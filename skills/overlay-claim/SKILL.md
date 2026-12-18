---
name: overlay-claim
description: "Factual-claim review overlay for the review panel (artifact_type: claim). Load only when the dispatch names this overlay. Supplies the per-type evidence contract for judging single factual claims against verify-receipt-v1 receipts or sources."
---

# overlay-claim v1

version: 1
artifact_type: claim

## When to load

Load this overlay **only when the review-panel dispatch names `overlay-claim`**.
The dispatch declares `artifact_type: claim`; if the artifact type is not
`claim`, do not apply this overlay. Record `overlay: { "name": "overlay-claim", "version": "1" }`
in the receipt before emitting it.

## Evidence contract

Follow `skills/review/assets/contracts/claim.md` exactly: the finding restates
the claim verbatim in `quote`; `rationale` contains `evidence` (what was
observed, where) and `observed` (the concrete observation that confirms or
refutes the claim); the first line of the finding is `GLOBAL` unless the claim
names a `path:line`, which then becomes the first line.

## Judging claims

Judge each claim against the supplied `verify-receipt-v1` receipt
(`skills/review/assets/verify-receipt-schema-v1.md`) or against sources the
dispatch provides:

- **Claim holds** — no finding; zero findings is a blessed explicit state
  (verdict ACCEPT).
- **Claim fails** — DEFECT with `defect_class: factual-accuracy` from the
  closed enum in `skills/review/assets/defect-classes-v1.md`.
- **Claim cannot be checked** — UNVERIFIABLE with the reason in `rationale`.

A claim may be treated as confirmed only when executed evidence supports it
(per `verify-receipt-v1`: a claim is CONFIRMED only with at least one executed
command classified PASS supporting it); do not confirm from unexecuted or
failed commands.

## Findings and style

Emit findings per the `review-v1.1` receipt schema
(`skills/review/assets/review-receipt-schema-v1.1.md`) with `defect_class`
drawn only from the closed enum in `skills/review/assets/defect-classes-v1.md`.
Do not invent classes. Style/readability observations are **non-gating** and
are emitted as `findings[]` entries with kind `STYLE_READABILITY` and
`defect_class: readability-blocker`, capped at 5 per receipt, each with
`reader_impact` and `rewrite`.
