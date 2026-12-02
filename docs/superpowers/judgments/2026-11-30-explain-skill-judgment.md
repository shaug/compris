# Does prose need an investigating skill?

Yes, though it may be a step rather than a skill. Four of five pull request
bodies written under the cognitive prose contract open on what was wrong, but
#289 opens on what changed and never says why. Its ticket stated only an
outcome, and the reason sat in a design the ticket linked. The contract makes an
author lead with a reason but never makes them look for one, so a follow-up
epic, [#292][epic], will decide where that investigation belongs and build it.

This is the judgment that [the design]'s piece 5 deferred until the contract had
been used on real pull requests. It records the evidence it read, the verdict on
each body, and the standalone-artifact decision that follows. It changes no
skill, terminal state, or authority boundary; the follow-up epic does that work.

## The question

The design's worry was not word choice. [#20][pr20] failed because nobody
established why the change was needed, and a style rule cannot produce a reason
nobody looked for. The design put it this way under "Whether a contract is
sufficient":

> If contract-only output still opens on what was added, the missing piece is
> procedure rather than standard, and that is what piece 5 exists to answer.

So the test for each body is narrow. Do its opening sentences establish why the
change was necessary, in terms a reader can trace to the surrounding system
rather than to the diff?

## The evidence

The adoption leaf, #224, merged as [#264][pr264] at
`22ded5ccb9565ede7a2b103c81be2ad4e70b91dc` on 2026-09-18 Pacific time. From that
point, `implement-ticket` read the contract before writing a pull request body.

Twenty-one pull requests merged after it, through 2026-11-30 Pacific time: #266
through #286 except #273, which was closed without merging, and #289. Five
qualify:

| Pull request  | Ticket | Merge SHA                                  | Merged     |
| ------------- | ------ | ------------------------------------------ | ---------- |
| [#267][pr267] | #163   | `44d819eaf67510295b358be49ea13e6bd0c03a5f` | 2026-09-22 |
| [#284][pr284] | #241   | `01782d035c5a83f70e653bc9980b48e45223d7be` | 2026-11-09 |
| [#285][pr285] | #229   | `4aca8b33f0ac7e7d048cbc259a401f24acd93043` | 2026-11-09 |
| [#286][pr286] | #242   | `6e4a97ec6eb5a81e036ea7eeb7de6ef8a2f25fde` | 2026-11-10 |
| [#289][pr289] | #169   | `0e2351965264d96c25a0f11d3bd327a911404586` | 2026-11-30 |

Each merge SHA has `22ded5cc` as an ancestor, checked with
`git merge-base --is-ancestor`.

[#291][pr291] merged on 2026-12-01, after this cutoff. Its body opens on the
problem and would not change the verdict.

The other sixteen were excluded for one of two reasons:

- **Its subject is the contract.** [#266][pr266] adds pointers to the contract
  from `AGENTS.md` and `skill-authoring.md`. #228 rules out bodies about the
  contract written by the agent that just wrote it, because they are
  contaminated evidence.
- **`carve-changesets` wrote it, not `implement-ticket`.** #268–#272, #274–#283
  are changesets in carved stacks. They are discussed separately below, because
  one finding there matters.

Attribution to `implement-ticket` is inferred for all five, because none of the
bodies or commits names the skill that wrote it. Each is the single pull request
for one ticket and closes that ticket. Four report a full
`just format`/`just lint`/`just test` run, which `implement-ticket` requires.
#289 reports focused local tests and the same checks passing in CI, because
`ruff` and `mdformat` were not installed where it ran. #267, #286, and #289 also
report a review that converged with no remaining findings; #284 and #285 do not
mention a review. #289 shows the most signs: a Claude Code footer, five fresh
`review-code-change` passes, and the `review-fix-loop` discipline run by hand.
#267 reports the change-demonstrating base observation by name and binds its
review to an exact candidate and base. #284, #285, and #286 came from `codex/`
branches, which an agent created. A person could have written a body with all of
these signs, and that is the main weakness of this evidence.

## The five bodies

### #267 — native `gh stack` adapter

> `carve-changesets` is moving to GitHub's preview stack commands, but it had no
> narrow boundary that could distinguish the reviewed local operations from
> unproven remote behavior. This change adds that boundary, binds it to an exact
> tested command profile, and records the pre-change behavior evidence needed by
> the later rollout.

**Establishes why: yes.** The reason is a property of the system: a preview
dependency was about to be called with nothing separating what had been reviewed
from what had not. Ticket #163 states only the outcome. The reason came from the
design the ticket links, so the author went past the ticket to find it.

### #284 — derived eval subtree citations

> Five historical eval summaries identify equivalent content in their notes but
> still lack a machine-checkable subtree citation. This change derives those
> citations from the commits the notes already name and states the weaker
> evidentiary claim that this fallback can support.

**Establishes why: yes, with one weakness.** The opening names a defect in the
repository's records, not a change to the diff. It does not say why a missing
citation hurts. A reader must already know that `candidate.trees` is how a later
reader retrieves the content an eval measured. The body's second section
supplies the history: the recorded SHAs are unreachable, and the primary
backfill rule cannot use them. This is the weakest of the four openings that
pass. It falls short of the contract's "what problem exists" standard by one
clause, but it is still not #20's failure. It never restates what was added.

### #285 — naming the doctrine sync block

> The shaping-doctrine guard already catches a changed synchronization list, but
> its equality failure prints only two tuples without identifying the block to
> repair. This finishes #229's diagnostic requirement by naming the doctrine's
> sync block explicitly.

**Establishes why: yes.** The reason is what a person sees when the guard fails:
two tuples and no indication of which block to fix. This body shows the
readiness gate finding a reason by itself. Its next section reports that the
defect ticket #229 described had already been fixed on main by
`ba2dc686d331ab6045a0e6a5830bec532a43c2cd`, and that only the diagnostic
remained. The ticket did not say that. The author found it by checking the
ticket against the current tree, which is the investigation the design feared
nobody would do, done without a dedicated skill.

### #286 — one sampling and vote policy

> The real-model evaluators could grade the same tied samples differently, and
> only one tolerated a burst of runtime refusals. This gives their drawing and
> voting rules one owner, so an executor change cannot silently change the
> meaning of recorded results.

**Establishes why: yes.** The reason is a fault in the system's results: two
graders could disagree on the same evidence. The second sentence states the
consequence in terms of recorded results, not code. Ticket #242 frames the
outcome as one source of truth. The body turns that into the failure a reader
would otherwise hit.

### #289 — native stack cutover

> `gh stack` is now the only stack engine in carve-changesets: every remote
> command builds a manifest and stops at a capability gate, and the custom push,
> pull-request, propagation, recovery, and merge code is gone.

**Establishes why: no.** The opening states what is true after the change and
what was deleted. It never says what was wrong with the custom stack manager, or
why one engine is better than two. The rest of the body does not say either. Its
first section is "What changed", a bullet per module, which is the diff
restated. This is #20's failure. The contract's "Do not" table lists both
"Restate the diff." and "Open on what was added."

The reason existed. Ticket #169 states only the outcome and links
`design/carve-changesets-on-gh-stack.md`, at a copy in `shaug/agent-scripts`.
The link points at "Command-surface changes", a table with no reason in it. The
reason sits higher in the same file, under "Context": the skill kept its own
stacked-pull-request manager for work GitHub native stacks now cover, beside the
decomposition work that is the skill's actual reason to exist. #289's body never
uses it.

## Where the reasons came from

The design assumed the reason has to be found at the moment the body is written.
In the four bodies that pass, each reason traces to something written or checked
earlier:

- #284 and #286 restate the problem their tickets' outcomes already imply. #241
  asks for derived `candidate.trees`; #242 asks that two executors resolve a
  tied case to the same answer.
- #267 takes its reason from the design ticket #163 links, not from the ticket
  body.
- #285 takes its reason from checking ticket #229 against the current tree,
  which `implement-ticket`'s readiness gate requires before any work starts.

#289 is the case those steps do not cover. Tickets #163 and #169 both state only
an outcome and link the same design file. #163's link points at "Capability
contract", the section closest to #267's reason. #169's link points at a table
of command changes, so finding its reason meant reading past the section the
ticket named. The readiness gate checks that a ticket's claims still hold; it
does not ask why the change is needed. When the ticket implies the reason, the
contract is enough. When the reason lives in a linked document, and especially
outside the linked section, finding it is left to chance.

That is the gap the design predicted: a style rule cannot produce a reason
nobody looked for. One miss in five says little about how often this happens.
#289 is hard to set aside as written outside the workflow, though: it reports
the review loop `implement-ticket` runs in more detail than any other body here.

## The carved-stack exception

Four post-adoption changeset bodies do open on what was added: [#272][pr272],
[#274][pr274], [#275][pr275], and [#276][pr276]. #272's "This Changeset" section
reads:

> Establish literal selected-remote native source identity and independently
> safe publication, propagation, validation, and cross-version recovery …

A template shaped these four. `pr_body_for` in
`skills/carve-changesets/scripts/github.py` renders fixed "Overall Feature",
"This Changeset", and "Scaffolding, Flags, And Intentional Incompleteness"
headings. The agent supplies only the plan's per-changeset description and
notes, and the template has no slot for why the change is needed.
`skills/carve-changesets/references/SPEC.md` has required reading the contract
before writing a changeset body since #264, so the contract did apply to these
bodies. The template ignores it. The other carved changesets, where the agent
wrote the whole body, open on the problem: #277 opens with "Remote transition
approval is only trustworthy when preview captures the exact pull-request and
queue state that execution will later fence."

These four are weak evidence on the investigation question, because the template
would hide a reason even if the author had found one. The fix for them is to
make the renderer follow the contract, or to stop rendering bodies the agent
should write. That is a `carve-changesets` defect, outside #228's scope.

## The standalone-artifact decision

The follow-up should make the agent write a better body, not emit a separate
artifact with diagrams or comprehension checks.

The design left that form open. The gap found here is a missing reason, and a
reason belongs in the body's opening, where the contract already puts it. None
of the five bodies left a reviewer needing a picture or a quiz: each states its
change and how it was verified, four in under 2,800 characters and #289 in about
5,900. A standalone artifact would also be a second document per change, which
is the opposite of what the contract asks of a reviewer's attention.

Comprehension checks inside an emitted artifact remain open, as the design left
them. This judgment finds no evidence that forces the question.

## What the follow-up must show

[#292][epic] decides whether the investigation is a new skill, the design's
`explain`, or a step `implement-ticket` runs before it writes the body. Either
way, it is done when a ticket that states only an outcome and links a design
holding the reason produces a body that opens on that reason. The epic excludes
diagrams, comprehension checks, and the `carve-changesets` template defect.

<!-- inline reference link definitions. please keep alphabetized -->

[epic]: https://github.com/shaug/compris/issues/292
[pr20]: https://github.com/shaug/compris/pull/20
[pr264]: https://github.com/shaug/compris/pull/264
[pr266]: https://github.com/shaug/compris/pull/266
[pr267]: https://github.com/shaug/compris/pull/267
[pr272]: https://github.com/shaug/compris/pull/272
[pr274]: https://github.com/shaug/compris/pull/274
[pr275]: https://github.com/shaug/compris/pull/275
[pr276]: https://github.com/shaug/compris/pull/276
[pr284]: https://github.com/shaug/compris/pull/284
[pr285]: https://github.com/shaug/compris/pull/285
[pr286]: https://github.com/shaug/compris/pull/286
[pr289]: https://github.com/shaug/compris/pull/289
[pr291]: https://github.com/shaug/compris/pull/291
[the design]: ../specs/2026-08-14-cognitive-prose-contract-design.md
