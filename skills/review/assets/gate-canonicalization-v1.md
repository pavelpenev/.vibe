# Gate canonicalization contract (CP11) — version pin `canonicalization=v1`

Single normative home of the CP11 anchor canonicalization pipeline and the
step-3 anchor matching tolerances, extracted from `skills/review/SKILL.md`
§3 rule 3 in chunk P6.1 (CP26) under design decision D7. Every block below is
byte-identical to the pre-extraction inline text (byte-compare drift-checked
at extraction). Operative rules remain inline in SKILL.md; the Granularity
adjudication (CP13) sentence and the Title-anchor backstop (rules 3/4)
paragraph remain inline in SKILL.md §3 rule 3 at the extraction-site pointer.

Version lock (D3×D7): version-locked to the implementation in
`skills/review/assets/gate_compute.py` (`CANONICALIZATION = "v1"`); the
script-vs-asset semantic diff (including all 17 worked-example rows run
against the script's canonicalization) is clean at extraction.

**Anchor tolerance and canonicalization (step 3).** Receipt bytes are persisted byte-identical (§2); canonicalization affects only comparison, never stored receipts. Check anchor tolerance per artifact type: for `code`, two anchors match when `|line_a - line_b| <= 5`; for markdown artifacts (`design`, `plan`, `prose`), when the `section` paths are equal after the CP11 anchor canonicalization below — except **headingless `prose` artifacts**, which may anchor by `{line}` and then match with the same tolerance as `code` (`|line_a - line_b| <= 5`); anchors in different modes (`section` vs `line`) never match; for `claim`, when both are `GLOBAL`, or when both are anchored as `path:line`, in which case they match on identical `path` with `|line_a - line_b| <= 5`. Line anchors, `path:line` claim anchors, and `GLOBAL` are NOT canonicalized.

**Anchor canonicalization pipeline (CP11).** Applies to markdown `section` anchors only (`design`, `plan`, `prose`); `defect_class` labels and `blocking` flags are **never** canonicalized.

**Split / trim / rejoin (pinned):** scan the raw section string; the `>` and `/` characters are the separators. Split at each separator; **trim each segment's leading and trailing whitespace before any step below** (so separator-adjacent whitespace never reaches S2 and the multi-segment `#` case is deterministic). Canonicalize each trimmed segment by S1–S4+S7 **in order**. The canonical anchor string is the canonical segments joined by the original separator characters (no added whitespace). **Comparison is element-wise on the canonical segment lists; separator identity (`>` vs `/`) between corresponding segments is not compared** — unchanged from the pre-CP11 rule. This segment list is the **one pinned comparison object** for rule-3 corroboration, rule-4 NEW matching, and divergence counting; the rejoined string is a display serialization only.

**Pinned whitespace class:** everywhere this spec says "whitespace" (the per-segment trim, S2's "whitespace following them", S4), it means exactly **ASCII space (U+0020), TAB (U+0009), LF (U+000A), CR (U+000D), FF (U+000C), VT (U+000B)**. Non-ASCII whitespace (e.g. NBSP U+00A0, U+3000) is **not** whitespace for this pipeline and passes through unchanged.

**Steps (per trimmed segment, in order):**

| # | Step | Deterministic spec |
|---|---|---|
| S1 | Case-fold | **ASCII-only** lowercase; non-ASCII characters pass through unchanged |
| S2 | Leading-`#` strip | Remove leading `#` characters and any **pinned-class** whitespace following them |
| S3 | Separator unification | Replace every maximal run of ASCII `-`, `_`, or Unicode dashes **U+2010–U+2015** with one ASCII space. **Disclosure:** the class is exactly these characters; lookalikes outside it (e.g. U+2212 MINUS SIGN) are not unified and pass through unchanged |
| S4 | Whitespace collapse | Replace every run of **pinned-class** whitespace with one ASCII space; trim ends |
| S7 | Ordinal alias | If the segment matches the regex below, replace the whole segment with `chunk<N>` (`<N>` = captured digits as a decimal integer, leading zeros stripped); otherwise unchanged |

S5 and S6 are not part of this pipeline; numbering is preserved for cross-reference stability.

```regex
^(?:step )?(?:chunk|c) ?(\d+)$
```

**Disclosure (S7 leader optionality):** the optional `(?:step )?` group means a bare `c6` / `chunk 6` anchor (no `step` prefix) also aliases to `chunk6`. No corpus pair evidences this firing. Otherwise the leader token is required: bare digits (`6`) and bare `step 5` do not alias; the leader vocabulary is exactly `chunk|c` (`section`/`part` do not alias).

**Disclosure (S7 application):** S7 is applied unarily to every segment — the canonical form is a function of the anchor alone; agreement on normalized path and `defect_class` is enforced separately by the corroboration key's conjunctive components, not by S7.

**Worked examples:**

| Anchor A | Anchor B | Canonical forms | Result |
|---|---|---|---|
| `chunk-5` | `Chunk 5` | `chunk5` / `chunk5` | **MATCH** |
| `step chunk-5` | `step Chunk 5` | `chunk5` / `chunk5` | **MATCH** |
| `step C6` | `step Chunk 6` | `chunk6` / `chunk6` | **MATCH** |
| `step chunk-3` | `step chunk 3` | `chunk3` / `chunk3` | **MATCH** |
| `Chunk 0 — step 2` | `chunk 0 step 2` | `chunk 0 step 2` / `chunk 0 step 2` | **MATCH via S3 alone** (em-dash; S7 does not fire — compound) |
| `step chunk-1` | `step Chunk 1` | `chunk1` / `chunk1` | **MATCH** |
| `step 5(a)` | `step Chunk 5` | `step 5(a)` / `chunk5` | no match (paren suffix load-bearing) |
| `step chunk-1-step-5` | `chunk 1 step 5` | `step chunk 1 step 5` / `chunk 1 step 5` | no match (compound anchor) |
| `## 6. Behavior changes (deliberate, each test-pinned)` | same with `deliberative` | `6. behavior changes (deliberate, each test pinned)` / `… (deliberative, …)` | no match (genuine word difference) |
| `## A > ## B` | `a>b` | segment lists `[a,b]` / `[a,b]` | **MATCH** (multi-segment; the pre-step trim makes S2 fire per segment) |
| `A > ## B` | `a > b` | `[a,b]` / `[a,b]` | **MATCH** (separator-adjacent whitespace trimmed per segment) |
| `step Chunk 7` | `step Chunk 7` | `chunk7` / `chunk7` | match |
| bare `6` | `chunk 6` | `6` / `chunk6` | no match (leader required) |
| `section 6` | `chunk 6` | `section 6` / `chunk6` | no match (vocabulary is `chunk|c` only) |
| `c6` | `chunk 6` | `chunk6` / `chunk6` | MATCH (optional `step` group) |
| `chunk<TAB>5` | `Chunk 5` | `chunk5` / `chunk5` | **MATCH** (TAB is in the pinned whitespace class; S4 collapses it before S7) |
| `chunk<NBSP>5` (U+00A0) | `Chunk 5` | `chunk<NBSP>5` / `chunk5` | **no match** (NBSP is not in the pinned class; it survives S4 and blocks the S7 regex) |
