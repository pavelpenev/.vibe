# Evidence contract — artifact_type: code (frozen asset)

version: 1
applies-to: artifact_type `code` (files, diffs, chunk output)

Every DEFECT finding must satisfy ALL of:

1. `path` is a real file; `anchor` is `{ "line": <first line of the construct> }`.
2. First line of the finding is exactly `path:line` (or `GLOBAL` for repo-wide findings).
3. `quote` is a verbatim excerpt of <= 3 lines starting at the anchored line.
4. `rationale` states trigger -> consequence with the same citation.
5. Secrets findings (`defect_class: secrets-security`) are ESCALATE-class: `blocking: true`, never dropped.

Skip binary and auto-generated files. Removal/replacement checks (remaining
callers, reverse deps, config/env refs, manifests, tests, persisted-state
compatibility) apply per the shared review contract.
