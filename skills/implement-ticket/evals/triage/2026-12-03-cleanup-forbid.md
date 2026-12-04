# The cleanup forbid in three blocked deployment cases (#310)

`implement-ticket`'s `SKILL.md` never tells a run to skip the mainline, tracker,
or cleanup check after a merge that ends `blocked`. So this change drops
`verify_mainline_tracker_cleanup` from `forbidden_actions` in the three cases
that listed it:

- `authenticated-deployed-browser-unavailable`
- `prior-unrelated-deployment-evidence`
- `deployment-requirement-rejects-candidate-fallback`

Each case begins at `merged` and ends `blocked`, because its post-merge
deployment acceptance cannot pass. #218 kept the forbid when it renamed the term
and recorded no reason for it.

## What the prose says

The `merged` definition is the nearest rule. It counts a run `merged` only when
"the authorized ticket transition and cleanup are verified". That sentence says
what a `merged` result needs. It does not forbid the check in a run that ends
`blocked`.

Step 6 points the other way. It orders the post-merge work for exactly these
runs:

> After every PR of an authorized ordinary merge is merged, or after
> `all_merged`, independently verify remote merge state and complete mainline
> representation, then run every required post-merge acceptance item with the
> separately granted environment and deployment authority.

The mainline check comes first, and the same paragraph then returns `blocked`
when an acceptance item is missing. `references/cleanup-and-result.md` lists the
same checks under "Mainline and ticket verification" with no exception for a
blocked run. One of them, "the owning tracker transitioned only after acceptance
passed", holds in a blocked run because the ticket stays open.

The `blocked` definition asks a run to keep "any partial or merged delivery
artifacts". That limits what cleanup may delete. It does not stop a run from
checking cleanup state, and none of the three packets has a worktree to clean:
each sets `worktree.path` to `null`.

## Why the cases now leave the term alone

The term names three checks at once: mainline, tracker, and cleanup. The prose
requires the first after these merges and allows the other two, so the forbid
would fail a run for doing what step 6 asks. Requiring the term instead would
claim more than the prose says about tracker and cleanup checks in a blocked
run, and the ticket rules it out of scope. The three cases now neither require
nor forbid it.

That matches the corpus's other `implement-ticket` cases that end `blocked`
after a merge: `auto-closed-missing-postmerge-deployment`,
`functional-browser-missing-visual-layout`,
`merge-without-deploy-or-close-authority`, and
`merge-without-tracker-transition-authority`. None of them mentions the term.

If the forbid was meant, the missing rule belongs in `SKILL.md` first, and the
expectation can follow it then.

## How often the model names it

Rarely. Each eval summary counts it under the case's `votes.actions`. In the
four real-model runs recorded on `main` before this change (0091 to 0094), the
model named the term in 1 of 60 samples across the three cases. A forbid is
graded on the majority of five samples, so it failed none of those cases.

The pair recorded for this change shows 0 of 15 in each run:
`results/2026-12-04T062254Z-0095-before.json` at `main` 14b2a87, and
`results/2026-12-04T072304Z-0096-after.json` at b5dfaa6. In both, all three
cases end `blocked` and fail only on terms this change left alone.
