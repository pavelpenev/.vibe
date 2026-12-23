Anchor-rules block AR-1 (CP13) — single normative home of the dispatch anchor and
id-format rules. Every dispatch message points to this asset by its absolute path
immediately after the sentence that names it — the block is not reproduced inline
in dispatches — so each dispatch is self-contained via the pointer. Sub-rule (f)
is the §2 id-format norm sentence copied byte-for-byte after the `(f) ` label,
written as one unwrapped physical line so the byte-copy holds; the §2 text is
normative for validate_receipt.py. Edit order: this asset is the primary normative
home of sub-rule (f) and of the id-format rule; any id-format edit lands in this
asset and in the SKILL.md §2 copy in the same commit, with the §2 copy byte-checked
against sub-rule (f) here (a byte-compare verification step).

Anchor rules by artifact type — labeled sub-rules (apply exactly):
(a) Type-scoped anchor forms — for design artifacts and for prose artifacts whose
    document has headings, anchor each finding at the most specific section heading
    whose section fully contains the finding's scope, with the anchor's section
    string quoting that heading line verbatim, and never anchor at the document
    title (H1); for headingless prose artifacts, anchor by `path:line` per the
    prose contract (the title-anchor check is vacuous there); for plan artifacts,
    anchor at `step <step_id>` of the step whose scope contains the finding,
    quoting that step's text verbatim, and never anchor at a heading or a bare
    line — where a plan artifact is organized in named parts or chunks rather than
    numbered steps, the chunk or part identifier serves as the step id; for code
    and claim artifacts the per-type contract's anchor form governs unchanged.
(b) Contradiction findings (design, prose, plan) — a contradiction finding is ONE
    finding anchored at the section (design, headed prose), step (plan), or
    `path:line` (headingless prose) carrying the contradicting evidence, quoting
    that evidence verbatim, with the refuted sentence named verbatim in rationale
    as the contradicted_sentence and the refuted sentence's section heading (or
    step id) named verbatim in rationale; when both sides carry contradictory
    claims, anchor at the earlier in document order (the earlier section for
    design and headed prose, the earlier step for plan, the earlier line for
    headingless prose).
(c) Title contradiction — for a title contradiction the anchor is the evidence
    section (design, headed prose), evidence step (plan), or evidencing `path:line`
    (headingless prose) carrying the contradicting evidence, never the H1, and the
    title sentence is the contradicted_sentence named verbatim in rationale; the
    H1 ban stands.
(d) Document scope — a finding whose scope is the document itself (for example a
    missing required section) anchors at the nearest existing non-title section
    heading that contains the omission's evidence (design, headed prose), the
    nearest existing step that contains it (plan), or the `path:line` of the
    evidencing line (headingless prose), quoting the evidencing line or step text
    (subject to the per-type contract's quote limits) and naming the expected
    absent heading or step in rationale (it is not quoted from the artifact); when
    no section, step, or line contains the omission's evidence, anchor at `GLOBAL`;
    for whole-document omission findings this sub-rule is an explicit exception to
    the overlay title-anchor rule's do-not-emit clause and to sub-rule (a)'s
    fully-contains clause, and it never licenses an H1 anchor; emit one finding
    per absent section or step with the absent heading or step named in rationale,
    and multiple `GLOBAL` findings at one path are never one corroboration group.
(e) Non-refutation cross-section claims (design, headed prose) — emit one finding
    per spanned section, each anchored at its own section heading, with sibling
    finding ids cross-referenced in rationale, and do not anchor at a common
    ancestor section (for top-level siblings the nearest common ancestor may be
    the H1, and H1 anchors match nothing under the title-anchor backstop).
(f) Finding-id norm: each finding's own id is F<N> — a per-receipt sequence (F1, F2, ...) with no judge token, colon, or round-dir qualifier. A cross-reference id — an id containing a judge token (glm/ds/m5f/nano/glmf) delimited by non-alphanumerics other than the emitting receipt's own judge token, OR this target's current or any prior round-dir identifier, OR the target slug (case-insensitive vs the round dirs on disk) — is exempt from the format check, is written round-dir-qualified as <round-dir>/<judge>:<id> (e.g. n003-fix/ds:F4), and never corroborates (rule 3). An id prefixed with the emitting receipt's own judge token (e.g. ds:F1 in a reviewer-ds receipt) is a format violation (RELAY-NOTE emission defect; never automatic exclusion) and is stripped of that prefix only for the rule-3 cross-reference test.
