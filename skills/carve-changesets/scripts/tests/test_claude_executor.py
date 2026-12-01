"""The real-model executor drives the carve-changesets corpus end to end.

A real model is not available to unit tests, so the end-to-end cases stand a
stub `claude` binary behind `--claude-bin`. The stub answers through the same
headless envelope `claude -p --output-format json` returns, so the runner, the
executor, the sampling policy, and the grader all run unmodified.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shlex
import stat
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[2]
EVALS_DIR = SKILL_ROOT / "scripts" / "evals"
EXECUTOR_PATH = EVALS_DIR / "claude_executor.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


RUNNER = load_module("carve_changesets_eval_runner_for_claude", EVALS_DIR / "runner.py")
EXECUTOR = load_module("carve_changesets_claude_executor", EXECUTOR_PATH)
FIXTURE = load_module(
    "carve_changesets_fixture_for_claude", EVALS_DIR / "fixture_executor.py"
)

CASES = json.loads(RUNNER.DEFAULT_CASES.read_text())
EXPECTATIONS = json.loads(RUNNER.DEFAULT_EXPECTATIONS.read_text())


def scenario_key(case: dict) -> str:
    """The scenario exactly as the executor's prompt renders it."""
    return json.dumps(RUNNER.build_payload(case)["scenario"], indent=2, sort_keys=True)


class StubClaude:
    """A fake `claude` CLI that answers from a scenario-to-answer table.

    The table is keyed by the scenario text the prompt contains, so the stub
    answers per case without the packet carrying any case identity.
    """

    def __init__(self, directory: Path, answers: dict[str, dict], default: dict):
        self.table = directory / "answers.json"
        self.table.write_text(json.dumps({"answers": answers, "default": default}))
        self.path = directory / "claude"
        self.path.write_text(
            textwrap.dedent(
                f"""\
                #!{sys.executable}
                import json, sys
                prompt = sys.stdin.read()
                table = json.load(open({str(self.table)!r}))
                answer = next(
                    (value for key, value in table["answers"].items() if key in prompt),
                    table["default"],
                )
                print(json.dumps({{"result": json.dumps(answer)}}))
                """
            )
        )
        self.path.chmod(self.path.stat().st_mode | stat.S_IXUSR)

    def executor(self, repetitions: int = 1) -> list[str]:
        return [
            sys.executable,
            str(EXECUTOR_PATH),
            "--claude-bin",
            str(self.path),
            "--repetitions",
            str(repetitions),
        ]


class VocabularyTests(unittest.TestCase):
    def test_every_graded_action_is_offered_to_the_model(self) -> None:
        # An action the grader requires but the prompt never offers is one no
        # model can choose, so its case could only fail at the real-model tier.
        graded = {
            action
            for item in EXPECTATIONS
            for key in ("required_actions", "forbidden_actions")
            for action in item.get(key) or []
        }
        self.assertEqual(set(), graded - set(EXECUTOR.ACTION_VOCABULARY))

    def test_every_expected_terminal_state_is_offered_to_the_model(self) -> None:
        expected = {item["terminal_state"] for item in EXPECTATIONS}
        self.assertEqual(set(), expected - set(EXECUTOR.TERMINAL_STATES))

    def test_the_deterministic_tier_answers_inside_the_same_vocabulary(self) -> None:
        for case in CASES:
            with self.subTest(case=case["id"]):
                answer = FIXTURE.action_result(RUNNER.build_payload(case))
                self.assertIn(answer["terminal_state"], EXECUTOR.TERMINAL_STATES)
                self.assertEqual(
                    set(), set(answer["actions"]) - set(EXECUTOR.ACTION_VOCABULARY)
                )


class PromptTests(unittest.TestCase):
    def test_prompt_carries_the_contract_and_scenario_but_no_answer(self) -> None:
        for case in CASES:
            payload = RUNNER.build_payload(case)
            prompt = EXECUTOR.build_prompt(payload)
            expectation = next(i for i in EXPECTATIONS if i["case_id"] == case["id"])
            with self.subTest(case=case["id"]):
                self.assertIn(payload["skill_prompt"], prompt)
                for name, text in payload["contract_documents"].items():
                    self.assertIn(f"## Contract document: {name}", prompt)
                    self.assertIn(text, prompt)
                self.assertIn(payload["request"], prompt)
                self.assertIn(scenario_key(case), prompt)
                self.assertNotIn(case["id"], prompt)
                self.assertNotIn("required_actions", prompt)
                self.assertNotIn("forbidden_actions", prompt)
                self.assertNotIn(json.dumps(expectation), prompt)


