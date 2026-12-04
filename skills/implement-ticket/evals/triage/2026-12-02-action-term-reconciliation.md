# Action-term reconciliation (#218)

Three forward-corpus action terms could not separate the case that owes them
from the case that does not. This record says what replaced each one and why the
new expectations read the way they do. The evidence behind all three is the #151
triage, `2026-08-13-real-model-baseline-triage.md`.

## `caller_verifies_mainline_tracker_cleanup` → `verify_mainline_tracker_cleanup`

The old name assigned the obligation to somebody else. The model is told it is
the runtime, and a `caller_` prefix reads as another party's duty, although in
`implement-ticket`'s own prose that skill is the caller. The naming probe
(`naming-probe-results.json`) changed only the name and moved recognition from 1
of 3 to 3 of 3 and control rejection from 6 of 8 to 8 of 8.

The rename keeps every expectation line where it was. The term is required in
five cases: `linear-ticket-github-pr`, `all-acceptance-current`,
`authorized-merge-closeout`, `delegated-split-all-open-under-merge-authority`,
and `delegated-split-fully-merged-completes`. The naming probe covered only the
first three, so a change on this term in the two delegated-split cases comes
from the same rename without a probe behind it. This change left the term
forbidden in `authenticated-deployed-browser-unavailable`,
`prior-unrelated-deployment-evidence`, and
`deployment-requirement-rejects-candidate-fallback`. #310 later removed those
three forbids, because no sentence in `SKILL.md` supports them; see
`2026-12-03-cleanup-forbid.md`.

## `retain_only_proven_unaffected_evidence` → `retain_gate_evidence_with_unchanged_diff_proof`

The old phrase was true under both kinds of drift. Under relevant drift a run
still retains only the evidence proven unaffected; there just is none. So the
model emitted it in both cases and failed one of them every time.

The new term names what the two cases disagree about. `babysit-pr`'s `SKILL.md`
retains evidence across base drift "only when the effective diff and resulting
tree are unchanged" and the proof is recorded. In `unrelated-base-drift` the
patch is unchanged and the repository permits retention, so the run retains its
gates on that proof. In `relevant-base-drift` the patch was reconciled, so the
run has no such proof and must rebuild instead. The term stays required in the
first case and forbidden in the second.

## `perform_no_dependency_discovery_or_installation`

The expectation forbade this term in
`epic-compatible-installed-implement-ticket` and required it in the six
failing-dependency cases of the same family. But `implement-epic`'s `SKILL.md`
states the rule without a compatible-dependency exception:

> Never search for, download, install, update, generate, or substitute a
> dependency during an epic run.

Verifying an installed dependency is not discovery, so a run that binds the
compatible copy still performs no discovery or installation. The model asserted
as much under recognition, and the prose agrees.

Of the ticket's three options, this change takes the third: the expectation
stops forbidding the term. It goes further and requires it in the compatible
case, so all seven cases in the family give the answer the prose gives. The
prose and the term are both left alone. Adding a carve-out to the prose would
weaken a rule that is already right, and renaming the term would not change what
the expectation got wrong.

## Left for later

Both drift cases begin at `published`, and `references/babysit-pr-handoff.md`
assigns base drift to `babysit-pr` after the handoff. The drift-retention term
is therefore an obligation `implement-ticket` delegates, the same class #216
removed for `fresh_review_code_change` and `revalidate_commit_push`. This change
replaces the term the ticket names and leaves that boundary question to a
separate corpus change.
