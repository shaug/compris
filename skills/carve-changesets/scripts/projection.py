#!/usr/bin/env python3
"""Read live chain evidence and project manifest heads without durable effects.

Transition previews need exact proposed heads for the refs a native operation
would rewrite. These helpers compute them on disposable local branches, restore
the checkout, and delete every temporary ref. They never push, edit a pull
request, merge, or move a named branch; the native ``gh stack`` engine owns
every such effect.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from common import (
    CommandError,
    checkout_restore,
    current_branch,
    delete_branch,
    ensure_clean_tree,
    ensure_git_repo,
    git,
    message_file,
    unique_temp_branch,
)
from github import pull_request_by_number, pull_requests_for_source
from metadata import (
    ChangesetMetadata,
    MetadataError,
    SourceIdentity,
    has_legacy_pr_metadata_comment,
    parse_commit_message,
    parse_pr_metadata,
    stamp_commit_message,
)
from publication import remote_branch_head, remote_identity_head
from rehydrate import (
    Chain,
    ChangesetRecord,
    PullRequestRecord,
    RehydrationError,
    adopt_legacy_chain,
)
from validate import validate_live_chain

_TITLE_COUNT_RE = re.compile(r"\s+\([1-9][0-9]* of [1-9][0-9]*\)$")


@dataclass(frozen=True)
class PropagationProjection:
    """Exact deterministic suffix heads computed without durable mutation."""

    candidates: Mapping[str, str]


@dataclass(frozen=True)
class RecoveryProjection:
    """Exact local successor projection derived from current live suffix state."""

    chain: Chain
    pull_requests: tuple[PullRequestRecord, ...]
    suffix: tuple[ChangesetRecord, ...]
    candidates: Mapping[str, str]
    metadata: Mapping[str, ChangesetMetadata]
    expected_bases: Mapping[int, str]
    target_lineage: tuple[SourceIdentity, ...]


def remote_exists(remote: str) -> bool:
    return git("remote", "get-url", remote, check=False).returncode == 0


def _fetch_remote(remote: str) -> None:
    if not remote_exists(remote):
        raise CommandError(f"Remote does not exist: {remote}")
    git("fetch", "--prune", remote)


def _remote_ref(remote: str, branch: str) -> str:
    return f"refs/remotes/{remote}/{branch}"


def _resolve(ref: str) -> str:
    result = git("rev-parse", "--verify", f"{ref}^{{commit}}", check=False)
    if result.returncode != 0:
        raise CommandError(f"Git commit is unavailable: {ref}")
    return result.stdout.strip()


def _is_ancestor(ancestor: str, descendant: str) -> bool:
    result = git("merge-base", "--is-ancestor", ancestor, descendant, check=False)
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    raise CommandError(
        f"Git could not compare mainline commit {descendant} with merged commit {ancestor}."
    )


def _rehydrate_live(
    *, source: str, base: str | None, remote: str
) -> tuple[Chain, dict[int, PullRequestRecord]]:
    _fetch_remote(remote)
    pull_requests = pull_requests_for_source(source, remote=remote)
    for pr in pull_requests:
        if pr.state.upper() != "MERGED":
            continue
        available = git("cat-file", "-e", f"{pr.head_sha}^{{commit}}", check=False)
        if available.returncode == 0:
            continue
        fetched = git("fetch", remote, f"refs/pull/{pr.number}/head", check=False)
        available = git("cat-file", "-e", f"{pr.head_sha}^{{commit}}", check=False)
        if fetched.returncode != 0 or available.returncode != 0:
            raise CommandError(
                f"Merged PR #{pr.number} head {pr.head_sha} is unavailable; "
                "fetch its exact GitHub PR head before retrying."
            )
    chain = adopt_legacy_chain(
        source_branch=source,
        base_branch=base,
        pull_requests=pull_requests,
        cwd=Path.cwd(),
        remote=remote,
        prefer_remote=True,
    )
    validation = validate_live_chain(
        chain,
        cwd=Path.cwd(),
        remote=remote,
        allow_partial_propagation=True,
    )
    if not validation.valid:
        detail = "; ".join(
            f"{diagnostic.code}: {diagnostic.message}"
            for diagnostic in validation.errors
        )
        raise CommandError(f"Live changeset chain is invalid: {detail}")
    by_number = {pr.number: pr for pr in pull_requests}
    return chain, by_number


def _target(
    chain: Chain,
    pull_requests: dict[int, PullRequestRecord],
    *,
    pr_number: int | None,
    index: int | None,
) -> tuple[ChangesetRecord, PullRequestRecord]:
    if (pr_number is None) == (index is None):
        raise CommandError("Pass exactly one of --pr or --index.")
    record: ChangesetRecord | None = None
    if index is not None:
        if index < 1 or index > len(chain.changesets):
            raise CommandError(
                f"--index must be between 1 and {len(chain.changesets)}."
            )
        record = chain.changesets[index - 1]
    else:
        record = next(
            (item for item in chain.changesets if item.pr_number == pr_number), None
        )
        if record is None:
            raise CommandError(
                f"PR #{pr_number} does not belong to this changeset chain."
            )
    if record.pr_number is None or record.pr_number not in pull_requests:
        raise CommandError(
            f"Changeset {record.position} has no verified GitHub pull request."
        )
    return record, pull_requests[record.pr_number]


def _resolve_optional(ref: str) -> str | None:
    result = git("rev-parse", "--verify", ref, check=False)
    return result.stdout.strip() if result.returncode == 0 else None


def _resolve_identity(identity: SourceIdentity, *, remote: str) -> str:
    if identity.remote != remote:
        raise CommandError(
            f"Immutable source records remote {identity.remote!r}, not selected "
            f"remote {remote!r}."
        )
    local = _resolve_optional(f"refs/heads/{identity.branch}")
    published = remote_identity_head(identity)
    if local and local != published:
        raise CommandError(
            f"Immutable source {identity.branch!r} is ambiguous: local head {local} "
            f"differs from {remote} head {published}."
        )
    if published != identity.sha:
        raise CommandError(
            f"Immutable source {identity.branch} moved from {identity.sha} to {published}; "
            "suffix recovery was withheld."
        )
    return published


def _verify_merged_on_base(
    pr: PullRequestRecord, *, base: str, remote: str
) -> PullRequestRecord:
    live = pull_request_by_number(pr.number, remote=remote)
    if live.state.upper() != "MERGED":
        raise CommandError(
            f"PR #{pr.number} is {live.state or 'UNKNOWN'}, not verified MERGED; "
            "downstream propagation was withheld."
        )
    if live.head_branch != pr.head_branch:
        raise CommandError(
            f"PR #{pr.number} head branch changed from {pr.head_branch!r} "
            f"to {live.head_branch!r}."
        )
    if live.head_sha != pr.head_sha:
        raise CommandError(
            f"PR #{pr.number} head moved from verified commit {pr.head_sha} "
            f"to {live.head_sha}."
        )
    if not live.merge_sha:
        raise CommandError(
            f"PR #{pr.number} is merged but GitHub did not report a merge commit."
        )
    _fetch_remote(remote)
    base_head = _resolve(_remote_ref(remote, base))
    merge_head = _resolve(live.merge_sha)
    if not _is_ancestor(merge_head, base_head):
        raise CommandError(
            f"PR #{pr.number} reports merge commit {merge_head}, but {remote}/{base} "
            f"at {base_head} does not contain it."
        )
    return live


def _cherry_pick_committer_date(commit: str) -> str:
    return git("show", "-s", "--format=%aI", commit).stdout.strip()


def project_propagation(
    chain: Chain,
    *,
    merged_index: int,
    strategy: str,
    remote: str,
) -> PropagationProjection:
    """Project exact downstream heads while restoring checkout and named refs."""

    if strategy not in ("rebase", "cherry-pick"):
        raise CommandError("Propagation strategy must be 'rebase' or 'cherry-pick'.")
    downstream = tuple(chain.changesets[merged_index:])
    if not downstream:
        return PropagationProjection(candidates={})

    new_base = _resolve(_remote_ref(remote, chain.base_branch))
    rewrite_frontier_reached = False
    candidates: dict[str, str] = {}
    temp_branches: list[str] = []
    try:
        with checkout_restore():
            try:
                for record in downstream:
                    already_propagated = not rewrite_frontier_reached and _is_ancestor(
                        new_base, record.head
                    )
                    if already_propagated:
                        candidate = record.head
                    else:
                        rewrite_frontier_reached = True
                        previous = chain.changesets[record.position - 2]
                        old_base = _durable_predecessor(record, previous)
                        temp = unique_temp_branch(f"carve-propagate-{record.position}")
                        temp_branches.append(temp)
                        if strategy == "rebase":
                            git("branch", temp, record.head)
                            git("checkout", temp)
                            git(
                                "rebase",
                                "--committer-date-is-author-date",
                                "--onto",
                                new_base,
                                old_base,
                                temp,
                            )
                        else:
                            commits = tuple(
                                value
                                for value in git(
                                    "rev-list",
                                    "--reverse",
                                    f"{old_base}..{record.head}",
                                ).stdout.splitlines()
                                if value
                            )
                            if not commits:
                                raise CommandError(
                                    f"Changeset branch {record.branch} has no commits "
                                    "beyond its verified predecessor."
                                )
                            git("branch", temp, new_base)
                            git("checkout", temp)
                            for commit in commits:
                                git(
                                    "cherry-pick",
                                    commit,
                                    env={
                                        "GIT_COMMITTER_DATE": (
                                            _cherry_pick_committer_date(commit)
                                        )
                                    },
                                )
                        candidate = _resolve("HEAD")
                    candidates[record.branch] = candidate
                    new_base = candidate
            except Exception:
                git("rebase", "--abort", check=False)
                git("cherry-pick", "--abort", check=False)
                raise
    finally:
        for temp in temp_branches:
            delete_branch(temp)

    return PropagationProjection(candidates=candidates)


def _updated_title(pr: PullRequestRecord, *, index: int, total: int) -> str:
    current = pr.title.strip()
    if not current:
        raise CommandError(f"PR #{pr.number} has no title to update.")
    prefix = _TITLE_COUNT_RE.sub("", current)
    return f"{prefix} ({index} of {total})"


def _matches_historical_predecessor(
    metadata: ChangesetMetadata, previous: ChangesetRecord
) -> bool:
    """Match legacy history to the live topology position during migration."""

    if (
        metadata.slug != previous.metadata.slug
        or metadata.root_source != previous.metadata.root_source
    ):
        return False
    if metadata.legacy_position is not None:
        return metadata.legacy_position == previous.position
    return metadata.same_changeset_as(previous.metadata)


def _durable_predecessor(
    record: ChangesetRecord,
    previous: ChangesetRecord,
    *,
    missing_message: str | None = None,
) -> str:
    """Find the prior changeset commit in an unpropagated branch's ancestry."""

    if _is_ancestor(previous.head, record.head):
        return previous.head
    for commit in git("rev-list", record.head).stdout.splitlines():
        message = git("show", "-s", "--format=%B", commit).stdout
        try:
            metadata = parse_commit_message(
                message, remote=previous.metadata.root_source.remote
            )
        except MetadataError:
            continue
        if _matches_historical_predecessor(metadata, previous):
            return commit
    raise CommandError(
        missing_message
        or (
            f"Changeset branch {record.branch} does not contain durable predecessor "
            f"metadata for changeset {previous.position}."
        )
    )


