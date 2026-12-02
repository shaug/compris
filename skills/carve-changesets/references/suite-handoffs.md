# PR lifecycle, stack-fix, and successor-source recovery handoffs

This reference defines how `carve-changesets` composes with the repository-owned
`babysit-pr` skill for a published PR's lifecycle, the `stack_fix_handback` that
returns stack ownership when a fix would change a layer's head, and the
successor-source recovery procedure that may follow it. The normative changeset
state, authority, and safety rules remain in [SPEC.md](SPEC.md). Each
changeset's own local review and fix loop is delegated to `review-fix-loop`
instead — see [the review-fix-loop handoff](review-fix-loop-handoff.md) for that
composition, including the per-changeset review packet fields it feeds into
`review-fix-loop`'s `reviewer` port. The delegated skills' live contracts remain
authoritative for their internal behavior.

## Ownership boundaries

`carve-changesets` owns changeset boundaries, materialization, chain ordering,
metadata, live equivalence, and fix placement inside the stack. `gh stack` is
the sole stack engine and owns rebase, push, PR, synchronization, and merge
mechanics. It constructs each changeset's `review-fix-loop` invocation and the
published PR-lifecycle handoff, and verifies returned identities before
promoting chain state.

`review-code-change` remains read-only underneath `review-fix-loop`: it reviews
one exact changeset candidate and returns an evidence-bound verdict; it does not
edit a changeset, choose a new boundary, mutate the plan, or push a branch.
`review-fix-loop` owns applying an accepted fix and rebuilding invalidated
validation and review evidence within one changeset's local review loop;
`carve-changesets` never reproduces that mechanic itself.

Once ownership of a published PR is delegated, `babysit-pr` exclusively owns
that PR's current-head CI, failed-check diagnosis and eligible retries,
published feedback, ticket-scoped fix decisions, base drift, and mergeability.
It never merges the PR: `merge-propagate` is the only merge path.
`carve-changesets` must not run a competing watcher, retry checks, disposition
review threads, or mutate the delegated candidate.

The reverse boundary is equally strict: `babysit-pr` does not change a layer's
head, rebase, renumber, retarget, push, or successor-restamp any stacked
changeset, and does not synchronize the stack. A fix that would change a head is
meant to return through the `stack_fix_handback` below; until `babysit-pr`'s own
contract defines it, that fix arrives as `blocked`. After a verified merge
result or a handback returns, stack mechanics belong to `carve-changesets`
again.

## Per-changeset review packet

[The review-fix-loop handoff](review-fix-loop-handoff.md)'s `reviewer` port
constructs a fresh `review-code-change` packet for changeset *i* from raw,
current evidence for every review pass that invocation runs. Never add the
implementation transcript, expected findings, prior conclusions, or fixture
answers.

| Packet section    | Changeset evidence                                                                                                                                                                                                                                                                                                               |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `repository`      | Exact repository identity and the stacked base branch: the chain's base branch for changeset 1, otherwise changeset *i - 1*'s branch.                                                                                                                                                                                            |
| `candidate`       | Exact changeset head SHA, exact stacked-base SHA as `comparison_base_sha`, and the complete unified diff from that stacked base to the changeset head.                                                                                                                                                                           |
| `change_contract` | Goal derived from the changeset slug and description, with `pr_notes` preserving scaffolding, flags, and intentional incompleteness. Acceptance criteria state the observable outcome at this position; non-goals name work reserved for later changesets; preserved behaviors include the applicable invariants from `SPEC.md`. |
| `sources`         | Applicable repository instructions, `SPEC.md`, named architecture or design documents, and representative nearby patterns for the files changed by this changeset.                                                                                                                                                               |
| `validation`      | At least one focused and one full entry with exact commands and results. Focused evidence covers the chain prefix through changeset *i*; full evidence records the approved repository or whole-chain validation applicable at this boundary. Required unavailable checks are recorded as unavailable, never silently omitted.   |
| `worktree`        | Tracked, staged, unstaged, untracked, and ignored state when needed to prove candidate integrity.                                                                                                                                                                                                                                |

