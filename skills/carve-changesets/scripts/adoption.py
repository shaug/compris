#!/usr/bin/env python3
"""Adopt one proven legacy v1/v2 chain into a native local stack in place."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from chain import _complete_unpublished_native_layers
from common import CommandError, checkout_restore, ensure_clean_tree, git
from gh_stack import GhStackClient, GhStackError, StackCapability, probe_profile
from metadata import SourceIdentity
from native_stack import NativeStackError, parse_native_stack, reconcile_native_stack
from publication import remote_branch_head
from rehydrate import (
    PullRequestRecord,
    RehydrationError,
    adopt_legacy_chain,
    discover_changeset_heads,
)
from validate import validate_live_chain

ADOPTED = "adopted"
BLOCKED = "blocked"
LOCAL_ADOPTION_CAPABILITIES = frozenset(
    {StackCapability.LOCAL_INIT, StackCapability.VIEW_JSON}
)


@dataclass(frozen=True)
class LegacyAdoptionResult:
    """One adoption outcome: an adopted local stack or one concrete blocker."""

    state: str
    source: str
    base: str
    active_source: SourceIdentity | None = None
    merged_prefix: tuple[str, ...] = ()
    layers: tuple[tuple[str, str], ...] = ()
    blocker: str | None = None
    next_action: str | None = None


def legacy_adoption_to_json(result: LegacyAdoptionResult) -> str:
    payload = {
        "operation": "legacy_adoption",
        "state": result.state,
        "source": result.source,
        "base": result.base,
        "active_source": (
            None if result.active_source is None else result.active_source.trailer
        ),
        "merged_prefix": list(result.merged_prefix),
        "layers": [{"branch": branch, "head": head} for branch, head in result.layers],
        "blocker": result.blocker,
        "next_action": result.next_action,
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def _local_head(branch: str) -> str | None:
    result = git("rev-parse", "--verify", f"refs/heads/{branch}^{{commit}}", check=False)
    return result.stdout.strip() if result.returncode == 0 else None


def adopt_legacy_native_stack(
    *,
    source: str,
    base: str,
    remote: str,
    pull_requests: Sequence[PullRequestRecord],
    pull_requests_for_branch: Callable[[str], Sequence[PullRequestRecord]],
    allow_local_stack_state: bool,
    client: GhStackClient | None = None,
) -> LegacyAdoptionResult:
    """Prove a legacy chain, then register its unchanged open layers natively.

    Every refusal happens before ``gh stack init`` and leaves local and remote
    state untouched. Open pull requests need fenced native submit to join a
    GitHub stack; without it adoption is blocked rather than widened to the
    ``link`` subcommand of ``gh stack`` or to any custom publication path.
    Heads are never rewritten to normalize legacy trailers.

    ``pull_requests`` is the bulk listing, which a repository-wide limit can
    truncate. ``pull_requests_for_branch`` looks up one layer branch's PRs
    directly; its results are merged in before the proof, so an older open PR
    the bulk listing missed still blocks adoption.
    """

    def blocked(blocker: str, next_action: str, **fields) -> LegacyAdoptionResult:
        return LegacyAdoptionResult(
            state=BLOCKED,
            source=source,
            base=base,
            blocker=blocker,
            next_action=next_action,
            **fields,
        )

    if not allow_local_stack_state:
        raise CommandError(
            "Legacy adoption requires explicit authority for rerere, local stack "
            "state, and checkout restoration; pass --ack-local-stack-state."
        )

    ensure_clean_tree()
    unchanged = "no local or remote state changed"
    probe = probe_profile(cwd=Path.cwd())
    if probe.status != "supported" or probe.profile is None:
        reason = probe.blocker.reason if probe.blocker is not None else probe.status
        return blocked(
            f"compatible local gh stack capability is unavailable ({reason})",
            f"install the repository-reviewed gh-stack profile; {unchanged}",
        )
    profile = probe.profile
    missing_local = sorted(
        item.value for item in LOCAL_ADOPTION_CAPABILITIES - profile.capabilities
    )
    if missing_local:
        return blocked(
            f"gh stack profile {profile.version} lacks: {', '.join(missing_local)}",
            f"install the repository-reviewed gh-stack profile; {unchanged}",
        )

    trunk_ref = f"refs/remotes/{remote}/{base}"
    trunk_head = git("rev-parse", "--verify", trunk_ref, check=False).stdout.strip()
    if not trunk_head:
        return blocked(
            f"native trunk {remote}/{base} is unavailable locally",
            f"fetch {remote} and rerun adopt; {unchanged}",
        )
    live_trunk = remote_branch_head(remote, base)
    if live_trunk != trunk_head:
        return blocked(
            f"native trunk {remote}/{base} is at {live_trunk or 'absent'}; the "
            f"local tracking ref is {trunk_head}",
            f"fetch {remote} and rerun adopt; {unchanged}",
        )

    try:
        layer_heads = discover_changeset_heads(Path.cwd(), source, remote)
    except RehydrationError as exc:
        return blocked(
            f"legacy chain proof failed: {exc}",
            f"repair the named branch evidence; {unchanged}",
        )
    evidence = {record.number: record for record in pull_requests}
    for _index, (branch, _head) in sorted(layer_heads.items()):
        for record in pull_requests_for_branch(branch):
            evidence.setdefault(record.number, record)

    try:
        chain = adopt_legacy_chain(
            source_branch=source,
            base_branch=base,
            pull_requests=tuple(evidence.values()),
            cwd=Path.cwd(),
            remote=remote,
        )
    except RehydrationError as exc:
        return blocked(
            f"legacy chain proof failed: {exc}",
            f"repair the named branch or pull-request evidence; {unchanged}",
        )

    native_layers = tuple(
        record.branch for record in chain.changesets if record.metadata.version == 3
    )
    if native_layers:
        return blocked(
            "chain is not legacy: native v3 trailers on "
            + ", ".join(native_layers),
            "read native state with status --allow-stack-state-refresh; "
            f"{unchanged}",
        )

    validation = validate_live_chain(chain, cwd=Path.cwd(), remote=remote)
    if not validation.valid:
        detail = "; ".join(
            f"{diagnostic.code}: {diagnostic.message}"
            for diagnostic in validation.errors
        )
        return blocked(
            f"legacy chain does not reproduce its active source: {detail}",
            f"rebase the unpublished open layers onto {remote}/{base} in order, "
            f"or re-carve the source with create-chain, then rerun adopt; "
            f"{unchanged}",
        )

    merged = tuple(
        record for record in chain.changesets if record.pr_state == "MERGED"
    )
    open_layers = chain.changesets[len(merged) :]
    if any(record.pr_state == "MERGED" for record in open_layers):
        return blocked(
            "a merged changeset follows an open changeset",
            f"resolve the out-of-order merge before adoption; {unchanged}",
        )
    merged_prefix = tuple(record.branch for record in merged)
    if not open_layers:
        return blocked(
            "every changeset is merged; there is no open suffix to adopt",
            "no adoption is needed",
            merged_prefix=merged_prefix,
        )

    open_pull_requests = tuple(
        record.pr_number for record in open_layers if record.pr_number is not None
    )
    if open_pull_requests:
        numbers = ", ".join(f"#{number}" for number in open_pull_requests)
        if StackCapability.FENCED_SUBMIT not in profile.capabilities:
            reason = (
                f"gh stack profile {profile.version} lacks "
                f"{StackCapability.FENCED_SUBMIT.value}"
            )
        else:
            reason = "no fenced native submit adoption executor exists"
        return blocked(
            f"native GitHub adoption of open pull request(s) {numbers} requires "
            f"fenced submit: {reason}; the link subcommand of gh stack is never used",
            "install a repository-tested gh-stack profile with fenced submit, "
            f"then rerun adopt; {unchanged}",
            merged_prefix=merged_prefix,
        )

    heads: dict[str, str] = {}
    for record in open_layers:
        local = _local_head(record.branch)
        if local is None:
            return blocked(
                f"open layer {record.branch} is absent locally",
                f"create local branch {record.branch} at {record.head}, then rerun "
                f"adopt; {unchanged}",
                merged_prefix=merged_prefix,
            )
        if local != record.head:
            return blocked(
                f"open layer {record.branch} is at {local}; proven head is "
                f"{record.head}",
                f"restore {record.branch} to its proven head; {unchanged}",
                merged_prefix=merged_prefix,
            )
        live_remote = remote_branch_head(remote, record.branch)
        if live_remote is not None and live_remote != record.head:
            return blocked(
                f"open layer {record.branch} is at {live_remote} on {remote}; "
                f"proven head is {record.head}",
                f"fetch {remote} and rerun adopt so the proof reads the live "
                f"layer; {unchanged}",
                merged_prefix=merged_prefix,
            )
        heads[record.branch] = record.head

    # Live validation checks an unpublished layer that follows a merged prefix
    # only against its merged predecessor, so prove here that the first open
    # layer already descends from the trunk head native init will stack it on.
    first_open = open_layers[0]
    descends = git(
        "merge-base", "--is-ancestor", trunk_head, first_open.head, check=False
    )
    if descends.returncode != 0:
        return blocked(
            f"open layer {first_open.branch} does not descend from {remote}/{base} "
            f"at {trunk_head}",
            f"rebase the unpublished open layers onto {remote}/{base} in order, "
            f"or re-carve the source with create-chain, then rerun adopt; "
            f"{unchanged}",
            merged_prefix=merged_prefix,
        )

    branches = tuple(heads)
    native = client or GhStackClient(cwd=Path.cwd())
    try:
        with checkout_restore():
            git("checkout", branches[-1])
            init_error: GhStackError | None = None
            try:
                native.init(base=base, branches=branches)
            except GhStackError as exc:
                init_error = exc
            try:
                payload = native.view_json(allow_state_refresh=True)
            except GhStackError:
                if init_error is not None:
                    raise init_error
                raise
            snapshot = parse_native_stack(
                _complete_unpublished_native_layers(payload, heads),
                expected_trunk_branch=base,
                trunk_head=trunk_head,
            )
        observed_order = tuple(layer.branch for layer in snapshot.layers)
        if observed_order != branches:
            raise CommandError(
                f"native order mismatch: expected {list(branches)!r}; observed "
                f"{list(observed_order)!r}"
            )
        local_heads = {branch: _local_head(branch) for branch in branches}
        for branch, head in heads.items():
            if local_heads[branch] != head:
                raise CommandError(
                    f"layer {branch} moved during adoption: expected {head}; "
                    f"observed {local_heads[branch]}"
                )
        remote_heads = {
            branch: head
            for branch in branches
            if (head := remote_branch_head(remote, branch)) is not None
        }
        reconcile_native_stack(
            snapshot,
            remote_heads=remote_heads,
            pull_requests={},
            local_heads=local_heads,
        )
    except (
        CommandError,
        GhStackError,
        NativeStackError,
        OSError,
        subprocess.CalledProcessError,
    ) as exc:
        raise CommandError(
            f"Legacy adoption stopped after gh stack init with heads unchanged "
            f"{dict(heads)!r}: {exc}"
        ) from exc

    return LegacyAdoptionResult(
        state=ADOPTED,
        source=source,
        base=base,
        active_source=chain.source_lineage[-1],
        merged_prefix=merged_prefix,
        layers=tuple((layer.branch, layer.head) for layer in snapshot.layers),
    )