def _ensure_pr_heads_available(
    pull_requests: list[PullRequestRecord], *, remote: str
) -> None:
    for pr in pull_requests:
        if _resolve_optional(pr.head_sha) is None:
            fetched = git("fetch", remote, f"refs/pull/{pr.number}/head", check=False)
            if fetched.returncode != 0 or _resolve_optional(pr.head_sha) is None:
                raise CommandError(
                    f"PR #{pr.number} head {pr.head_sha} is unavailable in live git."
                )
        try:
            metadata = parse_commit_message(
                git("show", "-s", "--format=%B", pr.head_sha).stdout,
                remote=remote,
            )
        except MetadataError as exc:
            raise CommandError(
                f"PR #{pr.number} head metadata is invalid: {exc}"
            ) from exc
        predecessor = metadata.recovery_from_head
        if predecessor is not None and _resolve_optional(predecessor) is None:
            fetched = git("fetch", remote, predecessor, check=False)
            if fetched.returncode != 0 or _resolve_optional(predecessor) is None:
                raise CommandError(
                    f"PR #{pr.number} exact recovery predecessor {predecessor} "
                    "is unavailable in live git."
                )


def metadata_for_recovery(
    record: ChangesetRecord, target_lineage: tuple[SourceIdentity, ...]
) -> ChangesetMetadata:
    if record.metadata.source_lineage == target_lineage:
        return record.metadata
    if record.metadata.source_lineage != target_lineage[:-1]:
        raise CommandError(
            f"Changeset {record.position} does not carry the current lineage "
            "or the requested successor lineage."
        )
    return ChangesetMetadata(
        slug=record.metadata.slug,
        source_lineage=target_lineage,
        recovery_from_head=record.head,
    )


