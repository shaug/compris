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

Give an evaluated agent only the case artifacts; never show it any expectations
file.
