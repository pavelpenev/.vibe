---
name: overlay-plan
description: "Plan-review overlay for the review panel (artifact_type: plan). Load only when the dispatch names this overlay. Supplies the per-type review facets and the evidence contract for implementation plans and chunk specs."
---

# overlay-plan v1

version: 1
artifact_type: plan

## When to load

Load this overlay **only when the review-panel dispatch names `overlay-plan`**.
The dispatch declares `artifact_type: plan`; if the artifact type is not
`plan`, do not apply this overlay. Record `overlay: { "name": "overlay-plan", "version": "1" }`
in the receipt before emitting it.

## Evidence contract

Follow `skills/review/assets/contracts/plan.md` exactly: every DEFECT finding
anchors to `{ "section": "step <step_id>" }` (never a bare line), quotes the
verbatim plan text of that step, and its `rationale` includes both
`missing_field` (the omitted plan field) and `claim_vs_evidence` (what the
step claims vs. what the repo/evidence shows). A step that cannot work as
written is `blocking: true`. First line of each finding is `step <step_id>`
(or `GLOBAL`).

## Review facets

Review implementation plans and chunk specs through all of these facets:

1. **Chunk boundedness** — each chunk is small enough to implement and verify
   in one pass; a chunk that sprawls across unrelated files or concerns is a
   finding.
2. **Dependency ordering** — steps respect real dependencies; a step that
   depends on another must come after it.
3. **Parallel-safety** — steps meant to run in parallel must not touch shared
   files or shared state; flag any overlap.
4. **Executable per-step verification** — every step carries a concrete,
   runnable verification command and expected result, not a vague "test it".
5. **Rollback checkpoints** — the plan names checkpoints where work can be
   safely rolled back; missing checkpoints for risky steps are findings.
6. **Ambiguity a fresh executor could misread** — any step whose wording a
   fresh executor could interpret differently than intended, with the
   misreading spelled out in `claim_vs_evidence`.

## Findings and style

Emit findings per the `review-v1.1` receipt schema
(`skills/review/assets/review-receipt-schema-v1.1.md`) with `defect_class`
drawn only from the closed enum in `skills/review/assets/defect-classes-v1.md`
(plan-relevant classes include `missing-requirement`,
`interface-contract`, `state-consistency`, `dependency`). Do not invent
classes. Style/readability observations are **non-gating** and are emitted as
`findings[]` entries with kind `STYLE_READABILITY` and `defect_class:
readability-blocker`, capped at 5 per receipt, each with `reader_impact` and
`rewrite`.
