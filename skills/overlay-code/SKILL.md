---
name: overlay-code
description: "Code-review overlay for the review panel (artifact_type: code). Load only when the dispatch names this overlay. Supplies the per-type review facets and the evidence contract for files, diffs, and chunk output."
---

# overlay-code v1

version: 1
artifact_type: code

## When to load

Load this overlay **only when the review-panel dispatch names `overlay-code`**.
The dispatch declares `artifact_type: code`; if the artifact type is not
`code`, do not apply this overlay. Record `overlay: { "name": "overlay-code", "version": "1" }`
in the receipt before emitting it.

## Evidence contract

Follow `skills/review/assets/contracts/code.md` exactly: `path` is a real
file, `anchor` is `{ "line": <first line of the construct> }`, the first line
of the finding is exactly `path:line` (or `GLOBAL` for repo-wide findings),
`quote` is a verbatim excerpt of <= 3 lines starting at the anchored line, and
`rationale` states trigger -> consequence with the same citation. Skip binary
and auto-generated files. Secrets findings (`defect_class: secrets-security`)
are ESCALATE-class: `blocking: true`, never dropped, downgraded, or reworded.

## Review facets

Review files, diffs, and chunk output through all of these facets:

1. **Defects and edge cases** — bugs, boundary conditions, unhandled cases;
   classes such as `correctness`, `boundary-validation`, `concurrency-race`,
   `state-consistency`, `data-loss`, `resource-lifecycle`.
2. **Error handling** — every fallible path handled deliberately; class
   `error-handling`.
3. **Security/secrets** — hardcoded credentials, tokens, or keys are
   `secrets-security`, ESCALATE-class, `blocking: true`; `secrets-security`
   applies only to actual secret/credential/key/token exposure. Other security
   issues (injection, unsafe deserialization, path traversal) take the
   closest closed class — `boundary-validation` for unvalidated input,
   otherwise `correctness`.
4. **Intent vs plan chunk** — the change does what the plan chunk it implements
   says; deviations are findings against the chunk.
5. **Tests** — the change is covered by tests that exercise the new behavior
   (and, where relevant, load the `testing` skill's review dimensions).
6. **Performance** — no obvious hot-path regressions; class `performance`.
7. **Accessibility (UI-adjacent)** — for UI-adjacent code, labels, focus,
   contrast, keyboard access.
8. **Removal/replacement checklist** — when the change removes or replaces a
   symbol, interface, config key, file, or dependency, check: remaining
   callers (grep first), reverse dependencies, config/env references,
   packaging manifests and entry points, tests that exercised the removed
   behavior, persisted-state compatibility (old data the new version must
   still read/migrate), and unintended capability loss. A dangling reference
   is at least a warning; broken persisted-state compatibility is blocking.

## Findings and style

Emit findings per the `review-v1.1` receipt schema
(`skills/review/assets/review-receipt-schema-v1.1.md`) with `defect_class`
drawn only from the closed enum in `skills/review/assets/defect-classes-v1.md`.
Do not invent classes. Style/readability observations are **non-gating**: emit
them as `findings[]` entries with kind `STYLE_READABILITY` and
`defect_class: readability-blocker`, capped at 5 per receipt, each with
`reader_impact` and `rewrite`.
