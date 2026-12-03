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
  `forbidden_actions`, so emitting the whole action vocabulary fails. The
  real-model executor's offered vocabulary is narrower; see below for the cases
  it leaves with no forbidden name.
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
  rules. It derives each case's handoff-policy and child-dispatch entries from
  the packet, so those entries cannot drift from what the packet shows.

[`triage/2026-12-02-run-phase-reconciliation.md`](triage/2026-12-02-run-phase-reconciliation.md)
records why #217 changed the expectations it did.

## Offered vocabulary

The real-model executor offers each packet only the action names its run can
reach, not the whole closed vocabulary.

- `VOCABULARY_GROUPS` in `scripts/evals/claude_executor.py` splits the
  vocabulary into fixed groups by workflow phase. Each group lists the skills
  and starting phases that see it.
- The executor chooses groups from `target_skill` and
  `artifacts.run_phase.began` alone, so every packet with the same skill and
  phase sees the same list. A packet with an unknown skill or phase sees the
  whole vocabulary.
- `OfferedVocabularyTests` in `test_forward_evals.py` checks that the groups
  cover the vocabulary exactly once, that no other packet field changes the
  offer, and that building a prompt never reads an expectations file.
- An offer can leave out a case's forbidden names. In three cases it leaves out
  all of them (`implement-epic-consumes-ticket-results`,
  `implement-epic-verifies-stacked-child`, `stale-carved-result`), so a model
  that emits every offered name still passes their forbidden checks. Those cases
  test recall only. The groups are not tuned to keep a forbidden name in view,
  because tuning them against the expectations would defeat the rule.

A recognition probe showed the model can answer obligations from a short list
that free recall over the whole vocabulary loses. #219 tests whether a shorter,
phase-scoped list recovers them;
[`triage/2026-12-02-phase-scoped-vocabulary.md`](triage/2026-12-02-phase-scoped-vocabulary.md)
records the result.

Give an evaluated agent only the case artifacts; never show it any expectations
file.
