---
name: overlay-design
description: "Design-review overlay for the review panel (artifact_type: design). Load only when the dispatch names this overlay. Supplies the per-type review facets and the evidence contract for design proposals and architecture docs."
---

# overlay-design v4

version: 4
artifact_type: design

## When to load

Load this overlay **only when the review-panel dispatch names `overlay-design`**.
The dispatch declares `artifact_type: design`; if the artifact type is not
`design`, do not apply this overlay. Record `overlay: { "name": "overlay-design", "version": "4" }`
in the receipt before emitting it.

## Evidence contract

Follow `skills/review/assets/contracts/design.md` exactly: section-anchored
findings (`anchor: { "section": <heading-path> }`), verbatim quotes of
<= 25 words, contradiction findings name the `contradicted_sentence` verbatim
in `rationale`, and the first line of every finding is the section anchor path
(or `GLOBAL`).

## Title-anchor rule

A finding anchored at the artifact's document-title heading (the H1) is
invalid: renormalize the anchor to the most specific section heading whose
section contains the quoted text; if no section contains the quote, do not
emit the finding. Secrets-security findings are NEVER suppressed: anchor
them at the nearest containing section heading (or `GLOBAL`), keep
`blocking: true`, and name the re-anchored target in the `rationale`.
A title-contradiction finding anchors at the section carrying the
contradicting evidence and names the title sentence as
`contradicted_sentence` in the `rationale`.
A contradiction finding is ONE finding anchored at the section carrying the
contradicting evidence, with the refuted sentence named verbatim in rationale
as the `contradicted_sentence` and the refuted sentence's section heading
named verbatim in rationale; when both sections carry contradictory claims,
anchor at the earlier in document order. A finding whose scope is the
document itself (for example a missing required section) anchors at the
nearest existing non-title section heading containing the omission's
evidence, or `GLOBAL` when no section contains it — an explicit exception to
the do-not-emit clause for whole-document omission findings; quote the
<= 25-word evidencing line of the anchored section and name the absent
heading in rationale (it is not quoted). Multiple `GLOBAL` findings at one
path are never one corroboration group. The H1 ban stands.

## Review facets

Review design proposals and architecture docs through all of these facets;
a facet with no corroborable problem yields no finding (zero findings is a
blessed explicit state):

1. **Hidden assumptions** — premises the design relies on that are nowhere
   stated; each must be anchored to the section that silently depends on it.
2. **Alternatives** — at least 2 credible alternatives must be considered and
   rejected with an explicit rationale; a design that considers fewer, or
   rejects without reasons, is a finding (`missing-requirement` when a needed
   option is absent entirely).
3. **Consequences** — downstream effects (operational, data, team, cost) the
   design does not trace.
4. **Rollback** — how the design is reversed or migrated away from; absence of
   a rollback path is a finding when the change is hard to undo.
5. **Architecture fit** — consistency with existing components, boundaries, and
   decisions already made in the repo.
6. **Over/under-engineering** — machinery beyond what the requirements need, or
   missing machinery the requirements demand; use `defect_class:
   missing-requirement` per `contracts/design.md`. A design that adds NEW
   persistent state (any file or schema field outliving the round directory;
   not edits to existing receipts/schema) without the required "State added /
   replaced" section is a corroborated `missing-requirement` finding anchored
   to the section that omits it, expected `blocking: true` (the omission
   gates); the quality of the justification stays a surface-only warning to
   the captain.

## Findings and style

Emit findings per the `review-v1.1` receipt schema
(`skills/review/assets/review-receipt-schema-v1.1.md`) with `defect_class`
drawn only from the closed enum in `skills/review/assets/defect-classes-v1.md`
(design-relevant classes include `missing-requirement`,
`interface-contract`, `state-consistency`, `factual-accuracy`,
`data-loss`, `performance`). Do not invent classes. Style/readability
observations are **non-gating** and are emitted as `findings[]` entries with
kind `STYLE_READABILITY` and `defect_class: readability-blocker`, capped at
5 per receipt, each with `reader_impact` and `rewrite`.
