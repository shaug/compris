# Plan-implementation evaluations

`cases.json` holds scenario inputs and `expectations.json` records the required
terminal result and actions for each case. The pair is consumed by
`scripts/tests/test_authoring_contract.py` as contract data and can be replayed
manually or through a compatible headless agent harness. Give an evaluated agent
only the scenario inputs; never show it the expectations.

Every case is result-blind: no case carries a `workflow_state` or a
`required_actions` field, and no case narrates the outcome its scenario is meant
to produce. The six terminal results — `ticket_ready`, `draft_ready`,
`decomposition_recommended`, `graph_created`, `requires_brainstorming`, and
`blocked` — are each covered, and the contract test fails if the expectation set
ever drifts from exactly those six.

## Baseline pressure test and forward evals

`baseline/` holds #137's RED (no-skill) and GREEN (skill-loaded) transcripts,
the mapping from verbatim baseline wording to `SKILL.md`'s rationalization
table, and a paired before/after comparison. See
[`baseline/README.md`](baseline/README.md).

`forward_cases.json` / `forward_expectations.json` are result-blind forward-eval
cases in the shape `../implement-ticket/evals/forward_cases.json` established,
run through `scripts/evals/run_forward.py` with a real-model or
deterministic-fixture executor and recorded per the #135 eval-evidence
convention. Two of the cases in `forward_cases.json` are the strongest scenarios
from the baseline pressure test; the rest round out coverage of all five
terminal results, including both approved-design scales, a missing design, a
sufficient design whose residue cannot be resolved, and the form a body cites
repository state in.

Those two baseline scenarios changed answer with #197 rather than changing
grade: both are missing-design scenarios, so the approved-design boundary routes
them to `requires_brainstorming` where they were previously only `blocked`. A
before/after diff across that commit compares two different questions for them,
and their movement is not evidence about the prose either way.

## Summary-token near-misses from #137 (#157)

#137's first real-model run missed one summary token in each of two cases, and
both reached the right terminal state. That run took one sample per case. The
executor has taken five since 2026-08-15, and the votes decide the two cases
differently.

`autonomous-tracker-unchosen` keeps `choose_no_tracker_on_requesters_behalf`.
Every five-sample run since then gave it 3 to 5 votes, so the #137 miss was
single-sample variance.

`no-authority-draft-ready` no longer requires
`meet_the_ticket_ready_readiness_target`. It requires `fill_every_template_slot`
and `elicit_public_surface_behavior` instead. Over the three runs recorded on
2026-08-20, the summary token got 2, 1, and 1 votes of 5 in this case, while
both replacements got 5 of 5 in every run. In the `ticket_ready` cases the
summary token held 5 of 5. The term names `ticket_ready`, and this case ends in
`draft_ready`. `SKILL.md` says `draft_ready` meets "the same readiness target",
but a model choosing from the closed vocabulary can read the term's name
literally. The replacements cover what the target asks of a body: every slot
filled, and every criterion stated as public-surface behavior.
`test_forward_evals.py` rejects a required term that names a terminal state
other than the case's own.

The near-miss has not come back since. Every run #288 recorded, and the
before-stage run for this change (record 0033, on `claude-opus-5-5`), gave the
summary token 5 of 5 votes in this case. The one exception is #288's record
0027, taken before #288 gave this case an approved design, where 4 of 5 samples
ended in `requires_brainstorming` instead. The change still stands, because
grading a `draft_ready` case by the parts of the readiness target keeps its
result from depending on how a model reads one term's name.
