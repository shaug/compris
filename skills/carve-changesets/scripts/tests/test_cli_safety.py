from __future__ import annotations

import ast
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

import cli as cli_mod
import helpers  # noqa: F401
from cli import COMMAND_MUTATION_CLASSES, build_parser
from gh_stack import GhStackError
from native_stack import NativeStackError

FORBIDDEN_PULL_REQUEST_WRITES = frozenset({"create", "edit", "merge", "ready", "close"})
RETIRED_MANAGER_SYMBOLS = frozenset(
    {
        "pr_create",
        "merge_pull_request",
        "edit_pull_request",
        "push_chain",
        "push_changeset_branch",
        "propagate_from_live",
        "merge_propagate_from_live",
        "recover_suffix_from_live",
    }
)


def _stack_write_errors(filename: str, source: str) -> list[str]:
    """Find ordinary PR writes, gh stack link, and retired manager symbols."""

    errors: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.List, ast.Tuple)):
            values = [
                item.value
                for item in node.elts
                if isinstance(item, ast.Constant) and isinstance(item.value, str)
            ]
            if values[:1] == ["gh"]:
                values = values[1:]
            if (
                values[:1] == ["pr"]
                and values[1:2]
                and (values[1] in FORBIDDEN_PULL_REQUEST_WRITES)
            ):
                errors.append(f"{filename} writes pull requests with gh pr {values[1]}")
            if values[:2] == ["stack", "link"] or (
                filename == "gh_stack.py" and "link" in values
            ):
                errors.append(f"{filename} invokes gh stack link")
        if isinstance(node, (ast.FunctionDef, ast.Name, ast.alias)):
            name = (
                node.name if isinstance(node, (ast.FunctionDef, ast.alias)) else node.id
            )
            if name in RETIRED_MANAGER_SYMBOLS:
                errors.append(f"{filename} references retired manager {name}")
    return errors


def _gh_chokepoint_errors(filename: str, source: str) -> list[str]:
    commands: list[str | None] = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, (ast.List, ast.Tuple)) or not node.elts:
            continue
        first = node.elts[0]
        if not isinstance(first, ast.Constant) or first.value != "gh":
            continue
        second = node.elts[1] if len(node.elts) > 1 else None
        commands.append(second.value if isinstance(second, ast.Constant) else None)

    if filename == "github.py":
        if "stack" in commands:
            return ["github.py may not contain literal gh stack argv"]
        return []
    if filename == "gh_stack.py":
        if not commands:
            return ["gh_stack.py must contain its literal gh stack boundary"]
        if any(command != "stack" for command in commands):
            return ["gh_stack.py may contain only literal gh stack argv"]
        return []
    if commands:
        return [f"{filename} may not contain literal gh argv"]
    return []


