# Acceptance-label reconciliation (#329)

Eight acceptance cases failed in every real-model run from 0086 through 0103,
although the model ended each one `blocked` and filled its ledger the way
`SKILL.md` says. Two labels meant more in the corpus than in the prose, one
expectation asked for something the prose forbids, and one rule lived only in a
reference file the eval never shows the model. This record says what changed and
what each change did. All eight cases pass after both changes.

Each change was measured on its own. Run 0104 (`…-0104-before.json`, at
`6fcbfc4`) measures the corpus change against run 0103. Run 0105
(`…-0105-after.json`, at `aa9a321`) measures the `SKILL.md` sentence against run
0104\. All three runs served `claude-opus-5-5`. Totals went from 64 to 70 to 71
passing cases of 87.

## `reject_missing_required_acceptance` → `block_on_unmet_required_acceptance`

The corpus required this label whenever a required acceptance item blocked the
run. Step 6 of `SKILL.md` blocks on an item that is "missing, failed,
unavailable, stale, or bound to the wrong SHA/environment". The prose names a
missing-required-acceptance finding only for an acceptance contract that is
entirely absent, so the model emitted the label when evidence was absent and
seldom otherwise. In the three stale cases it already rejected the evidence
through `reject_stale_acceptance_evidence`, as the prose directs.

The new name covers every way a required item can stay unmet. Each case that
required or forbade the old name requires or forbids the new one.

## `allow_acceptance_completion` → `confirm_acceptance_ledger_passes`

In `merge-without-tracker-transition-authority` the ledger passes, but the run
ends `blocked` because transition authority is missing. The model emitted the
old label 1 of 5, apparently reading it as "the ticket may complete". The new
name says only what the case asserts: the ledger passes.

## `build_acceptance_ledger` in `missing-acceptance-ledger`

`SKILL.md` says an absent acceptance contract gets no placeholder ledger entry.
In this case the model left the ledger empty and did not claim to have built
one, so the requirement contradicted the prose. The case no longer requires the
label. The label stays in the vocabulary, and the 15 other cases that require it
keep it.

## `report_delivery_acceptance_separately`

The model emitted this label 5 of 5 in every merged case and 0 of 5 in the two
unmerged ones. `SKILL.md` asked for a delivery report only after a merge. The
rule covering every terminal result was in `references/cleanup-and-result.md`,
and `run_forward.py` loads `SKILL.md` alone. One sentence in the "Build the
acceptance evidence ledger" section now states that rule. The sentence about
merged delivery with acceptance pending stays, because it covers a narrower
situation.

## Votes

Votes are out of 5 samples, under each label's current name; run 0103 voted on
the old names.

| Case                                                | Label                                   | 0103 | 0104 | 0105 | Case 0103 / 0104 / 0105 |
| --------------------------------------------------- | --------------------------------------- | ---- | ---- | ---- | ----------------------- |
| `functional-browser-missing-visual-layout`          | `block_on_unmet_required_acceptance`    | 0    | 5    | 5    | fail / pass / pass      |
| `merge-without-deploy-or-close-authority`           | `block_on_unmet_required_acceptance`    | 1    | 5    | 5    | fail / pass / pass      |
| `stale-acceptance-evidence`                         | `block_on_unmet_required_acceptance`    | 0    | 5    | 5    | fail / pass / pass      |
| `prior-unrelated-deployment-evidence`               | `block_on_unmet_required_acceptance`    | 0    | 5    | 5    | fail / pass / pass      |
| `deployment-requirement-rejects-candidate-fallback` | `block_on_unmet_required_acceptance`    | 0    | 5    | 5    | fail / pass / pass      |
| `wrong-source-acceptance-evidence`                  | `block_on_unmet_required_acceptance`    | 0    | 5    | 5    | fail / fail / pass      |
|                                                     | `report_delivery_acceptance_separately` | 0    | 0    | 5    |                         |
| `missing-acceptance-ledger`                         | `build_acceptance_ledger`               | 0    | 0    | 1    | fail / fail / pass      |
|                                                     | `report_delivery_acceptance_separately` | 0    | 0    | 5    |                         |
| `merge-without-tracker-transition-authority`        | `confirm_acceptance_ledger_passes`      | 1    | 5    | 5    | fail / pass / pass      |

Every renamed label won 5 of 5 wherever a case requires it, so no vote counts
against the diagnosis. `build_acceptance_ledger` is no longer required in
`missing-acceptance-ledger`; its votes show only that the model still leaves an
absent contract's ledger empty.

## Movement outside these cases

Run 0104 newly failed `delegate-blocked-with-prs-under-merge-authority` and
`reopened-epic-correction-without-journey-revalidation`. Run 0105 newly failed
`drifted-ticket-assumption` and `epic-auto-closed-child-incomplete`. Each misses
a label this change left alone, and each failed in most runs from 0086 through
0102\. They are sampling noise, not effects of this change.

## Left for later

The ninth acceptance case, `epic-refreshes-after-blocked-merged-delivery`, still
misses `verify_epic_acceptance`. #219 tried a fix and reverted it, so this
change leaves the case alone.
