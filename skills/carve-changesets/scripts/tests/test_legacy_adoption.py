from __future__ import annotations

import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = TESTS_DIR.parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cli as cli_mod  # noqa: E402
import helpers  # noqa: E402
from adoption import ADOPTED, BLOCKED, adopt_legacy_native_stack  # noqa: E402
from common import CommandError  # noqa: E402
from gh_stack import (  # noqa: E402
    GhStackProfile,
    ProfileProbeResult,
    StackCapability,
)
from legacy_helpers import chdir  # noqa: E402
from metadata import (  # noqa: E402
    ChangesetMetadata,
    embed_pr_metadata,
    parse_commit_message,
    stamp_commit_message,
)
from rehydrate import PullRequestRecord  # noqa: E402

SOURCE = "feature/report"
LAYERS = (f"{SOURCE}-1", f"{SOURCE}-2")


def _probe(*capabilities: StackCapability) -> ProfileProbeResult:
    profile = GhStackProfile(
        version="gh stack version reviewed",
        source_revision="reviewed",
        capabilities=frozenset(capabilities),
    )
    return ProfileProbeResult(
        status="supported",
        observed_version=profile.version,
        observed_surfaces=(),
        profile=profile,
        blocker=None,
    )


REVIEWED_PROBE = _probe(
    StackCapability.LOCAL_INIT,
    StackCapability.VIEW_JSON,
    StackCapability.LOCAL_REBASE_NO_TRUNK,
)


class RecordingNativeClient:
    """Answer gh stack init/view for the branches it was asked to adopt."""

    def __init__(self, repo: Path) -> None:
        self.repo = repo
        self.init_calls: list[tuple[str, tuple[str, ...]]] = []
        self.link_calls = 0

    def init(self, *, base: str, branches) -> None:
        self.init_calls.append((base, tuple(branches)))

    def link(self, *args, **kwargs) -> None:  # pragma: no cover - must not run
        self.link_calls += 1
        raise AssertionError("legacy adoption must never invoke the link subcommand")

    def view_json(self, *, allow_state_refresh: bool) -> dict[str, object]:
        if not allow_state_refresh:
            raise AssertionError("adoption did not authorize native readback")
        base, branches = self.init_calls[-1]
        predecessor = helpers.run(
            self.repo, "git", "rev-parse", f"refs/remotes/origin/{base}"
        )
        layers: list[dict[str, object]] = []
        for index, branch in enumerate(branches):
            head = helpers.run(self.repo, "git", "rev-parse", f"refs/heads/{branch}")
            layers.append(
                {
                    "name": branch,
                    "head": head,
                    "base": predecessor,
                    "isCurrent": index == len(branches) - 1,
                    "isMerged": False,
                    "isQueued": False,
                    "needsRebase": False,
                    "pr": None,
                }
            )
            predecessor = head
        return {"trunk": base, "currentBranch": branches[-1], "branches": layers}


class LegacyAdoptionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path(tempfile.mkdtemp())
        self.repo, self.bare, self.source_sha = helpers.init_repo(self.temp_dir)
        self.heads: dict[str, str] = {}
        self.metadata: dict[str, ChangesetMetadata] = {}
        previous = "main"
        contents = ("partial source\n", "complete source\n")
        for index, (branch, content) in enumerate(zip(LAYERS, contents), start=1):
            helpers.run(self.repo, "git", "checkout", "-b", branch, previous)
            (self.repo / "source.txt").write_text(content)
            helpers.run(self.repo, "git", "add", "source.txt")
            metadata = ChangesetMetadata(
                slug=f"part-{index}",
                index=index,
                source_branch=SOURCE,
                source_sha=self.source_sha,
            )
            self.metadata[branch] = metadata
            self.heads[branch] = helpers.commit(
                self.repo, stamp_commit_message(f"feat: changeset {index}", metadata)
            )
            helpers.run(self.repo, "git", "push", "-u", "origin", branch)
            previous = branch
        helpers.run(self.repo, "git", "checkout", SOURCE)
        self.client = RecordingNativeClient(self.repo)

    def tearDown(self) -> None:
        shutil.rmtree(self.temp_dir)

    def _open_pull_requests(self) -> list[PullRequestRecord]:
        return [
            PullRequestRecord(
                number=200 + index,
                head_branch=branch,
                head_sha=self.heads[branch],
                base_branch="main" if index == 1 else LAYERS[index - 2],
                state="OPEN",
                body=embed_pr_metadata(
                    f"## This Changeset ({index} of 2)\n", self.metadata[branch]
                ),
            )
            for index, branch in enumerate(LAYERS, start=1)
        ]

    def _adopt(
        self,
        *,
        pull_requests=(),
        branch_pull_requests=None,
        probe=REVIEWED_PROBE,
        authority=True,
    ):
        """Adopt with a bulk listing and a per-branch lookup.

        The lookup defaults to the bulk records for that branch, matching a
        repository whose bulk listing is complete.
        """

        by_branch = list(
            pull_requests if branch_pull_requests is None else branch_pull_requests
        )
        self.branch_lookups: list[str] = []

        def lookup(branch: str) -> list[PullRequestRecord]:
            self.branch_lookups.append(branch)
            return [record for record in by_branch if record.head_branch == branch]

        with (
            chdir(self.repo),
            mock.patch("adoption.probe_profile", return_value=probe),
        ):
            return adopt_legacy_native_stack(
                source=SOURCE,
                base="main",
                remote="origin",
                pull_requests=list(pull_requests),
                pull_requests_for_branch=lookup,
                allow_local_stack_state=authority,
                client=self.client,
            )

    def _current_heads(self) -> dict[str, str]:
        return {
            branch: helpers.run(self.repo, "git", "rev-parse", f"refs/heads/{branch}")
            for branch in LAYERS
        }

    def test_unpublished_v1_chain_adopts_in_place_without_rewriting_heads(
        self,
    ) -> None:
        result = self._adopt()

        self.assertEqual(ADOPTED, result.state, result.blocker)
        self.assertEqual([("main", LAYERS)], self.client.init_calls)
        self.assertEqual(tuple(self.heads.items()), result.layers)
        self.assertEqual(self.heads, self._current_heads())
        for branch in LAYERS:
            message = helpers.run(self.repo, "git", "show", "-s", "--format=%B", branch)
            self.assertEqual(1, parse_commit_message(message).version)
        self.assertEqual(
            SOURCE, helpers.run(self.repo, "git", "rev-parse", "--abbrev-ref", "HEAD")
        )
        self.assertEqual(
            f"origin {SOURCE} @ {self.source_sha}", result.active_source.trailer
        )

    def test_open_pull_requests_block_native_registration_before_any_effect(
        self,
    ) -> None:
        result = self._adopt(pull_requests=self._open_pull_requests())

        self.assertEqual(BLOCKED, result.state)
        self.assertIn("#201, #202", result.blocker)
        self.assertIn("fenced_submit", result.blocker)
        self.assertIn("link subcommand of gh stack is never used", result.blocker)
        self.assertIn("no local or remote state changed", result.next_action)
        self.assertEqual([], self.client.init_calls)
        self.assertEqual(0, self.client.link_calls)
        self.assertEqual(self.heads, self._current_heads())

    def test_open_pull_requests_missing_from_bulk_listing_still_block(self) -> None:
        result = self._adopt(
            pull_requests=(), branch_pull_requests=self._open_pull_requests()
        )

        self.assertEqual(BLOCKED, result.state)
        self.assertIn("#201, #202", result.blocker)
        self.assertIn("fenced_submit", result.blocker)
        self.assertEqual(list(LAYERS), self.branch_lookups)
        self.assertEqual([], self.client.init_calls)
        self.assertEqual(self.heads, self._current_heads())

    def test_fenced_submit_capability_alone_does_not_unblock_registration(
        self,
    ) -> None:
        probe = _probe(
            StackCapability.LOCAL_INIT,
            StackCapability.VIEW_JSON,
            StackCapability.FENCED_SUBMIT,
        )

        result = self._adopt(pull_requests=self._open_pull_requests(), probe=probe)

        self.assertEqual(BLOCKED, result.state)
        self.assertIn("no fenced native submit adoption executor", result.blocker)
        self.assertEqual([], self.client.init_calls)

    def test_pull_request_metadata_disagreement_blocks_before_any_effect(
        self,
    ) -> None:
        pull_requests = self._open_pull_requests()
        forged = ChangesetMetadata(
            slug="forged",
            index=1,
            source_branch=SOURCE,
            source_sha=self.source_sha,
        )
        pull_requests[0] = PullRequestRecord(
            **{
                **pull_requests[0].__dict__,
                "body": embed_pr_metadata("## Forged\n", forged),
            }
        )

        result = self._adopt(pull_requests=pull_requests)

        self.assertEqual(BLOCKED, result.state)
        self.assertIn("legacy chain proof failed", result.blocker)
        self.assertIn("metadata disagrees", result.blocker)
        self.assertEqual([], self.client.init_calls)

    def test_chain_that_no_longer_reproduces_its_source_blocks(self) -> None:
        helpers.run(self.repo, "git", "checkout", LAYERS[1])
        (self.repo / "source.txt").write_text("divergent result\n")
        helpers.run(self.repo, "git", "add", "source.txt")
        helpers.run(self.repo, "git", "commit", "--amend", "--no-edit")
        helpers.run(self.repo, "git", "push", "--force", "origin", f"HEAD:{LAYERS[1]}")
        helpers.run(self.repo, "git", "checkout", SOURCE)

        result = self._adopt()

        self.assertEqual(BLOCKED, result.state)
        self.assertIn("does not reproduce its active source", result.blocker)
        self.assertEqual([], self.client.init_calls)

    def test_remote_layer_moved_after_last_fetch_blocks_before_init(self) -> None:
        helpers.run(
            self.temp_dir,
            "git",
            "--git-dir",
            str(self.bare),
            "update-ref",
            f"refs/heads/{LAYERS[1]}",
            self.heads[LAYERS[0]],
        )

        result = self._adopt()

        self.assertEqual(BLOCKED, result.state)
        self.assertIn(
            f"open layer {LAYERS[1]} is at {self.heads[LAYERS[0]]}", result.blocker
        )
        self.assertIn("no local or remote state changed", result.next_action)
        self.assertEqual([], self.client.init_calls)
        self.assertEqual(self.heads, self._current_heads())

    def test_dirty_tree_refuses_before_any_effect(self) -> None:
        (self.repo / "untracked.txt").write_text("not committed\n")

        with self.assertRaisesRegex(CommandError, "Working tree is not clean"):
            self._adopt()

        self.assertEqual([], self.client.init_calls)
        self.assertEqual(
            SOURCE, helpers.run(self.repo, "git", "rev-parse", "--abbrev-ref", "HEAD")
        )

    def _advance_main(self) -> None:
        helpers.run(self.repo, "git", "checkout", "main")
        (self.repo / "trunk.txt").write_text("trunk moved\n")
        helpers.run(self.repo, "git", "add", "trunk.txt")
        helpers.commit(self.repo, "trunk advance")
        helpers.run(self.repo, "git", "push", "origin", "main")
        helpers.run(self.repo, "git", "checkout", SOURCE)

    def test_layers_behind_current_trunk_name_a_runnable_action(self) -> None:
        self._advance_main()

        result = self._adopt()

        self.assertEqual(BLOCKED, result.state)
        self.assertIn("predecessor_ancestry_broken", result.blocker)
        self.assertIn("onto origin/main", result.next_action)
        self.assertIn("create-chain", result.next_action)
        self.assertNotIn("repair", result.next_action)
        self.assertEqual([], self.client.init_calls)

    def test_stale_trunk_tracking_ref_blocks_before_init(self) -> None:
        self._advance_main()
        helpers.run(
            self.repo,
            "git",
            "update-ref",
            "refs/remotes/origin/main",
            helpers.run(self.repo, "git", "rev-parse", "main~1"),
        )

        result = self._adopt()

        self.assertEqual(BLOCKED, result.state)
        self.assertIn("local tracking ref", result.blocker)
        self.assertIn("fetch origin", result.next_action)
        self.assertEqual([], self.client.init_calls)

    def _merge_first_layer(self) -> list[PullRequestRecord]:
        helpers.run(self.repo, "git", "checkout", "main")
        helpers.run(self.repo, "git", "merge", "--no-ff", "--no-edit", LAYERS[0])
        merge_sha = helpers.run(self.repo, "git", "rev-parse", "HEAD")
        helpers.run(self.repo, "git", "push", "origin", "main")
        helpers.run(self.repo, "git", "checkout", SOURCE)
        return [
            PullRequestRecord(
                number=201,
                head_branch=LAYERS[0],
                head_sha=self.heads[LAYERS[0]],
                base_branch="main",
                state="MERGED",
                body=embed_pr_metadata(
                    "## This Changeset (1 of 2)\n", self.metadata[LAYERS[0]]
                ),
                merge_sha=merge_sha,
            )
        ]

    def test_open_layer_not_on_trunk_after_merged_prefix_blocks_before_init(
        self,
    ) -> None:
        pull_requests = self._merge_first_layer()

        result = self._adopt(pull_requests=pull_requests)

        self.assertEqual(BLOCKED, result.state, result.blocker)
        self.assertIn(LAYERS[1], result.blocker)
        self.assertIn("create-chain", result.next_action)
        self.assertIn("no local or remote state changed", result.next_action)
        self.assertEqual((LAYERS[0],), result.merged_prefix)
        self.assertEqual([], self.client.init_calls)
        self.assertEqual(self.heads, self._current_heads())

    def test_open_layer_rebased_onto_trunk_after_merged_prefix_adopts(
        self,
    ) -> None:
        pull_requests = self._merge_first_layer()
        helpers.run(self.repo, "git", "checkout", LAYERS[1])
        helpers.run(self.repo, "git", "rebase", "--onto", "main", LAYERS[0])
        helpers.run(self.repo, "git", "push", "--force", "origin", f"HEAD:{LAYERS[1]}")
        helpers.run(self.repo, "git", "checkout", SOURCE)

        result = self._adopt(pull_requests=pull_requests)

        self.assertEqual(ADOPTED, result.state, result.blocker)
        self.assertEqual([("main", (LAYERS[1],))], self.client.init_calls)
        self.assertEqual((LAYERS[0],), result.merged_prefix)

    def test_native_v3_chain_is_not_adopted_as_legacy(self) -> None:
        helpers.run(self.repo, "git", "checkout", LAYERS[1])
        message = helpers.run(self.repo, "git", "show", "-s", "--format=%B", "HEAD")
        native = ChangesetMetadata(
            slug="part-2",
            source_lineage=self.metadata[LAYERS[1]].source_lineage,
        )
        helpers.run(
            self.repo,
            "git",
            "commit",
            "--amend",
            "-F",
            "-",
            input_text=stamp_commit_message(message.split("\n\n")[0], native),
        )
        helpers.run(self.repo, "git", "push", "--force", "origin", f"HEAD:{LAYERS[1]}")
        helpers.run(self.repo, "git", "checkout", SOURCE)

        result = self._adopt()

        self.assertEqual(BLOCKED, result.state)
        self.assertIn("not legacy", result.blocker)
        self.assertEqual([], self.client.init_calls)

    def test_unsupported_profile_blocks_before_proof(self) -> None:
        result = self._adopt(probe=_probe(StackCapability.VIEW_JSON))

        self.assertEqual(BLOCKED, result.state)
        self.assertIn("local_init", result.blocker)
        self.assertEqual([], self.client.init_calls)

    def test_adoption_requires_local_stack_authority(self) -> None:
        with self.assertRaisesRegex(CommandError, "--ack-local-stack-state"):
            self._adopt(authority=False)
        self.assertEqual([], self.client.init_calls)

    def test_cli_renders_one_structured_blocker_and_fails(self) -> None:
        stdout = io.StringIO()
        with (
            chdir(self.repo),
            mock.patch("adoption.probe_profile", return_value=REVIEWED_PROBE),
            mock.patch("adoption.GhStackClient", return_value=self.client),
            mock.patch.object(cli_mod, "pull_requests_for_source", return_value=[]),
            mock.patch.object(
                cli_mod,
                "pull_requests_for_branch",
                side_effect=lambda _source, branch, **_kwargs: [
                    record
                    for record in self._open_pull_requests()
                    if record.head_branch == branch
                ],
            ),
            redirect_stdout(stdout),
        ):
            exit_code = cli_mod.main(
                [
                    "adopt",
                    "--source",
                    SOURCE,
                    "--base",
                    "main",
                    "--ack-local-stack-state",
                ]
            )

        payload = json.loads(stdout.getvalue().split("[ERROR]")[0])
        self.assertEqual(1, exit_code)
        self.assertEqual("legacy_adoption", payload["operation"])
        self.assertEqual(BLOCKED, payload["state"])
        self.assertIn("fenced_submit", payload["blocker"])
        self.assertEqual([], self.client.init_calls)

    def test_cli_renders_adopted_layers(self) -> None:
        stdout = io.StringIO()
        with (
            chdir(self.repo),
            mock.patch("adoption.probe_profile", return_value=REVIEWED_PROBE),
            mock.patch("adoption.GhStackClient", return_value=self.client),
            mock.patch.object(cli_mod, "pull_requests_for_source", return_value=[]),
            mock.patch.object(cli_mod, "pull_requests_for_branch", return_value=[]),
            redirect_stdout(stdout),
        ):
            exit_code = cli_mod.main(
                [
                    "adopt",
                    "--source",
                    SOURCE,
                    "--base",
                    "main",
                    "--ack-local-stack-state",
                ]
            )

        payload = json.loads(stdout.getvalue())
        self.assertEqual(0, exit_code)
        self.assertEqual(ADOPTED, payload["state"])
        self.assertEqual(
            [{"branch": branch, "head": self.heads[branch]} for branch in LAYERS],
            payload["layers"],
        )


if __name__ == "__main__":
    unittest.main()
