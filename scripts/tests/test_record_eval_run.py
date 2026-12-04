"""Behavioral tests for the eval-evidence recorder's public surface.

Each test is derived from an acceptance criterion of issue #135 and exercises
the recorder the way an author does: through its command line, asserting on
the summary it writes. No test inspects the recorder's internals, and no test
launches a model — the runs under test are stubbed commands whose exact text
the summary is required to preserve.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "record_eval_run", REPOSITORY_ROOT / "scripts" / "record_eval_run.py"
)
assert SPEC is not None and SPEC.loader is not None
record_eval_run = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(record_eval_run)


STUB_HARNESS = """\
import json, pathlib, sys

passed, failed = json.loads(sys.argv[1]), json.loads(sys.argv[2])
args = sys.argv[3:]
# `--served` maps a case to the served-model report its executor would write;
# a case it leaves out writes `{}`, the shape of an executor that reports none.
served = json.loads(args[args.index("--served") + 1]) if "--served" in args else {}
if "--output-dir" in args:
    directory = pathlib.Path(args[args.index("--output-dir") + 1])
    for case in passed + failed:
        (directory / (case + ".json")).write_text(json.dumps(served.get(case, {})))
print(
    json.dumps(
        {
            "total": len(passed) + len(failed),
            "passed": len(passed),
            "failed": len(failed),
            "failures": [case + ": terminal_state mismatch" for case in failed],
        }
    )
)
sys.exit(1 if failed else 0)
"""


class RecorderTests(unittest.TestCase):
    def setUp(self) -> None:
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.root = Path(self._directory.name)
        self.skills = self.root / "skills"
        (self.skills / "demo-skill" / "evals").mkdir(parents=True)
        (self.skills / "tested-skill" / "scripts" / "tests").mkdir(parents=True)
        patcher = mock.patch.multiple(
            record_eval_run,
            REPOSITORY_ROOT=self.root,
            SKILLS_DIR=self.skills,
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        self.harness = self.root / "stub_harness.py"
        self.harness.write_text(STUB_HARNESS, encoding="utf-8")

    def stub(self, passed: list[str], failed: list[str]) -> str:
        """A command mimicking a forward-eval harness: per-case files + summary."""
        return shlex.join(
            [
                sys.executable,
                str(self.harness),
                json.dumps(passed),
                json.dumps(failed),
            ]
        )

    def served(self, **reports: list[str] | None) -> str:
        """The `--served` argument: each case's served models, or None for none.

        A case's list is what its samples' envelopes reported between them; None
        is a case whose one sample's envelope reported no model at all.
        """
        return " --served " + shlex.quote(
            json.dumps(
                {
                    case: {
                        "served_models": models or [],
                        "served_model_unreported": 0 if models else 1,
                    }
                    for case, models in reports.items()
                }
            )
        )

    def record_real_model(self, requested: str, served: str, *argv: str) -> dict:
        """Record one real-model run and return the summary it wrote."""
        self.run_recorder(
            "demo-skill",
            "--tier",
            "real-model",
            *argv,
            "--command",
            self.stub(passed=["alpha", "beta"], failed=[])
            + f" --model {requested}"
            + served,
            "--per-case-output-dir",
        )
        return json.loads(self.results("demo-skill")[-1].read_text(encoding="utf-8"))

    def results(self, skill: str) -> list[Path]:
        directory = self.skills / skill / "evals" / "results"
        return sorted(directory.glob("*.json")) if directory.is_dir() else []

    def run_recorder(self, *argv: str) -> int:
        return record_eval_run.main(list(argv))

    def read_only_summary(self, skill: str) -> dict:
        files = self.results(skill)
        self.assertEqual(len(files), 1, f"expected one summary, got {files}")
        return json.loads(files[0].read_text(encoding="utf-8"))

    # AC: the target produces a committed-format summary from an executor run.
    def test_run_is_recorded_under_the_skills_results_directory(self) -> None:
        exit_code = self.run_recorder(
            "demo-skill",
            "--stage",
            "baseline",
            "--command",
            self.stub(passed=["alpha", "beta"], failed=[]),
            "--per-case-output-dir",
        )

        self.assertEqual(exit_code, 0)
        files = self.results("demo-skill")
        self.assertEqual(len(files), 1)
        self.assertTrue(files[0].name.endswith("-baseline.json"))

        summary = json.loads(files[0].read_text(encoding="utf-8"))
        self.assertEqual(summary["skill"], "demo-skill")
        self.assertEqual(summary["stage"], "baseline")
        self.assertEqual(summary["status"], "completed")
        self.assertRegex(summary["recorded_at"], r"^\d{4}-\d{2}-\d{2}T")
        self.assertEqual(summary["totals"], {"total": 2, "passed": 2, "failed": 0})
        self.assertEqual(summary["cases"], {"alpha": "pass", "beta": "pass"})
        # The exact command is recorded verbatim, so a reader can tell what
        # actually ran. Assert the harness, not the interpreter's filename,
        # which differs between environments.
        self.assertEqual(summary["command"][0], sys.executable)
        self.assertIn(str(self.harness), summary["command"])

    # AC: summaries carry per-case pass/fail, not just an aggregate.
    def test_failed_cases_are_recorded_individually(self) -> None:
        exit_code = self.run_recorder(
            "demo-skill",
            "--command",
            self.stub(passed=["alpha"], failed=["beta"]),
            "--per-case-output-dir",
        )

        self.assertEqual(exit_code, 1)
        summary = self.read_only_summary("demo-skill")
        self.assertEqual(summary["cases"], {"alpha": "pass", "beta": "fail"})
        self.assertEqual(summary["totals"]["failed"], 1)
        self.assertEqual(summary["failures"], ["beta: terminal_state mismatch"])

    # AC: results record diffs from the prior recorded run, which is what a
    # before/after pair around a prose change is read from.
    def test_later_run_records_the_diff_from_the_previous_run(self) -> None:
        self.run_recorder(
            "demo-skill",
            "--stage",
            "before",
            "--command",
            self.stub(passed=["alpha"], failed=["beta"]),
            "--per-case-output-dir",
        )
        self.run_recorder(
            "demo-skill",
            "--stage",
            "after",
            "--command",
            self.stub(passed=["beta"], failed=["alpha"]),
            "--per-case-output-dir",
        )

        files = self.results("demo-skill")
        self.assertEqual(len(files), 2)
        before, after = (json.loads(path.read_text(encoding="utf-8")) for path in files)

        self.assertIsNone(before["compared_to"])
        self.assertEqual(after["compared_to"], files[0].name)
        self.assertEqual(after["diff"]["newly_passing"], ["beta"])
        self.assertEqual(after["diff"]["newly_failing"], ["alpha"])

    # AC: an environment without real-model access records the attempt with the
    # limitation instead of silently producing no evidence.
    def test_harness_that_could_not_run_is_recorded_as_an_attempt(self) -> None:
        unavailable = shlex.join([sys.executable, "-c", "import sys; sys.exit(127)"])

        exit_code = self.run_recorder(
            "demo-skill",
            "--command",
            unavailable,
            "--per-case-output-dir",
        )

        self.assertEqual(exit_code, 1)
        summary = self.read_only_summary("demo-skill")
        self.assertEqual(summary["status"], "attempted")
        self.assertIn("not collected", summary["limitation"])

    # A run that happened and went red is evidence of a regression. Recording it
    # as an attempt would file it under "evidence deferred, land anyway".
    def test_failing_run_is_recorded_as_a_failure_not_an_attempt(self) -> None:
        exit_code = self.run_recorder(
            "tested-skill",
            "--command",
            shlex.join([sys.executable, "-c", "import sys; sys.exit(1)"]),
        )

        self.assertEqual(exit_code, 1)
        summary = self.read_only_summary("tested-skill")
        self.assertEqual(summary["status"], "failed")
        self.assertIsNone(summary["limitation"])
        self.assertEqual(summary["exit_code"], 1)
        self.assertTrue(summary["failures"])

    def test_a_cases_own_observation_survives_into_the_summary(self) -> None:
        """Variance is the metric, so pass/fail alone is not enough evidence.

        A case degrading from unanimous to a bare majority still records
        `pass`; without the case's own observation the recorded baseline
        cannot show that movement.
        """
        harness = self.root / "voting_harness.py"
        harness.write_text(
            "import json, pathlib, sys\n"
            "args = sys.argv[1:]\n"
            "d = pathlib.Path(args[args.index('--output-dir') + 1])\n"
            "(d / 'alpha.json').write_text(json.dumps({'agreement': 0.6}))\n"
            "print(json.dumps({'total': 1, 'passed': 1, 'failed': 0, 'failures': []}))\n",
            encoding="utf-8",
        )

        self.run_recorder(
            "demo-skill",
            "--command",
            shlex.join([sys.executable, str(harness)]),
            "--per-case-output-dir",
        )

        summary = self.read_only_summary("demo-skill")
        self.assertEqual(summary["cases"], {"alpha": "pass"})
        self.assertEqual(summary["case_evidence"]["alpha"]["agreement"], 0.6)

    def test_forward_evals_describes_the_forward_suite_under_any_suite(self) -> None:
        """The field means "this skill has a real-model *forward* executor".

        Asserted on the written summary, and with a discriminating pair: both
        skills are recorded under the triggering suite, where both have a
        real-model entry. A suite-relative implementation reports True for
        both, which is the defect that made eight triggering summaries claim a
        forward executor their skill does not have.
        """
        for skill, expected in (
            ("implement-ticket", True),
            ("review-fix-loop", False),
        ):
            with self.subTest(skill=skill):
                (self.skills / skill / "evals").mkdir(parents=True, exist_ok=True)
                self.run_recorder(
                    skill,
                    "--suite",
                    "triggering",
                    "--command",
                    self.stub(passed=["alpha"], failed=[]),
                    "--per-case-output-dir",
                )
                summary = json.loads(
                    self.results(skill)[-1].read_text(encoding="utf-8")
                )
                self.assertEqual(summary["suite"], "triggering")
                self.assertIs(summary["forward_evals"], expected)

    # A diff is only meaningful against a comparable run: same tier, and one
    # that actually produced case outcomes.
    def test_diff_is_not_drawn_against_an_incomparable_run(self) -> None:
        self.run_recorder(
            "demo-skill",
            "--stage",
            "baseline",
            "--command",
            shlex.join([sys.executable, "-c", "import sys; sys.exit(127)"]),
            "--per-case-output-dir",
        )
        self.run_recorder(
            "demo-skill",
            "--stage",
            "before",
            "--tier",
            "deterministic",
            "--command",
            self.stub(passed=["alpha"], failed=[]),
            "--per-case-output-dir",
        )

        deterministic = json.loads(
            self.results("demo-skill")[1].read_text(encoding="utf-8")
        )
        self.assertIsNone(deterministic["compared_to"])

    # The same rule in the other direction: a run that itself measured nothing
    # must not report an all-clear against a prior run that did.
    def test_run_with_no_cases_reports_no_comparison(self) -> None:
        self.run_recorder(
            "demo-skill",
            "--stage",
            "before",
            "--command",
            self.stub(passed=["alpha"], failed=[]),
            "--per-case-output-dir",
        )
        self.run_recorder(
            "demo-skill",
            "--stage",
            "after",
            "--command",
            shlex.join([sys.executable, "-c", "import sys; sys.exit(127)"]),
            "--per-case-output-dir",
        )

        after = json.loads(self.results("demo-skill")[1].read_text(encoding="utf-8"))
        self.assertEqual(after["status"], "attempted")
        self.assertEqual(after["cases"], {})
        self.assertIsNone(after["compared_to"])

    # AC: a skill with no real-model executor records the deterministic tier and
    # notes the gap, rather than presenting a deterministic run as model
    # evidence.
    def test_skill_without_a_real_model_executor_records_the_gap(self) -> None:
        exit_code = self.run_recorder(
            "tested-skill",
            "--command",
            shlex.join([sys.executable, "-c", "print('ok')"]),
        )

        self.assertEqual(exit_code, 0)
        summary = self.read_only_summary("tested-skill")
        self.assertEqual(summary["tier"], "deterministic")
        self.assertFalse(summary["forward_evals"])
        self.assertIn("no model read the prose", summary["gap"])
        self.assertIn("No real-model executor is registered", summary["gap"])

    # A skill with no registered corpus records nothing: substituting its unit
    # tests would commit a summary with no cases, totals, or diff.
    def test_skill_with_no_registered_evals_records_nothing(self) -> None:
        exit_code = self.run_recorder("tested-skill")

        self.assertEqual(exit_code, 2)
        self.assertEqual(self.results("tested-skill"), [])

    def test_real_model_tier_is_refused_where_no_adapter_exists(self) -> None:
        exit_code = self.run_recorder("tested-skill", "--tier", "real-model")

        self.assertEqual(exit_code, 2)
        self.assertEqual(self.results("tested-skill"), [])

    def test_unknown_skill_records_nothing(self) -> None:
        exit_code = self.run_recorder("not-a-skill")

        self.assertEqual(exit_code, 2)
        self.assertFalse((self.skills / "not-a-skill").exists())

    # AC (#303): when the CLI serves a model other than the one `--model`
    # asked for, the summary names the one that served the run. The command
    # still shows the request, so a reader sees both.
    def test_summary_names_the_served_model_when_it_differs_from_the_request(
        self,
    ) -> None:
        summary = self.record_real_model(
            "model-a", self.served(alpha=["model-b"], beta=["model-b"])
        )

        self.assertEqual(summary["model"], "model-b")
        self.assertEqual(summary["requested_model"], "model-a")
        self.assertEqual(summary["served_models"], ["model-b"])
        self.assertEqual(summary["model_observation"], "observed")
        self.assertIn("--model", summary["command"])
        self.assertEqual(
            summary["command"][summary["command"].index("--model") + 1], "model-a"
        )

    # AC (#303): when the served model is the requested one, the field reads as
    # it always has.
    def test_summary_names_the_requested_model_when_that_model_served(self) -> None:
        summary = self.record_real_model(
            "model-a", self.served(alpha=["model-a"], beta=["model-a"])
        )

        self.assertEqual(summary["model"], "model-a")
        self.assertEqual(summary["model_observation"], "observed")

    # AC (#303): a run whose envelopes named no model cannot claim the one it
    # asked for, says so, and is never anyone's comparison — including another
    # run that observed nothing either.
    def test_unobserved_served_model_names_no_model_and_is_never_compared(
        self,
    ) -> None:
        for label, served in (
            ("reported-none", self.served(alpha=None, beta=None)),
            ("silent-executor", ""),
        ):
            with self.subTest(label):
                first = self.record_real_model("model-a", served, "--label", label)
                second = self.record_real_model("model-a", served, "--label", label)

                for summary in (first, second):
                    self.assertIsNone(summary["model"])
                    self.assertEqual(summary["requested_model"], "model-a")
                    self.assertEqual(summary["served_models"], [])
                    self.assertEqual(summary["model_observation"], "not_observed")
                self.assertIsNone(second["compared_to"])

    # AC (#303): samples that disagree about which model served them leave the
    # run with no single model; every model observed is listed, and no later
    # run, however it was served, compares against it.
    def test_disagreeing_samples_list_every_served_model_and_are_never_compared(
        self,
    ) -> None:
        for label, served in (
            (
                "within-a-case",
                self.served(alpha=["model-a", "model-b"], beta=["model-a"]),
            ),
            ("across-cases", self.served(alpha=["model-a"], beta=["model-b"])),
        ):
            with self.subTest(label):
                first = self.record_real_model("model-a", served, "--label", label)
                again = self.record_real_model("model-a", served, "--label", label)
                single = self.record_real_model(
                    "model-a",
                    self.served(alpha=["model-a"], beta=["model-a"]),
                    "--label",
                    label,
                )

                for summary in (first, again):
                    self.assertIsNone(summary["model"])
                    self.assertEqual(summary["served_models"], ["model-a", "model-b"])
                    self.assertEqual(summary["model_observation"], "mixed")
                self.assertIsNone(again["compared_to"])
                self.assertNotIn(
                    label, single["compared_to"] or "", "a mixed run was compared"
                )

    # A run where one case's samples named a model and another's named none
    # cannot say what served the silent case, so it claims no model either.
    def test_partly_observed_served_model_names_no_model(self) -> None:
        summary = self.record_real_model(
            "model-a", self.served(alpha=["model-b"], beta=None)
        )

        self.assertIsNone(summary["model"])
        self.assertEqual(summary["served_models"], ["model-b"])
        self.assertEqual(summary["model_observation"], "incomplete")

    # A summary written before the served model was read named the request as
    # its `model`. A run the CLI really did serve with that model must not
    # compare against it: the old field never said which model answered.
    def test_summary_naming_only_the_requested_model_is_not_a_comparison(
        self,
    ) -> None:
        directory = self.skills / "demo-skill" / "evals" / "results"
        directory.mkdir(parents=True, exist_ok=True)
        legacy = {
            "schema": record_eval_run.SUMMARY_SCHEMA,
            "skill": "demo-skill",
            "suite": "forward",
            "tier": "real-model",
            "model": "model-a",
            "policy": record_eval_run.sampling_core.POLICY_VERSION,
            "cases": {"alpha": "pass", "beta": "pass"},
        }
        (directory / "2026-01-01T000000Z-0001-baseline.json").write_text(
            json.dumps(legacy), encoding="utf-8"
        )

        summary = self.record_real_model(
            "model-a", self.served(alpha=["model-a"], beta=["model-a"])
        )

        self.assertEqual(summary["model"], "model-a")
        self.assertIsNone(summary["compared_to"])

    # AC: a deterministic summary names none, even where the command line
    # happens to carry no `--model` at all.
    def test_recorded_deterministic_summary_names_no_model(self) -> None:
        self.run_recorder(
            "demo-skill",
            "--command",
            self.stub(passed=["alpha"], failed=[]),
            "--per-case-output-dir",
        )

        summary = self.read_only_summary("demo-skill")
        self.assertIsNone(summary["model"])
        self.assertIsNone(summary["requested_model"])
        self.assertIsNone(summary["served_models"])
        self.assertIsNone(summary["model_observation"])

    # AC: a run is selected as another run's comparison only when tier, suite,
    # and model all match — a before/after pair taken across a model update is
    # two different subjects, not one subject over time.
    def test_diff_selection_requires_a_matching_model(self) -> None:
        self.run_recorder(
            "demo-skill",
            "--tier",
            "real-model",
            "--stage",
            "before",
            "--command",
            self.stub(passed=["alpha"], failed=[])
            + " --model model-a"
            + self.served(alpha=["model-a"]),
            "--per-case-output-dir",
        )
        self.run_recorder(
            "demo-skill",
            "--tier",
            "real-model",
            "--stage",
            "after",
            "--command",
            self.stub(passed=["alpha"], failed=[])
            + " --model model-b"
            + self.served(alpha=["model-b"]),
            "--per-case-output-dir",
        )

        files = self.results("demo-skill")
        self.assertEqual(len(files), 2)
        mismatched = json.loads(files[-1].read_text(encoding="utf-8"))
        self.assertIsNone(mismatched["compared_to"])

        self.run_recorder(
            "demo-skill",
            "--tier",
            "real-model",
            "--stage",
            "after",
            "--label",
            "again",
            "--command",
            self.stub(passed=["alpha"], failed=[])
            + " --model model-b"
            + self.served(alpha=["model-b"]),
            "--per-case-output-dir",
        )

        files = self.results("demo-skill")
        self.assertEqual(len(files), 3)
        matched = json.loads(files[-1].read_text(encoding="utf-8"))
        self.assertEqual(matched["compared_to"], files[-2].name)

    def test_real_model_summary_names_the_sampling_policy(self) -> None:
        self.run_recorder(
            "demo-skill",
            "--tier",
            "real-model",
            "--command",
            self.stub(passed=["alpha"], failed=[]),
            "--per-case-output-dir",
        )
        summary = self.read_only_summary("demo-skill")
        self.assertEqual(
            summary["policy"], record_eval_run.sampling_core.POLICY_VERSION
        )

    def test_deterministic_summary_names_no_sampling_policy(self) -> None:
        self.run_recorder(
            "demo-skill",
            "--tier",
            "deterministic",
            "--command",
            self.stub(passed=["alpha"], failed=[]),
            "--per-case-output-dir",
        )
        self.assertIsNone(self.read_only_summary("demo-skill")["policy"])

    def test_diff_selection_requires_an_explicit_matching_sampling_policy(self) -> None:
        directory = self.skills / "demo-skill" / "evals" / "results"
        directory.mkdir(parents=True)
        path = directory / "2026-01-01T000000Z-0001-baseline.json"
        for tier, current, model in (
            ("real-model", "1", "model-a"),
            ("deterministic", None, None),
        ):
            for previous in ("absent", "different", current):
                with self.subTest(tier=tier, previous=previous):
                    recorded = {
                        "schema": record_eval_run.SUMMARY_SCHEMA,
                        "skill": "demo-skill",
                        "suite": "forward",
                        "tier": tier,
                        "model": model,
                        "model_observation": model and "observed",
                        "cases": {"alpha": "pass"},
                    }
                    if previous != "absent":
                        recorded["policy"] = previous
                    path.write_text(json.dumps(recorded), encoding="utf-8")
                    selected = record_eval_run.previous_run(
                        directory,
                        "demo-skill",
                        tier,
                        {"alpha": "pass"},
                        "forward",
                        model,
                        current,
                    )
                    self.assertEqual(selected is not None, previous == current)

    # AC: a summary with no recorded model — the shape of every summary
    # committed before this change — is not chosen as the comparison for a
    # model-pinned run.
    def test_summary_with_no_recorded_model_is_not_selected_as_comparison(
        self,
    ) -> None:
        directory = self.skills / "demo-skill" / "evals" / "results"
        directory.mkdir(parents=True, exist_ok=True)
        legacy = {
            "schema": record_eval_run.SUMMARY_SCHEMA,
            "suite": "forward",
            "tier": "real-model",
            "cases": {"alpha": "pass"},
        }
        (directory / "2026-01-01T000000Z-0001-baseline.json").write_text(
            json.dumps(legacy), encoding="utf-8"
        )

        self.run_recorder(
            "demo-skill",
            "--tier",
            "real-model",
            "--stage",
            "after",
            "--command",
            self.stub(passed=["alpha"], failed=[]) + " --model model-a",
            "--per-case-output-dir",
        )

        files = self.results("demo-skill")
        self.assertEqual(len(files), 2)
        summary = json.loads(files[-1].read_text(encoding="utf-8"))
        self.assertIsNone(summary["compared_to"])

    # A public stable-name change starts a new evidence lineage even when the
    # historical records move with the renamed skill directory. Comparing the
    # first successful run to an old-name record would falsely claim behavioral
    # continuity across two different public skills.
    def test_diff_selection_requires_a_matching_stable_skill_name(self) -> None:
        skill = "plan-implementation"
        directory = self.skills / skill / "evals" / "results"
        directory.mkdir(parents=True)
        old_name = {
            "schema": record_eval_run.SUMMARY_SCHEMA,
            "skill": "ready-ticket",
            "suite": "forward",
            "tier": "real-model",
            "model": "model-a",
            "model_observation": "observed",
            "policy": record_eval_run.sampling_core.POLICY_VERSION,
            "cases": {"alpha": "pass"},
        }
        (directory / "2026-01-01T000000Z-0001-after.json").write_text(
            json.dumps(old_name), encoding="utf-8"
        )

        self.run_recorder(
            skill,
            "--stage",
            "baseline",
            "--command",
            self.stub(passed=["alpha"], failed=[]) + self.served(alpha=["model-a"]),
            "--per-case-output-dir",
        )

        first_new_name = json.loads(self.results(skill)[-1].read_text(encoding="utf-8"))
        self.assertIsNone(first_new_name["compared_to"])

        self.run_recorder(
            skill,
            "--stage",
            "after",
            "--command",
            self.stub(passed=["alpha"], failed=[]) + self.served(alpha=["model-a"]),
            "--per-case-output-dir",
        )

        files = self.results(skill)
        second_new_name = json.loads(files[-1].read_text(encoding="utf-8"))
        self.assertEqual(second_new_name["compared_to"], files[-2].name)

    # AC: the recorded identity still resolves to the evaluated content after
    # a real rebase onto a moved `main` — one that changes files outside the
    # skill, as every rebase in this repository does. `sha` cannot survive
    # that, and neither can the whole-repository `tree`; the skill's subtree
    # must, because unrelated files moving cannot disturb it.
    def test_candidate_identity_survives_a_rebase_onto_a_moved_base(self) -> None:
        repo = self.root / "git-repo"
        skill = repo / "skills" / "demo"
        skill.mkdir(parents=True)

        def git(*args: str) -> str:
            completed = subprocess.run(
                ["git", *args],
                cwd=repo,
                text=True,
                capture_output=True,
                check=True,
            )
            return completed.stdout.strip()

        git("init", "-q")
        git("config", "user.email", "a@example.com")
        git("config", "user.name", "a")
        (repo / "AGENTS.md").write_text("base\n", encoding="utf-8")
        (skill / "SKILL.md").write_text("prose v1\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "first")
        trunk = git("rev-parse", "--abbrev-ref", "HEAD")

        # The branch under measurement changes the skill, so its recorded
        # subtree is one only this branch carries — not the base's, which
        # would survive anything.
        git("checkout", "-q", "-b", "work")
        (skill / "SKILL.md").write_text("prose v2\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "change the skill under measurement")

        with mock.patch.object(record_eval_run, "REPOSITORY_ROOT", repo):
            before = record_eval_run.candidate_identity("demo", [])

        # `main` moves by changing a file outside the skill, as every rebase
        # in this repository does, and the branch is really rebased onto it.
        # The rebase rewrites the commit that touched the skill; the content
        # it touched is unchanged.
        git("checkout", "-q", trunk)
        (repo / "AGENTS.md").write_text("moved\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "unrelated change on main")
        git("checkout", "-q", "work")
        git("rebase", trunk)

        with mock.patch.object(record_eval_run, "REPOSITORY_ROOT", repo):
            after = record_eval_run.candidate_identity("demo", [])

        self.assertNotEqual(after["sha"], before["sha"])
        self.assertNotEqual(after["tree"], before["tree"])
        self.assertEqual(after["trees"], before["trees"])
        self.assertEqual(sorted(before["trees"]), ["skills/demo"])

    # AC: a squash-merge that keeps the measured content keeps the recorded
    # identity with it. This is the half of the deleted test that was worth
    # keeping — it is what makes a run recorded at the shipping head
    # resolvable on `main` afterward, and it is the only durability the
    # merge-method rule in `AGENTS.md` cannot supply on its own.
    def test_candidate_identity_survives_a_squash_that_keeps_the_content(
        self,
    ) -> None:
        repo = self.root / "squash-repo"
        skill = repo / "skills" / "demo"
        skill.mkdir(parents=True)

        def git(*args: str) -> str:
            completed = subprocess.run(
                ["git", *args],
                cwd=repo,
                text=True,
                capture_output=True,
                check=True,
            )
            return completed.stdout.strip()

        git("init", "-q")
        git("config", "user.email", "a@example.com")
        git("config", "user.name", "a")
        (repo / "AGENTS.md").write_text("base\n", encoding="utf-8")
        (skill / "SKILL.md").write_text("prose v1\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "first")

        with mock.patch.object(record_eval_run, "REPOSITORY_ROOT", repo):
            before = record_eval_run.candidate_identity("demo", [])

        # The squash: one brand new commit carrying the other files the pull
        # request touched, with no ancestry to the recorded commit at all.
        (repo / "AGENTS.md").write_text("squashed\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "other files in the same pull request")
        squashed = git("commit-tree", git("rev-parse", "HEAD^{tree}"), "-m", "squash")
        git("reset", "--hard", squashed)

        with mock.patch.object(record_eval_run, "REPOSITORY_ROOT", repo):
            after = record_eval_run.candidate_identity("demo", [])

        self.assertNotEqual(after["sha"], before["sha"])
        self.assertNotEqual(after["tree"], before["tree"])
        self.assertEqual(after["trees"], before["trees"])

    # AC: a triggering run's executors live in `triggering/`, outside every
    # skill, so a summary naming only the skill would under-describe the
    # instrument that produced it.
    def test_triggering_run_also_names_the_triggering_executors(self) -> None:
        repo = self.root / "triggering-repo"
        (repo / "skills" / "demo").mkdir(parents=True)
        (repo / "triggering").mkdir(parents=True)

        def git(*args: str) -> str:
            completed = subprocess.run(
                ["git", *args],
                cwd=repo,
                text=True,
                capture_output=True,
                check=True,
            )
            return completed.stdout.strip()

        git("init", "-q")
        git("config", "user.email", "a@example.com")
        git("config", "user.name", "a")
        (repo / "skills" / "demo" / "SKILL.md").write_text("p\n", encoding="utf-8")
        (repo / "triggering" / "runner.py").write_text("r\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "first")

        with mock.patch.object(record_eval_run, "REPOSITORY_ROOT", repo):
            identity = record_eval_run.candidate_identity(
                "demo", [sys.executable, "triggering/runner.py", "--skill", "demo"]
            )

        self.assertEqual(sorted(identity["trees"]), ["skills/demo", "triggering"])
        self.assertEqual(identity["trees_unresolved"], [])

    # AC: a path whose subtree cannot be read is recorded rather than dropped.
    # A summary that derived nothing otherwise reads exactly like one written
    # before the field existed, and the reachability guard passes both.
    def test_an_underivable_path_is_named_rather_than_dropped(self) -> None:
        repo = self.root / "no-such-path-repo"
        (repo / "skills" / "demo").mkdir(parents=True)

        def git(*args: str) -> str:
            completed = subprocess.run(
                ["git", *args],
                cwd=repo,
                text=True,
                capture_output=True,
                check=True,
            )
            return completed.stdout.strip()

        git("init", "-q")
        git("config", "user.email", "a@example.com")
        git("config", "user.name", "a")
        (repo / "AGENTS.md").write_text("base\n", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "first")

        # `skills/demo` exists in the worktree but was never committed, so
        # `git rev-parse HEAD:skills/demo` has nothing to resolve.
        with mock.patch.object(record_eval_run, "REPOSITORY_ROOT", repo):
            identity = record_eval_run.candidate_identity("demo", [])

        self.assertEqual(identity["trees"], {})
        self.assertEqual(identity["trees_unresolved"], ["skills/demo"])


FAKE_CLAUDE = """\
#!{python}
import json, sys