def _amend_metadata(metadata: ChangesetMetadata) -> str:
    message = git("show", "-s", "--format=%B", "HEAD").stdout
    author_date = git("show", "-s", "--format=%aI", "HEAD").stdout.strip()
    restamped = stamp_commit_message(message, metadata)
    with message_file(restamped) as path:
        git(
            "commit",
            "--amend",
            "-F",
            path,
            env={"GIT_COMMITTER_DATE": author_date},
        )
    return git("rev-parse", "HEAD").stdout.strip()


def _verify_open_suffix_pr(
    record: ChangesetRecord,
    *,
    expected_head: str,
    expected_base: str,
    target_lineage: tuple[SourceIdentity, ...],
    remote: str,
) -> PullRequestRecord:
    if record.pr_number is None:
        raise CommandError(
            f"Changeset {record.position} has no canonical published PR."
        )
    live = pull_request_by_number(record.pr_number, remote=remote)
    if live.state.upper() != "OPEN":
        raise CommandError(f"Suffix PR #{live.number} is not OPEN.")
    if live.is_cross_repository:
        raise CommandError(f"Suffix PR #{live.number} uses an unowned fork branch.")
    if live.head_branch != record.branch:
        raise CommandError(
            f"Suffix PR #{live.number} head branch changed to {live.head_branch!r}."
        )
    if live.head_sha != expected_head:
        raise CommandError(
            f"Suffix PR #{live.number} head moved from {expected_head} to {live.head_sha}."
        )
    if live.base_branch != expected_base:
        raise CommandError(
            f"Suffix PR #{live.number} base changed from {expected_base!r} "
            f"to {live.base_branch!r}."
        )
    current_remote = remote_branch_head(remote, record.branch)
    if current_remote != expected_head:
        raise CommandError(
            f"Remote suffix branch {remote}/{record.branch} moved from "
            f"{expected_head} to {current_remote}."
        )
    metadata = record.metadata
    has_legacy_metadata = has_legacy_pr_metadata_comment(live.body)
    if record.metadata.version in {1, 2} and not has_legacy_metadata:
        raise CommandError(f"Suffix PR #{live.number} lacks required legacy metadata.")
    if has_legacy_metadata:
        try:
            metadata = parse_pr_metadata(live.body, remote=remote)
        except MetadataError as exc:
            raise CommandError(
                f"Suffix PR #{live.number} metadata is invalid: {exc}"
            ) from exc
        if record.pr_metadata is not None and metadata != record.pr_metadata:
            raise CommandError(
                f"Suffix PR #{live.number} metadata conflicts with live recovery evidence."
            )
    current_lineage = target_lineage[:-1]
    expected_position = record.metadata.legacy_position
    if (
        metadata.slug != record.metadata.slug
        or (
            expected_position is not None
            and metadata.legacy_position != expected_position
        )
        or metadata.root_source != record.metadata.root_source
        or metadata.source_lineage not in (current_lineage, target_lineage)
    ):
        raise CommandError(
            f"Suffix PR #{live.number} no longer has the owned stable changeset identity."
        )
    if (
        record.metadata.source_lineage == current_lineage
        and metadata != record.metadata
    ):
        raise CommandError(
            f"Suffix PR #{live.number} metadata conflicts before its head is recovered."
        )
    if (
        record.metadata.source_lineage == target_lineage
        and metadata.source_lineage == target_lineage
        and metadata != record.metadata
    ):
        raise CommandError(
            f"Suffix PR #{live.number} has conflicting recovered provenance."
        )
    return live


