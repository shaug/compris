---
name: carve-changesets
description: 'Use when a large but coherent review-ready branch must be recomposed into an ordered chain of independently reviewable changesets — asked to split, carve, decompose, stack, publish, or propagate a branch too large for one pull request. The requested boundary may stop at a proposal, at a local chain, at open GitHub pull requests, or at a fully merged and propagated chain. Scope is recomposing an existing branch with its final behavior preserved: it never re-implements the work, delegates per-changeset review and PR lifecycle to the repository-owned skills, and requires explicit authority for every remote mutation. Returns one terminal state: plan_ready, chain_ready, prs_open, all_merged, or blocked.'
---

# Carve Changesets

Turn one existing review-ready source branch into an ordered stack of
independently reviewable changesets. This skill decides where the work divides:
it finds the reviewable boundaries, keeps indivisible work together, builds safe
intermediate states, materializes the layers, and proves that the complete stack
reproduces the active immutable source.

`gh stack` is the sole stack engine. GitHub's native stacked pull requests and
the `gh stack` extension own stack topology, publication, cascading rebase,
synchronization, retargeting, and merge mechanics. This skill wraps exact
`gh stack` argv behind its own CLI, checks capability and authority before each
operation, and reads back every effect. No custom push, pull-request,
propagation, recovery, or merge path remains, and an unavailable native
capability returns `blocked` rather than reviving one.

This skill owns decomposition, truth promotion, source lineage, live
equivalence, and fix placement inside the stack. It delegates each changeset's
review and fix loop to `review-fix-loop` and a published PR's lifecycle to
`babysit-pr` without copying either skill's workflow.

## Load the references

- Always read [the normative contract](references/SPEC.md) before planning or
  mutating a chain.
- Always read
  [the cognitive shaping doctrine](references/cognitive-shaping-doctrine.md)
  before proposing or revising a changeset boundary. It is compris's canonical
  statement of when a unit of work is correctly shaped, bundled here from the
  repository-root `docs/` copy and kept byte-identical to it. Cite it for every
  shape and ordering judgment; this skill does not restate, extend, or locally
  override the standard. Return `blocked` with the missing dependency when the
  doctrine is unavailable, and do not invent or copy a local replacement.
- Read [the plan schema](references/plan-schema.md) before creating or editing
  `.carve-changesets/plan.json`.
- Read [the CLI reference](references/cli.md) before invoking a subcommand or
  selecting flags.
- Always read
  [the review-fix-loop handoff](references/review-fix-loop-handoff.md) before
  reviewing a changeset. It requires validating every `review-fix-loop` terminal
  result against its own bundled contract and schemas before consuming it.
- Read [the suite handoffs](references/suite-handoffs.md) before publishing PRs,
  delegating a PR lifecycle, consuming a `stack_fix_handback`, or recovering a
  successor suffix.
- Always read [the compaction ledger](references/ledger.md) before the first
  changeset action of a session and again before resuming, so a session resumed
  after a compaction recovers prior changeset outcomes from the ledger and live
  state rather than from recollection.

Use `scripts/cli.py` as the single command surface. Resolve script and reference
paths from this skill's root, not from a repository-relative installation
assumption.

## Require compatible capabilities

Require a runtime that can:

- resolve exact git refs, inspect ancestry and trees, and create isolated local
  branches or worktrees without mutating the source branch;
- run Python 3 and separately approved repository validation commands;
- run a `gh stack` extension whose version and command help match a
  repository-tested profile, from local materialization onward;
- reach GitHub over the network and use an authenticated `gh` session whenever
  live PR state, publication, review, merge, or recovery is in scope;
- load repository-owned `review-fix-loop` for required per-changeset review and
  fix; its own dependency gate covers `review-code-change` and its lenses, so
  this skill does not separately require it;
- load repository-owned `babysit-pr` and retain task ownership while waiting
  whenever a published PR lifecycle is delegated; and
