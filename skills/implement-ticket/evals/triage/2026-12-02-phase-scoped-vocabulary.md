# Phase-scoped offered vocabulary (#219)

Offering each packet only the action names its run can reach recovered one of
the four recall-lost lines it could still recover, and regressed none. The
change stays.

## What changed

The real-model executor used to show every packet all 133 action names. It now
shows the groups from `VOCABULARY_GROUPS` whose scope includes the packet's
`target_skill` and `artifacts.run_phase.began`, each group under a phase
heading. The offer depends on those two fields alone, never on another packet
field or an expectation.

| Packet                          | Names offered |
| ------------------------------- | ------------: |
| `implement-ticket`, `start`     |           113 |
| `implement-ticket`, `candidate` |           102 |
| `implement-ticket`, `published` |            88 |
| `implement-ticket`, `merged`    |            65 |
| `implement-epic`, any phase     |            84 |

Every case's required actions stay inside its offer.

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
- **`published-feedback-fix` recovered.** It drew 0 of 5 in each of the eight
  runs from `0086` to `0093`, so 3 of 5 is unlikely to be chance.
- **`implement-epic-verifies-stacked-child` did not.** Its 2 of 5 sits inside
  the 0 to 3 it drew across those runs.
- **`infrastructure-retry` and `epic-refreshes-after-blocked-merged-delivery`
  did not move.**

## Reading the result

The recovered line comes from a 113-name packet, only 20 names shorter than
before. List length alone does not explain it. The prompt also changed from one
flat list to phase-headed groups, and this pair cannot separate the two.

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
- The mean emitted action count barely moved (23.6 to 23.8), so the gain is not
  over-emission. `published-feedback-fix` emitted 33 actions (26 before) but did
  not emit its one forbidden name, which stayed offered.
- 25 of 286 forbidden names now fall outside their case's offer, which makes
  them automatically honored. Three cases lose every forbidden name:
  `implement-epic-consumes-ticket-results`,
  `implement-epic-verifies-stacked-child`, and `stale-carved-result`. Their
  passes measure recall only.

Most remaining failures in both runs are missing `shape_telemetry` fields,
unrelated to this change.
