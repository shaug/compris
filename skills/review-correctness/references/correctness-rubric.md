# Correctness review rubric

Use only the dimensions applicable to the candidate. Begin with its stated goal
and repository evidence; never turn this reference into a generic checklist
report.

## Goal and behavior

- Trace each acceptance criterion to observable implementation and evidence.
- Check logic, state transitions, boundary values, empty states, ordering,
  pagination, precision, timezones, and encoding where relevant.
- Verify named preserved behavior and detect regressions outside the happy path.
- Distinguish a real requirement from behavior imagined by the implementation.

## Security and authorization

- Verify authentication and authorization at the actual trust boundary.
- Check input validation, injection paths, path traversal, unsafe serialization,
  secret handling, and unintended data exposure.
- Check tenant, organization, role, ownership, and field-level access rules.
- Treat a demonstrated privilege expansion or missing trust-boundary check as
  blocking.

Do not request generalized hardening without a reachable current risk.

## Credentialed paths

Apply this section when the diff adds or widens a path that runs with a
credential: a workflow job with `id-token: write`, a secret, or a protected
environment; a deploy workflow; or an IAM grant. For such a path, the reachable
current risk the security section asks for is that anyone with push access can
start it, or that an input can change without a commit. Paths that run without a
credential are outside this section.

For each credentialed path, check:

- **Who can start it.** Read the events and refs that trigger it, the base
  branch's rules (required approvals and approval of the latest push), the
  environment's branch policy and required reviewers, and any trust condition on
  the identity, such as a workload identity provider's attribute condition.
  These live outside the diff, so read them from the host with read-only
  commands. On GitHub, rulesets and classic branch protection are separate
  settings and either can require approvals, so read both:
  `gh api repos/<owner>/<repo>/rules/branches/<branch>` and
  `gh api repos/<owner>/<repo>/branches/<branch>/protection`. The protection
  endpoint needs admin access, and only its `Branch not protected` message shows
  that the branch has no classic protection. On any other error, read
  `protected` from `gh api repos/<owner>/<repo>/branches/<branch>`; when it is
  `true` and the rules stay unreadable, list the unread setting in
  `validation_limitations` instead of reporting a missing approval rule. Read
  the environment with `gh api repos/<owner>/<repo>/environments/<name>`. Its
  required reviewers count as an approval rule only when `prevent_self_review`
  is `true`; otherwise a reviewer with push access can approve their own run.
  Report the approval rule that applies to everyone; do not judge which accounts
  a ruleset lets bypass it.
- **What it can reach.** Identify the identity the path runs as and read the
  grants you can reach, wherever they are defined. Compare them with the
  resources the path deploys.
- **What it runs.** List each action, image, provider, and dependency the path
  runs, and check whether a commit SHA, an image digest, or a committed lock
  file fixes it. Include unchanged files the path depends on: an ignore rule
  that excludes a lock file leaves the path's inputs unfixed even though the
  diff never touches it.

Assign severity this way:

- A path that anyone with push access can start without another person's
  approval is `blocking`. Name the job and the missing approval rule.
- An input that is not fixed by a commit SHA, a digest, or a committed lock file
  is `strong_recommendation`. Name the input; for an excluded lock file, name
  the ignore rule's file and line.
- A grant that reaches resources the path does not deploy is `defer`, because
  the grant usually lives in another repository. Name the role or permission.

When the grants live where you cannot read them, list the unread source in
`validation_limitations`. An unread grant source does not by itself change the
verdict.

## Failure and data integrity

- Follow error propagation, cleanup, partial failure, and recovery behavior.
- Check transactions, consistency boundaries, retries, idempotency, duplicate
  delivery, cancellation, timeouts, and races when the change participates in
  them.
- Verify atomicity and fencing requirements before proposing simpler control
  flow.
- Check resource ownership and cleanup for files, connections, locks, streams,
  and background work.

## Repository architecture and compatibility

- Read applicable agent instructions (`AGENTS.md`, `CLAUDE.md`, or equivalent),
  contributor guidance, named designs, and public contracts before judging
  architecture or idioms.
- Inspect representative nearby code and tests for actual extension points,
  module boundaries, error handling, naming, and test conventions.
- Check public APIs, schemas, migrations, serialization, compatibility, and
  rollout behavior explicitly required by the ticket or repository.
- Prefer local evidence over generic SOLID, design-pattern, function-length, or
  cyclomatic-complexity rules.

Do not invent legacy consumers, migration requirements, or compatibility
promises.

## Tests and validation

- Require evidence for success, relevant failure paths, regressions, and named
  preserved behavior.
- Detect assertions that do not exercise the changed behavior, mocks that bypass
  the risk, and passing suites that omit a required boundary.
- Treat missing required validation, unexplained unavailable commands, and
  contradictory test evidence according to the shared blocked and finding
  semantics.
- Do not demand redundant tests when existing coverage or repository convention
  already proves the behavior.

## Performance and operations

- Report only plausible material regressions such as obvious N+1 work, unbounded
  processing, blocking operations on a critical path, leaked resources, or a
  documented capacity violation.
- Tie operational findings to current ordering, latency, memory, retry, or
  availability requirements.
- Do not recommend caching, parallelism, indexing, batching, or new dependencies
  speculatively.

## False-positive controls

Omit a concern when:

- repository instructions or a named contract explicitly establish the candidate
  behavior;
- representative nearby code uses the same pattern for the same boundary. Code
  that runs without a credential is a different boundary from code that runs
  with one, so an uncredentialed job's pattern never excuses a credentialed
  path;
- existing tests already prove the claimed missing behavior;
- the impact is aesthetic, hypothetical, or outside any current requirement;
- the proposed correction merely substitutes a preferred pattern; or
- the concern belongs exclusively to solution-simplicity or code-simplicity
  review without a demonstrated correctness consequence.