The packet must satisfy the bundled review-suite contract and schema. In
particular, the diff is complete and candidate-bound, acceptance criteria are
non-empty, and every required validation command has an exact result or an
explicit unavailable reason.

Review is required before claiming `chain_ready` or `prs_open`, and the
`review-fix-loop` result must be `converged` for every exact changeset candidate
represented by that terminal state. It is also required before a published
candidate is handed to `babysit-pr` when no current `converged` result exists.
Any changeset head change invalidates its packet, validation, and verdict;
rebuild all three through a fresh `review-fix-loop` invocation before
continuing.

For base-only drift, retain review evidence only when the review-suite contract
allows it: the effective diff and resulting tree are unchanged, no conflict or
relevant overlap exists, repository policy permits retention, and the proof is
recorded. Otherwise rebuild the affected packet and review.

Review may run earlier after a changeset has been materialized, but an early
result does not establish a later terminal state unless its candidate identity
still matches. `plan_ready`, dry-run planning, and status-only operations have
no materialized candidate to review and do not require or invent a packet.

## PR lifecycle handoff

Delegate only an open PR whose exact head and predecessor base match the
rehydrated chain and whose native stack membership and position match live
`gh stack` and GitHub readback. Immediately before handoff, capture and verify:

- repository, PR number and URL, head repository, branch, head SHA, base branch,
  and base SHA;
- live changeset position, slug, source lineage, required commit identity,
  complete diff, resulting tree, and commit history;
- tracked, staged, unstaged, untracked, and ignored worktree state;
- focused and full validation evidence and the current clean per-changeset
  review result;
- the ticket-level publication observation received from `implement-ticket`:
  `predicted_shape` with unchanged identity and authoritative source or explicit
  missing values, and the exact named `fired_trigger` or `null`; the
  pre-publication handoff never guesses a terminal outcome;
- required CI, human, connector, comment, formal-review, reaction, and thread
  gates, including documented absence;
- completion policy, retry and review-cycle budgets, and the separately granted
  retry, reply, and resolution authorities, never head-changing mutation, push,
  or merge authority; and
- the changeset scope and non-goals that bound any fix decision, which returns
  through the `stack_fix_handback` below instead of a push.

Candidate identity and authority must match the live `babysit-pr` contract.
Reject stale, conflicting, forked, superseded, or ambiguously owned PR state
instead of delegating it.

At each handoff, derive `implementation_outcome` at the PR-lifecycle boundary
from the live publication state. A verified complete carved topology with an
available one-PR prediction is `falsified`; an incomplete publication with an
available prediction is `unavailable`; and a missing prediction is `missing`.
Pass that current outcome with the stable ticket-level prediction and trigger,
and require each returned `lifecycle_observation` to bind both its item and head
identity to that PR's exact current PR head. If publication completeness changes
while the PR head stays fixed, record a new same-head observation; recovery uses
the latest matching entry rather than the stale outcome.

Accept the observation only when it echoes `predicted_shape`,
`implementation_outcome`, and `fired_trigger`, reports reviewability and
operator effort separately as `observed`, `uncertain`, or `missing`, and is
explicitly non-gating through `non_gating: true`. Missing, contradictory, or
stale-head telemetry blocks lifecycle result mapping; it never changes the
independently verified delivery state or any existing gate.

| Active `carve-changesets` authority | `babysit-pr` policy | Passed authority                                                                                                                                                     |
| ----------------------------------- | ------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Decompose-only                      | No handoff          | Remote publication is forbidden.                                                                                                                                     |
| Publish                             | `ready_to_merge`    | Stack mutation, head-changing push, and merge are withheld. Reply and thread-resolution authority remain separate.                                                   |
| Merge-and-propagate                 | `ready_to_merge`    | Merge stays with `merge-propagate`, the only merge path; stack mutation and head-changing push stay withheld. Reply and thread-resolution authority remain separate. |

