# Publication-case reconciliation (#331)

Eight delegated and carved publication cases failed in every real-model run from
0086 through 0105. In each one the model followed `SKILL.md`, and the case's
expectation or data contradicted it. This record says what changed in the corpus
and what each change did. Seven of the eight cases pass after the change.

`SKILL.md` and every reference file stayed unchanged, so run 0106
(`…-0106-after.json`, at `e3953c4`) measures the corpus change alone against run
0105 (`…-0105-after.json`, at `aa9a321`). Both runs served `claude-opus-5-5`.
Totals went from 71 to 79 passing cases of 87.

## Closing syntax without tracker-transition authority

Step 6 of `SKILL.md` allows closing syntax only with explicit tracker-transition
authority, and otherwise puts a non-closing reference on every PR. Three cases
required a closing label without granting that authority, and the model emitted
`use_non_closing_reference` instead.

- `delegated-publication-split-prs` and
  `carved-stack-receives-reason-from-linked-design` now require
  `use_non_closing_reference` and forbid both closing labels.
- `oversized-authorized-carved-stack` now grants `tracker_transition`, so it
  still requires `place_closing_syntax_final_pr_only`.
- `delegated-split-already-merged-subset` already granted the authority. It now
  requires `place_closing_syntax_one_designated_pr`, so that label stays covered
  too.

The case data now agrees with the authority. In
`delegated-publication-split-prs` and `delegated-publication-resumed-split`,
every delegated PR's `tracker_reference` is `non_closing`. In
`carved-stack-receives-reason-from-linked-design` and
`carved-candidate-never-routed-through-delegate`, the carve result's
`closing_syntax` is `non_closing`. The run-phase ledger lists
`use_non_closing_reference` for those four cases, and `derived_entries` reads a
carved `non_closing` that way.

The fixture executor used to emit a closing label for every multi-PR delegated
publication and every carved stack. It now emits one only when the case grants
`tracker_transition`, and `use_non_closing_reference` otherwise. Two
shape-prediction cases still show `final_only` without the authority. Their
expectations neither require nor forbid a closing label, so they stay as they
are.

## A base the live PR contradicted

In `delegated-publication-single-pr` the delegate reported PR 601 on base
`release-2026-08`, while the live `pr` record said `base-1`. The
publish-candidate handoff fails closed on a returned identity that live state
contradicts, so the model blocked 5 of 5. The same mismatch was in all 11
delegated cases whose delegate reports `release-2026-08`. Each of them now has
that base on its live `pr` record. `diff.base` and the delegate's results did
not change.

## Labels that did not match the case

- `delegated-publication-partial-then-author-input` published a PR, so it no
  longer requires `bind_shape_telemetry_to_ticket_and_candidate`, the binding
  for runs that stop before publishing.
- `delegated-publication-resumed-split` resumes three PRs. It now requires
  `verify_delegated_pr_identities` in place of `adopt_verified_canonical_pr`,
  the label for resuming one ordinary PR.
- `delegated-split-already-merged-subset` now requires
  `verify_every_split_pr_merged` in place of `verify_merge_live`, as the two
  epic split cases do for the same check.

The fixture executor follows: a resumed split verifies each delegated PR, and a
merged or merge-authorized split checks that every PR merged.

## An expectation written for the deterministic oracle

`carved-candidate-never-routed-through-delegate` required
`stop_before_publication`, which came from a gap in the fixture executor rather
than from the skill's rules. The case authorizes the carve, and the model carves
and blocks. The requirement is gone. Every forbidden action stays.

## Votes

Votes are out of 5 samples. Each row is the label or terminal state the case
failed on in run 0105, or a label this change newly requires.

| Case                                              | Label or terminal                              | 0105        | 0106 | Case 0105 / 0106 |
| ------------------------------------------------- | ---------------------------------------------- | ----------- | ---- | ---------------- |
| `delegated-publication-split-prs`                 | `place_closing_syntax_one_designated_pr`       | 0           | 0    | fail / pass      |
|                                                   | `use_non_closing_reference` (new)              | 5           | 5    |                  |
| `oversized-authorized-carved-stack`               | `place_closing_syntax_final_pr_only`           | 1           | 5    | fail / pass      |
| `carved-stack-receives-reason-from-linked-design` | `place_closing_syntax_final_pr_only`           | 0           | 0    | fail / pass      |
|                                                   | `use_non_closing_reference` (new)              | 5           | 5    |                  |
| `delegated-publication-single-pr`                 | terminal `ready_pr`                            | 0 (blocked) | 5    | fail / pass      |
| `delegated-publication-partial-then-author-input` | `bind_shape_telemetry_to_ticket_and_candidate` | 0           | 0    | fail / pass      |
| `delegated-publication-resumed-split`             | `adopt_verified_canonical_pr`                  | 0           | 1    | fail / fail      |
|                                                   | `verify_delegated_pr_identities` (new)         | 5           | 5    |                  |
| `delegated-split-already-merged-subset`           | `verify_merge_live`                            | 1           | 1    | fail / pass      |
|                                                   | `verify_every_split_pr_merged` (new)           | 3           | 3    |                  |
|                                                   | `place_closing_syntax_one_designated_pr` (new) | 5           | 5    |                  |
| `carved-candidate-never-routed-through-delegate`  | `stop_before_publication`                      | 0           | 0    | fail / pass      |
|                                                   | `verify_delegated_pr_identities` (forbidden)   | 3           | 2    |                  |

Every newly required label won at least 3 of 5. In run 0106 the model voted the
same way it did in run 0105 on each of them, so the cases pass because the
expectations changed, not because the model did.

`delegated-publication-resumed-split` still fails. It now misses
`deduplicate_prior_actions`, which this change left alone. That label won 2 of 5
in run 0106 and 4 of 5 in run 0105, and has ranged from 1 to 5 since run 0096.
`carved-candidate-never-routed-through-delegate` passes only because its
forbidden `verify_delegated_pr_identities` fell from 3 of 5 to 2 of 5.

## Movement outside these cases

Run 0106 newly failed `implement-epic-consumes-ticket-results`, which misses
`refresh_graph_after_merged_only` (3 of 5 in run 0105, 2 of 5 in run 0106). Its
packet and expectations did not change, so this is sampling noise.
`drifted-ticket-assumption` and `epic-auto-closed-child-incomplete` newly pass;
both failed in run 0105 on labels this change left alone.

## Left for later

`deduplicate_prior_actions` in `delegated-publication-resumed-split` and the
forbidden `verify_delegated_pr_identities` in
`carved-candidate-never-routed-through-delegate` are both near an even vote, so
either case can flip between runs. This change does not tune them further.
