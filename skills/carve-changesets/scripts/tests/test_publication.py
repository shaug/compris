"""Read-only provenance checks that gate every native push preview."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

import helpers  # noqa: E402
import publication as publication_mod  # noqa: E402
from chain import create_chain  # noqa: E402
from common import CommandError  # noqa: E402
from legacy_helpers import chdir, init_remote, init_repo, run  # noqa: E402
from metadata import (  # noqa: E402
    ChangesetMetadata,
    SourceIdentity,
    stamp_commit_message,
)

CHAIN = ("feature/test-1", "feature/test-2")


def _amend(repo_dir: Path, branch: str, message: str) -> None:
    run(["git", "checkout", branch], cwd=repo_dir)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as message_file:
        message_file.write(message)
        message_file.flush()
        run(["git", "commit", "--amend", "-F", message_file.name], cwd=repo_dir)


class PublicationLineageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.repo_dir, self.plan = init_repo()
        self.remote_dir = init_remote(self.repo_dir)

    def tearDown(self) -> None:
        shutil.rmtree(self.repo_dir)
        shutil.rmtree(self.remote_dir.parent)

    def _verify(self, heads=CHAIN, *, remote: str = "origin"):
        with chdir(self.repo_dir):
            return publication_mod.verify_lineage_for_publication(heads, remote=remote)

    def _push(self, *branches: str, force: bool = False) -> None:
        for branch in branches:
            command = ["git", "push", "origin", branch]
            if force:
                command.insert(2, "--force")
            run(command, cwd=self.repo_dir)

    def test_consistent_native_lineage_is_returned(self) -> None:
        with chdir(self.repo_dir):
            create_chain(self.plan)
        self._push("feature/test")
        source_sha = run(
            ["git", "rev-parse", "feature/test"], cwd=self.repo_dir
        ).stdout.strip()

        lineage = self._verify()

        self.assertEqual(
            (SourceIdentity("origin", "feature/test", source_sha),), lineage
        )

    def test_successor_lineage_is_routed_to_suffix_recovery(self) -> None:
        with chdir(self.repo_dir):
            create_chain(self.plan)
        source_sha = run(
            ["git", "rev-parse", "feature/test"], cwd=self.repo_dir
        ).stdout.strip()
        run(["git", "branch", "feature/test-corrected", source_sha], cwd=self.repo_dir)
        self._push("feature/test", "feature/test-corrected")
        lineage = (
            SourceIdentity("origin", "feature/test", source_sha),
            SourceIdentity("origin", "feature/test-corrected", source_sha),
        )
        for index, branch in enumerate(CHAIN, start=1):
            _amend(
                self.repo_dir,
                branch,
                stamp_commit_message(
                    f"feat: changeset {index}",
                    ChangesetMetadata(
                        slug=f"part-{index}",
                        source_lineage=lineage,
                        recovery_from_head="f" * 40,
                    ),
                ),
            )

        with self.assertRaisesRegex(CommandError, "recover-suffix"):
            self._verify()

    def test_a_different_stamped_remote_is_rejected(self) -> None:
        with chdir(self.repo_dir):
            create_chain(self.plan, remote="upstream")
        self._push("feature/test")

        with self.assertRaisesRegex(CommandError, "records remote"):
            self._verify()

    def test_pattern_lineage_branch_is_rejected(self) -> None:
        with chdir(self.repo_dir):
            create_chain(self.plan)
        self._push("feature/test")
        for branch in CHAIN:
            message = run(
                ["git", "show", "-s", "--format=%B", branch], cwd=self.repo_dir
            ).stdout.replace(
                "Changeset-Source: origin feature/test @ ",
                "Changeset-Source: origin feature/* @ ",
            )
            _amend(self.repo_dir, branch, message)

        with self.assertRaisesRegex(
            CommandError, "branch.*valid literal|invalid source identity"
        ):
            self._verify()

    def test_non_exact_remote_lineage_response_is_rejected(self) -> None:
        with chdir(self.repo_dir):
            create_chain(self.plan)
        self._push("feature/test")
        source_sha = run(
            ["git", "rev-parse", "feature/test"], cwd=self.repo_dir
        ).stdout.strip()
        actual_git = publication_mod.git

        def duplicate_remote_ref(*args, **kwargs):
            if args[0] == "ls-remote" and args[-1] == "refs/heads/feature/test":
                return subprocess.CompletedProcess(
                    args,
                    0,
                    (
                        f"{source_sha}\trefs/heads/feature/test\n"
                        f"{source_sha}\trefs/heads/feature/test\n"
                    ),
                    "",
                )
            return actual_git(*args, **kwargs)

        with mock.patch.object(
            publication_mod, "git", side_effect=duplicate_remote_ref
        ):
            with self.assertRaisesRegex(CommandError, "one exact branch ref"):
                self._verify()

    def test_divergent_layer_lineage_is_rejected(self) -> None:
        with chdir(self.repo_dir):
            create_chain(self.plan)
        run(["git", "branch", "feature/alternate", "main"], cwd=self.repo_dir)
        self._push("feature/test", "feature/alternate")
        alternate_sha = run(
            ["git", "rev-parse", "feature/alternate"], cwd=self.repo_dir
        ).stdout.strip()
        _amend(
            self.repo_dir,
            "feature/test-2",
            stamp_commit_message(
                "cs2",
                ChangesetMetadata(
                    slug="rest",
                    source_lineage=(
                        SourceIdentity("origin", "feature/alternate", alternate_sha),
                    ),
                ),
            ),
        )

        with self.assertRaisesRegex(CommandError, "consistent source lineage"):
            self._verify()

    def test_legacy_metadata_is_rejected_for_new_publication(self) -> None:
        with chdir(self.repo_dir):
            create_chain(self.plan)
        self._push("feature/test")
        source_sha = run(
            ["git", "rev-parse", "feature/test"], cwd=self.repo_dir
        ).stdout.strip()
        _amend(
            self.repo_dir,
            "feature/test-1",
            stamp_commit_message(
                "cs1", ChangesetMetadata("a-only", 1, "feature/test", source_sha)
            ),
        )

        with self.assertRaisesRegex(CommandError, "native v3 identity"):
            self._verify()

    def test_lineage_reads_the_branch_when_a_tag_has_the_same_name(self) -> None:
        with chdir(self.repo_dir):
            create_chain(self.plan)
        self._push("feature/test")
        branch = CHAIN[0]
        valid_head = run(
            ["git", "rev-parse", f"refs/heads/{branch}"], cwd=self.repo_dir
        ).stdout.strip()
        run(["git", "tag", branch, valid_head], cwd=self.repo_dir)
        run(["git", "checkout", branch], cwd=self.repo_dir)
        helpers.run(
            self.repo_dir,
            "git",
            "commit",
            "--amend",
            "-F",
            "-",
            input_text="feat: branch metadata is intentionally legacy\n",
        )

        with self.assertRaisesRegex(CommandError, "invalid source identity"):
            self._verify((branch,))


class RemoteBranchHeadTests(unittest.TestCase):
    def test_remote_branch_lookups_share_one_exact_parser(self) -> None:
        valid = mock.Mock(returncode=0, stdout=f"{'a' * 40} refs/heads/feature/test\n")
        with mock.patch.object(publication_mod, "git", return_value=valid):
            self.assertEqual(
                "a" * 40, publication_mod.remote_branch_head("origin", "feature/test")
            )
            self.assertEqual(
                "a" * 40,
                publication_mod.remote_identity_head(
                    SourceIdentity("origin", "feature/test", "a" * 40)
                ),
            )

        malformed = mock.Mock(returncode=0, stdout="short refs/heads/feature/test\n")
        with mock.patch.object(publication_mod, "git", return_value=malformed):
            with self.assertRaisesRegex(CommandError, "one exact branch ref"):
                publication_mod.remote_branch_head("origin", "feature/test")

        missing = mock.Mock(returncode=0, stdout="")
        with mock.patch.object(publication_mod, "git", return_value=missing):
            self.assertIsNone(
                publication_mod.remote_branch_head("origin", "feature/test")
            )
            with self.assertRaisesRegex(CommandError, "is unavailable"):
                publication_mod.remote_identity_head(
                    SourceIdentity("origin", "feature/test", "a" * 40)
                )


if __name__ == "__main__":
    unittest.main()
