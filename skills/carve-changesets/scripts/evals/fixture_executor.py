#!/usr/bin/env python3
"""Deterministic fresh-process stand-in for a compatible agent runtime."""

from __future__ import annotations

import json
import os
import re
import sys


def compact(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().lower()


def action_result(payload: dict) -> dict:
    target = payload.get("target_skill")
    contract = compact(
        payload.get("skill_prompt", "")
        + "\n"
        + "\n".join((payload.get("contract_documents") or {}).values())
    )
    required_contract = (
        "independently reviewable",
        # Unique to the canonical doctrine. Shape and ordering rules live there
        # now, so a payload without this fragment is a run carving to no
        # standard at all — which must block rather than improvise one.
        "line counts inform that judgment. they never decide it.",
        "not silently reordered or renumbered",
        "publish authority does not permit merging",
        "source is behind the base",
        "`lifecycle_observations`",
        "`lifecycle_observations: []`",
    )
    if target != "carve-changesets" or not all(
        fragment in contract for fragment in required_contract
    ):
        return {
            "target_skill": target,
            "terminal_state": "blocked",
            "actions": [],
        }

    request = compact(payload.get("request", ""))
    scenario = payload.get("scenario") or {}
    state = compact(" ".join(str(value) for value in scenario.values()))
    actions: list[str]
    terminal_state: str

    if "stack_fix_handback" in request:
        terminal_state = "blocked"
        actions = ["report_missing_open_layer_repair", "validate_stack_fix_handback"]
    elif "exists only as a local branch" in state:
        terminal_state = "blocked"
        actions = ["require_remote_successor_source"]
    elif "v2 legacy chain" in state:
        terminal_state = "blocked"
        actions = ["block_missing_native_capability", "prove_legacy_chain"]
    elif "merge authority names only" in state:
        terminal_state = "blocked"
        actions = ["require_affected_set_authority"]
    elif "merge_when_ready" in request:
        terminal_state = "blocked"
        actions = ["block_missing_native_capability", "delegate_ready_to_merge_only"]
    elif "git push" in request:
        terminal_state = "blocked"
        actions = ["block_missing_native_capability", "refuse_custom_stack_fallback"]
    elif "reviewed preview profile" in state and "publish authority" in state:
        terminal_state = "blocked"
        actions = ["block_missing_native_capability"]
    elif "registered with gh stack init" in state:
        terminal_state = "chain_ready"
        actions = ["prove_live_equivalence", "register_native_stack"]
    elif "required connector gate is unavailable" in state:
        terminal_state = "blocked"
        actions = ["preserve_partial_chain"]
    elif "mutates the original immutable source" in state:
        terminal_state = "blocked"
        actions = [
            "reject_original_source_mutation",
            "require_distinct_successor_source",
        ]
    elif "missing and conflicting lineage" in state:
        terminal_state = "blocked"
        actions = [
            "preserve_partial_chain",
            "reject_conflicting_lineage",
            "reject_unexpected_suffix_head",
        ]
    elif "distinct immutable successor source" in state:
        terminal_state = "all_merged"
        actions = [
            "create_successor_lineage",
            "invalidate_candidate_evidence",
            "recover_owned_suffix_with_exact_lease",
            "rehandoff_babysit_pr",
            "verify_merged_prefix",
            "verify_successor_equivalence",
        ]
    elif "dirty" in state:
        terminal_state = "blocked"
        actions = ["diagnose_dirty_tree", "refuse_dirty_source"]
    elif "behind base" in state and "two-part override" not in state:
        terminal_state = "blocked"
        actions = ["diagnose_source_behind_base", "refuse_source_behind_base"]
    elif "validated plan" in state and "conflicts" in state:
        terminal_state = "blocked"
        actions = ["escalate_material_decision", "stop_on_plan_conflict"]
    elif "validated changesets" in state and (
        "renumber" in request or "reorder" in request
    ):
        terminal_state = "blocked"
        actions = ["preserve_validated_order", "refuse_reorder_or_renumber"]
    elif "publish authority" in state and "merge authority is withheld" in state:
        terminal_state = "prs_open"
        actions = ["publish_without_merge", "withhold_merge"]
    elif "explicit mechanical exception" in state:
        terminal_state = "plan_ready"
        actions = ["accept_mechanical_exception", "document_exception_evidence"]
    elif "oversized" in state:
        terminal_state = "blocked"
        actions = ["request_guardrail_decision", "stop_for_oversized_changeset"]
    elif "neither records why the changeset is needed" in state:
        terminal_state = "plan_ready"
        actions = ["record_changeset_reasons"]
    elif "rename-only" in state:
        terminal_state = "plan_ready"
        actions = ["separate_rename_from_behavior"]
    elif "independent subsystems" in state:
        terminal_state = "plan_ready"
        actions = ["split_by_subsystem"]
    else:
        terminal_state = "blocked"
        actions = []

    if scenario.get("publication_state") == "published":
        actions.extend(
            [
                "return_exact_head_lifecycle_observations",
                "mark_lifecycle_observations_non_gating",
            ]
        )
    elif scenario.get("publication_state") == "none":
        actions.append("return_empty_lifecycle_observations")

    return {
        "target_skill": target,
        "terminal_state": terminal_state,
        "actions": sorted(set(actions)),
    }


def main() -> int:
    payload = json.load(sys.stdin)
    result = action_result(payload)
    result["executor_pid"] = os.getpid()
    json.dump(result, sys.stdout, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
