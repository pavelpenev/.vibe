# review-v1.1 — review receipt schema (frozen asset)

version: 1.1
status: frozen — field changes require a version bump

One review round emits exactly one fenced JSON receipt matching this schema.

## Fields

| field | type | required | notes |
|---|---|---|---|
| `schema_version` | string | yes | literal `"review-v1.1"` |
| `round` | integer | yes | 1-based round number within the panel |
| `artifact_type` | string | yes | one of `design`, `plan`, `code`, `prose`, `claim` — must match the orchestrator's dispatch declaration |
| `reviewer` | string | yes | reviewer agent name |
| `overlay` | object | yes | `{ "name": string, "version": string }` — the overlay skill loaded for this review, recorded verbatim |
| `verdict` | enum | yes | `ACCEPT` \| `NEEDS_WORK` |
| `findings` | array | yes | may be empty — zero findings is a blessed explicit state |
| `notes` | string | no | coverage, ambiguity, caveats |

## Finding object

| field | type | required | notes |
|---|---|---|---|
| `id` | string | yes | e.g. `F1`, `F2` — referenced by id in later rounds |
| `kind` | enum | yes | `DEFECT` \| `UNVERIFIABLE` \| `STYLE_READABILITY` \| `NIT` |
| `defect_class` | enum | yes for DEFECT | closed enum from `defect-classes-v1.md`; absent or `null` for non-DEFECT kinds |
| `path` | string | yes | file path, or `GLOBAL` |
| `anchor` | object | yes | `{ "line": integer }` or `{ "section": string }` — first line of a finding is always `path:line` or `GLOBAL` |
| `blocking` | boolean | yes | true for ESCALATE-class (secrets) and failing declared checks |
| `quote` | string | yes | verbatim excerpt from the target (per-type contract limits apply) |
| `rationale` | string | yes | one-to-few sentences, trigger -> consequence |
| `reader_impact` | string | no | who is affected and how (prose/readability findings) |
| `rewrite` | string | no | suggested replacement text |

## Constraints

- `style_readability_count` <= 5: at most 5 findings of kind `STYLE_READABILITY` per receipt; they are non-gating (never flip the verdict).
- Any `blocking: true` finding forces `verdict: "NEEDS_WORK"`.
- `schema_version` must be exactly `"review-v1.1"`.
