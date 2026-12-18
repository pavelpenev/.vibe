# Evidence contract — artifact_type: plan (frozen asset)

version: 1
applies-to: artifact_type `plan` (implementation plans, chunk specs)

Every DEFECT finding must satisfy ALL of:

1. `anchor` is `{ "section": "step <step_id>" }` — findings anchor to a
   step_id, never to a bare line.
2. `quote` is the verbatim plan text of that step (no word cap; keep it
   minimal).
3. `rationale` must include `missing_field` (the plan field the step omits)
   and `claim_vs_evidence` (what the step claims vs. what the repo/evidence
   shows).
4. Plan-fatal flaws (a step that cannot work as written) are `blocking: true`.
5. First line of the finding is `step <step_id>` (or `GLOBAL`).
