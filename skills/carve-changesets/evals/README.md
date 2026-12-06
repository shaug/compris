# Carve-changesets evaluations

`cases.json` contains peer-shaped behavioral scenarios. `expectations.json`
keeps their terminal states and action obligations separate so an evaluated
runtime never receives grader answers or fixture identities. The runner sends
one JSON packet on stdin to a fresh `--executor` process for each case and
expects one JSON object on stdout.

The bundled `fixture_executor.py` is a deterministic simulation used to test the
harness and contract plumbing. It is not a model evaluation.

`claude_executor.py` is the real-model adapter. It asks a fresh `claude -p`
process to answer each case from the skill, its contract documents, and the
scenario, chosen from a closed action vocabulary. It samples each case five
times and grades the majority answer, keeping every vote count in the per-case
output. `just eval-record carve-changesets` selects it by default:

```bash
python3 scripts/evals/runner.py --executor "python3 scripts/evals/claude_executor.py"
```

Any other compatible agent adapter can be supplied the same way.

`integration_cases.json` replaces the former mechanics-only prompt CSV. Run it
with `scripts/evals/runner.py --integration-self-test`. That mode directly
exercises the real helpers and retains the deterministic grader as an objective
validation layer: it checks a clean tree, plan validity, source-hash
immutability, complete chain materialization, reconstructed-tree equivalence,
and approved prefix validation. It does not evaluate agent judgment.

`just eval-carve-changesets` runs both the integration self-test and the
result-blind forward cases without requiring any particular agent CLI.

`triage/` records why a case's expectations changed. Read
[`triage/2026-12-05-oversized-guardrail-negotiation.md`](triage/2026-12-05-oversized-guardrail-negotiation.md)
before requiring an action of `oversized-guardrail-negotiation` again: the case
stopped requiring `request_guardrail_decision` because no document the runner
sends asks for it. Read
[`triage/2026-12-05-recover-successor-suffix.md`](triage/2026-12-05-recover-successor-suffix.md)
before giving `recover-successor-suffix` a fix to move: the recovery prose moves
no content, so that scenario can only end `blocked`.
