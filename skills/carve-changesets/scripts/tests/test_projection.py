"""Recover-suffix preview projection checks, all of which run before any effect.

These cases moved here from the retired custom recovery executor's suite: the
projection still decides which suffix a recovery manifest may name, so its
ownership, lineage, provenance, and successor-tree proofs keep direct coverage.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import helpers  # noqa: E402
import projection as projection_mod  # noqa: E402
from common import CommandError  # noqa: E402
from legacy_helpers import chdir  # noqa: E402
from metadata import (  # noqa: E402
    ChangesetMetadata,
    SourceIdentity,
    embed_pr_metadata,
    parse_commit_message,
    stamp_commit_message,
)
from projection import project_suffix_recovery_from_live  # noqa: E402
from rehydrate import PullRequestRecord  # noqa: E402


class SuffixRecoveryProjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = Path(tempfile.mkdtemp())
        self.repo, self.bare, _ = helpers.init_repo(self.temp_dir)
        helpers.run(
            self.temp_dir,
            "git",
            "--git-dir",
            str(self.bare),
            "symbolic-ref",
            "HEAD",
            "refs/heads/main",
        )
        helpers.run(self.repo, "git", "checkout", "feature/report")
        (self.repo / "second.txt").write_text("second source part\n")
        helpers.run(self.repo, "git", "add", "second.txt")
        self.source_sha = helpers.commit(self.repo, "complete original source")
        helpers.run(self.repo, "git", "push", "-u", "origin", "feature/report")

        root = SourceIdentity("feature/report", self.source_sha)
        helpers.run(self.repo, "git", "checkout", "-b", "feature/report-1", "main")
        source_text = helpers.run(self.repo, "git", "show", "feature/report:source.txt")
        (self.repo / "source.txt").write_text(source_text + "\n")
        helpers.run(self.repo, "git", "add", "source.txt")
        first_metadata = ChangesetMetadata("part-1", 1, root.branch, root.sha)
        self.first_head = helpers.commit(
            self.repo, stamp_commit_message("feat: changeset 1", first_metadata)
        )
        helpers.run(self.repo, "git", "push", "-u", "origin", "feature/report-1")

        helpers.run(
            self.repo,
            "git",
            "checkout",
            "-b",
            "feature/report-2",
            "feature/report-1",
        )
        second_text = helpers.run(self.repo, "git", "show", "feature/report:second.txt")
        (self.repo / "second.txt").write_text(second_text + "\n")
        helpers.run(self.repo, "git", "add", "second.txt")
        second_metadata = ChangesetMetadata("part-2", 2, root.branch, root.sha)
        second_head = helpers.commit(
            self.repo, stamp_commit_message("feat: changeset 2", second_metadata)
        )
        helpers.run(self.repo, "git", "push", "-u", "origin", "feature/report-2")

        helpers.run(self.repo, "git", "checkout", "main")
        helpers.run(
            self.repo,
            "git",
            "merge",
            "--no-ff",
            "--no-edit",
            "feature/report-1",
        )
        merge_sha = helpers.run(self.repo, "git", "rev-parse", "HEAD")
        helpers.run(self.repo, "git", "push", "origin", "main")

        helpers.run(self.repo, "git", "checkout", "feature/report-2")
        helpers.run(
            self.repo,
            "git",
            "rebase",
            "--onto",
            "main",
            self.first_head,
            "feature/report-2",
        )
        propagated_head = helpers.run(self.repo, "git", "rev-parse", "HEAD")
        self.assertNotEqual(second_head, propagated_head)
        helpers.run(
            self.repo,
            "git",
            "push",
            "--force-with-lease",
            "origin",
            "feature/report-2",
        )

        (self.repo / "accepted-fix.txt").write_text("accepted review fix\n")
        helpers.run(self.repo, "git", "add", "accepted-fix.txt")
        self.fixed_head = helpers.commit(
            self.repo,
            stamp_commit_message("fix: accept review feedback", second_metadata),
        )
        helpers.run(self.repo, "git", "push", "origin", "feature/report-2")
        helpers.run(
            self.repo,
            "git",
            "branch",
            "feature/report-corrected",
            self.fixed_head,
        )
        helpers.run(
            self.repo,
            "git",
            "push",
            "-u",
            "origin",
            "feature/report-corrected",
        )
        self.successor_sha = self.fixed_head

        self.prs = {
            101: PullRequestRecord(
                number=101,
                head_branch="feature/report-1",
                head_sha=self.first_head,
                base_branch="main",
                state="MERGED",
                body=embed_pr_metadata("Position 1\n", first_metadata),
                title="Report (1 of 2)",
                merge_sha=merge_sha,
            ),
            102: PullRequestRecord(
                number=102,
                head_branch="feature/report-2",
                head_sha=self.fixed_head,
                base_branch="main",
                state="OPEN",
                body=embed_pr_metadata("Position 2\n", second_metadata),
                title="Report (2 of 2)",
            ),
        }

    def tearDown(self) -> None:
        shutil.rmtree(self.temp_dir)

    def _remote_head(self, branch: str) -> str:
        output = helpers.run(
            self.repo,
            "git",
            "ls-remote",
            "origin",
            f"refs/heads/{branch}",
        )
        return output.split()[0]

    def _live_pr(self, number: int, **_kwargs) -> PullRequestRecord:
        pr = self.prs[number]
        head = self._remote_head(pr.head_branch)
        if head != pr.head_sha:
            pr = PullRequestRecord(
                **{
                    **pr.__dict__,
                    "head_sha": head,
                    "head_rewrite_edges": pr.head_rewrite_edges
                    + ((pr.head_sha, head),),
                }
            )
            self.prs[number] = pr
        return pr

    def _all_live_prs(self, *_args, **_kwargs) -> list[PullRequestRecord]:
        return [self._live_pr(number) for number in sorted(self.prs)]

    def _prepare_completed_legacy_recovery(
        self, *, prove_boundary: bool, merge_tail: bool = False
    ) -> tuple[str, str, str]:
        root = SourceIdentity("origin", "feature/report", self.source_sha)
        prior = SourceIdentity("origin", "feature/report-reviewed", self.fixed_head)
        helpers.run(
            self.repo,
            "git",
            "branch",
            prior.branch,
            prior.sha,
        )
        helpers.run(
            self.repo,
            "git",
            "push",
            "-u",
            "origin",
            prior.branch,
        )
        prior_metadata = ChangesetMetadata(
            slug="part-2",
            index=2,
            source_branch=prior.branch,
            source_sha=prior.sha,
            source_lineage=(root, prior),
            recovery_from_head=self.fixed_head,
        )
        helpers.run(self.repo, "git", "checkout", "feature/report-2")
        helpers.run(
            self.repo,
            "git",
            "commit",
            "--amend",
            "-F",
            "-",
            input_text=stamp_commit_message(
                "fix: accept review feedback",
                prior_metadata,
            ),
        )
        boundary_head = helpers.run(self.repo, "git", "rev-parse", "HEAD")
        helpers.run(
            self.repo,
            "git",
            "push",
            "--force-with-lease",
            "origin",
            "feature/report-2",
        )

        if merge_tail:
            helpers.run(
                self.repo,
                "git",
                "checkout",
                "-b",
                "feature/report-side",
                boundary_head,
            )
            (self.repo / "legacy-side.txt").write_text("side history\n")
            helpers.run(self.repo, "git", "add", "legacy-side.txt")
            helpers.commit(
                self.repo,
                stamp_commit_message("fix: side history", prior_metadata),
            )
            helpers.run(self.repo, "git", "checkout", "feature/report-2")
        (self.repo / "legacy-follow-up.txt").write_text("later accepted fix\n")
        helpers.run(self.repo, "git", "add", "legacy-follow-up.txt")
        current_head = helpers.commit(
            self.repo,
            stamp_commit_message("fix: preserve later review fix", prior_metadata),
        )
        if merge_tail:
            helpers.run(
                self.repo,
                "git",
                "merge",
                "--no-ff",
                "--no-commit",
                "feature/report-side",
            )
            current_head = helpers.commit(
                self.repo,
                stamp_commit_message("fix: merge later history", prior_metadata),
            )
        helpers.run(self.repo, "git", "push", "origin", "feature/report-2")

        requested_branch = "feature/report-final"
        helpers.run(self.repo, "git", "branch", requested_branch, current_head)
        helpers.run(
            self.repo,
            "git",
            "push",
            "-u",
            "origin",
            requested_branch,
        )
        rewrite_edges = ((self.fixed_head, boundary_head),) if prove_boundary else ()
        self.prs[102] = PullRequestRecord(
            **{
                **self.prs[102].__dict__,
                "head_sha": current_head,
                "body": embed_pr_metadata("Position 2\n", prior_metadata),
                "head_rewrite_edges": rewrite_edges,
            }
        )
        return boundary_head, current_head, requested_branch

    def _push_v3_with_legacy_body(self, *, recovery_from_head: str) -> str:
        metadata = ChangesetMetadata(
            slug="part-2",
            source_lineage=(
                SourceIdentity("origin", "feature/report", self.source_sha),
                SourceIdentity(
                    "origin", "feature/report-corrected", self.successor_sha
                ),
            ),
            recovery_from_head=recovery_from_head,
        )
        helpers.run(self.repo, "git", "checkout", "feature/report-2")
        helpers.run(
            self.repo,
            "git",
            "commit",
            "--amend",
            "-F",
            "-",
            input_text=stamp_commit_message(
                "fix: accept review feedback",
                metadata,
            ),
        )
        head = helpers.run(self.repo, "git", "rev-parse", "HEAD")
        helpers.run(
            self.repo,
            "git",
            "push",
            "--force-with-lease",
            "origin",
            "feature/report-2",
        )
        return head

    def _restamp_open_suffix_as_native(self, *, identity_remote: str) -> str:
        metadata = ChangesetMetadata(
            slug="part-2",
            source_lineage=(
                SourceIdentity(
                    identity_remote,
                    "feature/report",
                    self.source_sha,
                ),
            ),
        )
        helpers.run(self.repo, "git", "checkout", "feature/report-2")
        helpers.run(
            self.repo,
            "git",
            "commit",
            "--amend",
            "-F",
            "-",
            input_text=stamp_commit_message("fix: accept review feedback", metadata),
        )
        head = helpers.run(self.repo, "git", "rev-parse", "HEAD")
        helpers.run(
            self.repo,
            "git",
            "push",
            "--force-with-lease",
            "origin",
            "feature/report-2",
        )
        self.prs[102] = PullRequestRecord(
            **{
                **self.prs[102].__dict__,
                "head_sha": head,
                "body": "Human-readable recovery context only.\n",
            }
        )
        return head

    def _run_recovery(
        self,
        *,
        successor_branch: str = "feature/report-corrected",
        successor_sha: str | None = None,
    ):
        """Project the recovery preview; every check here runs before any effect."""

        with (
            chdir(self.repo),
            mock.patch.object(
                projection_mod,
                "pull_requests_for_source",
                side_effect=self._all_live_prs,
            ),
            mock.patch.object(
                projection_mod, "pull_request_by_number", side_effect=self._live_pr
            ),
            mock.patch.object(projection_mod, "_verify_merged_on_base"),
        ):
            return project_suffix_recovery_from_live(
                source="feature/report",
                base="main",
                from_index=2,
                successor_branch=successor_branch,
                successor_sha=successor_sha or self.successor_sha,
                remote="origin",
            )

    def _named_refs(self) -> str:
        return helpers.run(
            self.repo,
            "git",
            "for-each-ref",
            "--format=%(refname) %(objectname)",
            "refs/heads",
            "refs/tags",
        )

    def test_projection_rebuilds_successor_without_moving_named_refs(self) -> None:
        refs_before = self._named_refs()
        checkout_before = helpers.run(
            self.repo, "git", "rev-parse", "--abbrev-ref", "HEAD"
        )

        projection = self._run_recovery()

        candidate = projection.candidates["feature/report-2"]
        self.assertNotEqual(self.fixed_head, candidate)
        self.assertEqual(
            helpers.run(
                self.repo, "git", "rev-parse", f"{self.successor_sha}^{{tree}}"
            ),
            helpers.run(self.repo, "git", "rev-parse", f"{candidate}^{{tree}}"),
        )
        metadata = parse_commit_message(
            helpers.run(self.repo, "git", "show", "-s", "--format=%B", candidate)
        )
        self.assertEqual(
            ("feature/report", "feature/report-corrected"),
            tuple(identity.branch for identity in metadata.source_lineage),
        )
        self.assertEqual(self.fixed_head, metadata.recovery_from_head)
        self.assertEqual(metadata, projection.metadata["feature/report-2"])
        self.assertEqual(refs_before, self._named_refs())
        self.assertEqual(
            checkout_before,
            helpers.run(self.repo, "git", "rev-parse", "--abbrev-ref", "HEAD"),
        )
        self.assertEqual(self.fixed_head, self._remote_head("feature/report-2"))

    def test_projection_rejects_successor_that_the_suffix_cannot_rebuild(self) -> None:
        helpers.run(
            self.repo,
            "git",
            "checkout",
            "-b",
            "feature/report-other",
            "feature/report-corrected",
        )
        (self.repo / "unrelated.txt").write_text("not in the suffix\n")
        helpers.run(self.repo, "git", "add", "unrelated.txt")
        other = helpers.commit(self.repo, "feat: unrelated successor content")
        helpers.run(self.repo, "git", "push", "-u", "origin", "feature/report-other")
        refs_before = self._named_refs()

        with self.assertRaisesRegex(CommandError, "does not recompose"):
            self._run_recovery(
                successor_branch="feature/report-other", successor_sha=other
            )

        self.assertEqual(refs_before, self._named_refs())

    def test_projection_requires_the_first_unmerged_position(self) -> None:
        with chdir(self.repo), self.assertRaisesRegex(CommandError, "first unmerged"):
            with (
                mock.patch.object(
                    projection_mod,
                    "pull_requests_for_source",
                    side_effect=self._all_live_prs,
                ),
                mock.patch.object(
                    projection_mod, "pull_request_by_number", side_effect=self._live_pr
                ),
                mock.patch.object(projection_mod, "_verify_merged_on_base"),
            ):
                project_suffix_recovery_from_live(
                    source="feature/report",
                    base="main",
                    from_index=1,
                    successor_branch="feature/report-corrected",
                    successor_sha=self.successor_sha,
                    remote="origin",
                )

    def test_public_recovery_rejects_unproven_legacy_successor_lineage(self) -> None:
        _, current_head, requested_branch = self._prepare_completed_legacy_recovery(
            prove_boundary=False
        )
        original_body = self.prs[102].body

        with self.assertRaisesRegex(
            CommandError,
            "Live suffix recovery state is invalid.*cannot prove",
        ):
            self._run_recovery(
                successor_branch=requested_branch,
                successor_sha=current_head,
            )

        self.assertEqual(current_head, self._remote_head("feature/report-2"))
        self.assertEqual(original_body, self.prs[102].body)

    def test_public_recovery_rejects_merge_in_legacy_successor_tail(self) -> None:
        _, current_head, requested_branch = self._prepare_completed_legacy_recovery(
            prove_boundary=True,
            merge_tail=True,
        )
        original_body = self.prs[102].body

        with self.assertRaisesRegex(
            CommandError,
            "Live suffix recovery state is invalid.*cannot prove",
        ):
            self._run_recovery(
                successor_branch=requested_branch,
                successor_sha=current_head,
            )

        self.assertEqual(current_head, self._remote_head("feature/report-2"))
        self.assertEqual(original_body, self.prs[102].body)

    def test_public_recovery_rejects_lineage_from_another_remote(self) -> None:
        self._restamp_open_suffix_as_native(identity_remote="upstream")

        with self.assertRaisesRegex(
            CommandError,
            "Live suffix recovery state is invalid.*root source",
        ):
            self._run_recovery()

    def test_recovery_rejects_original_source_mutation(self) -> None:
        helpers.run(self.repo, "git", "checkout", "feature/report")
        (self.repo / "mutated.txt").write_text("forbidden source advance\n")
        helpers.run(self.repo, "git", "add", "mutated.txt")
        helpers.commit(self.repo, "mutate original source")
        helpers.run(self.repo, "git", "push", "origin", "feature/report")

        with self.assertRaisesRegex(CommandError, "moved from"):
            self._run_recovery()

    def test_recovery_rejects_a_local_only_successor_before_remote_mutation(
        self,
    ) -> None:
        suffix_before = self._remote_head("feature/report-2")
        body_before = self.prs[102].body
        helpers.run(
            self.repo,
            "git",
            "push",
            "origin",
            "--delete",
            "feature/report-corrected",
        )

        with self.assertRaisesRegex(CommandError, "unavailable"):
            self._run_recovery()

        self.assertEqual(suffix_before, self._remote_head("feature/report-2"))
        self.assertEqual(body_before, self.prs[102].body)

    def test_recovery_rejects_stale_cached_successor_ref_before_remote_mutation(
        self,
    ) -> None:
        suffix_before = self._remote_head("feature/report-2")
        body_before = self.prs[102].body
        helpers.run(
            self.repo,
            "git",
            "config",
            "--replace-all",
            "remote.origin.fetch",
            "+refs/heads/main:refs/remotes/origin/main",
        )
        helpers.run(
            self.temp_dir,
            "git",
            "--git-dir",
            str(self.bare),
            "update-ref",
            "-d",
            "refs/heads/feature/report-corrected",
        )

        with self.assertRaisesRegex(CommandError, "unavailable"):
            self._run_recovery()

        self.assertEqual(suffix_before, self._remote_head("feature/report-2"))
        self.assertEqual(body_before, self.prs[102].body)

    def test_recovery_rejects_unowned_suffix_pr(self) -> None:
        self.prs[102] = PullRequestRecord(
            **{**self.prs[102].__dict__, "is_cross_repository": True}
        )

        with self.assertRaisesRegex(CommandError, "fork"):
            self._run_recovery()

    def test_recovery_rejects_legacy_head_without_pr_metadata(self) -> None:
        self.prs[102] = PullRequestRecord(
            **{**self.prs[102].__dict__, "body": "Position 2\n"}
        )
        suffix_before = self._remote_head("feature/report-2")
        body_before = self.prs[102].body

        with self.assertRaisesRegex(CommandError, "lacks required legacy metadata"):
            self._run_recovery()

        self.assertEqual(suffix_before, self._remote_head("feature/report-2"))
        self.assertEqual(body_before, self.prs[102].body)

    def test_interrupted_resume_rejects_unproven_same_metadata_predecessor(
        self,
    ) -> None:
        older_same_metadata = helpers.run(
            self.repo, "git", "rev-parse", f"{self.fixed_head}^"
        )
        forged_head = self._push_v3_with_legacy_body(
            recovery_from_head=older_same_metadata
        )
        self.prs[102] = PullRequestRecord(
            **{**self.prs[102].__dict__, "body": "Position 2\n"}
        )
        body_before = self.prs[102].body

        with self.assertRaisesRegex(CommandError, "cannot prove|unsupported"):
            self._run_recovery()

        self.assertEqual(forged_head, self._remote_head("feature/report-2"))
        self.assertEqual(body_before, self.prs[102].body)

    def test_interrupted_resume_rejects_conflicting_legacy_pr_evidence(self) -> None:
        pushed_head = self._push_v3_with_legacy_body(recovery_from_head=self.fixed_head)
        conflicting = ChangesetMetadata(
            "foreign-part",
            2,
            "feature/report",
            self.source_sha,
        )
        self.prs[102] = PullRequestRecord(
            **{
                **self.prs[102].__dict__,
                "body": embed_pr_metadata("Tampered position 2\n", conflicting),
            }
        )
        body_before = self.prs[102].body

        with self.assertRaisesRegex(CommandError, "unsupported|cannot prove"):
            self._run_recovery()

        self.assertEqual(pushed_head, self._remote_head("feature/report-2"))
        self.assertEqual(body_before, self.prs[102].body)

    def test_interrupted_resume_requires_exact_predecessor_pr_evidence(self) -> None:
        pushed_head = self._push_v3_with_legacy_body(recovery_from_head=self.fixed_head)
        wrong_position = ChangesetMetadata(
            "part-2",
            3,
            "feature/report",
            self.source_sha,
        )
        self.prs[102] = PullRequestRecord(
            **{
                **self.prs[102].__dict__,
                "body": embed_pr_metadata("Tampered position 2\n", wrong_position),
            }
        )
        body_before = self.prs[102].body

        with self.assertRaisesRegex(CommandError, "cannot prove"):
            self._run_recovery()

        self.assertEqual(pushed_head, self._remote_head("feature/report-2"))
        self.assertEqual(body_before, self.prs[102].body)

    def test_interrupted_resume_rejects_malformed_legacy_pr_evidence(self) -> None:
        pushed_head = self._push_v3_with_legacy_body(recovery_from_head=self.fixed_head)
        malformed = (
            "Tampered position 2\n\n"
            "<!-- carve-changesets:metadata:v1\n"
            "{not-json}\n"
            "-->\n"
        )
        self.prs[102] = PullRequestRecord(
            **{**self.prs[102].__dict__, "body": malformed}
        )

        with self.assertRaisesRegex(CommandError, "unsupported|cannot prove"):
            self._run_recovery()

        self.assertEqual(pushed_head, self._remote_head("feature/report-2"))
        self.assertEqual(malformed, self.prs[102].body)


if __name__ == "__main__":
    unittest.main()
