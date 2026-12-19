---
name: overlay-prose
description: "Prose/doc-review overlay for the review panel (artifact_type: prose). Load only when the dispatch names this overlay. Supplies the per-type review facets, the reference-file load-when table, and the evidence contract for docs, reports, and non-design narrative."
---

# overlay-prose v3

version: 3
artifact_type: prose

## When to load

Load this overlay **only when the review-panel dispatch names `overlay-prose`**.
The dispatch declares `artifact_type: prose`; if the artifact type is not
`prose`, do not apply this overlay. Record `overlay: { "name": "overlay-prose", "version": "3" }`
in the receipt before emitting it.

Review technical prose only (specs, API docs, design docs, reference manuals)
— not code, tests, build config, blog posts, or marketing copy.

## Evidence contract

Follow `skills/review/assets/contracts/prose.md` exactly: `anchor` is
`{ "section": <heading-path> }` when the document has headings, otherwise
`{ "line": <n> }` with `path:line` as the first line; `quote` is a verbatim
excerpt of <= 25 words; factual errors are `defect_class: factual-accuracy`
with the `contradicted_sentence` (verbatim) in `rationale`; the first line of
every finding is the anchor (or `GLOBAL`).

## Title-anchor rule

A finding anchored at the artifact's document-title heading (the H1) is
invalid: renormalize the anchor to the most specific section heading whose
section contains the quoted text; if no section contains the quote, do not
emit the finding. Secrets-security findings are NEVER suppressed: anchor
them at the nearest containing section heading (or `GLOBAL`), keep
`blocking: true`, and name the re-anchored target in the `rationale`.
A title-contradiction finding anchors at the section carrying the
contradicting evidence and names the title sentence as
`contradicted_sentence` in the `rationale`. For headingless prose (anchors
given as `{ "line": <n> }`) the title-anchor check is vacuous: there is no
H1 section anchor to invalidate.
A contradiction finding is ONE finding anchored at the section carrying the
contradicting evidence, with the refuted sentence named verbatim in rationale
as the `contradicted_sentence` and the refuted sentence's section heading
named verbatim in rationale; when both sections carry contradictory claims,
anchor at the earlier in document order (for headingless prose, the earlier
line). A finding whose scope is the document itself (for example a missing
required section) anchors at the nearest existing non-title section heading
containing the omission's evidence, or `GLOBAL` when no section contains it
— an explicit exception to the do-not-emit clause for whole-document
omission findings; quote the <= 25-word evidencing line of the anchored
section and name the absent heading in rationale (it is not quoted). For
headingless prose, a document-scope finding anchors at the path:line of the
evidencing line, or GLOBAL when no line contains the omission's evidence.
Multiple `GLOBAL` findings at one path are never one corroboration group.
The H1 ban stands.

## Review facets

1. **Accuracy vs actual code/behavior** — every checkable statement is checked
   against the code or observed behavior it describes; wrong or unverifiable
   statements are `factual-accuracy` findings.
2. **RFC 2119 normative force** — `must`/`should`/`may` and document-defined
   vocabulary carry exactly the force the document assigns them (BCP 14 /
   CLHS style); never guess which vocabulary is normative — flag
   semantic-risk edits that would alter modality, negation, or defined terms.
3. **Staleness** — statements that were true once but no longer match the
   repo; each cites the current contradicting evidence.
4. **Clarity** — jargon, ambiguity, and passages a reader would trip on. These
   are **non-gating style**: kind `STYLE_READABILITY` with `reader_impact` and
   `rewrite`, capped at 5 per receipt.

## Reference files

Load the reference files on demand from `agents/retired/doc-reviewer.references/`
per the load-when table (from `agents/retired/doc-reviewer.toml`):

| File | Load when |
|---|---|
| `agents/retired/doc-reviewer.references/technical-writing.md` | Style profile |
| `agents/retired/doc-reviewer.references/anti-slop.md` | Anti-slop profile |
| `agents/retired/doc-reviewer.references/normative-language.md` | Normative profile (BCP 14 / CLHS / document-defined vocab — never guess which) |
| `agents/retired/doc-reviewer.references/report-contract.md` | Always — defines the output format |
| `agents/retired/doc-reviewer.references/examples.md` | Borderline cases |
| `agents/retired/doc-reviewer.references/sources.md` | Provenance only, never required |

Apply the profiles named in the dispatch; if none are named, apply all
three (style, anti-slop, normative). Report only findings with reader-facing
harm — if you cannot state the harm, it is not a finding. Never classify
authorship ("sounds AI-generated" is not evidence — quote the pattern).

## Findings and style

Emit findings per the `review-v1.1` receipt schema
(`skills/review/assets/review-receipt-schema-v1.1.md`) with `defect_class`
drawn only from the closed enum in `skills/review/assets/defect-classes-v1.md`
(prose-relevant classes include `factual-accuracy`, `missing-requirement`).
Do not invent classes. Clarity/style observations are **non-gating** and are
emitted as `findings[]` entries with kind `STYLE_READABILITY` and
`defect_class: readability-blocker`, capped at 5 per receipt, each with
`reader_impact` and `rewrite`.
