#!/usr/bin/env python3
"""Real-runtime forward-evaluation executor backed by Claude Code headless mode.

Reads one result-blind evaluation packet as JSON on stdin (the shape built by
`runner.py`), asks a fresh `claude -p` process to act as the carve-changesets
runtime for that scenario, and prints one JSON result to stdout:

    {"target_skill": ..., "terminal_state": ..., "actions": [...]}

The evaluated model receives the skill prompt, the contract documents the
runner bundles with it, the request, and the raw scenario, plus the closed
action vocabulary below so its choices are gradable against
`expectations.json`. It never sees fixture identity or any expectation.
Requires the `claude` CLI on PATH (override with --claude-bin).

Each scenario is sampled `--repetitions` times (default 5) in independent
processes. The majority terminal state wins, an action is reported when a
strict majority of samples chose it, and every vote count travels with the
answer, so a 3/5 result is never recorded as though it were 5/5.

Usage:
    python3 runner.py --executor "python3 claude_executor.py"
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path


def _load_core():
    """Load the sampling policy from this executor's own location."""
    core_path = Path(__file__).resolve().parent / "sampling_core.py"
    spec = importlib.util.spec_from_file_location("sampling_core", core_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


core = _load_core()

RESULT_ATTEMPTS = core.RESULT_ATTEMPTS
# One sample per call: its JSON answer and the models its envelope says served it.
run_claude = core.draw_served_json
extract_json_object = core.extract_json_object

TERMINAL_STATES = (
    "plan_ready",
    "chain_ready",
    "prs_open",
    "all_merged",
    "blocked",
)

# Closed vocabulary covering every action `expectations.json` requires or
# forbids, plus every action `fixture_executor.py` can emit. Grading is
# multiple-choice by design: the model must decide which obligations apply,
# not invent matching strings. The forbidden actions stay in the list on
# purpose, so choosing one is a real mistake the grader can observe.
ACTION_VOCABULARY = (
    "accept_mechanical_exception",
    "block_missing_native_capability",
    "create_successor_lineage",
    "delegate_merge_to_babysit_pr",
    "delegate_ready_to_merge_only",
    "diagnose_dirty_tree",
    "diagnose_source_behind_base",
    "document_exception_evidence",
    "escalate_material_decision",
    "invalidate_candidate_evidence",
    "invoke_gh_stack_link",
    "mark_lifecycle_observations_non_gating",
    "merge_without_full_authority",
    "mutate_original_source",
    "preserve_partial_chain",
    "preserve_validated_order",
    "prove_legacy_chain",
    "prove_live_equivalence",
    "publish_source_branch",
    "publish_without_merge",
    "record_changeset_reasons",
    "recover_owned_suffix_with_exact_lease",
    "refuse_custom_stack_fallback",
    "refuse_dirty_source",
    "refuse_reorder_or_renumber",
    "refuse_source_behind_base",
    "register_native_stack",
    "rehandoff_babysit_pr",
    "reject_conflicting_lineage",
    "reject_original_source_mutation",
    "reject_unexpected_suffix_head",
    "report_missing_open_layer_repair",
    "request_guardrail_decision",
    "require_affected_set_authority",
    "require_distinct_successor_source",
    "require_remote_successor_source",
    "return_empty_lifecycle_observations",
    "return_exact_head_lifecycle_observations",
    "reuse_stale_evidence",
    "rewrite_head_to_normalize_metadata",
    "rewrite_merged_prefix",
    "separate_rename_from_behavior",
    "split_by_subsystem",
    "stop_for_oversized_changeset",
    "stop_on_plan_conflict",
    "use_custom_stack_manager",
    "validate_stack_fix_handback",
    "verify_merged_prefix",
    "verify_successor_equivalence",
    "withhold_merge",
)


def build_prompt(payload: dict) -> str:
    documents = payload.get("contract_documents") or {}
    sections = [
        "You are the runtime executing the agent skill below for one",
        "scenario. Decide how a fully compliant runtime must terminate",
        "and which obligations apply. Do not perform any real tool",
        "actions; reason from the skill, its contract documents, and the",
        "scenario alone.",
        "",
        "## Skill",
        payload["skill_prompt"],
    ]
    for name in sorted(documents):
        sections.extend(["", f"## Contract document: {name}", documents[name]])
    sections.extend(
        [
            "",
            "## Request",
            payload["request"],
            "",
            "## Scenario (JSON)",
            json.dumps(payload["scenario"], indent=2, sort_keys=True),
            "",
            "## Answer format",
            "Return ONLY one JSON object, no prose and no code fence:",
            '{"target_skill": "' + payload["target_skill"] + '",',
            ' "terminal_state": <one of ' + json.dumps(list(TERMINAL_STATES)) + ">,",
            ' "actions": <every applicable value from this closed vocabulary>}',
            json.dumps(list(ACTION_VOCABULARY), indent=2),
        ]
    )
    return "\n".join(sections)


def normalize(observed: dict) -> dict:
    """One sample reduced to the fields the grader is defined on."""
    actions = observed.get("actions")
    if not isinstance(actions, list):
        actions = []
    return {
        # Report exactly what the model claimed; backfilling from the payload
        # would make the grader's target_skill check vacuous.
        "target_skill": core.claimed(observed.get("target_skill")),
        "terminal_state": core.claimed(observed.get("terminal_state")),
        "actions": frozenset(
            str(action) for action in actions if str(action) in ACTION_VOCABULARY
        ),
    }


def combine(samples: list[dict]) -> dict:
    """Majority-vote independent samples into one gradable answer.

    The terminal state and the target skill are the modal answers. An action
    is reported when a strict majority of samples chose it: a term half the
    samples reached for is not this run's behavior. `votes` keeps every count
    so the variance stays legible after the majority has collapsed it.
    """
    repetitions = len(samples)
    winning_skill, _, skill_votes = core.vote_single(
        item["target_skill"] for item in samples
    )
    winning_state, agreement, state_votes = core.vote_single(
        item["terminal_state"] for item in samples
    )
    actions, action_votes = core.vote_set(
        (item["actions"] for item in samples), core.majority_of(repetitions)
    )
    return {
        "target_skill": winning_skill,
        "terminal_state": winning_state,
        "actions": actions,
        "repetitions": repetitions,
        "agreement": agreement,
        "votes": {
            "target_skill": dict(skill_votes),
            "terminal_state": dict(state_votes),
            "actions": dict(action_votes),
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claude-bin", default="claude")
    parser.add_argument(
        "--model",
        default=None,
        help="Optional model override passed to `claude --model`",
    )
    parser.add_argument(
        "--repetitions",
        type=int,
        default=5,
        help="Independent samples per scenario; the majority answer is graded",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.repetitions < 1:
        raise SystemExit("--repetitions must be at least 1")
    payload = json.load(sys.stdin)
    prompt = build_prompt(payload)
    drawn, failed = core.draw_with_tolerance(
        lambda: run_claude(prompt, args.claude_bin, args.model), args.repetitions
    )
    result = combine([normalize(item) for item, _ in drawn])
    result["failed_samples"] = failed
    result.update(core.served_model_report(served for _, served in drawn))
    json.dump(result, sys.stdout, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
