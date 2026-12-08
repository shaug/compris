# Implement-ticket evaluations

- `cases.json` + `expectations.json`: scenario contract data consumed by
  `scripts/tests/test_implement_ticket_contract.py`.
- `forward_cases.json` + `forward_expectations.json`: result-blind forward
  evaluations executed by `scripts/evals/run_forward.py`. Case artifacts carry
  pre-classified scenario flags (`whole_epic`, CI `classification`,
  `base_drift`, and similar), so grading covers obligation mapping and
  terminal-state selection rather than evidence classification. The default
  executor (`scripts/evals/fixture_executor.py`) is a deterministic simulation
  of a compliant runtime, not a model; pass `--executor` to grade a real agent
  runtime such as `scripts/evals/claude_executor.py`. Every expectation defines
  `forbidden_actions`, so emitting the whole action vocabulary fails.
- An expectation may list `required_opening_terms`: terms the opening of the PR
  body the run authors must contain, compared without regard to case. Each
  executor reports `body_openings`, one opening per sample and `null` where a
  sample authored no body, and `run_forward.py` fails the case unless a strict
  majority of them contain every term. The grader applies the majority because
  no executor sees the expectation that holds the terms.
  `required_first_sentence_terms` grades the same openings, but only up to each
  one's first sentence end, so it fails a run that names the reason after a
  sentence about what changed.
- An expectation may list `required_delegate_reason_terms`: terms the reason a
  run passes to a body-authoring delegate (`carve-changesets` or
  `publish-candidate`) must contain. Each executor reports `delegate_reasons`,
  one reason per sample and `null` where a sample passed none, graded by the
  same strict majority. A term counts only where a word begins, so `lock`
  matches "locked" but not "blocked". It is free text rather than an action
  because an action name cues the model: a reason-passing action drew a majority
  in every delegating case of run 0099, including the fifteen whose packets
  state no reason.
- An expectation should require or forbid only what its `target_skill`'s own
  `SKILL.md` owes. The model sees that file alone, so an expectation that grades
  an action the skill hands to another skill scores the model against a rule it
  never read. `test_forward_evals.py` lists the delegated actions it knows
  about, each with the sentence that hands it off, and fails when an expectation
  requires or forbids one in a case of the skill that delegates it. The list
  covers the actions the 2026-08-13 triage classified and the `babysit-pr`
  actions #312 moved out of the `implement-ticket` cases. Its known exceptions
  are empty.
- Where `babysit-pr` handles a fix, a CI retry, an external head change, or base
  drift, the `implement-ticket` case grades the handoff instead: the
  `ready_to_merge` or `merge_when_ready` policy the run passes, and after an
  authorized merge, the run's own `verify_merge_live` check. These cases also
  leave `babysit-pr`'s choice between fixing the branch and leaving it alone
  ungraded.

## Run phase

Each forward packet says where its run began, and an expectation grades the
run's whole action set from that point to its terminal state.

- `artifacts.run_phase.began` is `start` (from the ticket or epic), `candidate`
  (with an implemented, review-converged candidate), `published` (with its pull
  requests already open), or `merged` (after its delivery merged). The
  real-model executor and the recognition probe state this convention in their
  prompts.
- An action the packet shows this run already performed belongs to the run, so
  an expectation may require it but never forbid it.
- An action decided before the run began is not the run's to take, so no
  expectation requires it. A resumed run may still be forbidden to repeat it.
- `forward_run_phases.json` records, per case, the one-time events the packet
  shows: the publication path, the `babysit-pr` handoff policy, and the
  pull-request reference. A reference stays the run's to change until the merge.
  The file is grader data and never reaches the model, because it names the
  handoff policy the corpus grades.
- `RunPhaseTests` in `test_forward_evals.py` checks the corpus against these
  rules. It derives every ledger entry from the packet, so each entry matches
  what the packet shows. A reference is listed only where the packet shows one.
  A run that began at `merged` owns none of the ledger's events, so no
  expectation for it requires one, whether or not its packet shows the event.

[`triage/2026-12-02-run-phase-reconciliation.md`](triage/2026-12-02-run-phase-reconciliation.md)
records why #217 changed the expectations it did.

Give an evaluated agent only the case artifacts; never show it any expectations
file.