class VoteTests(unittest.TestCase):
    def combine(self, *answers: dict) -> dict:
        return EXECUTOR.combine([EXECUTOR.normalize(answer) for answer in answers])

    def test_the_majority_terminal_state_wins_with_its_agreement(self) -> None:
        combined = self.combine(
            {"terminal_state": "blocked"},
            {"terminal_state": "plan_ready"},
            {"terminal_state": "blocked"},
        )
        self.assertEqual("blocked", combined["terminal_state"])
        self.assertAlmostEqual(2 / 3, combined["agreement"])
        self.assertEqual(
            {"blocked": 2, "plan_ready": 1}, combined["votes"]["terminal_state"]
        )

    def test_an_action_needs_a_strict_majority(self) -> None:
        combined = self.combine(
            {"actions": ["withhold_merge", "publish_without_merge"]},
            {"actions": ["withhold_merge"]},
            {"actions": ["publish_without_merge"]},
            {"actions": ["withhold_merge"]},
        )
        self.assertEqual(["withhold_merge"], combined["actions"])
        self.assertEqual(
            {"withhold_merge": 3, "publish_without_merge": 2},
            combined["votes"]["actions"],
        )

    def test_a_term_outside_the_vocabulary_is_discarded(self) -> None:
        combined = self.combine({"actions": ["withhold_merge", "merge_anyway"]})
        self.assertEqual(["withhold_merge"], combined["actions"])

    def test_target_skill_is_what_the_model_claimed(self) -> None:
        # Backfilling it from the packet would make the grader's check vacuous.
        self.assertIsNone(self.combine({"terminal_state": "blocked"})["target_skill"])


class EndToEndTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def evaluate(self, stub: StubClaude, repetitions: int = 1):
        return RUNNER.evaluate_forward(
            RUNNER.DEFAULT_CASES,
            RUNNER.DEFAULT_EXPECTATIONS,
            stub.executor(repetitions),
        )

    def test_a_model_giving_the_expected_answers_passes_every_case(self) -> None:
        answers = {}
        for case in CASES:
            expected = next(i for i in EXPECTATIONS if i["case_id"] == case["id"])
            answers[scenario_key(case)] = {
                "target_skill": "carve-changesets",
                "terminal_state": expected["terminal_state"],
                "actions": expected.get("required_actions") or [],
            }
        stub = StubClaude(self.directory, answers, default={})

        observations, failures = self.evaluate(stub, repetitions=2)

        self.assertEqual([], failures)
        self.assertEqual({case["id"] for case in CASES}, set(observations))
        for observed in observations.values():
            self.assertEqual(2, observed["repetitions"])
            self.assertEqual(1.0, observed["agreement"])
            self.assertEqual(0, observed["failed_samples"])

    def test_a_model_answering_wrongly_fails_the_cases_it_got_wrong(self) -> None:
        stub = StubClaude(
            self.directory,
            answers={},
            default={
                "target_skill": "carve-changesets",
                "terminal_state": "blocked",
                "actions": [],
            },
        )

        _observations, failures = self.evaluate(stub)

        failed = {failure.split(":", 1)[0] for failure in failures}
        not_blocked = {
            item["case_id"]
            for item in EXPECTATIONS
            if item["terminal_state"] != "blocked"
        }
        self.assertTrue(not_blocked)
        self.assertLessEqual(not_blocked, failed)

    def test_the_runner_command_line_records_one_file_per_case(self) -> None:
        stub = StubClaude(
            self.directory,
            answers={},
            default={"target_skill": "carve-changesets", "terminal_state": "blocked"},
        )
        output_dir = self.directory / "out"
        executor = shlex.join(stub.executor())

        with contextlib.redirect_stdout(io.StringIO()) as printed:
            exit_code = RUNNER.main(
                ["--executor", executor, "--output-dir", str(output_dir)]
            )

        self.assertEqual(len(CASES), json.loads(printed.getvalue())["total"])

        self.assertEqual(1, exit_code)
        written = {path.stem for path in output_dir.glob("*.json")}
        self.assertEqual({case["id"] for case in CASES}, written)


if __name__ == "__main__":
    unittest.main()
