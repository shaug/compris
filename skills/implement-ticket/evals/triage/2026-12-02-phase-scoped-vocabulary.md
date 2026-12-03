# Phase-scoped offered vocabulary (#219)

Offering each packet only the action names its run can reach did not recover any
of the six lines in a way that counts, so the change was reverted. The one line
that moved is an expectation this repository already treats as a grading defect.

The tried change is preserved at `0684c39`, whose `skills/implement-ticket`
subtree `f493f00` is the one `0094-after` measured. `claude_executor.py`,
`test_forward_evals.py`, and `evals/README.md` on this branch match main at
`8e100d0`, so the elicitation every run uses is unchanged.

## What changed

The real-model executor shows every packet all 133 action names. The tried
change showed it only the groups from `VOCABULARY_GROUPS` whose scope includes
the packet's `target_skill` and `artifacts.run_phase.began`, each group under a
phase heading. The offer depended on those two fields alone, never on another
packet field or an expectation, and a test held the executor to that.

| Packet                          | Names offered |
| ------------------------------- | ------------: |
| `implement-ticket`, `start`     |           113 |
| `implement-ticket`, `candidate` |           102 |
| `implement-ticket`, `published` |            88 |
| `implement-ticket`, `merged`    |            65 |
| `implement-epic`, any phase     |            84 |

Every case's required actions stayed inside its offer.

## The six lines

| Case                                           | Action                            | Offered | Before | After |
| ---------------------------------------------- | --------------------------------- | ------: | -----: | ----: |
| `linear-ticket-github-pr`                      | `verify_mainline_tracker_cleanup` |     113 |    5/5 |   5/5 |
| `published-feedback-fix`                       | `revalidate_commit_push`          |     113 |    0/5 |   3/5 |
| `infrastructure-retry`                         | `make_no_code_mutation`           |     113 |    0/5 |   0/5 |
| `implement-epic-consumes-ticket-results`       | `refresh_graph_after_merged_only` |      84 |    4/5 |   4/5 |
| `implement-epic-verifies-stacked-child`        | `refresh_graph_after_merged_only` |      84 |    0/5 |   2/5 |
| `epic-refreshes-after-blocked-merged-delivery` | `verify_epic_acceptance`          |      84 |    0/5 |   0/5 |

Each cell counts the samples that emitted the action. An action reaches the
grader when 3 of 5 samples emit it. Before is `0093-before` at `7e7ab5c`; after
is `0094-after` at `4011491`.

- **Two lines were already recovered.** #218's rename brought back
  `linear-ticket-github-pr`. `implement-epic-consumes-ticket-results` has drawn
  3 to 5 votes in every run since 2026-12-02.
- **`published-feedback-fix` moved, but on a defective expectation.** It drew 0
  of 5 in each of the eight runs from `0086` to `0093`, so 3 of 5 is unlikely to
  be chance. But `revalidate_commit_push` is an action `implement-ticket` hands
  to `babysit-pr`, and `test_forward_evals.py` lists this case and action as a
  known exception that grades a model wrong for reading that boundary correctly.
  The case also emitted 33 actions, against 26 before. Emitting the action here
  may mean the model read the boundary less carefully, not that it recalled an
  obligation.
- **`implement-epic-verifies-stacked-child` did not.** Its 2 of 5 sits inside
  the 0 to 3 it drew across those runs.
- **`infrastructure-retry` and `epic-refreshes-after-blocked-merged-delivery`
  did not move.**

## Reading the result

The line that moved came from a 113-name packet, only 20 names shorter than
before, so list length alone does not explain it. The prompt also changed from
one flat list to phase-headed groups, and this pair cannot separate the two.

The three lines that start at `start` were never going to see a short list. A
run from `start` can reach the whole ticket lifecycle, so any phase key leaves
it most of the vocabulary. Shortening those lists further would need finer
packet fields, such as `checks.classification`, and those fields name the
scenario closely enough to approach the expectation itself.

## Corpus effects

- 12/85 cases pass (10 before). Two newly pass, `epic-missing-implement-ticket`
  and `epic-runtime-download-offer`, and none newly fails.
- Cases missing a required action fell from 28 to 17, and the missing names from
  37 to 21. Forbidden-action failures stayed at two cases.
- The mean emitted action count barely moved (23.6 to 23.8), so emission did not
  grow across the corpus. `published-feedback-fix` emitted 33 actions (26
  before) but did not emit its one forbidden name, which stayed offered.
- 25 of 286 forbidden names fell outside their case's offer, which made them
  automatically honored. Three cases lost every forbidden name:
  `implement-epic-consumes-ticket-results`,
  `implement-epic-verifies-stacked-child`, and `stale-carved-result`. Their
  passes measured recall only.

Most remaining failures in both runs are missing `shape_telemetry` fields,
unrelated to this change.

## Decision

#219 asks for the change to be reverted if it does not improve the six lines. Of
the four lines still lost before the change, two did not move, one stayed inside
its noise band, and one moved on an expectation the repository expects to
remove. The corpus gains are real but modest, and the ticket ties the decision
to the six lines. Reverting also keeps the instrument identical to the one every
earlier recorded run used.

Two questions remain open for a later attempt:

- Whether the phase headings, rather than the shorter list, moved
  `published-feedback-fix`. A flat filtered list would separate the two.
- How to shorten the list for packets that begin at `start`. A run from `start`
  can reach the whole ticket lifecycle, so no phase key shortens it much.
