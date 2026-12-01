from __future__ import annotations

import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import github as github_mod  # noqa: E402
from common import CommandError  # noqa: E402
from legacy_helpers import chdir, init_repo, run  # noqa: E402


class GithubTests(unittest.TestCase):
    def test_pr_discovery_preserves_draft_queue_and_auto_merge_fence_state(
        self,
    ) -> None:
        pull_request = {
            "number": 92,
            "headRefName": "feature/test-1",
            "headRefOid": "c" * 40,
            "baseRefName": "main",
            "state": "OPEN",
            "body": "Current body\n",
            "title": "Current title",
            "mergeCommit": None,
            "isCrossRepository": False,
            "isDraft": True,
            "mergeStateStatus": "CLEAN",
            "autoMergeRequest": {"enabledAt": "2026-09-25T00:00:00Z"},
        }
        timeline = {
            "data": {
                "repository": {
                    "pullRequest": {
                        "mergeQueueEntry": {"id": "MQE_queued"},
                        "timelineItems": {
                            "nodes": [],
                            "pageInfo": {
                                "hasNextPage": False,
                                "endCursor": None,
                            },
                        },
                    }
                }
            }
        }
        with (
            mock.patch.object(
                github_mod,
                "github_repo_for_remote",
                return_value="github.com/acme/widgets",
            ),
            mock.patch.object(
                github_mod, "gh_json", side_effect=([pull_request], timeline)
            ),
        ):
            record = github_mod.pull_requests_for_source("feature/test")[0]

        self.assertTrue(record.draft)
        self.assertTrue(record.queued)
        self.assertTrue(record.auto_merge)
        self.assertEqual("CLEAN", record.merge_state_status)

    def test_pr_discovery_rejects_missing_or_malformed_transition_fields(self) -> None:
        valid = {
            "number": 92,
            "headRefName": "feature/test-1",
            "headRefOid": "c" * 40,
            "baseRefName": "main",
            "state": "OPEN",
            "body": "Human context only.\n",
            "title": "Feature (1 of 1)",
            "mergeCommit": None,
            "isCrossRepository": False,
            "isDraft": False,
            "mergeStateStatus": "CLEAN",
            "autoMergeRequest": None,
        }
        timeline = {
            "data": {
                "repository": {
                    "pullRequest": {
                        "mergeQueueEntry": None,
                        "timelineItems": {
                            "nodes": [],
                            "pageInfo": {
                                "hasNextPage": False,
                                "endCursor": None,
                            },
                        },
                    }
                }
            }
        }
        invalid_values = {
            "isDraft": (None, "false", 0),
            "autoMergeRequest": (False, "enabled", []),
            "mergeStateStatus": (None, "", 7),
        }

        for field, values in invalid_values.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    pull_request = {**valid, field: value}
                    with (
                        mock.patch.object(
                            github_mod,
                            "github_repo_for_remote",
                            return_value="github.com/acme/widgets",
                        ),
                        mock.patch.object(
                            github_mod,
                            "gh_json",
                            side_effect=([pull_request], timeline),
                        ),
                    ):
                        with self.assertRaisesRegex(CommandError, f"valid {field}"):
                            github_mod.pull_requests_for_source("feature/test")

        for field in invalid_values:
            with self.subTest(field=field, value="missing"):
                pull_request = dict(valid)
                del pull_request[field]
                with (
                    mock.patch.object(
                        github_mod,
                        "github_repo_for_remote",
                        return_value="github.com/acme/widgets",
                    ),
                    mock.patch.object(
                        github_mod,
                        "gh_json",
                        side_effect=([pull_request], timeline),
                    ),
                ):
                    with self.assertRaisesRegex(CommandError, f"valid {field}"):
                        github_mod.pull_requests_for_source("feature/test")

    def test_pr_discovery_rejects_missing_or_malformed_queue_evidence(self) -> None:
        pull_request = {
            "number": 92,
            "headRefName": "feature/test-1",
            "headRefOid": "c" * 40,
            "baseRefName": "main",
            "state": "OPEN",
            "body": "Human context only.\n",
            "title": "Feature (1 of 1)",
            "mergeCommit": None,
            "isCrossRepository": False,
            "isDraft": False,
            "mergeStateStatus": "CLEAN",
            "autoMergeRequest": None,
        }
        base_timeline = {
            "nodes": [],
            "pageInfo": {"hasNextPage": False, "endCursor": None},
        }

        for queue_value in (False, "queued", {}, {"id": ""}, {"id": 7}):
            with self.subTest(queue_value=queue_value):
                timeline = {
                    "data": {
                        "repository": {
                            "pullRequest": {
                                "mergeQueueEntry": queue_value,
                                "timelineItems": base_timeline,
                            }
                        }
                    }
                }
                with (
                    mock.patch.object(
                        github_mod,
                        "github_repo_for_remote",
                        return_value="github.com/acme/widgets",
                    ),
                    mock.patch.object(
                        github_mod,
                        "gh_json",
                        side_effect=([pull_request], timeline),
                    ),
                ):
                    with self.assertRaisesRegex(CommandError, "merge-queue evidence"):
                        github_mod.pull_requests_for_source("feature/test")

        missing = {
            "data": {"repository": {"pullRequest": {"timelineItems": base_timeline}}}
        }
        with (
            mock.patch.object(
                github_mod,
                "github_repo_for_remote",
                return_value="github.com/acme/widgets",
            ),
            mock.patch.object(
                github_mod,
                "gh_json",
                side_effect=([pull_request], missing),
            ),
        ):
            with self.assertRaisesRegex(CommandError, "merge-queue evidence"):
                github_mod.pull_requests_for_source("feature/test")

    def test_pr_discovery_rejects_incomplete_force_push_history(self) -> None:
        pull_request = {
            "number": 92,
            "headRefName": "feature/test-1",
            "headRefOid": "c" * 40,
            "baseRefName": "main",
            "state": "OPEN",
            "body": "Human context only.\n",
            "title": "Feature (1 of 2)",
            "mergeCommit": None,
            "isCrossRepository": False,
            "isDraft": False,
            "mergeStateStatus": "CLEAN",
            "autoMergeRequest": None,
        }
        timeline = {
            "data": {
                "repository": {
                    "pullRequest": {
                        "mergeQueueEntry": None,
                        "timelineItems": {
                            "nodes": [
                                {
                                    "beforeCommit": None,
                                    "afterCommit": {"oid": "b" * 40},
                                },
                                {
                                    "beforeCommit": {"oid": "b" * 40},
                                    "afterCommit": {"oid": "c" * 40},
                                },
                            ],
                            "pageInfo": {
                                "hasNextPage": False,
                                "endCursor": None,
                            },
                        },
                    }
                }
            }
        }
        partial = {
            **timeline,
            "errors": [{"message": "Commit object is unavailable"}],
        }

        for force_push_history in (timeline, partial):
            with self.subTest(partial_errors="errors" in force_push_history):
                with (
                    mock.patch.object(
                        github_mod,
                        "github_repo_for_remote",
                        return_value="github.com/acme/widgets",
                    ),
                    mock.patch.object(
                        github_mod,
                        "gh_json",
                        side_effect=([pull_request], force_push_history),
                    ),
                ):
                    with self.assertRaisesRegex(
                        CommandError, "incomplete force-push history"
                    ):
                        github_mod.pull_requests_for_source("feature/test")

    def test_force_push_history_paginates_exact_commit_edges(self) -> None:
        pull_request = {
            "number": 92,
            "headRefName": "feature/test-1",
            "headRefOid": "c" * 40,
            "baseRefName": "main",
            "state": "OPEN",
            "body": "Human context only.\n",
            "title": "Feature (1 of 1)",
            "mergeCommit": None,
            "isCrossRepository": False,
            "isDraft": False,
            "mergeStateStatus": "CLEAN",
            "autoMergeRequest": None,
        }
        first = {
            "data": {
                "repository": {
                    "pullRequest": {
                        "mergeQueueEntry": None,
                        "timelineItems": {
                            "nodes": [
                                {
                                    "beforeCommit": {"oid": "a" * 40},
                                    "afterCommit": {"oid": "b" * 40},
                                }
                            ],
                            "pageInfo": {
                                "hasNextPage": True,
                                "endCursor": "next-page",
                            },
                        },
                    }
                }
            }
        }
        second = {
            "data": {
                "repository": {
                    "pullRequest": {
                        "mergeQueueEntry": None,
                        "timelineItems": {
                            "nodes": [
                                {
                                    "beforeCommit": {"oid": "b" * 40},
                                    "afterCommit": {"oid": "c" * 40},
                                }
                            ],
                            "pageInfo": {
                                "hasNextPage": False,
                                "endCursor": None,
                            },
                        },
                    }
                }
            }
        }

        with (
            mock.patch.object(
                github_mod,
                "github_repo_for_remote",
                return_value="github.enterprise.test/acme/widgets",
            ),
            mock.patch.object(
                github_mod,
                "gh_json",
                side_effect=([pull_request], first, second),
            ),
        ):
            records = github_mod.pull_requests_for_source("feature/test")

        self.assertEqual(
            (("a" * 40, "b" * 40), ("b" * 40, "c" * 40)),
            records[0].head_rewrite_edges,
        )

    def test_shared_pr_decoder_reports_operation_context(self) -> None:
        with self.assertRaisesRegex(
            CommandError, "changeset PR for feature/test-2.*valid PR number"
        ):
            github_mod._pull_request_record(
                {"number": "not-a-number"},
                context="changeset PR for feature/test-2",
            )

    def test_gh_capture_wraps_missing_executable(self) -> None:
        with mock.patch("github.subprocess.run", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(CommandError, "not found"):
                github_mod.gh_capture(("auth", "status"))

    def test_gh_capture_allows_only_named_return_codes(self) -> None:
        error = subprocess.CalledProcessError(
            4, ["gh", "example"], output="allowed", stderr="detail"
        )
        with mock.patch("github.subprocess.run", side_effect=error):
            stdout, stderr = github_mod.gh_capture(
                ("example",), allowed_returncodes=(4,)
            )
        self.assertEqual("allowed", stdout)
        self.assertEqual("detail", stderr)

        with mock.patch("github.subprocess.run", side_effect=error):
            with self.assertRaisesRegex(CommandError, "GitHub CLI command failed"):
                github_mod.gh_capture(("example",))

    def test_non_default_remote_binds_gh_pr_reads_to_its_repository(self) -> None:
        repo_dir, plan = init_repo()
        try:
            with chdir(repo_dir):
                run(
                    ["git", "remote", "add", "origin", "git@github.com:wrong/repo.git"],
                    cwd=repo_dir,
                )
                run(
                    [
                        "git",
                        "remote",
                        "add",
                        "release",
                        "ssh://git@github.enterprise.test/acme/widgets.git",
                    ],
                    cwd=repo_dir,
                )
                repository = "github.enterprise.test/acme/widgets"
                with (
                    mock.patch.dict("os.environ", {"GH_REPO": "wrong/other"}),
                    mock.patch.object(
                        github_mod, "gh_json", return_value=[]
                    ) as list_call,
                ):
                    self.assertEqual(
                        [],
                        github_mod.pull_requests_for_source(
                            plan["source_branch"], remote="release"
                        ),
                    )
                self.assertIn(
                    ("-R", repository),
                    list(
                        zip(
                            list_call.call_args.args[0],
                            list_call.call_args.args[0][1:],
                        )
                    ),
                )
        finally:
            shutil.rmtree(repo_dir)

    def test_branch_lookup_queries_by_head_and_keeps_only_that_branch(self) -> None:
        def item(number: int, head: str) -> dict:
            return {
                "number": number,
                "headRefName": head,
                "headRefOid": "a" * 40,
                "baseRefName": "main",
                "state": "OPEN",
                "body": "",
                "title": f"PR {number}",
                "mergeCommit": None,
                "isCrossRepository": False,
                "isDraft": False,
                "mergeStateStatus": "CLEAN",
                "autoMergeRequest": None,
            }

        with (
            mock.patch.object(
                github_mod, "github_repo_for_remote", return_value="acme/widgets"
            ),
            mock.patch.object(
                github_mod,
                "gh_json",
                return_value=[item(7, "feature/test-2"), item(8, "feature/test-20")],
            ) as list_call,
            mock.patch.object(
                github_mod, "_pull_request_remote_evidence", return_value=((), False)
            ),
        ):
            records = github_mod.pull_requests_for_branch(
                "feature/test", "feature/test-2", remote="origin"
            )

        argv = list(list_call.call_args.args[0])
        self.assertEqual("feature/test-2", argv[argv.index("--head") + 1])
        self.assertEqual("all", argv[argv.index("--state") + 1])
        self.assertEqual([7], [record.number for record in records])

    def test_module_exposes_no_pull_request_write_surface(self) -> None:
        for name in (
            "pr_create",
            "merge_pull_request",
            "edit_pull_request",
            "ensure_gh_ready",
        ):
            with self.subTest(name=name):
                self.assertFalse(hasattr(github_mod, name))


if __name__ == "__main__":
    unittest.main()