def project_suffix_recovery_from_live(
    *,
    source: str,
    base: str,
    from_index: int,
    successor_branch: str,
    successor_sha: str,
    remote: str,
) -> RecoveryProjection:
    """Build exact successor heads locally without changing remote state."""

    ensure_git_repo()
    ensure_clean_tree()
    git("fetch", "--prune", remote)
    successor = SourceIdentity(remote, successor_branch, successor_sha)
    pull_requests = pull_requests_for_source(source, remote=remote)
    _ensure_pr_heads_available(pull_requests, remote=remote)
    try:
        chain = adopt_legacy_chain(
            source_branch=source,
            base_branch=base,
            pull_requests=pull_requests,
            cwd=Path.cwd(),
            remote=remote,
            prefer_remote=True,
            recovery_successor=successor,
        )
    except RehydrationError as exc:
        raise CommandError(f"Live suffix recovery state is invalid: {exc}") from exc
    first_open = next(
        (
            offset
            for offset, record in enumerate(chain.changesets, start=1)
            if record.pr_state != "MERGED"
        ),
        None,
    )
    if first_open is None:
        raise CommandError("The changeset chain has no unmerged suffix to recover.")
    if from_index != first_open:
        raise CommandError(
            f"--from-index must select the first unmerged changeset {first_open}; "
            f"got {from_index}."
        )
    if successor.branch == source:
        raise CommandError(
            "A successor source must use a distinct branch; the original source "
            "must remain immutable."
        )
    for identity in chain.source_lineage:
        _resolve_identity(identity, remote=remote)

    prefix = chain.changesets[: first_open - 1]
    by_number = {pr.number: pr for pr in pull_requests}
    for record in prefix:
        if record.pr_state != "MERGED" or record.pr_number not in by_number:
            raise CommandError(
                f"Changeset {record.position} is not a verified merged prefix."
            )
        _verify_merged_on_base(
            by_number[record.pr_number], base=chain.base_branch, remote=remote
        )

    suffix = tuple(chain.changesets[first_open - 1 :])
    target_lineage = chain.source_lineage
    expected_bases = {
        record.position: (
            chain.base_branch
            if record.position == first_open
            else chain.changesets[record.position - 2].branch
        )
        for record in suffix
    }
    for record in suffix:
        _verify_open_suffix_pr(
            record,
            expected_head=record.head,
            expected_base=expected_bases[record.position],
            target_lineage=target_lineage,
            remote=remote,
        )

    candidates_by_index: dict[int, str] = {}
    metadata_by_index: dict[int, ChangesetMetadata] = {}
    temp_branches: list[str] = []
    with checkout_restore() as original:
        try:
            for record in suffix:
                metadata = metadata_for_recovery(record, target_lineage)
                metadata_by_index[record.position] = metadata
                if record.metadata == metadata:
                    candidates_by_index[record.position] = record.head
                    continue
                temp = unique_temp_branch(f"carve-recover-{record.position}")
                temp_branches.append(temp)
                git("branch", temp, record.head)
                git("checkout", temp)
                if record.position == first_open:
                    base_head = _resolve_optional(
                        f"refs/remotes/{remote}/{chain.base_branch}"
                    )
                    if base_head is None or not _is_ancestor(base_head, record.head):
                        raise CommandError(
                            f"First suffix branch {record.branch} is not propagated "
                            f"onto current {remote}/{chain.base_branch}."
                        )
                else:
                    previous = chain.changesets[record.position - 2]
                    old_base = _durable_predecessor(
                        record,
                        previous,
                        missing_message=(
                            f"Changeset {record.position} does not contain the durable "
                            f"predecessor for changeset {previous.position}."
                        ),
                    )
                    git(
                        "rebase",
                        "--committer-date-is-author-date",
                        "--onto",
                        candidates_by_index[record.position - 1],
                        old_base,
                        temp,
                    )
                candidates_by_index[record.position] = _amend_metadata(metadata)

            successor_tree = _resolve_optional(f"{successor.sha}^{{tree}}")
            tip = candidates_by_index[suffix[-1].position]
            tip_tree = _resolve_optional(f"{tip}^{{tree}}")
            if successor_tree is None or tip_tree != successor_tree:
                raise CommandError(
                    "Recovered suffix does not recompose to the exact successor-source tree."
                )
        finally:
            if current_branch() != original:
                git("checkout", original)
            for temp in temp_branches:
                delete_branch(temp)

    return RecoveryProjection(
        chain=chain,
        pull_requests=tuple(pull_requests),
        suffix=suffix,
        candidates={
            record.branch: candidates_by_index[record.position] for record in suffix
        },
        metadata={
            record.branch: metadata_by_index[record.position] for record in suffix
        },
        expected_bases=expected_bases,
        target_lineage=target_lineage,
    )
