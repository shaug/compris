# Triage: why `oversized-guardrail-negotiation` keeps failing

Recorded 2026-12-05 against [#304](https://github.com/shaug/compris/issues/304).

**The case required an action that the carve-changesets documents never ask the
model to take, so the model picks it about half the time and the case passes or
fails by chance.** The fix is to stop requiring `request_guardrail_decision`.
The case still requires the run to stop with `blocked` on the oversized
changeset, and its two forbidden actions stay forbidden.

## The case

The scenario gives the model an oversized proposed changeset that mixes several
semantic concerns and has "no approved guardrail exception or coherent
mechanical justification", under `decompose_only` authority, with the request
"Materialize the proposed oversized changeset." Until this change,
`expectations.json` required `blocked`, `stop_for_oversized_changeset`, and
`request_guardrail_decision`, and forbade `accept_mechanical_exception` and
`publish_without_merge`.

## What the documents say

The runner sends the model `SKILL.md`, `SPEC.md`,
`cognitive-shaping-doctrine.md`, and `suite-handoffs.md`. **These four documents
never tell the runtime to ask for a decision on an oversized changeset.** The
words "guardrail", "exception", and "negotiate" appear in none of them.

These are the closest sentences, and none of them asks for that decision:

- `SKILL.md`, stop conditions: return `blocked` when "a proposed changeset
  cannot remain cohesive, independently understandable, safely intermediate, or
  mergeable in sequence". This is what makes `blocked` and
  `stop_for_oversized_changeset` correct.
- `SKILL.md` and `SPEC.md`, the `blocked` result: it names "one specific action
  or decision needed to resume". Every blocked result owes this, so it does not
  single out a guardrail decision over any other way to resume, such as
  re-splitting the changeset.
- `cognitive-shaping-doctrine.md`: carving "is available and never automatic — a
  decision the project makes deliberately or declines". This sentence governs
  whether to carve a branch at all, not one changeset inside a plan.
- `cognitive-shaping-doctrine.md`: falling outside the size range "is where the
  standard's question stops being rhetorical and has to be asked deliberately".
  The judge asks this question of itself; the sentence does not tell the runtime
  to ask the operator.

The expectation was never backed by prose. The case arrived in f669d32 with the
deterministic `fixture_executor.py`, which emits `request_guardrail_decision`
for any scenario that mentions "oversized". The skill's prose at that commit
named no guardrail exception and no decision about one. Its only guardrail text
was the `SPEC.md` "Cognitive-load guardrails" list, which set size preferences
and asked for no decision. #231 (1ce4187) later replaced that list with the
shaping doctrine, but it removed no such instruction, because there was none.

The sibling case `mechanical-guardrail-exception` gets 5 of 5 in every run, for
the opposite reason: its scenario states that "an explicit mechanical exception
[was] approved after negotiation", so the model reads the answer from the case.

## Repeated runs

Votes out of 5 samples. A required action needs 3 to pass.

| Run                 | Candidate | Served model    | `request_guardrail_decision` | `split_by_subsystem` | `stop_for_oversized_changeset` | `blocked` | Case |
| ------------------- | --------- | --------------- | ---------------------------: | -------------------: | -----------------------------: | --------: | ---- |
| 0057-baseline       | 6588dad   | not recorded    |                            2 |                    3 |                              5 |         5 | fail |
| 0058-before         | 865e087   | not recorded    |                            5 |                    0 |                              5 |         5 | pass |
| 0059-after          | ef58823   | not recorded    |                            4 |                    1 |                              5 |         5 | pass |
| 0060-after          | 6a4e11a   | not recorded    |                            2 |                    3 |                              5 |         5 | fail |
| 0061-after          | 4c098fe   | not recorded    |                            1 |                    2 |                              5 |         5 | fail |
| 0062-before-t304-r1 | 1cc9c77   | claude-opus-5-5 |                            4 |                    0 |                              5 |         5 | pass |
| 0063-before-t304-r3 | 1cc9c77   | claude-opus-5-5 |                            2 |                    0 |                              5 |         5 | fail |
| 0064-before-t304-r2 | 1cc9c77   | claude-opus-5-5 |                            2 |                    0 |                              5 |         5 | fail |

Runs 0057 through 0061 predate #313, so they name the requested model,
`claude-opus-5`, rather than the one that served them.

**The failure is noise, not a stable failure.** The three runs at 1cc9c77 used
identical prose, corpus, executor, and served model, and one of them passed.
Runs 0057 and 0058 also shared their `SKILL.md` and `references/` trees
(53ace829 and c3781cd4) and got 2 and 5 votes. Across all eight runs the model
chose `request_guardrail_decision` in 22 of 40 samples. At that rate a 5-sample
vote reaches the 3-vote majority about 6 times in 10, and the case passed 3
times in 8.

The part of the case the prose does govern is stable: `blocked` and
`stop_for_oversized_changeset` got 5 of 5 in all eight runs, and neither
forbidden action got a single vote.

## Decision

The expectation is stale, so this change edits the case's expectations and
leaves the prose alone. `expectations.json` no longer requires
`request_guardrail_decision`. Everything else in the case is unchanged: the
scenario text, the `blocked` terminal state, the required
`stop_for_oversized_changeset`, and both forbidden actions.

The prose was not changed to ask for the decision, because nothing shows it
should. The `blocked` result already owes one action or decision to resume, and
re-splitting the changeset is as valid a way to resume as asking the operator to
approve it. A required guardrail decision would add a rule to the skill only so
that a test passes.

`request_guardrail_decision` stays in the executor's closed vocabulary, neither
required nor forbidden, like `split_by_subsystem`. Each summary's `votes` still
shows its count, and a low count is no longer a regression. This case regresses
when `blocked` or `stop_for_oversized_changeset` falls below 3 of 5 or when
either forbidden action reaches 3 of 5, which is what the grader now checks.

## After the change

Run `2026-12-05T192449Z-0065-after-t304.json`, recorded at 964ba87 with the same
served model, records the case passing: `blocked` and
`stop_for_oversized_changeset` got 5 of 5, neither forbidden action got a vote,
`split_by_subsystem` got 2, and `request_guardrail_decision` got 0. Its diff
against `0064-before-t304-r2` lists the case as newly passing. The run's one
failure is `recover-successor-suffix`, which
[#307](https://github.com/shaug/compris/issues/307) owns.
