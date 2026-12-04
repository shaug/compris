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
- An expectation should require only what its `target_skill`'s own `SKILL.md`
  owes. The model sees that file alone, so an expectation that requires an
  action the skill hands to another skill grades a model wrong for reading the
  boundary correctly. `test_forward_evals.py` lists the delegated actions it
  knows about, each with the sentence that hands it off, and fails when an
  expectation requires one of its own skill. The list covers only the actions
  the 2026-08-13 triage classified. Two cases still break the rule and are named
  as known exceptions: `published-feedback-fix` and `branch-caused-ci-fix`. The
  test fails if either stops breaking it, so that list can only shrink.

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
