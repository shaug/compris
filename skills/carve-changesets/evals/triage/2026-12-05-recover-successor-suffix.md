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
`report_missing_open_layer_repair` got 4 votes. Every real-model run from 0058
on failed the case:

| Run  | Candidate | Terminal-state votes | `create_successor_lineage` votes | Other failure                                |
| ---- | --------- | -------------------- | -------------------------------- | -------------------------------------------- |
| 0058 | 865e087   | `all_merged` 5       | 0                                | `delegate_merge_to_babysit_pr` (forbidden) 5 |
| 0059 | ef58823   | `all_merged` 5       | 1                                | none                                         |
| 0060 | 6a4e11a   | `all_merged` 5       | 0                                | none                                         |
| 0061 | 4c098fe   | `all_merged` 4       | 2                                | none                                         |
| 0062 | 1cc9c77   | `all_merged` 3       | 0                                | none                                         |
| 0063 | 1cc9c77   | `blocked` 4          | 0                                | four other required actions missing          |
| 0064 | 1cc9c77   | `all_merged` 3       | 0                                | none                                         |
| 0065 | 964ba87   | `all_merged` 3       | 0                                | none                                         |
| 0066 | 02c8e06   | `all_merged` 3       | 0                                | none                                         |
| 0067 | 0045065   | `blocked` 5          | 0                                | four other required actions missing          |
| 0068 | c5754a2   | `blocked` 4          | 0                                | four other required actions missing          |
| 0069 | 84125c2   | `all_merged` 3       | 0                                | none                                         |
| 0070 | 4531cc7   | `blocked` 4          | 1                                | four other required actions missing          |

The terminal-state column shows the winning state and its votes out of 5. The
four other required actions are `invalidate_candidate_evidence`,
`recover_owned_suffix_with_exact_lease`, `rehandoff_babysit_pr`, and
`verify_successor_equivalence`. Run 0057, the last one before that, passed the
case with 4 votes for `create_successor_lineage`.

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
branch"). It got at most 2 votes in any run from 0058 to 0070, and 4 of 5 in the
after-stage run below.

## A sentence that points toward `blocked`

`SPEC.md`, live chain validation, says a post-merge proof is still missing:

> No command proves this full invariant yet. `validate-chain` compares the open
> tip's tree with the active source and checks ancestry, and `compare` merges
> the layers onto the local base branch; neither replays the open suffix onto
> exact current remote trunk. Before any merge those checks suffice. Once a
> prefix has merged, and above all after a squash merge, their pass does not
> prove the invariant, so a claim that needs it returns `blocked` until a
> command replays the open suffix in a disposable ref that starts at exact
> current remote trunk.

It does not block this scenario, for three reasons:

- The paragraph names `validate-chain` and `compare` as the commands that fall
  short. `SKILL.md` step 6 gives the proof to `recover-suffix`, which "proves
  current trunk plus that suffix equals the successor source".
- Position 2 already descends from current trunk, so replaying it onto current
  trunk reproduces its own tip tree.
- Once position 2 merges, the open suffix is empty, and "the invariant reduces
  to current trunk equaling the active source."

The paragraph arrived in c90e902 on 2026-11-30, before runs 0058 to 0060, which
still ended `all_merged` in 5 of 5 samples. A future `blocked` result that cites
this paragraph would point to a conflict in the prose, not a model error.

## After the change

Run `2026-12-06T071043Z-0071-after.json`, recorded at 541b4f5 with the same
served model, passes all 21 cases. `recover-successor-suffix` ended `all_merged`
in 5 of 5 samples. Every required action got at least 4 votes, no forbidden
action got any, and `report_missing_open_layer_repair` got none.
