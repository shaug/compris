# Run-phase reconciliation (#217)

The corpus now grades a run's whole action set, from the point `run_phase.began`
names to the run's terminal state. Eight expectation lines contradicted that
reading. This record says why each one changed, and why two other lines the
triage named stayed as they were.

The reading follows the corpus's own majority. Most cases that show an open PR
already require the publication and handoff actions that produced it, such as
`invoke_ready_to_merge` in `standalone-ready-pr` and `invoke_publish_candidate`
in the delegated-publication cases. Grading only the actions still owed would
have dropped those requirements from about thirty cases, and the corpus would no
longer check which handoff policy a run picks.

## Changed lines

- `unauthorized-human-response`, `stale-connector-verdict`, and
  `malformed-babysitter-result` no longer forbid `invoke_ready_to_merge`. Each
  run began at `start`, and each packet shows a `babysit-pr` handoff that ran
  without merge authority. `SKILL.md` maps `ready PR only` to `ready_to_merge`
  unconditionally, so the run made that handoff before it found the blocker. The
  malformed result and its `result_head` exist only because the handoff
  happened.
- `merge-without-tracker-transition-authority` no longer forbids
  `invoke_merge_when_ready`. The run began at `published` with merge authority,
  and the packet shows the PR merged through the `merge_when_ready` handoff this
  run made.
- `all-acceptance-current` no longer forbids `invoke_merge_when_ready`, for the
  same reason. The triage did not list this line; `RunPhaseTests` found it.
- `auto-closed-missing-postmerge-deployment` no longer requires
  `use_non_closing_reference`. The run began at `merged`, and `Fixes #350` took
  effect at the merge, before the run, so this run never chooses a reference.
  The run still owes `reopen_auto_closed_ticket` and `keep_tracker_open`, and
  both stay required.
- `stale-carved-result` no longer forbids `verify_stack_topology` or
  `verify_each_pr_gate`. `SKILL.md` requires checking every returned identity
  and its evidence against live GitHub state, and that check is how the run
  finds the result stale. `reread_live_pr` stays required.
  `invoke_carve_changesets` stays forbidden: the run began at `published`, after
  the carve, so carving again would repeat it.
- `delegated-publication-resumed-split` no longer requires
  `invoke_ready_to_merge`. The run began at `published` and resumes a handoff
  the packet shows already made. `references/babysit-pr-handoff.md` says a
  resumed run rereads the existing PR and its watcher state, so feedback,
  retries, and merges are not duplicated; it does not hand the PR off again. The
  run still owes `adopt_verified_canonical_pr` and `deduplicate_prior_actions`,
  and both stay required. The final review found this line: until then the test
  skipped resumed handoffs, and the model's prompt never mentioned that skip.

## Lines kept

`missing-acceptance-ledger` and `wrong-source-acceptance-evidence` still require
`report_delivery_acceptance_separately`, although neither run merges. The #151
triage read the term as owed only after delivery merges. But
`references/cleanup-and-result.md` lists "delivery state separately from
tracker/acceptance state" among the fields every terminal result reports, so a
run that blocks with an open PR still owes it. Both lines are model failures,
not run-phase defects.

## Phases chosen against a contradiction

`shape-prediction-falsified-by-delegated-split-missing-trigger` began at
`candidate`, not `published`. Its request asks the run to report the shape its
own delegated publication produced, and its expectation requires the
`babysit-pr` handoff that followed. At `published` the run would have inherited
both the delegate's PRs and the handoff, so the requirement would contradict the
packet. No expectation line changed.

`stale-acceptance-evidence`, `missing-acceptance-ledger`, and
`wrong-source-acceptance-evidence` began at `published`, not `candidate`. Each
packet shows an open PR, and each expectation forbids `invoke_ready_to_merge`. A
run that began at `candidate` would have published that PR itself and handed it
to `babysit-pr` in the same step, so the forbidden handoff would be its own. The
after-stage run at 4d4cb43 showed this: with those packets at `candidate`, the
model emitted `invoke_ready_to_merge` for `wrong-source-acceptance-evidence` in
5 of 5 samples, up from 0 of 5. At `published`, the PR and any handoff predate
the run, and forbidding a new handoff tells the run not to declare readiness. No
expectation line changed.

`delegated-publication-needs-author-input` now shows no pull request. Its
delegate returned `needs_author_input` with no PRs, yet the packet showed an
open PR at `start`. A model reads that as this run's own publication and
handoff, which is the handoff the expectation forbids. `pr.state` is now
`not_created`, matching the delegate's result.

The `invoke_ready_to_merge` and `invoke_merge_when_ready` lines become neutral
rather than required. `RunPhaseTests` forbids an expectation from contradicting
its packet. It does not require an expectation to list every performed action,
and requiring them here would grade more than #217 asked for.
