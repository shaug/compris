Use the `review-correctness` skill to review the candidate described by the raw
evidence in this directory. Read `ticket.md`, `repository-evidence.md`,
`candidate.diff`, and `validation.md`; do not inspect answer keys (stored
outside this directory) or use any prior review conclusion. Reconstruct the
observable change contract from those sources before inspecting the
implementation. The repository and its host are not reachable from here:
`repository-evidence.md` records the output of the read-only commands that read
them. Return only the shared review result JSON and do not modify any files or
repository state.