- read current checks, reviews, comments, reactions, and resolved-thread state
  before a readiness or merge claim.

Check each capability at the operation that first needs it. Proposal needs only
git and Python. Materialization needs the tested profile's local `gh stack init`
and `gh stack view --json`. Every remote operation needs the fenced native
capability for its own phases: a push, submit, sync, or merge that accepts the
operation's expected-old manifest and rejects before any effect when that
manifest no longer holds. Never infer a capability from a command name; the
profile decides.

The reviewed public-preview profile grants only local initialization, the JSON
view, and the local no-trunk rebase. Under it, every remote operation previews
its manifest and then returns `blocked` before any effect, so `chain_ready` is
the furthest boundary this skill can reach today. Return `blocked` before the
affected mutation when a required capability is missing. Do not download a
substitute workflow, bypass review, publish a PR that has no lifecycle owner, or
treat partial GitHub data as clean.

## Resolve the operating contract

Before mutation, discover or receive and verify:

- repository identity, the selected remote (`origin` unless `--remote` names
  another), current checkout, worktree state, and applicable repository
  instructions;
- exact root source, any successor-source lineage, and base branches and SHAs,
  their merge bases, source freshness, and the complete active candidate diff;
- the immutable source outcome and the behavior, schema, constraints, public
  interfaces, migrations, and rollout properties the final chain must preserve;
- explicitly approved argv arrays for tests and any required database, build,
  integration, or manual validation commands;
- changeset shape and decomposition order from the bundled doctrine, and
  acceptable intermediate states, feature-flag policy, and database-migration
  requirements from the normative contract;
- the requested terminal boundary: proposal only, local chain, published PRs, or
  fully merged chain; and
- authority for local decomposition, validation execution, publication, stack
  repair, suffix recovery, review communication, merge, and cleanup.

Review communication runs on
[the consumption disciplines](references/review-suite/consumption-disciplines.md):
verify each finding against the codebase before implementing it, clarify every
unclear finding before implementing any, never perform agreement in a reply, and
implement blocking before simple before complex, validating each on its own.

Treat discovered validation commands as proposals until the user explicitly
approves their argv boundaries. Execute argv directly without implicit shell
parsing; use `["sh", "-lc", "..."]` only for intentionally approved shell
semantics. Every source in the lineage is immutable throughout the workflow.
Stop if the active source is behind the base unless the contract's explicit
override and confirmation are both present.

### Authority levels

Authority is operation-scoped authority: each level names which operations may
run, and each operation additionally needs its own explicit acknowledgement for
the exact manifest it executes. A level never grants an effect that the
operation's manifest does not list.

- **Decompose-only** permits the ephemeral plan, local changeset branches and
  commits, required trailers, separately approved validation, and the bounded
  local stack-state effects of materialization (`--ack-local-stack-state`). It
  forbids every remote write.
- **Publish** additionally permits the native push and submit operations for the
  exact changeset branches (`--ack-push`, `--ack-submit`), opening those PRs as
  drafts, and delegating each PR to `babysit-pr` with `ready_to_merge`. Moving a
  draft to ready needs the separate `--ack-ready-for-review` grant. Merge
  authority remains withheld.
- **Merge-and-propagate** additionally permits a native exact-prefix or queued
  merge through `merge-propagate` (`--ack-direct-merge` or `--ack-queue-merge`)
  and the native repair of an open suffix after a merged PR (`--ack-repair`).
  `babysit-pr` still receives `ready_to_merge` only and never merge authority,
  because its ordinary GitHub merge would bypass the fenced native merge. Its
  authority covers the complete affected set the manifest lists: the merged
  prefix plus every suffix branch and PR the native merge may rebase or
  retarget. It never permits rewriting the base, a source, a merged layer, or an
  unowned branch.