class CliSafetyTests(unittest.TestCase):
    def test_every_operation_has_one_mutation_class(self) -> None:
        parser = build_parser()
        help_text = parser.format_help()
        self.assertEqual(18, len(COMMAND_MUTATION_CLASSES))
        for command, mutation_class in COMMAND_MUTATION_CLASSES.items():
            self.assertIn(command, help_text)
            self.assertIn(f"[{mutation_class}]", help_text)

    def test_status_class_covers_authorized_native_state_refresh(self) -> None:
        self.assertEqual("local-mutating", COMMAND_MUTATION_CLASSES["status"])

    def test_status_cli_bounds_native_reconciliation_errors(self) -> None:
        output = StringIO()
        error = NativeStackError("layer feature-2 remote head differs from native head")

        with (
            mock.patch.object(cli_mod, "status_from_live", side_effect=error),
            redirect_stdout(output),
        ):
            result = cli_mod.main(
                ["status", "--source", "feature", "--allow-stack-state-refresh"]
            )

        self.assertEqual(1, result)
        self.assertEqual(
            "[ERROR] layer feature-2 remote head differs from native head\n",
            output.getvalue(),
        )

    def test_status_cli_bounds_failed_native_view_invocation(self) -> None:
        output = StringIO()
        error = GhStackError("gh stack view --json failed: exit 7: denied")

        with (
            mock.patch.object(cli_mod, "status_from_live", side_effect=error),
            redirect_stdout(output),
        ):
            result = cli_mod.main(
                ["status", "--source", "feature", "--allow-stack-state-refresh"]
            )

        self.assertEqual(1, result)
        self.assertEqual(
            "[ERROR] gh stack view --json failed: exit 7: denied\n",
            output.getvalue(),
        )

    def test_issue_30_all_remote_mutations_default_to_dry_run(self) -> None:
        parser = build_parser()
        for argv in (
            ("pr-create",),
            ("push-chain",),
            ("repair", "--source", "feature/test", "--index", "1"),
            ("merge-propagate", "--source", "feature/test", "--index", "1"),
            (
                "recover-suffix",
                "--source",
                "feature/test",
                "--base",
                "main",
                "--from-index",
                "2",
                "--successor-source",
                "feature/test-corrected",
                "--successor-sha",
                "a" * 40,
            ),
        ):
            args = parser.parse_args(argv)
            self.assertEqual("remote-mutating", args.mutation_class)
            self.assertTrue(args.dry_run)

    def test_issue_167_remote_transitions_preview_and_require_distinct_grants(
        self,
    ) -> None:
        parser = build_parser()
        cases = (
            (("push-chain",), "ack_push"),
            (("pr-create",), "ack_submit"),
            (
                ("repair", "--source", "feature/test", "--index", "1"),
                "ack_repair",
            ),
            (
                (
                    "merge-propagate",
                    "--source",
                    "feature/test",
                    "--index",
                    "1",
                ),
                "ack_direct_merge",
            ),
            (
                (
                    "recover-suffix",
                    "--source",
                    "feature/test",
                    "--base",
                    "main",
                    "--from-index",
                    "2",
                    "--successor-source",
                    "feature/test-corrected",
                    "--successor-sha",
                    "a" * 40,
                ),
                "ack_suffix_recovery",
            ),
        )
        for argv, grant in cases:
            with self.subTest(command=argv[0]):
                args = parser.parse_args(argv)
                self.assertFalse(args.execute)
                self.assertIsNone(args.manifest)
                self.assertFalse(getattr(args, grant))

        queue = parser.parse_args(
            (
                "merge-propagate",
                "--source",
                "feature/test",
                "--index",
                "1",
                "--merge-mode",
                "queue",
                "--execute",
                "--ack-queue-merge",
            )
        )
        self.assertTrue(queue.execute)
        self.assertTrue(queue.ack_queue_merge)
        self.assertFalse(queue.ack_direct_merge)

    def test_issue_30_uses_file_messages_and_never_hard_resets(self) -> None:
        scripts = Path(__file__).resolve().parents[1]
        implementation = "\n".join(
            path.read_text()
            for path in scripts.glob("*.py")
            if path.name
            not in {"metadata.py", "rehydrate.py", "status.py", "validate.py"}
        )
        self.assertNotIn('"commit", "-m"', implementation)
        self.assertNotIn('"--body",', implementation)
        self.assertNotIn('"reset", "--hard"', implementation)

    def test_issue_163_stack_and_non_stack_gh_calls_have_separate_chokepoints(
        self,
    ) -> None:
        scripts = Path(__file__).resolve().parents[1]
        for path in scripts.glob("*.py"):
            source = path.read_text()
            self.assertEqual([], _gh_chokepoint_errors(path.name, source), path.name)

    def test_issue_169_production_code_has_no_custom_stack_manager(self) -> None:
        scripts = Path(__file__).resolve().parents[1]
        self.assertFalse((scripts / "propagate.py").exists())
        self.assertFalse((scripts / "recovery.py").exists())
        for path in sorted(scripts.glob("*.py")):
            with self.subTest(module=path.name):
                self.assertEqual([], _stack_write_errors(path.name, path.read_text()))

    def test_issue_169_stack_write_scan_detects_forbidden_calls(self) -> None:
        self.assertEqual(
            ["github.py writes pull requests with gh pr merge"],
            _stack_write_errors("github.py", 'gh_capture(("pr", "merge", "7"))'),
        )
        self.assertEqual(
            ["gh_stack.py invokes gh stack link"],
            _stack_write_errors("gh_stack.py", 'self._capture(("link", "a"))'),
        )
        self.assertEqual(
            ["cli.py references retired manager propagate_from_live"],
            _stack_write_errors("cli.py", "propagate_from_live()"),
        )
        self.assertEqual(
            [], _stack_write_errors("github.py", 'gh_json(("pr", "view", "7"))')
        )

    def test_issue_169_propagate_is_retired_with_native_repair_guidance(
        self,
    ) -> None:
        errors = StringIO()
        with mock.patch("sys.stderr", errors), self.assertRaises(SystemExit) as exit:
            cli_mod.main(["propagate", "--source", "feature/test", "--index", "1"])

        self.assertEqual(2, exit.exception.code)
        self.assertIn("use the native repair workflow", errors.getvalue())
        self.assertIn("gh stack rebase --no-trunk", errors.getvalue())
        self.assertNotIn("propagate", COMMAND_MUTATION_CLASSES)

    def test_issue_169_propagate_guidance_quotes_runnable_repair_commands(
        self,
    ) -> None:
        parser = build_parser()
        quoted = [
            command
            for command in cli_mod.RETIRED_COMMANDS["propagate"].split("`")[1::2]
            if command.startswith("repair ")
        ]
        self.assertEqual(2, len(quoted))
        values = {
            "<source>": "feature/test",
            "<base>": "main",
            "<merged-pr>": "7",
            "<approved-manifest>": "approved-repair.json",
        }
        parsed = []
        for command in quoted:
            argv = [values.get(token, token) for token in command.split()]
            parsed.append(parser.parse_args(argv))
        preview, execute = parsed
        self.assertFalse(preview.execute)
        self.assertTrue(preview.allow_stack_state_refresh)
        self.assertTrue(execute.execute)
        self.assertTrue(execute.ack_repair)
        self.assertTrue(execute.allow_stack_state_refresh)
        self.assertEqual("approved-repair.json", execute.manifest)

    def test_issue_169_remote_commands_route_only_through_native_transitions(
        self,
    ) -> None:
        parser = build_parser()
        for command in (
            "push-chain",
            "pr-create",
            "repair",
            "merge-propagate",
            "recover-suffix",
        ):
            with self.subTest(command=command):
                self.assertEqual("remote-mutating", COMMAND_MUTATION_CLASSES[command])
        args = parser.parse_args(("repair", "--source", "feature/test", "--pr", "7"))
        self.assertIs(cli_mod.cmd_repair, args.func)
        for executor in (
            cli_mod._execute_push_manifest,
            cli_mod._execute_publish_manifest,
            cli_mod._execute_repair_manifest,
            cli_mod._execute_merge_manifest,
            cli_mod._execute_recovery_manifest,
        ):
            manifest = mock.Mock(expected_refs=(), merge_mode=None, merge_prefix=())
            with self.subTest(executor=executor.__name__):
                with self.assertRaisesRegex(cli_mod.CommandError, "no .* effect"):
                    executor(manifest)

    def test_issue_163_stack_chokepoint_rejects_non_stack_gh_argv(self) -> None:
        errors = _gh_chokepoint_errors("gh_stack.py", 'runner(["gh", "pr", "view"])')

        self.assertEqual(["gh_stack.py may contain only literal gh stack argv"], errors)

    def test_database_compare_spelling_is_standardized(self) -> None:
        scripts = Path(__file__).resolve().parents[1]
        disallowed = "db" + "compare"
        for path in scripts.rglob("*.py"):
            self.assertNotIn(disallowed, path.name, str(path))
            self.assertNotIn(disallowed, path.read_text(), str(path))


if __name__ == "__main__":
    unittest.main()
