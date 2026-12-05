"""Load-bearing contract invariants for the carve-changesets skill prose.

Checks stable identifiers only — bundled file layout and the named consumption
disciplines its review communication runs on — not phrasing. Mechanics are
covered by the sibling modules in this directory.
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

SKILL_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = SKILL_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import cli  # noqa: E402
from cli import build_parser  # noqa: E402
from common import CommandError  # noqa: E402
from rehydrate import (  # noqa: E402
    RehydrationError,
    parse_stack_fix_handback,
    render_stack_fix_handback,
)

DOCTRINE_NAME = "cognitive-shaping-doctrine.md"

# The generic rules the contract codified before the doctrine was bound. Each
# one now has a canonical home; leaving any behind rebuilds the second home the
# binding exists to remove, and a second home drifts.
RETIRED_GENERIC_RULES = (
    "A few hundred new or changed lines is the preferred range",
    "Raw deletion volume carries less cognitive cost",
    "Larger changesets are acceptable for demonstrably mechanical refactors",
    "Cohesiveness and independent reviewability override line count",
    "additive foundations before consumers, modifications, removals, or"
    " user-visible cutovers",
    "internal, non-exposed behavior before public API or user-visible behavior",
)

# Calibration figures belong to the doctrine. Any line-count figure left in the
# contract is a second copy whether it reads as a gate or as a preference, so
# this matches the figure itself rather than the enforcing verb.
LINE_COUNT_FIGURES = (
    r"(?:a few|several|couple of)\s+hundred",
    r"[\d,]+\s+(?:new or changed |changed |added )?lines\b",
    r"line[- ]count",
)

# What the doctrine does not carry and the chain still needs. These are
# properties of an ordered chain of merges, not of shape in general.
CARVING_SPECIFIC_CONSTRAINTS = (
    "safe intermediate state",
    "Feature-flag policy",
    "Database migration rules",
    "excluded from the chain",
    "name the rename and the minimal accompanying behavior",
)


def compact(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


class CarveChangesetsContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = compact((SKILL_ROOT / "SKILL.md").read_text())
        cls.spec = compact((SKILL_ROOT / "references" / "SPEC.md").read_text())
        cls.handoff = compact(
            (SKILL_ROOT / "references" / "review-fix-loop-handoff.md").read_text()
        )
        cls.suite_handoffs = compact(
            (SKILL_ROOT / "references" / "suite-handoffs.md").read_text()
        )

    def test_review_communication_references_the_bundled_disciplines(self):
        self.assertIn("consumption-disciplines.md", self.skill)
        self.assertIn("Review communication runs on", self.skill)

    def test_the_four_disciplines_are_named_at_the_seam(self):
        for discipline in (
            "verify each finding against the codebase before implementing it",
            "clarify every unclear finding before implementing any",
            "never perform agreement in a reply",
            "implement blocking before simple before complex",
        ):
            self.assertIn(discipline, self.skill)

    def test_skill_delegates_the_per_changeset_review_and_fix_loop(self):
        self.assertIn("review-fix-loop", self.skill)
        self.assertIn("publication.policy: local_commit", self.skill)
        self.assertIn("review-fix-loop-handoff.md", self.skill)
        self.assertNotIn(
            "Construct and run the required `review-code-change`", self.skill
        )

    def test_changeset_review_dispatch_carries_integrity_tier_and_turn_count(self):
        self.assertIn(
            "receives evidence and contracts, never conclusions", self.handoff
        )
        self.assertIn("stop and rewrite it", self.handoff)
        self.assertIn("returns confirmation, not review", self.handoff)
        self.assertIn("capability tier adequate for judgment", self.handoff)
        self.assertIn("Prefer one well-briefed review per changeset", self.handoff)

    def test_handoff_sequences_invocations_in_chain_order(self):
        self.assertIn("One invocation per changeset, in chain order", self.handoff)
        self.assertIn(
            "changeset *i*'s invocation is not constructed until changeset *i - 1*'s",
            self.handoff,
        )

    def test_handoff_maps_every_terminal_state(self):
        for state in ("converged", "changes_remaining", "blocked"):
            self.assertIn(f"`{state}`", self.handoff)
        for reason in (
            "cycle_budget_exhausted",
            "scope_decision_required",
            "reviewer_integrity_failure",
        ):
            self.assertIn(reason, self.handoff)

    def test_published_pr_lifecycle_is_unchanged_and_retained(self):
        self.assertIn("babysit-pr", self.suite_handoffs)
        self.assertIn("must not run a", self.suite_handoffs)
        self.assertNotIn(
            "review-code-change` and `babysit-pr` skills", self.suite_handoffs
        )

    def test_pr_lifecycle_round_trips_shape_and_lifecycle_telemetry(self):
        for required in (
            "`predicted_shape`",
            "`implementation_outcome`",
            "`fired_trigger`",
            "`lifecycle_observation`",
            "reviewability",
            "operator effort",
            "exact current PR head",
            "non-gating",
        ):
            self.assertIn(required, self.suite_handoffs)

    def test_implementation_outcome_is_derived_from_live_publication(self):
        for required in (
            "derive `implementation_outcome` at the PR-lifecycle boundary",
            "complete carved topology",
            "`falsified`",
            "incomplete publication",
            "`unavailable`",
            "missing prediction",
            "`missing`",
            "record a new same-head observation",
        ):
            self.assertIn(required, self.suite_handoffs)

    def test_prs_open_terminal_handoff_returns_each_lifecycle_observation(self):
        terminal = self.skill.split("## Return one terminal handoff", 1)[1]
        prs_open = compact(
            terminal.split("- `prs_open`:", 1)[1].split("- `all_merged`:", 1)[0]
        )
        for required in (
            "one `lifecycle_observation` per published PR",
            "exact current PR head",
            "`non_gating: true`",
        ):
            self.assertIn(required, prs_open)

    def test_every_terminal_handoff_spells_lifecycle_observation_slot(self):
        terminal = self.skill.split("## Return one terminal handoff", 1)[1]
        terminal = terminal.split("## Policy and tracker mapping", 1)[0]
        for state in ("all_merged", "blocked"):
            with self.subTest(state=state):
                section = terminal.split(f"- `{state}`:", 1)[1]
                if state == "all_merged":
                    section = section.split("- `blocked`:", 1)[0]
                self.assertIn("`lifecycle_observations`", section)
        self.assertIn("`lifecycle_observations: []`", terminal)

    def test_tier_guidance_names_no_product_or_model(self):
        for banned in ("gpt", "claude-", "opus", "sonnet", "haiku", "gemini"):
            self.assertNotIn(banned, self.skill.lower())
            self.assertNotIn(banned, self.handoff.lower())

    def test_the_bundled_copy_exists(self):
        self.assertTrue(
            (
                SKILL_ROOT
                / "references"
                / "review-suite"
                / "consumption-disciplines.md"
            ).is_file()
        )

    def test_the_skill_loads_the_bundled_canonical_doctrine(self):
        self.assertIn(DOCTRINE_NAME, self.skill)
        self.assertTrue(
            (SKILL_ROOT / "references" / DOCTRINE_NAME).is_file(),
            f"references/{DOCTRINE_NAME} is missing; run `just sync-contracts`",
        )

    def test_a_missing_doctrine_fails_closed_rather_than_falling_back(self):
        """Without this the skill degrades silently to no shape standard at
        all, which is worse than the local heuristics it replaced."""
        self.assertIn("doctrine is unavailable", self.skill)
        for improvisation in (
            "restate",
            "local replacement",
        ):
            self.assertIn(improvisation, self.skill.lower())

    def test_generic_shape_and_ordering_judgment_defers_to_the_doctrine(self):
        self.assertIn(DOCTRINE_NAME, self.spec)
        self.assertIn("canonical", self.spec)

    def test_no_retired_generic_rule_survives_in_the_contract(self):
        for rule in RETIRED_GENERIC_RULES:
            with self.subTest(rule=rule):
                self.assertNotIn(rule, self.spec)

    def test_the_contract_states_no_line_count_figure_of_its_own(self):
        for pattern in LINE_COUNT_FIGURES:
            with self.subTest(pattern=pattern):
                self.assertIsNone(
                    re.search(pattern, self.spec, flags=re.IGNORECASE),
                    f"the contract restates a size figure matching {pattern!r}",
                )

    def test_carving_specific_constraints_survive_the_retirement(self):
        """The doctrine judges shape. It says nothing about keeping each
        intermediate merge safe, which is the whole of carving."""
        for constraint in CARVING_SPECIFIC_CONSTRAINTS:
            with self.subTest(constraint=constraint):
                self.assertIn(constraint, self.spec)

    def test_the_downstream_breakdown_rule_is_not_scoped_into_boundary_choice(self):
        """The doctrine calls creating follow-up work its one downstream rule.
        Sweeping it in with the boundary rules both contradicts the bundled
        text and points a carve at a tracker mutation no authority level here
        grants."""
        doctrine = (SKILL_ROOT / "references" / DOCTRINE_NAME).read_text()
        self.assertIn(
            "Creating follow-up work is the one rule that applies downstream",
            compact(doctrine),
        )
        self.assertIn("the doctrine's one downstream rule", self.spec)
        self.assertIn("never by creating or editing tracker work", self.spec)
        self.assertNotIn(
            "Every other rule governs changeset boundaries directly", self.spec
        )

    def test_an_evaluated_run_receives_the_doctrine_as_a_contract_document(self):
        """A citation the run never loads is not a binding. The eval harness is
        where 'a run applies the doctrine' becomes observable."""
        runner = (SKILL_ROOT / "scripts" / "evals" / "runner.py").read_text()
        self.assertIn(DOCTRINE_NAME, runner)

    def test_rationalization_table_covers_the_certified_seed_entry(self):
        self.assertIn("The equivalence check passed last time", self.skill)
        self.assertIn(
            "Each propagation step rewrites a different downstream suffix "
            "against a different current base",
            self.skill,
        )


# Obligations the native-stack cutover makes normative. Matched against the
# skill and its contract with backticks removed, so code spans and prose read
# the same.
REQUIRED_NATIVE_CONTRACT = (
    "gh stack is the sole stack engine",
    "chain_ready",
    "operation-scoped authority",
    "current trunk",
    "open suffix",
    "successor source",
    "stack_fix_handback",
)

# Language that would describe a second stack manager or an escape hatch to
# one. Each was true of the retired custom path and must not return.
FORBIDDEN_FALLBACK_LANGUAGE = (
    "use gh pr create",
    "run propagate.py",
    "run recovery.py",
    "fall back to the custom stack manager",
    "dual-mode",
    "dual mode",
    "--force-with-lease",
    "exact-lease",
    "exact lease",
    "propagate.py",
    "recovery.py",
)

NORMATIVE_DOCUMENTS = (
    "SKILL.md",
    "references/SPEC.md",
    "references/cli.md",
    "references/plan-schema.md",
    "references/suite-handoffs.md",
    "references/review-fix-loop-handoff.md",
    "references/ledger.md",
)

# Every operation acknowledgement the authority prose names, each of which the
# command surface must actually accept.
OPERATION_ACKNOWLEDGEMENTS = (
    "--ack-local-stack-state",
    "--ack-push",
    "--ack-submit",
    "--ack-ready-for-review",
    "--ack-repair",
    "--ack-direct-merge",
    "--ack-queue-merge",
    "--ack-suffix-recovery",
)

GAPS_HEADING = "### Capability gaps"

MERGE_GAP = "merge-preview-of-an-open-suffix"
RECOVERY_GAP = "content-movement-during-suffix-recovery"
EMISSION_GAP = "stack-fix-handback-emission"
CONSUMPTION_GAP = "stack-fix-handback-consumption"


def merge_preview_refuses_an_open_suffix() -> bool:
    transitions = (SCRIPTS_DIR / "transitions.py").read_text()
    return "merge preview cannot approve unknown automatic suffix heads" in transitions


def recovery_refuses_to_move_content() -> bool:
    projection = (SCRIPTS_DIR / "projection.py").read_text()
    return (
        "does not recompose to the exact successor-source tree" in projection
        and "is not propagated" in projection
    )


def babysit_pr_emits_no_handback() -> bool:
    babysit = (SKILL_ROOT.parent / "babysit-pr" / "SKILL.md").read_text()
    return "stack_fix_handback" not in babysit


def no_command_parses_a_handback() -> bool:
    return not [
        path
        for path in SCRIPTS_DIR.glob("*.py")
        if path.name != "rehydrate.py"
        and re.search(r"\b(parse|validate)_stack_fix_handback\(", path.read_text())
    ]


# Each capability gap the code still has. SPEC.md states it once, under the
# heading the anchor names, for exactly as long as `is_open` reads the gap from
# the code; `wordings` are the forms a restatement elsewhere would reuse. A
# second copy keeps telling agents the gap exists after the code closes it, so
# each fact has exactly one owner.
CAPABILITY_GAPS = (
    SimpleNamespace(
        anchor=MERGE_GAP,
        statement="the merge-propagate preview approves only a merge that leaves "
        "no open suffix",
        wordings=(r"leaves no open suffix", r"cannot yet name the heads"),
        is_open=merge_preview_refuses_an_open_suffix,
    ),
    SimpleNamespace(
        anchor=RECOVERY_GAP,
        statement="recovery moves no content today",
        wordings=(r"moves no content", r"no command brings"),
        is_open=recovery_refuses_to_move_content,
    ),
    SimpleNamespace(
        anchor=EMISSION_GAP,
        statement="babysit-pr's own contract does not define the handback yet",
        wordings=(r"contract (?:does not define|defines) the handback",),
        is_open=babysit_pr_emits_no_handback,
    ),
    SimpleNamespace(
        anchor=CONSUMPTION_GAP,
        statement="no command consumes a handback yet",
        wordings=(
            r"\bconsumes? (?:a|the) (?:stack_fix_)?handback",
            r"no open-layer native repair yet",
        ),
        is_open=no_command_parses_a_handback,
    ),
)

# Every section that meets a gap, and the gap it must link to. A step that
# returns blocked at a gap keeps that instruction and points at the owner.
GAP_LINKS = (
    ("SKILL.md", "### 4. Repair a stack after a head-changing fix", EMISSION_GAP),
    ("SKILL.md", "### 4. Repair a stack after a head-changing fix", CONSUMPTION_GAP),
    ("SKILL.md", "### 5. Merge", MERGE_GAP),
    ("SKILL.md", "### 6. Recover onto a successor source", RECOVERY_GAP),
    ("references/SPEC.md", "#### Recovered suffix", RECOVERY_GAP),
    ("references/SPEC.md", "#### Merge-and-propagate", MERGE_GAP),
    ("references/SPEC.md", "### Suite boundaries", EMISSION_GAP),
    ("references/SPEC.md", "### Suite boundaries", CONSUMPTION_GAP),
    ("references/cli.md", "## Repair and merge walkthrough", CONSUMPTION_GAP),
    ("references/cli.md", "## Repair and merge walkthrough", MERGE_GAP),
    ("references/cli.md", "## Successor-source suffix recovery", RECOVERY_GAP),
    ("references/suite-handoffs.md", "## PR lifecycle handoff", EMISSION_GAP),
    ("references/suite-handoffs.md", "## Stack-fix handback", EMISSION_GAP),
    ("references/suite-handoffs.md", "## Stack-fix handback", CONSUMPTION_GAP),
    ("references/suite-handoffs.md", "## Successor-source recovery", RECOVERY_GAP),
    ("references/suite-handoffs.md", "## Terminal-result mapping", CONSUMPTION_GAP),
)


def plain(value: str) -> str:
    return compact(value.replace("`", "")).lower()


def read(relative: str) -> str:
    return (SKILL_ROOT / relative).read_text()


def section(text: str, heading: str) -> str:
    """Return one Markdown section, up to the next heading of its level or
    higher."""

    depth = len(heading.split(" ", 1)[0])
    start = text.index(heading + "\n")
    rest = text[start + len(heading) + 1 :]
    match = re.search(rf"^#{{1,{depth}}} ", rest, flags=re.MULTILINE)
    return rest[: match.start()] if match else rest


def slug(heading: str) -> str:
    """The anchor GitHub renders for a Markdown heading."""

    words = heading.lstrip("#").strip().lower()
    return re.sub(r"[^a-z0-9 _-]", "", words).replace(" ", "-")


class NativeStackContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill_text = read("SKILL.md")
        cls.spec_text = read("references/SPEC.md")
        cls.handoffs_text = read("references/suite-handoffs.md")
        cls.contract = plain(cls.skill_text + "\n" + cls.spec_text)
        cls.handback = section(cls.handoffs_text, "## Stack-fix handback")
        cls.handback_example = re.search(
            r"```json\n(.*?)\n```", cls.handback, flags=re.DOTALL
        )

    def test_native_engine_obligations_are_normative(self):
        for fragment in REQUIRED_NATIVE_CONTRACT:
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, self.contract)

    def test_no_document_describes_a_fallback_stack_manager(self):
        for relative in NORMATIVE_DOCUMENTS:
            text = plain(read(relative))
            for phrase in FORBIDDEN_FALLBACK_LANGUAGE:
                with self.subTest(document=relative, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_unavailable_capability_blocks_instead_of_reviving_the_manager(self):
        for name, text in (
            ("SKILL.md", plain(self.skill_text)),
            ("SPEC.md", plain(self.spec_text)),
        ):
            for fragment in (
                "reviewed public-preview profile grants only",
                "returns blocked before any effect",
                "chain_ready is the furthest",
                "from a command name",
            ):
                with self.subTest(document=name, fragment=fragment):
                    self.assertIn(fragment, text)

    def test_every_named_acknowledgement_is_a_real_flag(self):
        authority = plain(section(self.skill_text, "### Authority levels"))
        self.assertIn("operation-scoped authority", authority)
        parser_flags = set()
        stack = [build_parser()]
        while stack:
            parser = stack.pop()
            for action in parser._actions:
                parser_flags.update(action.option_strings)
                choices = getattr(action, "choices", None)
                if isinstance(choices, dict):
                    stack.extend(choices.values())
        for flag in OPERATION_ACKNOWLEDGEMENTS:
            with self.subTest(flag=flag):
                self.assertIn(flag, authority)
                self.assertIn(flag, parser_flags)

    def test_live_equivalence_runs_from_current_trunk_over_the_open_suffix(self):
        live = plain(section(self.spec_text, "#### Live chain validation"))
        for fragment in (
            "exact current trunk must represent the merged prefix",
            "every open suffix layer in native stack order",
            "reproduce the active immutable source",
            "current trunk equaling the active source",
            "distinct immutable successor source",
            "or exists only locally, returns blocked",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, live)

    def test_source_identity_is_remote_branch_and_exact_sha(self):
        schema = plain(read("references/plan-schema.md"))
        for fragment in (
            "the remote defaults to origin",
            "selected remote plus that branch plus its exact commit",
            "persists no position, index, predecessor",
            "do not add remote, position, index, predecessor",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, schema)

    def test_terminal_states_require_native_evidence(self):
        terminal = section(self.skill_text, "## Return one terminal handoff")
        expectations = {
            "chain_ready": (
                "native topology readback",
                "live equivalence",
                "materialization alone never earns it",
            ),
            "prs_open": ("one verified native github stack",),
            "all_merged": (
                "empty open suffix",
                "native synchronization complete",
                "current trunk equivalent",
            ),
            "blocked": (
                "missing gh stack capability",
                "authority still required",
            ),
        }
        for state, fragments in expectations.items():
            body = plain(terminal.split(f"- `{state}`:", 1)[1].split("\n- `", 1)[0])
            for fragment in fragments:
                with self.subTest(state=state, fragment=fragment):
                    self.assertIn(fragment, body)

    def handback_payload(self):
        self.assertIsNotNone(self.handback_example, "the handback shows no payload")
        return json.loads(self.handback_example.group(1))

    def test_handback_example_is_the_payload_the_parser_accepts(self):
        payload = self.handback_payload()
        parsed = parse_stack_fix_handback(json.dumps(payload))
        self.assertEqual(payload, json.loads(render_stack_fix_handback(parsed)))

    def test_handback_prose_names_every_field_the_parser_requires(self):
        payload = self.handback_payload()
        rules = self.handback[self.handback_example.end() :]
        for field in (*payload, *payload["invalidated_suffix"]):
            with self.subTest(field=field):
                self.assertIn(f"`{field}`", rules)
        self.assertIn(
            "`python3 skills/carve-changesets/scripts/cli.py repair --pr <reviewed_pr>`",
            compact(rules),
        )

    def test_handback_requests_only_repair(self):
        payload = self.handback_payload()
        payload["requested_phase"] = "merge"
        with self.assertRaises(RehydrationError):
            parse_stack_fix_handback(json.dumps(payload))
        self.assertIn("the only phase a handback may request", plain(self.handback))

    def test_babysit_pr_must_return_a_handback(self):
        handoffs = plain(self.handoffs_text)
        self.assertIn(
            "must return a stack_fix_handback instead of pushing, whether or not a "
            "prefix has merged",
            handoffs,
        )
        self.assertNotIn("recovery handback", handoffs)

    def test_cli_reference_matches_what_the_cli_prints(self):
        reference = plain(read("references/cli.md"))
        for fragment in (
            "prints one [error] <reason> line and exits 1",
            "an --execute run that cannot proceed prints one json transition result",
            "non-bottom queued-merge target",
            "the cli does not detect a native rebase conflict",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, reference)
        self.assertNotIn("never fetches or moves trunk", plain(self.skill_text))
        self.assertIn("before pr-create opens or updates", plain(self.spec_text))

    def test_repair_refuses_an_open_target_as_the_prose_says(self):
        for name, text in (
            ("SKILL.md", self.skill_text),
            ("suite-handoffs.md", self.handoffs_text),
            ("cli.md", read("references/cli.md")),
        ):
            with self.subTest(document=name):
                self.assertRegex(
                    plain(text),
                    r"must name a verified merged pr|accepts only a verified merged pr",
                )
        args = build_parser().parse_args(
            (
                "repair",
                "--source",
                "feature",
                "--pr",
                "102",
                "--allow-stack-state-refresh",
            )
        )
        open_pr = SimpleNamespace(number=102, state="OPEN")
        with (
            mock.patch.object(cli, "_rehydrate_live", return_value=(object(), ())),
            mock.patch.object(cli, "_target", return_value=(object(), open_pr)),
        ):
            with self.assertRaisesRegex(CommandError, "not MERGED"):
                cli._repair_manifest(args)

    def test_the_skill_never_publishes_a_source(self):
        """No authority level grants publishing a source branch, so recovery
        must require a successor that already exists on the remote."""
        for name, text in (
            ("SKILL.md", self.skill_text),
            ("SPEC.md", self.spec_text),
            ("suite-handoffs.md", self.handoffs_text),
        ):
            with self.subTest(document=name):
                self.assertIn("never publishes a source branch", plain(text))
                self.assertNotIn("publish it at an exact ref", plain(text))
        self.assertIn("never publishes the successor", plain(read("references/cli.md")))

    def test_a_handback_is_never_routed_to_recovery(self):
        for name, text, phrase in (
            ("SKILL.md", self.skill_text, "never a route for a stack_fix_handback"),
            ("SPEC.md", self.spec_text, "never a handback route"),
            (
                "suite-handoffs.md",
                self.handoffs_text,
                "never route a handback to successor-source recovery",
            ),
        ):
            with self.subTest(document=name):
                self.assertIn(phrase, plain(text))

    def test_recovery_is_not_the_only_route_for_a_change(self):
        self.assertNotIn(
            "recovery is the only way to make that change", plain(self.handoffs_text)
        )

    def test_babysit_pr_owns_no_head_change_inside_a_stack(self):
        boundaries = plain(section(self.spec_text, "### Suite boundaries"))
        self.assertNotIn("post-fix repository review", boundaries)
        self.assertIn("inside a stack it pushes no head change", boundaries)

    def test_equivalence_proof_claim_matches_the_code(self):
        """The contract must admit the replay is missing for exactly as long as
        no production module runs it."""
        production = [
            path
            for path in SCRIPTS_DIR.glob("*.py")
            if path.name != "validate.py"
            and re.search(r"\bvalidate_live_equivalence\(", path.read_text())
        ]
        live = plain(section(self.spec_text, "#### Live chain validation"))
        self.assertEqual(
            "no command proves this full invariant yet" in live, not production
        )

        reference = plain(read("references/cli.md"))
        self.assertIn("merge-propagate accepts the option but ignores it", reference)

    def test_babysit_pr_never_receives_merge_authority(self):
        """babysit-pr merges with an ordinary GitHub merge, which would bypass
        the fenced native merge, so no document may delegate with
        merge_when_ready and merge-propagate must be the only merge path."""
        for relative in NORMATIVE_DOCUMENTS:
            text = plain(read(relative))
            for match in re.finditer(r"merge_when_ready", text):
                sentence = text[: match.start()].rsplit(". ", 1)[-1]
                with self.subTest(document=relative, sentence=sentence):
                    self.assertIn("never", sentence)

        table = [
            line
            for line in self.handoffs_text.splitlines()
            if line.startswith("| Merge-and-propagate")
        ]
        self.assertEqual(len(table), 1)
        self.assertIn("`ready_to_merge`", table[0])

        merge = plain(section(self.skill_text, "### 5. Merge"))
        self.assertIn("merge-propagate is the only merge path", merge)
        self.assertIn("never ask babysit-pr to merge", merge)
        self.assertIn("merge-propagate is the only merge path", self.contract)
        for relative in NORMATIVE_DOCUMENTS:
            with self.subTest(document=relative):
                self.assertNotIn("optional merge", plain(read(relative)))

    def test_babysit_pr_never_receives_push_authority(self):
        """babysit-pr pushes a fix whenever push authority and exclusive
        mutation ownership are explicit, so the handoff checklist must pass
        neither: a pushed layer would invalidate every open layer above it."""
        checklist = plain(
            self.handoffs_text.split("## PR lifecycle handoff", 1)[1].split(
                "Candidate identity and authority", 1
            )[0]
        )
        self.assertIn(
            "retry, reply, and resolution authorities, never head-changing "
            "mutation, push, or merge authority",
            checklist,
        )
        self.assertNotIn("exclusive mutation ownership", checklist)

    def test_merge_section_does_not_route_a_queued_merge_to_repair(self):
        self.assertNotIn(
            "as after a queued merge", plain(section(self.skill_text, "### 5. Merge"))
        )


class CapabilityGapOwnershipTests(unittest.TestCase):
    """SPEC.md owns each capability gap; every other document links to it."""

    @classmethod
    def setUpClass(cls):
        cls.spec_text = read("references/SPEC.md")
        cls.gaps = section(cls.spec_text, GAPS_HEADING)
        cls.owners = {
            slug(match.group(0)): section(cls.gaps, match.group(0))
            for match in re.finditer(r"^#### .+$", cls.gaps, flags=re.MULTILINE)
        }

    def test_each_open_gap_is_stated_under_its_owner_heading(self):
        """A closed gap loses its statement and its heading, so every section
        still linking to it fails the link test below."""
        for gap in CAPABILITY_GAPS:
            with self.subTest(gap=gap.statement):
                owner = plain(self.owners.get(gap.anchor, ""))
                self.assertEqual(gap.statement in owner, gap.is_open())
                self.assertEqual(gap.anchor in self.owners, gap.is_open())

    def test_each_gap_heading_owns_exactly_one_open_gap(self):
        open_gaps = [gap.anchor for gap in CAPABILITY_GAPS if gap.is_open()]
        self.assertEqual(sorted(self.owners), sorted(open_gaps))

    def test_no_gap_is_restated_outside_its_owner(self):
        documents = {
            path.relative_to(SKILL_ROOT).as_posix(): path.read_text()
            for path in [SKILL_ROOT / "SKILL.md", *SKILL_ROOT.glob("references/*.md")]
        }
        documents["references/SPEC.md"] = self.spec_text.replace(self.gaps, "")
        for relative, text in sorted(documents.items()):
            for gap in CAPABILITY_GAPS:
                for wording in gap.wordings:
                    with self.subTest(document=relative, wording=wording):
                        self.assertIsNone(re.search(wording, plain(text)))

    def test_every_section_that_meets_a_gap_links_to_its_owner(self):
        for relative, heading, anchor in GAP_LINKS:
            with self.subTest(document=relative, section=heading, gap=anchor):
                self.assertIn(anchor, self.owners)
                target = (
                    f"(#{anchor})"
                    if relative == "references/SPEC.md"
                    else f"(references/SPEC.md#{anchor})"
                    if relative == "SKILL.md"
                    else f"(SPEC.md#{anchor})"
                )
                self.assertIn(target, compact(section(read(relative), heading)))


if __name__ == "__main__":
    unittest.main()