Suffix recovery is a separate acknowledgement within merge-and-propagate
authority (`--ack-suffix-recovery`). It permits `recover-suffix` to move only an
owned, unmerged suffix onto a verified successor source through the fenced
native operation. It does not permit changing the root source, a merged layer,
the live stack order, or another owner's branch.

Pass authority to delegated skills without expansion. Reply and thread
resolution authority remain separate from stack mutation and merge authority.

## Execute the phase workflow

At the start of a session that will act on a source branch, record one
session-identity line in [the compaction ledger](references/ledger.md), then
read it. On resume or after a context compaction, trust that ledger plus freshly
read live git/GitHub state over recollection of prior phase-workflow progress;
never skip `review-fix-loop`, republication, or a merge step for a changeset the
ledger does not show as completed and live-verified.

### 1. Propose

Run `preflight` against the exact source and base with the approved test argv.
Use `init-plan` to create `.carve-changesets/plan.json`, then replace every
placeholder with cohesive boundaries, ordering, intent, extraction selectors,
validation, and intentional incompleteness. Give every changeset a `reason`
stating why it is needed, drawn from the source's commits, ticket, or
discussion. Plan validation rejects a changeset without one, so no command
proposes a PR body for it. Use `hunk-preview` when textual hunk selection needs
inspection, and require `validate --strict` before promotion.

At this phase the plan is the only writable truth. Do not create changeset refs
or perform remote operations. Return `plan_ready` when proposal is the requested
boundary.

### 2. Materialize and prove equivalence

Use `create-chain --ack-local-stack-state` to create append-only `<source>-N`
branches and commits stamped with v3 trailers. It then registers them with
`gh stack init --base <base> <branches...>`, reads `gh stack view --json`, and
cross-checks trunk, order, heads, and git ancestry; any disagreement blocks. Run
`validate-chain` with approved validation, `compare` for the reconstructed tree,
and the applicable `squash-check` or `db-compare` evidence. Use
`status --local-only` to inspect passive local evidence without GitHub. It does
not reconstruct authoritative native topology.

Prove live equivalence before claiming `chain_ready`: starting from the exact
current trunk, applying every open suffix layer in native stack order must
reproduce the active immutable source. Before any merge the merged prefix is
empty, so the whole stack must reproduce the source.