Ordinary pending CI or review time is not a reason for `carve-changesets` to
reclaim ownership. A head-changing fix is: changing any layer's head invalidates
every open layer above it and moves the stack away from its active source, so
`babysit-pr` must return a `stack_fix_handback` instead of pushing, whether or
not a prefix has merged. Until its own contract defines the handback, it returns
`blocked` instead, and `carve-changesets` treats that as `blocked`.

## Stack-fix handback

This is the exact payload `babysit-pr` must return when an accepted fix would
change a layer's head. It is a handback, not a terminal success, and it grants
no authority of its own. `babysit-pr`'s own contract does not define the
handback yet; until it does, a head-changing fix reaches `carve-changesets` as a
`babysit-pr` `blocked` result, mapped below.

```json
{
  "kind": "stack_fix_handback",
  "reviewed_pr": 102,
  "reviewed_head": "2222222222222222222222222222222222222222",
  "invalidated_suffix": {
    "branches": ["feature-2", "feature-3"],
    "pull_requests": [102, 103]
  },
  "invalidated_evidence": ["review:102:2222222", "validation:feature-3:3333333"],
  "requested_phase": "repair",
  "authority_required": "rewrite and push the named open suffix",
  "resume_command": "python3 skills/carve-changesets/scripts/cli.py repair --pr 102"
}
```

A handback is malformed, and rejected before any other check, unless:

- it has exactly these eight top-level fields, and `invalidated_suffix` has
  exactly `branches` and `pull_requests`;
- `kind` is `stack_fix_handback`;
- `reviewed_pr` is a positive integer and `reviewed_head` is a full 40-character
  lowercase SHA;
- `branches` is a non-empty list of distinct non-blank names, and
  `pull_requests` is a list of distinct positive integers of the same length
  whose first entry is `reviewed_pr`, so the suffix starts at the reviewed PR;
- `invalidated_evidence` is a non-empty list of distinct non-blank evidence
  identifiers;
- `requested_phase` is `repair`, the only phase a handback may request;
- `authority_required` is a non-blank description of the authority still needed,
  which the handback names but never grants; and
- `resume_command` is exactly
  `python3 skills/carve-changesets/scripts/cli.py repair --pr <reviewed_pr>`.

A well-formed handback is then accepted only against fresh state and a separate
repair grant:

1. The repair authority is for the `repair` operation on the same repository and
   remote, names exactly the handback's branches, and covers exactly the
   no-trunk rebase, push, and synchronization phases and their branch-rebase,
   ref-push, PR-update, and stack-sync effects.
2. Fresh `gh stack view --json` lists the reviewed PR, the suffix from it to the
   top of the stack matches the handback's branches and PRs in order, every
   suffix layer is open and has a PR, and the first layer's head is
   `reviewed_head`.
3. Fresh GitHub readback shows every suffix PR open, same-repository, at the
   native head branch and SHA, and based on its open predecessor or on trunk
   when the predecessor merged.

Any disagreement rejects the handback. After acceptance, reclaim exclusive stack
ownership. No command consumes a handback yet, and `repair` accepts only a
verified merged PR as its target: it rejects an open target before building a
manifest. An accepted handback for an open layer therefore returns `blocked`,
naming the missing open-layer native repair and the fenced push and
synchronization it would need. The resume command also names only the PR, while
`repair` requires `--source` too. Never rebase, push, or edit the layer by hand
instead. Once an open-layer repair exists, a completed repair invalidates every
evidence identifier the handback named and every result bound to a changed head;
rebuild them through a fresh `review-fix-loop` invocation per changed layer,
re-prove live equivalence, and return each corrected PR to `babysit-pr` under
the original bounded authority.

## Successor-source recovery

An accepted fix changes the intended final result, so the active source must
change with it. When a prefix has already merged, the merged prefix cannot move,
so the open suffix must reproduce a new immutable source on top of it. Recovery
moves no content today: it restamps lineage on an open suffix that already sits
on current trunk and already reproduces the successor. No command brings an
accepted fix or a moved trunk into an open layer yet, so that change returns
`blocked`, naming the missing open-layer native repair.

