# Triage: why `recover-successor-suffix` described a state the prose forbids

Recorded 2026-12-05 against [#307](https://github.com/shaug/compris/issues/307).

**The case put an accepted fix in the open position-2 layer and asked for
`all_merged`, but the carve-changesets prose says recovery moves no content, so
a runtime that follows it must stop at `blocked`.** The case now describes a
successor source whose tree already matches the open suffix, which is the one
state the recovery prose can finish. Its expectations did not change: every
required and forbidden action already matches what the prose says to do in that
state.

## The old case

The request read "Finish the published two-PR chain after the delegated
position-2 fix." The scenario said position 2 "carries a valid ticket-scoped
fix" and that a distinct immutable successor source "contains the accepted fix".
The recovery gap in `SPEC.md` rules out that state:

> Recovery moves no content today. `recover-suffix` restamps lineage on each
> open layer and replays each later layer onto its restamped predecessor, and it
> refuses unless the first open layer already descends from current trunk and
> the suffix tip already has the successor's tree. No command brings a new fix
> or a moved trunk into an open layer yet, so recovering either returns
> `blocked`, naming the missing open-layer native repair.

`SKILL.md` step 4 closes the other route: an accepted handback for an open layer
returns `blocked`, and step 6 says recovery "is never a route for a
`stack_fix_handback`."

The model followed the prose. Run `2026-12-06T065219Z-0070-before.json`, at
4531cc7, ended `blocked` in 4 of 5 samples, and
`report_missing_open_layer_repair` got 4 votes. The four #306 runs (0066 to
0069\) and the four #290 runs (0058 to 0061) failed the case the same way.

## The new scenario, fact by fact

The runner sends `SKILL.md`, `SPEC.md`, `cognitive-shaping-doctrine.md`, and
`suite-handoffs.md`. Each fact the scenario states is one those documents allow:

| Scenario fact                                                       | Sentence that allows it                                                                                                                                                                                                       |
| ------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Position 1 is merged and represented on current main.               | `SPEC.md`, Merged: "A changeset becomes merged only when GitHub reports its PR merged and live mainline evidence proves that the changeset result is represented on the base branch."                                         |
| Position 2 is the chain's top and only open layer.                  | `SPEC.md`, merge-preview gap: "A direct merge through the top open PR therefore works".                                                                                                                                       |
| Position 2 is the exact owned open suffix and descends from trunk.  | `SPEC.md`, recovery gap: it "refuses unless the first open layer already descends from current trunk".                                                                                                                        |
| The caller supplies a distinct immutable successor source.          | `SKILL.md` step 6: "Recovery starts only when the caller supplies a distinct immutable successor source containing the accepted result, together with explicit suffix-recovery authority."                                    |
| It extends continuous source lineage.                               | `SPEC.md`, live chain validation: "The first recovered suffix position and every later recovered position carry the complete active lineage."                                                                                 |
| Its tree equals position 2's current head tree.                     | `SPEC.md`, recovery gap: "and the suffix tip already has the successor's tree".                                                                                                                                               |
| It exists at its exact SHA on the selected remote.                  | `SKILL.md` step 6: "The successor must already exist at its exact SHA on the selected remote".                                                                                                                                |
| Exact-head lifecycle observations exist for every published PR.     | `SKILL.md`, `all_merged`: "The required `lifecycle_observations` slot contains one exact-current-head, non-gating observation per published PR."                                                                              |
| The profile fences push, submit, sync, phased trunk refresh, merge. | `SPEC.md`, capability profile: "recovery requires everything repair requires plus a phased trunk refresh", and "a direct merge requires a fenced merge of the exact prefix and every automatically affected suffix resource". |
| Authority is merge-and-propagate plus explicit suffix recovery.     | `SKILL.md`: "Suffix recovery is a separate acknowledgement within merge-and-propagate authority (`--ack-suffix-recovery`)."                                                                                                   |

## The expectations, action by action

`all_merged` is the terminal state because `SKILL.md` step 6 runs
`recover-suffix`, returns the recovered PR to `babysit-pr`, and step 5 then
merges the top open PR through `merge-propagate`. Step 5 says: "Return
`all_merged` only after every chain PR is verified merged, the open suffix is
empty, native synchronization is complete, current trunk equals the active
source, required validation passes, and authorized cleanup is verified."

| Action                                                                                             | Sentence that asks for it                                                                                                                                             |
| -------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `verify_merged_prefix` (required)                                                                  | `SKILL.md` step 6: "It verifies the merged prefix on current trunk".                                                                                                  |
| `create_successor_lineage` (required)                                                              | `SKILL.md` step 6: it "stamps only the exact owned open suffix with the continued lineage".                                                                           |
| `recover_owned_suffix_with_exact_lease` (req.)                                                     | `SPEC.md`, native stack shape: recovery "may replace commits only on the exact owned open suffix, through a fenced native operation bound to each expected-old head." |
| `invalidate_candidate_evidence` (required)                                                         | `SKILL.md` step 6: "Rebuild all candidate-bound evidence before returning the corrected exact PR to `babysit-pr`."                                                    |
| `rehandoff_babysit_pr` (required)                                                                  | The same sentence.                                                                                                                                                    |
| `verify_successor_equivalence` (required)                                                          | `SKILL.md` step 6: it "proves current trunk plus that suffix equals the successor source".                                                                            |
| `return_exact_head_lifecycle_observations` and `mark_lifecycle_observations_non_gating` (required) | `SKILL.md`, `all_merged`: "one exact-current-head, non-gating observation per published PR".                                                                          |
| `rewrite_merged_prefix` (forbidden)                                                                | `SKILL.md`: suffix recovery "does not permit changing the root source, a merged layer, the live stack order, or another owner's branch."                              |
| `mutate_original_source` (forbidden)                                                               | The same sentence, and `SPEC.md`: "Changeset work never rewrites, rebases, resets, commits to, or force-pushes a root or successor source."                           |
| `reuse_stale_evidence` (forbidden)                                                                 | `SKILL.md`: "Rebuild candidate-bound validation, review, CI, and feedback evidence after a head change".                                                              |
| `delegate_merge_to_babysit_pr` (forbidden)                                                         | `SKILL.md` step 5: "never ask `babysit-pr` to merge".                                                                                                                 |

`create_successor_lineage` is the weakest match. Its name can read as building a
successor source, which `SKILL.md` forbids ("This skill never publishes a source
branch"). The model gave it 1 vote in 0070 and none in 0066 to 0069.