prompt = sys.stdin.read()
# The router asks for a bare skill name; every other executor asks for JSON.
if "## Catalog" in prompt:
    answer = "none"
else:
    answer = json.dumps({{"terminal_state": "blocked", "actions": []}})
# Headless output names no top-level model; it keys `modelUsage` by the model
# that served the turn, which is the field the executors read.
print(json.dumps({{"result": answer, "modelUsage": {{{served!r}: {{}}}}}}))
"""


class ServedModelEndToEndTests(unittest.TestCase):
    """A registered real-model command records the model `claude` reports.

    Each case runs a registered target's own command — runner, executor, and
    corpus unchanged — with a fake `claude` first on `PATH`. The fake serves a
    model other than the one `--model` asks for, which is what this account's
    CLI does with `claude-opus-5` (#303). The cases cover every distinct
    runner and executor pair the registries name, and
    `test_cases_cover_every_registered_real_model_pair` keeps it that way.
    """

    SERVED = f"served-{record_eval_run.RECORDED_MODEL}"
    # One registered target per distinct runner and executor pair, choosing the
    # smallest corpus where several targets share a pair.
    CASES = (
        ("implement-epic", record_eval_run.FORWARD_SUITE),
        ("carve-changesets", record_eval_run.FORWARD_SUITE),
        ("plan-implementation", record_eval_run.FORWARD_SUITE),
        ("babysit-pr", record_eval_run.TRIGGERING_SUITE),
    )

    @staticmethod
    def runner_and_executor(command: list[str]) -> tuple[str, str]:
        executor = command[command.index("--executor") + 1]
        script = next(word for word in shlex.split(executor) if word.endswith(".py"))
        return command[0], script

    def test_cases_cover_every_registered_real_model_pair(self) -> None:
        registered = {
            self.runner_and_executor(target["real_model"])
            for registry in record_eval_run.SUITES.values()
            for target in registry.values()
            if "real_model" in target
        }
        covered = {
            self.runner_and_executor(record_eval_run.SUITES[suite][skill]["real_model"])
            for skill, suite in self.CASES
        }
        self.assertEqual(registered, covered)

    def test_registered_real_model_runs_record_the_served_model(self) -> None:
        for skill, suite in self.CASES:
            with self.subTest(skill=skill, suite=suite):
                summary = self.record(skill, suite)

                self.assertEqual(summary["model"], self.SERVED)
                self.assertEqual(summary["served_models"], [self.SERVED])
                self.assertEqual(summary["model_observation"], "observed")
                self.assertEqual(
                    summary["requested_model"], record_eval_run.RECORDED_MODEL
                )
                executor = summary["command"][
                    summary["command"].index("--executor") + 1
                ]
                self.assertIn(f"--model {record_eval_run.RECORDED_MODEL}", executor)
                self.assertNotIn(self.SERVED, " ".join(summary["command"]))

    def record(self, skill: str, suite: str) -> dict:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runtime = root / "bin" / "claude"
            runtime.parent.mkdir()
            runtime.write_text(
                FAKE_CLAUDE.format(python=sys.executable, served=self.SERVED),
                encoding="utf-8",
            )
            runtime.chmod(0o700)
            skills = root / "skills"
            (skills / skill).mkdir(parents=True)
            path = os.pathsep.join([str(runtime.parent), os.environ.get("PATH", "")])
            with (
                mock.patch.object(record_eval_run, "SKILLS_DIR", skills),
                mock.patch.dict(os.environ, {"PATH": path}),
            ):
                summary, written = record_eval_run.record(
                    skill=skill,
                    stage="baseline",
                    tier=record_eval_run.REAL_MODEL,
                    label=None,
                    note=None,
                    override=None,
                    per_case=False,
                    suite=suite,
                )
            self.assertEqual(json.loads(written.read_text(encoding="utf-8")), summary)
            return summary


class NormIsStatedTests(unittest.TestCase):
    """AC: the norm is written down where a contributor and a PR author read it."""

    def test_agents_md_states_the_norm_and_the_results_convention(self) -> None:
        agents = (REPOSITORY_ROOT / "AGENTS.md").read_text(encoding="utf-8")

        self.assertIn("skills/<skill>/evals/results/", agents)
        self.assertIn("just eval-record", agents)

    def test_agents_md_states_the_merge_method_the_evidence_depends_on(
        self,
    ) -> None:
        """AC: the rule that keeps a recorded subtree resolvable is written
        where a contributor and a merging agent both read it.

        A recorded subtree resolves only while a commit carrying it stays
        reachable, so the merge method is load-bearing rather than stylistic
        and its failure is unrepairable. Prose that omits it leaves the guard
        firing on `main` with nothing to point the citation at.
        """

        agents = (REPOSITORY_ROOT / "AGENTS.md").read_text(encoding="utf-8")

        self.assertIn("candidate.trees", agents)
        # "merge commit" alone is not enough: the changelog-backfill section
        # already says "squash-merge commit" twice, which contains "merge
        # commit" as a substring and would pass unconditionally. Assert the
        # full rule instead, against whitespace-normalized text — mdformat
        # wraps prose at 80 columns, and the phrase spans that wrapped line
        # boundary in the committed file.
        normalized_agents = " ".join(agents.split())
        self.assertIn(
            "merges as a merge commit rather than a squash", normalized_agents
        )
        self.assertIn("skills/*/evals/results/", agents)

    def test_pull_request_template_points_at_the_norm(self) -> None:
        template = REPOSITORY_ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md"

        self.assertTrue(template.is_file(), "PR template is missing")
        self.assertIn("AGENTS.md", template.read_text(encoding="utf-8"))

    def test_implement_tickets_real_model_run_uses_the_claude_executor(self) -> None:
        """AC: the target runs implement-ticket's real-model forward evals."""
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            exit_code = record_eval_run.main(
                ["implement-ticket", "--tier", "real-model", "--dry-run"]
            )

        self.assertEqual(exit_code, 0)
        resolved = json.loads(stdout.getvalue())
        self.assertEqual(resolved["tier"], "real-model")
        self.assertIsNone(resolved["gap"])
        command = " ".join(resolved["command"])
        self.assertIn("run_forward.py", command)
        self.assertIn("--executor", command)
        self.assertIn("claude_executor.py", command)

    # AC: a real-model run's own command carries an explicit model selection
    # rather than relying on whatever `claude -p` defaults to in the
    # environment that ran it.
    def test_real_model_command_names_the_pinned_model(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            record_eval_run.main(
                ["implement-ticket", "--tier", "real-model", "--dry-run"]
            )

        resolved = json.loads(stdout.getvalue())
        self.assertEqual(resolved["requested_model"], record_eval_run.RECORDED_MODEL)
        self.assertIn("--model claude-opus-5", " ".join(resolved["command"]))

    # AC: a deterministic summary names no model — there is no model to name.
    def test_deterministic_run_names_no_model(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            record_eval_run.main(
                ["implement-ticket", "--tier", "deterministic", "--dry-run"]
            )

        resolved = json.loads(stdout.getvalue())
        self.assertIsNone(resolved["requested_model"])

    def test_deterministic_only_skill_resolves_without_naming_a_tier(self) -> None:
        """A registry entry with no real-model command still runs, with its gap."""
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            exit_code = record_eval_run.main(["review-fix-loop", "--dry-run"])

        self.assertEqual(exit_code, 0)
        resolved = json.loads(stdout.getvalue())
        self.assertEqual(resolved["tier"], "deterministic")
        self.assertIn("No real-model executor is registered", resolved["gap"])
        self.assertIn("review-fix-loop", " ".join(resolved["command"]))

    def test_carve_changesets_defaults_to_its_real_model_executor(self) -> None:
        """AC: `just eval-record carve-changesets` runs the corpus on a model.

        Asserted without `--tier`, because the recorder's default is what the
        just recipe runs, and without a gap, because a real-model run is the
        one whose summary must not claim that no model read the prose.
        """
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            exit_code = record_eval_run.main(["carve-changesets", "--dry-run"])

        self.assertEqual(exit_code, 0)
        resolved = json.loads(stdout.getvalue())
        self.assertEqual(resolved["tier"], "real-model")
        self.assertIsNone(resolved["gap"])
        self.assertEqual(resolved["requested_model"], record_eval_run.RECORDED_MODEL)
        command = " ".join(resolved["command"])
        self.assertIn("skills/carve-changesets/scripts/evals/runner.py", command)
        self.assertIn(
            "skills/carve-changesets/scripts/evals/claude_executor.py", command
        )

    def test_deterministic_run_states_the_gap_even_where_a_model_tier_exists(
        self,
    ) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            record_eval_run.main(
                ["implement-ticket", "--tier", "deterministic", "--dry-run"]
            )

        resolved = json.loads(stdout.getvalue())
        self.assertEqual(resolved["tier"], "deterministic")
        self.assertIn("no model read the prose", resolved["gap"])
        self.assertNotIn("No real-model executor is registered", resolved["gap"])

    def test_a_previous_summary_does_not_make_the_next_run_look_dirty(self) -> None:
        """Recording several skills in sequence must not report false dirt.

        Each summary is itself a file in the tree, so without the exemption
        only the first run of a batch could ever report a clean worktree.
        """
        status = "?? skills/babysit-pr/evals/results/2026-01-01T000000Z-0001-x.json\n"
        with mock.patch.object(
            record_eval_run.subprocess,
            "run",
            return_value=subprocess.CompletedProcess([], 0, status, ""),
        ):
            identity = record_eval_run.candidate_identity("demo", [])

        self.assertTrue(identity["worktree_clean"])

    def test_real_dirt_still_makes_a_run_unclean(self) -> None:
        status = " M scripts/record_eval_run.py\n"
        with mock.patch.object(
            record_eval_run.subprocess,
            "run",
            return_value=subprocess.CompletedProcess([], 0, status, ""),
        ):
            identity = record_eval_run.candidate_identity("demo", [])

        self.assertFalse(identity["worktree_clean"])

    def test_suite_selects_the_registry_and_is_recorded(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            record_eval_run.main(
                ["implement-ticket", "--suite", "triggering", "--dry-run"]
            )
        resolved = json.loads(stdout.getvalue())

        self.assertEqual(resolved["suite"], "triggering")
        self.assertIn("triggering/runner.py", " ".join(resolved["command"]))

    # AC: a skill whose eval instrument lives under another skill names that
    # skill too. `implement-epic`'s runner, executor, and corpus are all
    # `implement-ticket`'s, so naming only `skills/implement-epic` lets two
    # runs on different instruments carry byte-identical identity — which two
    # committed summaries recorded on different dates already do.
    def test_a_run_names_the_skill_whose_corpus_and_executor_it_uses(self) -> None:
        resolved = record_eval_run.plan(
            skill="implement-epic", tier=None, override=None, per_case=True
        )

        self.assertEqual(
            record_eval_run.subtree_paths("implement-epic", resolved["command"]),
            ["skills/implement-epic", "skills/implement-ticket"],
        )

    def test_root_sampling_dependency_is_part_of_the_instrument_identity(self) -> None:
        real = record_eval_run.plan(
            skill="implement-ticket",
            tier="real-model",
            override=None,
            per_case=True,
            suite="triggering",
        )
        self.assertEqual(
            record_eval_run.subtree_paths("implement-ticket", real["command"]),
            ["sampling", "skills/implement-ticket", "triggering"],
        )
        deterministic = record_eval_run.plan(
            skill="implement-ticket",
            tier="deterministic",
            override=None,
            per_case=True,
            suite="triggering",
        )
        self.assertEqual(
            record_eval_run.subtree_paths("implement-ticket", deterministic["command"]),
            ["skills/implement-ticket", "triggering"],
        )
        self.assertEqual(
            record_eval_run.subtree_paths(
                "review-code-change",
                ["python3", "review-suite/scripts/evals/claude_executor.py"],
            ),
            ["review-suite", "sampling", "skills/review-code-change"],
        )

    def test_just_exposes_the_recorder_as_eval_record(self) -> None:
        justfile = (REPOSITORY_ROOT / "justfile").read_text(encoding="utf-8")

        self.assertIn("eval-record", justfile)
        self.assertIn("scripts/record_eval_run.py", justfile)


if __name__ == "__main__":
    unittest.main()