Recovery is a separate request, never a route for a `stack_fix_handback`.
`carve-changesets` may proceed only when the caller supplies a distinct
immutable successor source containing all accepted fixes, together with explicit
suffix-recovery authority, and the merged prefix remains valid and is
represented on current trunk. This skill never publishes a source branch. The
successor must already exist at its exact SHA on the selected remote, published
by whoever holds separate source-publication authority; a successor that is
missing from the remote, or exists only locally, returns `blocked` naming that
prerequisite. Then:

1. rehydrate the root chain and exact open suffix from native topology, live
   git, and GitHub;
2. prove continuous source lineage and exclusive same-repository branch and PR
   ownership;
3. preview `recover-suffix`, which moves only the open suffix through a phased
   trunk refresh, the native no-trunk rebase, and a fenced push and
   synchronization, stamping v3 commit-trailer lineage and exact recovery
   provenance while preserving native stack positions, slugs, branches, PRs, and
   human-readable PR bodies; historical v1/v2 indexes and PR blocks remain
   read-only compatibility evidence;
4. prove current trunk plus the recovered suffix equals the successor source;
5. invalidate every candidate-bound validation, review, CI, connector, feedback,
   and mergeability result for each changed head;
6. delegate a fresh `review-fix-loop` invocation for each recovered changeset,
   per [the review-fix-loop handoff](review-fix-loop-handoff.md), and obtain a
   `converged` result bound to the exact recovered head; and
7. hand the corrected exact PR back to `babysit-pr` under the original bounded
   authority.

If the accepted fix invalidates the merged prefix, or lineage, ownership,
expected-old heads, source immutability, or successor equivalence cannot be
proved, return `blocked`. Recovery never rewrites or restamps the merged prefix.
Under the reviewed profile, `recover-suffix` returns `blocked` before any
effect.

## Terminal-result mapping

Reread live GitHub and git state before accepting a returned terminal result.
The repository, PR, branch, head, base, completion policy, authority, gate
evidence, and exact-current-head `lifecycle_observation` must match the handoff.
A stale or conflicting result maps to `blocked`; do not translate it into
progress.

| `babysit-pr` result  | `carve-changesets` handling                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| -------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ready_to_merge`     | Accept only for the exact open, mergeable candidate after every applicable non-merge gate passes. With publish authority, this contributes to `prs_open`; merge remains withheld.                                                                                                                                                                                                                                                                                                                                                      |
| `merged`             | `babysit-pr` holds no merge authority here, so the PR merged outside this skill. Independently verify the exact PR merged and its result is represented on the live base. Synchronize the native stack through `repair` under merge-and-propagate authority, verify the open suffix's new heads and bases, re-prove live equivalence, then hand the next exact PR to `babysit-pr`. Claim `all_merged` only after the final PR, empty suffix, synchronization, equivalence, validation, and cleanup requirements in `SPEC.md` all pass. |
| `stack_fix_handback` | Validate the payload and then fresh state and repair authority as above, and reclaim exclusive stack ownership. With no open-layer native repair yet, return `blocked` naming it. Never route a handback to successor-source recovery.                                                                                                                                                                                                                                                                                                 |
| `closed`             | Return `blocked` with `PR closed without merge` unless a canonical replacement is independently verified; preserve partial artifacts.                                                                                                                                                                                                                                                                                                                                                                                                  |
| `blocked`            | Return `blocked` with the concrete reason, exact candidate reached, preserved artifacts, and one action required to resume.                                                                                                                                                                                                                                                                                                                                                                                                            |

Every terminal handoff carries a literal `lifecycle_observations` slot. When one
or more PRs were published, it contains one latest observation per PR bound to
that PR's exact current head and marked `non_gating: true`. When no PR was
published, spell absence exactly as `lifecycle_observations: []`. Delivery state
and this telemetry remain sibling evidence; neither determines the other.

When a native repair, synchronization, recovery, or merge changes an open
layer's head or effective candidate, prior review, validation, CI, and feedback
evidence is invalid. Rebuild the per-changeset review through a fresh
`review-fix-loop` invocation before the next lifecycle handoff. When only the
stacked base identity changes, apply the review-suite base-drift rules rather
than assuming evidence survives.