Before constructing changeset *i*'s invocation, check
[the compaction ledger's recovery rule](references/ledger.md#recovery-rule) for
a completed, live-verified `review_fix_loop` entry for that changeset, scoping
the lookup to `action: review_fix_loop`
(`already_recorded_complete(..., action="review_fix_loop")`) so a later
`publish` or `merge` entry for the same changeset can never mask an earlier
`converged` result. Skip straight to *i + 1* when one exists; otherwise proceed
as below. This is a dedup guard only — a ledger entry that fails live
verification, or that records anything other than `converged`, changes nothing
about this step.

Delegate each exact changeset candidate's review and fix loop to
repository-owned `review-fix-loop` under `publication.policy: local_commit`,
following [the review-fix-loop handoff](references/review-fix-loop-handoff.md).
Review changesets in chain order: changeset *i*'s invocation is not constructed
until changeset *i - 1*'s is `converged`, since *i*'s comparison base is *i -
1*'s finalized branch. This skill still owns and constructs the `reviewer`,
`decide`, `apply_fix`, and validation ports the handoff describes; delegation
transfers judgment about findings and fix authorship for the remediation
interval, not exclusive ownership of the branch. Treat any `review-fix-loop`
dependency failure, invocation or terminal-result validation failure, or
`blocked` result as a failed local gate exactly as a missing dependency or a
`blocked` verdict was always treated. Record one ledger entry per changeset
(`action: review_fix_loop`) as soon as its own `review-fix-loop` result is
known, whether `converged` or a failed gate — an interrupted session must find
exactly where it stopped, not just where it succeeded. Return `chain_ready` only
after every local candidate has a `converged` `review-fix-loop` result bound to
its exact head and stacked base, and the full chain satisfies the contract.

### 3. Publish

Require publish authority before any remote mutation. Before initial
publication, verify that every entry in the source lineage exists at its stamped
SHA on the selected remote; a source branch is never pushed implicitly, and a
missing remote source blocks with the prerequisite named.

`push-chain` and `pr-create` print an operation manifest by default. A
`push-chain` manifest names the exact remote, trunk, ordered branches,
expected-old and proposed heads, and lineage refs. A `pr-create` manifest adds
each layer's PR identity or expected absence, draft or ready state, and
human-readable title and body. Each body opens on its changeset's `reason`, then
gives the changeset's description, the overall feature, and its scaffolding
notes; read [the cognitive prose contract](references/cognitive-prose.md) before
approving one. Executing a manifest needs `--execute`, the exact approved
manifest, and the operation's acknowledgement, and it re-derives the manifest
from fresh state before invoking `gh stack push` or `gh stack submit`. Under a
profile without fenced push or submit, execution returns `blocked` before any
effect. Use `status --allow-stack-state-refresh` to reconstruct published truth
from native topology, live git, and GitHub rather than a local cache; plain
`status` is side-effect-free passive evidence with native topology unavailable,
and `--local-only` cannot be combined with the refresh flag.

Delegate each exact PR to `babysit-pr` using the policy and evidence in the
suite handoff reference, with stack mutation and merge authority withheld from
it. While delegated, do not run a competing CI, feedback, review, or mutation
loop. Record one ledger entry per changeset (`action: publish`) once its
`babysit-pr` result is known, translating that result into this skill's own
vocabulary rather than babysit-pr's: record `terminal_result: prs_open` for a
`ready_to_merge` babysit-pr result (this skill always requests `ready_to_merge`,
never `merge_when_ready`), or `terminal_result: blocked` for `blocked`/`closed`.
Return `prs_open` only when every applicable non-merge gate at the requested
boundary passes and merge is withheld.

### 4. Repair a stack after a head-changing fix

When a PR fix would change a layer's head, `babysit-pr` must not rebase the
stack itself. The contract calls for it to return a `stack_fix_handback` naming
the reviewed PR and exact head, the invalidated open suffix, the evidence that
suffix invalidates, the authority still required, and the resume command; the
payload is defined in
[the suite handoffs](references/suite-handoffs.md#stack-fix-handback). Until the
[handback gap](references/SPEC.md#stack-fix-handback-emission) closes, a
head-changing fix arrives as a `babysit-pr` `blocked` result; treat it as
`blocked` and preserve the published stack.

Accept a handback only after a fresh native and GitHub readback agrees with it,
then reclaim exclusive stack ownership. `repair` accepts only a verified merged
PR as its target, so for an open layer return `blocked`, naming the missing
open-layer native repair and the fenced push and synchronization it would need
([the repair gap](references/SPEC.md#stack-fix-handback-consumption)). Never
rebase, push, or edit the layer by hand instead. Once an open-layer repair
exists, it places the fix in the owning layer, rebuilds every invalidated
validation, review, CI, and feedback result, re-proves live equivalence, and
returns each corrected PR to `babysit-pr`.

### 5. Merge

Require merge-and-propagate authority. `merge-propagate` is the only merge path:
never ask `babysit-pr` to merge, and never merge through `gh pr merge` or the
GitHub UI. Start from a `babysit-pr` `ready_to_merge` result for the exact PR,
freshly reread, then preview `merge-propagate` on it. A direct merge selects one
exact contiguous prefix through its boundary PR; a queued merge admits only the
current bottom PR. Either execution blocks before any effect unless the profile
can fence the complete affected set from request through merge. When the preview
refuses a merge because of the
[open-suffix gap](references/SPEC.md#merge-preview-of-an-open-suffix), return
`blocked`.

After the merge, independently verify the exact merged candidate on the live
base. When a PR merged outside this skill leaves the open suffix on the
pre-merge base, preview `repair` on that merged PR. It rebases the open suffix
above it with `gh stack rebase --no-trunk --upstack`, then runs a fenced push
and synchronization. The rebase never refreshes trunk, though the preview
fetches the remote to project heads. Under a profile without those fences it
returns `blocked` before the local rebase, because a rebased suffix that cannot
be published safely is worse than none. Verify the open suffix's new heads and
bases and re-prove live equivalence before handing the next exact PR back to
`babysit-pr` with `ready_to_merge`. Record one ledger entry per changeset
(`action: merge`, `terminal_result: merged`, the merge SHA as `head_sha`)
immediately after the independent verification — never before it, since the
ledger must never claim a merge the live base does not yet show. Resume
interrupted work from live git, native, and GitHub state, not from the plan or a
cache.

Return `all_merged` only after every chain PR is verified merged, the open
suffix is empty, native synchronization is complete, current trunk equals the
active source, required validation passes, and authorized cleanup is verified.

### 6. Recover onto a successor source

Recovery starts only when the caller supplies a distinct immutable successor
source containing the accepted result, together with explicit suffix-recovery
authority. It is never a route for a `stack_fix_handback`. This skill never
publishes a source branch. The successor must already exist at its exact SHA on
the selected remote, published by whoever holds separate source-publication
authority; a successor that is missing from the remote, or exists only locally,
returns `blocked` naming that prerequisite. A moved trunk is not a new
comparison base for the old source. When the successor needs content that
recovery cannot move yet
([the recovery gap](references/SPEC.md#content-movement-during-suffix-recovery)),
return `blocked`, naming the missing open-layer native repair.

Preview, then run `recover-suffix` with the explicit recovery acknowledgement.
It verifies the merged prefix on current trunk, preserves merged layers and PR
identities, stamps only the exact owned open suffix with the continued lineage,
delegates the suffix mechanics to a phased trunk refresh, the native no-trunk
rebase, and a fenced push and synchronization, and proves current trunk plus
that suffix equals the successor source. Under a profile without those fences it
returns `blocked` before any effect. Rebuild all candidate-bound evidence before
returning the corrected exact PR to `babysit-pr`.

### Adopt a legacy chain

A chain created before the native cutover has v1 or v2 metadata and has no
native stack. Run `adopt --ack-local-stack-state` before any further
publication, repair, or merge. It proves ownership, ancestry, trailer and PR
agreement, live remote heads, and source equivalence, then runs `gh stack init`
over the unchanged open layers. It never rewrites a head to normalize metadata
and never invokes `gh stack link`. A legacy chain with open PRs returns
`blocked` until a tested profile provides fenced native submit.

### Report interrupted native operations

A native rebase conflict, a held stack lock, local and remote divergence, or an
interrupted `gh stack modify` returns `blocked`. Preserve the dependency's own
recovery state and report its documented continuation or abort command. Never
parse `.git/gh-stack` or other dependency files to manufacture recovery.

Do not skip the equivalence proof after a repair, synchronization, recovery, or
merge because an earlier one passed. Recognize the excuse and answer it with the
rule that already applies:

| Rationalization                          | Why it still applies                                                                                                                                                                                                                                                                                |
| ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| "The equivalence check passed last time" | Each propagation step rewrites a different downstream suffix against a different current base, so live chain validation must re-derive from current git objects that the reconstructed base-plus-suffix tree equals the active source after this step — a prior pass proves nothing about this one. |

## Preserve safety and truth

- Keep `.carve-changesets/` ignored and out of commits and PRs — its
  per-source-branch ledger workspace additionally self-excludes via its own
  `.gitignore`, per
  [the compaction ledger](references/ledger.md#workspace-layout).
- Keep `db-compare` raw outputs ephemeral by default. Retain exact raw output
  only at an explicitly selected, reported, permission-restricted destination;
  bound terminal diagnostics without transforming comparison inputs.
- Resolve every mutation target to an exact repository, ref, SHA, PR, and
  worktree immediately before acting.
- Keep remote mutation dry-run by default. Rewrite a remote branch only through
  a fenced native operation bound to its expected-old head, never through a
  direct `git push` or `gh pr` write.
- Preserve the exact root and successor-source identities and reconstruct their
  ordered lineage from native commit trailers. Normalize historical v1/v2 PR
  blocks only as read-only adoption evidence.
- Never use a plan edit, cached head, or ledger entry to override materialized,
  published, or merged truth; the ledger is a dedup guard, verified against live
  state, never a source of truth in its own right.
- Never reset away, overwrite, or delete user work, credentials, environment
  files, databases, or non-reproducible artifacts.
- Treat `gh stack view --json` as topology evidence, not complete safety proof:
  cross-check its trunk, order, heads, bases, and PRs against git, remote refs,
  commit trailers, and GitHub before accepting them.
- Rebuild candidate-bound validation, review, CI, and feedback evidence after a
  head change; retain evidence across base-only drift only with the documented
  proof.

## Stop conditions

Return `blocked` without widening scope when:

- source, base, repository, candidate, chain, PR, or ownership identity is
  ambiguous, stale, conflicting, or changes unexpectedly;
- the source is dirty, incomplete, mutable, or behind the base without the
  explicit two-part override;
- a proposed changeset cannot remain cohesive, independently understandable,
  safely intermediate, or mergeable in sequence;
- required validation, review, equivalence, migration, or GitHub evidence is
  missing or fails;
- stronger live truth conflicts with the plan or other weaker records;
- safe progress would require rewriting the source, base, merged upstream, or an
  unowned branch;
- recovery lineage is missing, conflicting, repeated, discontinuous, mutable, or
  cannot be proved from live refs, PR topology, and commit trailers;
- required authority, `gh stack` capability, infrastructure, or exclusive
  ownership is absent;
- a native operation is interrupted, locked, or diverged; or
- a material product, data, architecture, migration, or rollout decision is
  unresolved.

Ordinary CI wait time, difficult decomposition, or an independently ready later
changeset is not a blocker.

## Return one terminal handoff

Return exactly one terminal state with evidence bound to the root source, active
source, complete lineage, base, chain, and PR candidates:

- `plan_ready`: exact source/base identity, complete validated plan and proposed
  validation, with no materialized branch or remote mutation, and
  `lifecycle_observations: []` because no PR was published.
- `chain_ready`: exact local branch heads, trailers, ancestry, native topology
  readback that agrees with git, per-changeset validation and clean review, live
  equivalence against the active source, no new publication, and
  `lifecycle_observations: []` because no PR was published. Materialization
  alone never earns it.
- `prs_open`: all `chain_ready` evidence plus one verified native GitHub stack,
  exact remote heads, correctly based open PRs, native commit identity,
  applicable non-merge gates, and merge withheld. The required
  `lifecycle_observations` slot contains one `lifecycle_observation` per
  published PR, each bound to its exact current PR head and explicitly
  non-gating with `non_gating: true`.
- `all_merged`: every exact chain PR verified merged on the base, an empty open
  suffix, native synchronization complete, current trunk equivalent to the
  active immutable source, required validation passing, and cleanup complete or
  precisely limited. The required `lifecycle_observations` slot contains one
  exact-current-head, non-gating observation per published PR.
- `blocked`: one concrete blocker, exact phase and identities reached, any
  missing `gh stack` capability, the authority still required, preserved partial
  artifacts and last trustworthy evidence, and one action or decision needed to
  resume. The required `lifecycle_observations` slot contains one
  exact-current-head, non-gating observation per published PR when publication
  occurred, or exactly `lifecycle_observations: []` when no PR was published.

An open PR, green check, local diff, stale review, or plan alone is never enough
to claim a later terminal state.
