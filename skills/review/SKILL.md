---
name: review
description: "Review designs, plans, code, and docs with the 5-model parallel review panel: spawn reviewer-glm, reviewer-ds, reviewer-m5f, reviewer-nano, and reviewer-glmf concurrently per round, collect one review-v1.1 receipt per judge, apply the manual corroboration gate, and iterate bounded fix/re-review cycles. Verification rounds use verify-executor with verify-receipt-v1."
user-invocable: true
allowed-tools:
  - read_file
  - write_file
  - edit
  - bash
  - agents_spawn
  - skill
---

# Review — 5-model parallel review panel (CP13)

Review is an orchestrator procedure that expands the review steps of the system
prompt (design review, plan review, per-chunk verification, final review). It
replaces the old 2-agent tandem (domain reviewer + empirical-reviewer) with a
**5-model parallel panel**: five independent judge profiles review the same
artifact concurrently, each emitting one fenced `review-v1.1` JSON receipt, and
the orchestrator — not any aggregator code — applies a manual corroboration
gate to decide the round verdict. Reviewers are strictly read-only with no
write capability (a hard ceiling deny that holds under auto-approve); the
orchestrator persists each receipt byte-identical from the in-band fenced
emission and owns dispatch, gate, synthesis, and the fix/re-review loop.

## Panel profiles

The panel is five agent profiles identical except in judge name and
`active_model` only (no per-judge write allowlist exists anymore), plus
one verifier profile:

| Profile | Model | Role |
|---|---|---|
| `reviewer-glm` | `zai-glm-5-3` | panelist (judge glm) |
| `reviewer-ds` | `deepseek-v4-1-flash-1017` | panelist (judge ds) |
| `reviewer-m5f` | `mistral-5-0-flash` | panelist (judge m5f) |
| `reviewer-nano` | `mistral-5-0-nano` | panelist (judge nano) |
| `reviewer-glmf` | `zai-glm-5-3-flash` | panelist (judge glmf) |
| `verify-executor` | `mistral-5-0-nano` | verification rounds only |

Profiles live in `~/.vibe/agents/reviewer-glm.toml`,
`~/.vibe/agents/reviewer-ds.toml`, `~/.vibe/agents/reviewer-m5f.toml`,
`~/.vibe/agents/reviewer-nano.toml`, `~/.vibe/agents/reviewer-glmf.toml`, and
`~/.vibe/agents/verify-executor.toml`. Each panelist embeds REVIEW-CORE v1.4
verbatim (`skills/review/assets/review-core-v1.4.md`) and is strictly
read-only with no write capability (a hard ceiling deny that holds under
auto-approve), and non-interactive.

**Harness rules.**

- The panel size is **5** — dispatch all five panelists in one parallel
  block. The harness enforces its own live-child limit: when exceeded it
  silently closes the longest-finished idle child. If a panel slot is evicted
  this way, **respawn** it fresh per REVIEW-CORE v1.4 rule 20; if a spawn is
  blocked, wait and retry once, then report to the captain.
- New skills or agent profiles require a **session restart to register**; if a
  spawn fails with "unknown profile/skill", restart the session before retrying.

## 1. Panel dispatch

Every review round dispatches all five panelists in parallel — 5 spawns,
one per profile, in a single parallel block:

```text
// Harness signature: agents.spawn({ name, config_name, message }) — name must be unique per spawn
agents.spawn({ name: "<round-id>-reviewer-glm", config_name: "reviewer-glm", message: "..." })
agents.spawn({ name: "<round-id>-reviewer-ds", config_name: "reviewer-ds", message: "..." })
agents.spawn({ name: "<round-id>-reviewer-m5f", config_name: "reviewer-m5f", message: "..." })
agents.spawn({ name: "<round-id>-reviewer-nano", config_name: "reviewer-nano", message: "..." })
agents.spawn({ name: "<round-id>-reviewer-glmf", config_name: "reviewer-glmf", message: "..." })
```

Each spawn prompt must be self-contained (subagents do not see this
conversation) and must declare:

- **artifact type** (one of `design`, `plan`, `code`, `prose`, `claim`) —
  REVIEW-CORE v1.4 rule 4 requires the orchestrator to declare it in every
  dispatch;
- **the overlay skill** to load, chosen by artifact type:

| artifact_type | overlay skill |
|---|---|
| `design` | `overlay-design` |
| `plan` | `overlay-plan` |
| `code` | `overlay-code` |
| `prose` | `overlay-prose` |
| `claim` | `overlay-claim` |

- the target (files, diff, or artifact), the intent, relevant context, and
  the round number;
- **the exact absolute pre-created round-dir path** —
  `<vibe-root>/workspaces/<project>/review-receipts/<target-slug>/n<NNN>/`
  (review round) or `.../n<NNN>-fix/` (fix-round re-review), named in the
  dispatch;
- **two-phase re-review declaration** — a fix-round re-review is dispatched
  as two phases, never one: **Phase A** (resolution-confirmation, template
  T-A) then **Phase B** (blind new-defect sweep, template T-B);
- **version pins** — every dispatch names **REVIEW-CORE v1.4** and
  **defect-classes-v1** explicitly.

Ordering and bans (all rounds). The unchanged-input branch is evaluated FIRST:
if HEAD equals the prior round's HEAD AND `git status --porcelain`
is empty for the target paths, the round is Phase-A-only — no Phase B sweep
and no gate evaluation. **Phase A completes before Phase B is dispatched.**
Panel children are capped at 5 per phase — 5 Phase A spawns, then 5 Phase B spawns,
**never 10 concurrent panel children**. No dispatch ever contains "judge whether
corroborated" — corroboration is exclusively the orchestrator's gate job.
Dispatches never instruct a panelist to create any directory. Phase A
prohibits re-filing a finding from a prior round verbatim.

Dispatch templates — one per phase (a first-round review uses T-B only; a
fix-round re-review uses T-A, then T-B):

Template T-A (Phase A — resolution-confirmation; dispatched only to a judge
with at least one prior finding in the named prior round dir):

```text
agents.spawn({ name: "<round-id>-reviewer-glm", config_name: "reviewer-glm", message: "Fix-round re-review <N>, Phase A (resolution-confirmation). Artifact type: <design|plan|code|prose|claim>. REVIEW-CORE v1.4 and defect-classes-v1 apply. Prior round dir: <abs-prior-round-dir>. Your OWN prior finding ids from that round, as a bare list: <id>, <id>. Per id, the fix chunk's claimed status: <id>: claimed-resolved | not-claimed. Read your OWN prior receipt from the named prior round dir, verify each claim against the current tree at HEAD <sha>, and emit your receipt in-band as exactly one fenced review-v1.1 JSON receipt, which the orchestrator persists byte-identical to <abs-pre-created-round-dir>/reviewer-<judge>-res.json, with findings = exactly the prior findings you judge UNRESOLVED, re-anchored at the current HEAD with a fresh class and anchor. Include NO path, line, class, rationale, or quotes from the prior round beyond the bare ids and claimed status above; include NO other judge's ids. Never read other judges' receipts; never re-file a prior finding verbatim. Apply anchor-rules block AR-1 (reproduced verbatim in this dispatch immediately after this sentence) when re-anchoring unresolved findings and when writing finding ids. Emit exactly one fenced review-v1.1 JSON receipt." })
```

Template T-B (Phase B — blind new-defect sweep; the gate receipt; every
round, including fix-round re-reviews):

```text
agents.spawn({ name: "<round-id>-reviewer-glm", config_name: "reviewer-glm", message: "Review round <N>, artifact_type: <design|plan|code|prose|claim>. REVIEW-CORE v1.4 and defect-classes-v1 apply. Load the overlay skill `overlay-<type>` via the skill tool. Target: <files/diff/range>. Intent: <goal>. HEAD: <sha>. Quote every section anchor verbatim from the artifact's own heading text — copy the heading line including its numbering, punctuation, and casing; do not rephrase or reformat it. Apply anchor-rules block AR-1 (reproduced verbatim in this dispatch immediately after this sentence). Emit exactly one fenced review-v1.1 JSON receipt in-band — the orchestrator persists it byte-identical to <abs-pre-created-round-dir>/reviewer-<judge>.json. Never read any other round's receipts." })
```

```text
Anchor-rules block AR-1 (CP13) — single normative home of the dispatch anchor and
id-format rules. Every dispatch message reproduces this block verbatim immediately
after the sentence that names it, so each dispatch is self-contained. Sub-rule (f)
is the §2 id-format norm sentence copied byte-for-byte after the `(f) ` label,
written as one unwrapped physical line so the byte-copy holds; the §2 text is
normative for validate_receipt.py.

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
```

(repeat each template with `reviewer-ds` / `reviewer-m5f` / `reviewer-nano` / `reviewer-glmf` and their
receipt filenames)

The round dir named in the dispatch is pre-created by the orchestrator
before dispatch; a panelist never creates the dir or chooses the path.

## 2. Panelist behavior and receipts

Each panelist, per round:

1. Loads **exactly one** overlay skill — the one named in the dispatch —
   matching the declared artifact type (`overlay-design` /
   `overlay-plan` / `overlay-code` / `overlay-prose` / `overlay-claim`) and
   records it verbatim in the receipt `overlay` field. The overlay version
   is per-overlay, not uniform; the normative pin source is the fenced
   overlay-pin block below — record exactly the version it names for the
   loaded overlay.

```text
overlay-pin name=overlay-design version=4
overlay-pin name=overlay-prose version=3
overlay-pin name=overlay-plan version=2
overlay-pin name=overlay-code version=1
overlay-pin name=overlay-claim version=1
```

The fenced overlay-pin block above is the single normative, machine-parseable pin source; no other pin statement exists in this document.

Finding-id norm: each finding's own id is F<N> — a per-receipt sequence (F1, F2, ...) with no judge token, colon, or round-dir qualifier. A cross-reference id — an id containing a judge token (glm/ds/m5f/nano/glmf) delimited by non-alphanumerics other than the emitting receipt's own judge token, OR this target's current or any prior round-dir identifier, OR the target slug (case-insensitive vs the round dirs on disk) — is exempt from the format check, is written round-dir-qualified as <round-dir>/<judge>:<id> (e.g. n003-fix/ds:F4), and never corroborates (rule 3). An id prefixed with the emitting receipt's own judge token (e.g. ds:F1 in a reviewer-ds receipt) is a format violation (RELAY-NOTE emission defect; never automatic exclusion) and is stripped of that prefix only for the rule-3 cross-reference test.

2. Reviews per **REVIEW-CORE v1.4** and the per-type evidence contract in
   `skills/review/assets/contracts/{design,plan,code,prose,claim}.md`, using
   the closed defect-class enum v1
   (`skills/review/assets/defect-classes-v1.md`).
3. Emits **exactly one fenced `review-v1.1` JSON receipt**
   (`skills/review/assets/review-receipt-schema-v1.1.md`): `schema_version:
   "review-v1.1"`, `round`, `artifact_type`, `reviewer`, `overlay`, `verdict`
   (`ACCEPT` | `NEEDS_WORK`), `findings`, optional `notes`. Zero findings is a
   blessed explicit state (`"findings": []`, verdict ACCEPT).
4. Has **no write capability** (hard ceiling deny under auto-approve — the
   file-write tool is not in the panelist's enabled tools) and emits the
   receipt in-band as exactly one fenced `review-v1.1` JSON receipt in its
   final message; the **orchestrator** extracts that fenced JSON and persists
   it byte-identical to the dispatched receipt path:
   `<vibe-root>/workspaces/<project>/review-receipts/<target-slug>/n<NNN>/<judge>.json`
   (absolute path, e.g. `<vibe-root>/workspaces/vibe/review-receipts/<target-slug>/n<NNN>/{reviewer-glm,reviewer-ds,reviewer-m5f,reviewer-nano,reviewer-glmf}.json`).
   The destination covers both `n<NNN>/` and `n<NNN>-fix/` — `-fix` dirs hold
   the re-review receipts of the fix round they belong to. Phase A of a
   fix-round re-review additionally permits
   `<vibe-root>/workspaces/<project>/review-receipts/<target-slug>/n<NNN>-fix/reviewer-<judge>-res.json`
   (advisory resolution artifact — one fenced receipt per dispatch per
   REVIEW-CORE v1.4 rules 6/17; the Phase-B sweep receipt
   `reviewer-<judge>.json` is the normative round receipt).
   Panelists never write anywhere — review output travels only via the fenced
   receipt.

## 3. Manual corroboration gate — rules 1-5 (orchestrator-executed, no aggregator code)

There is deliberately **no aggregator code**: the orchestrator executes
rules 1-5 verbatim on the collected receipts.

### State (receipts are the state)

Receipts are the only normative loop state.
Exception: notes.md transition and decision records — the
accept-with-documented-residual record (§8 step 2), loop-decision lines
(§8 step 3), dispatch records (§8 step 1), adjudication lines (§3 rule 3, duty D2), convergence lines (§3 convergence pass), and receipt-validation lines (§4 step 2) — are normative for phase
transitions and loop decisions; citation-check decision lines (§4 step 1 sub-step 0a) are normative for the dispatch precondition they record; receipts remain the only normative REVIEW
state. Convergence lines are normative inputs to the §8 step 3 loop judgment, the §8 step 6 churn judgment, and fix-brief scoping; receipt-validation lines are normative for the collect-time validation step; neither alters gate counts, verdicts, or rule-5 arming. Rounds live in
`review-receipts/<target-slug>/n<NNN>/` (`reviewer-*.json` inside), where
`NNN` is one monotonic numeric counter per target, shared by review rounds
and fix rounds (fix rounds carry a `-fix` suffix: `n<NNN>-fix`); `NNN` is
compared numerically, never lexically. The one persistent session marker is
`review-receipts/<target-slug>/SESSION`, holding the session's first `NNN`,
written by the orchestrator as its first act. A receipt is **fresh** iff its
round dir's `NNN >= SESSION`; `NNN < SESSION` is **stale**. `gate.json` is
dropped as normative loop state (an optional free-form audit note may still
be written). Transition: v2 introduces this layout; existing flat round-id
dirs are out of scope — no migration.

**SESSION marker spec.** Writer: the orchestrator via `write_file`, exactly
once PER SESSION per target-slug, as the session's first act on that slug
(a later session rewrites it; a continuing session never touches it; never
mid-loop). Value: `001` if no round dirs exist under the slug, else
max(NNN over all `n*`/`n*-fix` dirs) + 1; max+1 > 999 ⇒ HOLD. Format: ASCII
zero-padded 3 digits, no trailing newline. Missing SESSION at gate time for a
slug with existing round dirs ⇒ HOLD (never improvise). Resume: max+1
marks all pre-session receipts stale. **Allocation rule:** the next NNN =
the smallest integer > every NNN in any existing `n*`/`n*-fix` dir AND
>= SESSION; the first round of a session uses NNN = SESSION (do not conflate
with the SESSION value rule). A **round dir** is `n<NNN>` OR `n<NNN>-fix`,
so the rule-1 collection covers fix-round re-reviews. **Advisory
resolution receipts:** `reviewer-<judge>-res.json` in an `n<NNN>-fix/`
round dir is **advisory** — it never counts toward `n_valid`, never
corroborates, never gates, is not a prior receipt for rule-5 NEW matching,
and is excluded from the rule-1 collection set.
**Known limitation:** `-res` receipts carry no `prior_anchor` echo field
(considered and rejected — the receipt schema is frozen at v1.1 and a v1.2
bump was unjustified); the prior anchor is recoverable by finding id from
the prior round dir.

1. **Validity (ordered tests).** Collect the 5 sweep receipts from
   `workspaces/<project>/review-receipts/<target-slug>/n<NNN>/{reviewer-glm,reviewer-ds,reviewer-m5f,reviewer-nano,reviewer-glmf}.json`
   only — `reviewer-<judge>-res.json` advisory receipts are excluded from the
   collection set. Index all `kind: "DEFECT"` findings across all collected
   receipts (valid and excluded alike) by `(normalized path, defect_class)`,
   where the **normalized path** strips the repo-root prefix and any leading
   `./`, converts backslashes to slashes, and is otherwise case-sensitive
   (`GLOBAL` matches only `GLOBAL`). A receipt is valid iff it
   parses as `review-v1.1` (required fields present with correct types per
   the frozen schema asset `skills/review/assets/review-receipt-schema-v1.1.md`
   are part of parsing — a clarification, outcomes preserved), is verdict-consistent under REVIEW-CORE v1.4
   rule 10 (`NEEDS_WORK` iff >= 1 `blocking: true` finding; `ACCEPT` iff 0
   blocking findings), and its round dir's `NNN >= SESSION`. The orchestrator
   consumes the emission-validation results (the §4 step 2 receipt-validation
   lines) at collect time as record-consumption-for-inform — the orchestrator
   reads the lines when collecting; this is not a gate-time precondition
   (§4 step 2's no-gate-time-precondition clause governs) and the tests below
   remain the normative gate; id-format and overlay-pin defects are RELAY-NOTE
   emission defects only, never automatic exclusion. The tests are
   ordered: **staleness is tested FIRST, from the round dir's `NNN` alone**,
   and wins over the other two.
   - **Stale** (`NNN < SESSION`): exclude immediately, **no respawn** — a
     respawn into the same dir cannot change the dir's `NNN`. If this drops
     `n_valid` below 3, rule 2 HOLDs the round.
   - **Missing, malformed, or verdict-inconsistent** (fresh dir): a
     respawn is dispatched only when the receipt could change the round
     outcome — `n_valid` without it would fall below quorum (rule 2), or
     any valid receipt in the round carries a `blocking: true` finding
     (the respawned judge may corroborate or refute it), or the captain
     directs it. Otherwise the bad or absent receipt is excluded
     immediately and a RELAY-NOTE records the emission defect; the round
     gates on the remaining valid receipts. A dispatched respawn still
     bad or still absent at re-collection => excluded from `n_valid`
     AND from corroboration (rule 3).
   Every excluded receipt, stale or not, still has its findings indexed:
   `secrets-security` findings are relayed to the captain verbatim before
   discard (REVIEW-CORE v1.4 rule 1), and any `blocking: true` finding
   surfaces as an **uncorroborated blocker** — one captain surface line
   only; only rule 2's quorum HOLDs the round.
2. **Quorum.** `n_valid < 3` => **HOLD** for the captain.
   A quorum HOLD surfaces exactly one captain line: `HOLD — quorum: n_valid=<k>/5 valid sweep receipts (< 3 required); round not gated, no verdict improvised. Rule-1 respawn leg exhausted or inapplicable; options: re-dispatch a fresh round, captain direction, or abandon.` A 2-valid round is never improvised into an ACCEPT/NEEDS_WORK gate.
   **Unchanged-input bypass:** if HEAD equals the prior round's HEAD AND
   `git status --porcelain` is empty for the target paths, the round is
   **Phase-A-only** — rules 1-4 do not run and no REVIEW-GATE line is emitted
   for that dir; the verdict is ACCEPT only if every prior corroborated
   blocker is confirmed resolved by all originally concurring judges'
   Phase-A receipts, else ESCALATE with no verdict. Any non-empty
   working-tree delta at the same HEAD is a normal delta round.
3. **Fail rule.** A round **fails** (NEEDS_WORK) iff a **corroborated
   blocker** exists among the sweep receipts only (`reviewer-<judge>-res.json`
   advisory receipts excluded): at least **min(2, n_valid)** valid sweep
   receipts, each a `kind: "DEFECT"` finding whose id is NOT a
   **cross-reference**, matching conjunctively on the corroboration key
   `(normalized path, defect_class, anchor)`: an equal normalized path
   (rule-1 normalization; `GLOBAL` matches only `GLOBAL`), the SAME
   `defect_class` enum-v1 literal, anchors matching under the step-3 tolerance, with markdown section anchors compared after the CP11 canonicalization (line anchors unchanged),
   AND `blocking: true` in all concurring receipts — every component of
   the key must match. A **cross-reference id** contains a judge token
   (`glm`/`ds`/`m5f`/`nano`/`glmf`) delimited by non-alphanumerics, OR this target's current
   or any prior round-dir identifier or slug (case-insensitive vs the round
   dirs on disk) — it never corroborates and surfaces as a single-judge
   finding. **Self-prefix strip (CP13):** before the cross-reference test, an id that begins with the emitting receipt's own judge token followed by a non-alphanumeric delimiter is stripped of that prefix (ds:F1 in a reviewer-ds receipt is tested as F1); the unstripped id is what the receipt records and what the validator format-checks. A cross-reference id is written round-dir-qualified as `<round-dir>/<judge>:<id>` (e.g. `n003-fix/ds:F4`); wherever a `<judge>:<id>` member token is parsed — a D2 adjudication entry's member list included — the member is parsed at the first known-judge-token prefix (so `n003-fix/ds:F4` parses as judge `ds`, id `F4`). **`GLOBAL` discriminator (CP13):** `GLOBAL`-anchored findings never form a corroboration group with each other — each is treated as a single-judge finding (surface + D2 arming per finding) and the group is examined by the convergence pass, which records the same-/distinct-substance judgment. **Classification divergence:** a DEFECT paired with a different
   kind OR a different `defect_class` at the same normalized path+anchor
   (within tolerance) in another valid receipt does NOT corroborate (`-res`
   receipts never corroborate) and NEVER counts toward
   `corroborated_blockers`; the divergence count is recomputed
   deterministically from the receipts — one classification divergence per
   unordered pair of findings from DISTINCT valid receipts whose normalized
   paths are equal, anchors matching under the step-3 tolerance, with markdown section anchors compared after the CP11 canonicalization (line anchors unchanged), at least one
   member is `kind: "DEFECT"`, and the pair's kind or `defect_class`
   differ. **Conflict adjudication (orchestrator duty):** every
   classification divergence, every divergent blocking-flag group, and
   any other direct contradiction between valid receipts the orchestrator
   detects (e.g. contradictory claims about the same anchor with equal
   classifications) is a reviewer conflict that the ORCHESTRATOR must
   investigate and adjudicate itself — never surfaced to the captain as
   options. Investigation: read the cited artifact locations and the
   receipts' quotes and rationales, and verify the claims against the
   artifact. Adjudication: determine which classification or claim the
   evidence supports (or that both or neither hold); record the evidence,
   decision, and rationale in notes.md; the adjudicated outcome guides
   the convergence view, fix briefs, and carried warnings. Surface
   exactly one captain line per round summarizing the adjudications
   (inform, not ask). If the evidence is inconclusive for a conflict,
   surface that conflict to the captain with the evidence (rare
   residue). The divergence count remains recomputed deterministically
   from the receipts and the gate line keeps its as-emitted counts —
   adjudication never rewrites gate-line grammar. **Prior-blocker duty
   (D1c):** every originally concurring judge's Phase-A receipt must mark
   each prior corroborated blocker resolved; unresolved or unknown after one
   respawn => escalate immediately, Phase-A-only rounds included; unresolved
   non-blocking priors get one surface line each. The v1 gate's second
   verdict-mapping clause is **dropped entirely**. A `blocking: true` finding
   that is NOT a corroborated blocker (single-judge, or a corroborated group
   with divergent blocking flags) does not fail the round: it surfaces to
   the captain (one line) AND arms one fix round, like a new warning; a
   divergent blocking-flag group is adjudicated per the conflict-
   adjudication duty above and reported in the same single captain line. **A `refuted` D2 adjudication does not arm — decided within the gate evaluation, before the REVIEW-GATE line is appended.** This arming clause applies to valid sweep receipts only: blocking findings in excluded or stale receipts surface only (rule 1: one captain surface line only) and never arm.
**Pre-arm adjudication duty (D2, CP11):** every `blocking: true` finding in a VALID sweep receipt that is NOT a corroborated blocker — single-judge blockers and members of divergent blocking-flag groups alike, **excluding `secrets-security` findings** (ESCALATE-class, relayed verbatim per the Secrets paragraph, never adjudicated) — must be covered by a recorded investigate-and-adjudicate entry in notes.md. **Timing:** D2 completes within the rule-3 gate evaluation, before the REVIEW-GATE line is appended and before the convergence view is issued; **for rounds that HOLD at rule 2 or otherwise do not run rule 3, the REVIEW-GATE line is appended without prior D2 coverage (no arming decision is made; the line reads `armed=none`) and the deviation clause below does not apply to that append**, while entries for rule-1-surfaced blocking findings from valid receipts remain due before the convergence view. **Investigation:** read the cited artifact location and the finding's quote and rationale; verify the claim against the artifact. **Adjudication and consequences:** `confirmed` → named in the armed fix round's brief; arms per rules 3-5. `refuted` → excluded from the brief; **does not arm** (one-sentence pin, decided within the gate evaluation before the REVIEW-GATE line is appended); carried in the Synthesis as refuted with its rationale; surfaces as **one inform-only captain line per refutation, REPLACING the finding's single-judge surface line** (the D2 record and the Synthesis line carry the evidence); `inconclusive` → **arms** (fail-closed); named in the brief as an open question for the re-review; all `inconclusive` findings of the round are **aggregated into ONE inform-only captain line per round** listing each finding with its evidence. **Record:** one line per finding id, or one line per explicitly named group listing all member ids; every in-scope finding id must be named in exactly one entry — coverage is checkable mechanically. A single line satisfies both D2 and the conflict-adjudication duty when the finding belongs to a divergent-flag group already adjudicated under that duty (no dual records). **Format (one line, fixed field order):** `adjudication <round-dir> <judge>:<id>[, <judge>:<id>...] decision=<confirmed|refuted|inconclusive> evidence=<free text> rationale=<free text>`. **Parse rule:** `decision=` is the first key=value field and takes a single token; `evidence` is everything between ` evidence=` and the FIRST ` rationale=` marker following it; `rationale` is everything after that marker to end of line; free text in both fields must not contain any of the marker strings ` decision=`, ` evidence=`, ` rationale=` (rephrase if needed). **Excluded receipts:** blocking findings in excluded or stale receipts keep the rule-1 surface-line treatment — they surface only and **never arm**; no D2 entry. D2 adds no log line, no REVIEW-GATE field, and no verdict state. A REVIEW-GATE line appended (except the HOLD-round append carved out above), a convergence view issued, or a fix round dispatched without full D2 coverage is a protocol deviation, surfaced to the captain as one line (inform, not ask). **Rule-10 clarification:** REVIEW-CORE v1.4 rule 10 governs each panelist's RECEIPT verdict (a receipt containing any blocking finding must read NEEDS_WORK — tested at rule 1 for receipt validity); the ROUND verdict is a separate object and fails only on a corroborated blocker (this rule). The two NEEDS_WORKs are different verdicts and do not conflict.
4. **Warnings.** All non-blocking findings => **ACCEPT**, carried verbatim
   into the synthesis (`STYLE_READABILITY` findings are recorded but never
   gating, cap 5 per receipt, per REVIEW-CORE v1.4 rule 14). A round whose
   only blocking finding is uncorroborated is ACCEPT with that finding
   surfaced and one fix round armed. An ACCEPT round with an armed fix round
   is presented to the captain immediately; the fix round runs alongside —
   a corroborated blocker in that re-review **escalates immediately** (this
   supersedes rule 3's arming for fix-round re-reviews).
5. **Delta / stop.** A corroborated non-blocking finding ("corroborated
   warning" = rule-3 matching minus the all-blocking requirement) is **NEW**
   iff it matches nothing in prior same-target sweep receipts with
   `NNN >= SESSION`; `-res` receipts are not prior receipts, and the NEW
   matching path comparison uses the rule-1 normalized path. Matching is
   per artifact type, because a fix round
   rewrites the artifact and line anchors drift:
   - `code`: `(path, defect_class)` agree, with prior finding ids passed per
     REVIEW-CORE v1.4 rule 19;
   - markdown types (`design`, `plan`, `prose`): `(path, defect_class)` agree
     + section anchor equal after the CP11 canonicalization;
   - `claim`: `(path, defect_class)` agree + anchor equal (`path:line` or
     `GLOBAL`) under the same step-3 tolerance (line-anchored; CP11 canonicalization does not apply).
   Zero new corroborated findings => **stop as ACCEPT** with warnings
   carried. At most **one fix round is armed per round**; a corroborated
   blocker supersedes the warning trigger. The stop condition only prevents
   arming NEW fix rounds — a fix round already armed still runs per rule 4,
   even in a round that would otherwise stop.

**Convergence pass (CP13; deliberately not a numbered gate rule — all "rules 1-5" glosses stay valid).** After rule 5 and before the convergence view is issued (§4 step 3), the orchestrator performs one substantive convergence pass by direct read only — the standing ban on automated substance matching is unchanged, and no matching, chaining, or union-find code or instruction may be introduced. Inputs: (i) the current round's collected sweep receipts; (ii) the rule-5 prior set (prior same-target sweep receipts with NNN >= SESSION); (iii) prior rounds' notes.md convergence and adjudication lines for the same slug; (iv) the cited artifact locations at current HEAD. Bounding: the pass examines (a) groups touching a blocking finding; (b) any multi-receipt group at the same normalized path whose corroboration keys diverge (candidate fragmentation) or match (candidate collision), blocking or non-blocking; (c) mechanically-NEW findings suspected survivors. De-dup/precedence: a group already covered by a rule-3 conflict-adjudication or D2 adjudication line is not re-recorded as a convergence line; a convergence line never substitutes for a required D2 entry. Judgments never alter the gate line, counts, verdict, or rule-5 outcomes; they are normative inputs to the §8 step 3 loop judgment, the §8 step 6 churn judgment, and fix-brief scoping. Record grammar (one line per group, notes.md):
```text
convergence <slug>/<round-dir> members=<judge>:<id>[, <judge>:<id>...] judgment=<same-substance|distinct-substance|unsure> evidence=<free text> rationale=<free text>
```
Parse rule: the first token after `convergence` is the slug-qualified round dir; `members=` is the first key=value field; `judgment=` takes a single token; `evidence` is everything between ` evidence=` and the first ` rationale=`; free text must not contain ` members=`, ` judgment=`, ` evidence=`, ` rationale=`; there is no `decision=` field.

**Anchor tolerance and canonicalization (step 3).** Receipt bytes are persisted byte-identical (§2); canonicalization affects only comparison and telemetry, never stored receipts. Check anchor tolerance per artifact type: for `code`, two anchors match when `|line_a - line_b| <= 5`; for markdown artifacts (`design`, `plan`, `prose`), when the `section` paths are equal after the CP11 anchor canonicalization below — except **headingless `prose` artifacts**, which may anchor by `{line}` and then match with the same tolerance as `code` (`|line_a - line_b| <= 5`); anchors in different modes (`section` vs `line`) never match; for `claim`, when both are `GLOBAL`, or when both are anchored as `path:line`, in which case they match on identical `path` with `|line_a - line_b| <= 5`. Line anchors, `path:line` claim anchors, and `GLOBAL` are NOT canonicalized. **Granularity adjudication (CP13):** when two findings' anchors differ in granularity (a section vs a subsection or step within it), the orchestrator adjudicates by direct read under the rule-3 conflict-adjudication duty, comparing scope containment, not string equality.

**Anchor canonicalization pipeline (CP11).** Applies to markdown `section` anchors only (`design`, `plan`, `prose`); `defect_class` labels and `blocking` flags are **never** canonicalized.

**Split / trim / rejoin (pinned):** scan the raw section string; the `>` and `/` characters are the separators. Split at each separator; **trim each segment's leading and trailing whitespace before any step below** (so separator-adjacent whitespace never reaches S2 and the multi-segment `#` case is deterministic). Canonicalize each trimmed segment by S1–S4+S7 **in order**. The canonical anchor string is the canonical segments joined by the original separator characters (no added whitespace). **Comparison is element-wise on the canonical segment lists; separator identity (`>` vs `/`) between corresponding segments is not compared** — unchanged from the pre-CP11 rule. This segment list is the **one pinned comparison object** for rule-3 corroboration, rule-5 NEW matching, and divergence counting; the rejoined string is a display serialization only.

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

**Title-anchor backstop (rules 3/5).** For markdown types a title (H1)
anchor matches nothing for rule-3 corroboration or rule-5 NEW matching;
each title-anchored finding surfaces as one captain line that REPLACES
(not duplicates) its single-judge surface line. The backstop is evaluated on the RAW anchor before canonicalization; canonicalization never applies to title-anchored findings.

**Holds.** Holds take precedence over ACCEPT: a round whose only substantive
findings are `UNVERIFIABLE` (no corroborated blocker) and any round with
quorum < 3 both **HOLD** for the captain — never ACCEPT.

**Secrets (all receipts).** Any `secrets-security` finding in ANY receipt —
valid or excluded, fresh or stale, including `reviewer-<judge>-res.json`
advisory receipts and Phase-A-only rounds — is **ESCALATE-class**: relay it
verbatim to the captain before anything else in that round, never dropped or
downgraded, regardless of corroboration (REVIEW-CORE v1.4 must-not-fail
rule 1).

## 4. Round protocol

1. **Dispatch** — ordered checkpoint, in this exact order: **(0) §8
   pre-dispatch gate — before any state change:** every dispatch on a
   downstream-phase slug first runs the §8 step 2 transition gate on the
   upstream slug (the §8 step 1 completion test, or a captain-recorded
   accept-with-documented-residual standing in notes.md); if it fails: no
   NNN allocation, no mkdir, no SESSION write, no REVIEW-DISPATCH line, no
   spawn — surface one protocol-violation line to the captain (§8 step 2); the
   refusal appends nothing to review-gate.log.
**(0a) Pre-dispatch citation check — markdown artifacts, before any NNN allocation.** The round's target paths are the orchestrator's dispatch-brief target list for this round — the same list sub-step (d) records in the notes.md dispatch record; no pre-(a) persistent record is read or created. If that list includes one or more markdown artifacts (artifact types `design`, `plan`, `prose`; `code` and `claim` rounds skip this sub-step), the orchestrator runs, before (a), one invocation per markdown artifact, in dispatch-brief target order: `python3 <vibe-root>/skills/review/assets/check_citations.py <artifact.md> <repo-root>` (orchestrator-run; `<repo-root>` is the reviewed project's root; absolute and `~`-prefixed citations resolve as-is / expanded). This sub-step runs at every dispatch whose target list includes a markdown artifact, first round and unchanged-input Phase-A dispatches included. An artifact that exists only inline is first persisted verbatim to `<vibe-root>/workspaces/<project>/.scratch/citation-check/<target-slug>-<i>.md` (i = the artifact's index in dispatch-brief target order; gitignored derived scratch, overwritten per run, read by no gate rule) and that file is checked. Every run appends exactly one notes.md citation-check decision line per artifact (one per session for exit=unavailable), grammar: `citation-check artifact=<path|-> sha256=<h|-> exit=<0|1|2|unavailable> flagged=<n|-> advisory=<n|-> suppressed=<n|-> flagged_list=<cite:status;...|-> advisory_list=<cite:status;...|-> [reason=<text>]` (<h> = sha256 of the checked artifact's bytes; exit 0/1: all fields computed; exit 2: fields that could not be computed are `-`, reason=<error class>; exit=unavailable: artifact=- sha256=- all counts and lists `-`, reason=interpreter-unavailable); these decision lines are an enumerated notes.md record kind (§3 State).
- **Exit 0 (every artifact clean; advisories allowed)** ⇒ proceed to (a). The round is dispatchable iff every artifact's run is exit 0 or adjudicated-clean.
- **Exit 1 (any artifact flagged)** ⇒ no NNN allocation, no round-dir mkdir, no SESSION write, no REVIEW-DISPATCH line, no spawn — excepted: the mandated decision line, and the pre-check inline-artifact scratch persistence (gitignored `.scratch/citation-check/` mkdir + verbatim copy), which must happen before any check can run: fold that artifact's flagged entries verbatim into a fix brief to the phase's authoring agent (§8 step 5) and re-run this sub-step on the re-derived artifact(s); the round dispatches only when every artifact is exit-0 or adjudicated-clean (each overridden flag recorded in notes.md with its evidence, mirroring the rule-3 conflict-adjudication duty).
- **Exit 2 (tool executed but errored)** ⇒ record via the decision line (uncomputable fields `-`), retry once; persistent exit 2 is genuine undecidability (§8 step 3). **Interpreter unavailable (the invocation fails to execute at all)** ⇒ record the exit=unavailable decision line (one per session), continue dispatches without the check for the rest of the session, and surface one inform-only captain line per session.
- **Fix rounds** ⇒ the armed `n<NNN>-fix/` dir already exists from arm time, so an exit-1 run there means no Phase A/B spawn and no REVIEW-DISPATCH line until every artifact is exit-0 or adjudicated-clean; flags persistent across fix briefs are churn input per §8 step 6 — no new escalation path.
- **Scope guard** ⇒ a clean run is a necessary precondition for dispatch, never evidence of review-readiness: the checker verifies citation mechanics only — file existence, line bounds, range extents, heading anchors, quote fidelity — and is blind to whether a citation supports the claim built on it and to all semantic defects; flags are mechanical inputs to orchestrator adjudication, not verdicts.
- **Output bans** ⇒ checker output never enters review-gate.log (closed grammar), panel-trial telemetry, or any panel dispatch — the panel never sees it and remains free to file citation findings.
   (a) allocate the
   next NNN per the State paragraph in section 3; (b) `mkdir -p` the round
   dir — `n<NNN>/` for a review round, `n<NNN>-fix/` for a fix round (the
   `-fix` dir is created AT ARM TIME); (c) verify the dir exists by listing
   it (`ls` / `test -d` / `find` on the round-dir path) — only then (d)
   append this dispatch's REVIEW-DISPATCH line to the gate log (one line
   per dispatch, appended BEFORE the spawn it describes) and
   record the dispatch line in notes.md per §8 step 1 (dispatch HEAD,
   content fingerprint, target paths) — and only then
   (e) spawn; the dispatch quotes the round-dir path verbatim. A missing
   expected dir at the verify step ⇒ HOLD (a protocol precondition, not a
   gate rule): emit a REVIEW-HOLD line (Synthesis), abort that NNN
   allocation, and arm a fresh NNN after mkdir + verify of the new dir
   (re-run steps b–c). Pre-dispatch missing-dir HOLDs are excluded from
   the REVIEW-GATE count identity. Then spawn reviewer-glm + reviewer-ds + reviewer-m5f +
   reviewer-nano + reviewer-glmf in parallel (section 1) — the REVIEW-DISPATCH line is
   already appended.
2. **Collect** — gather the 5 receipts from the round dir per the section-3
   round-dir definition (`n<NNN>/` OR `n<NNN>-fix/`):
   `workspaces/<project>/review-receipts/<target-slug>/n<NNN>/` (section 2).
   **Persist each receipt byte-identical to its round-dir path
   (`workspaces/<project>/review-receipts/<target-slug>/n<NNN>/reviewer-<judge>.json`
   — `n<NNN>-fix/` dirs and `reviewer-<judge>-res.json` Phase-A receipts
   included) IMMEDIATELY on arrival, before any verification, adjudication,
   or gate computation. A receipt not yet persisted does not exist for quorum
   purposes.**
   **Ordering (CP13): persist → collect-time read-back → validate.** Immediately after persisting, read the persisted file back and hash-compare `sha256(persisted file bytes)` against `sha256(extraction bytes)` — the in-band fenced extraction is the exact bytes between the opening and closing fence lines of the panelist's single fenced `review-v1.1` JSON block (fence lines and language tag excluded, no re-encoding, no newline added or removed); a missing or mismatched file is a protocol deviation surfaced to the captain (one line) and the receipt is treated as missing for rule-1 purposes until re-persisted. Then validate read-only: `python3 <vibe-root>/skills/review/assets/validate_receipt.py <receipt.json> <slug> <vibe-root>`, invoked only on receipts whose round's EARLIEST notes.md dispatch record carries `cp=<CP13>` or later — the earliest dispatch record governs the applicability boundary (a round first dispatched without `cp=` and respawned with it is not a validator input); a fresh round (`NNN >= SESSION`) whose earliest dispatch record lacks `cp=` is a protocol deviation — one notes.md deviation line plus one inform-only captain line; rounds with `NNN < SESSION` are historical and never validator inputs. **Interpreter unavailable** (the invocation fails to execute at all) ⇒ write the per-session line `receipt-validation unavailable reason=interpreter-unavailable` once per session and record-and-continue for the rest of the session; rule-1 gate-time validity tests remain fully in force. Record grammar (orchestrator-written, one line per validation run, appended immediately after each run, successes included):
   ```text
   receipt-validation <slug>/<round-dir> judge=<token> exit=<0|1|2> defects=<none|class;...|validator-error>
   receipt-validation unavailable reason=interpreter-unavailable
   ```
   `judge=<token>` ∈ {glm, ds, m5f, nano, glmf}; fixed defects vocabulary: `parse`, `schema-version`, `schema-fields`, `verdict-inconsistency`, `id-format`, `overlay-pin`, `style-cap`, `validator-error` (`validator-error` is emitted only with `exit=2`; exit-2 lines never read `defects=none`); per-receipt exit tokens are exactly `0|1|2`. These receipt-validation lines are normative for the collect-time validation step — the step is incomplete until each line is written; **no gate-time precondition consumes them** (rule 1 remains the normative gate).
3. **Gate** — run the manual corroboration gate (rules 1-5) verbatim (section 3), **including the rule-3 D2 adjudications, which complete within the gate evaluation and before the REVIEW-GATE line is appended**; the appended line's `armed=` field reflects the post-D2 state (a non-corroborated blocker adjudicated `refuted` does not arm — see rule 3); D2 coverage counts only non-corroborated `blocking: true` findings **from valid sweep receipts** (excluded receipts keep the rule-1 surface-line treatment and never arm; `secrets-security` findings are relayed, never adjudicated). Then perform the §3 convergence pass — inputs: (i) the current round's collected sweep receipts; (ii) the rule-5 prior set (prior same-target sweep receipts with `NNN >= SESSION`); (iii) prior rounds' notes.md convergence and adjudication lines for the same slug; (iv) the cited artifact locations at current HEAD — and issue the convergence view (Synthesis). **For rounds that HOLD at rule 2 or otherwise do not run rule 3, the REVIEW-GATE line is appended without prior D2 coverage (no arming decision is made; the line reads `armed=none`) and the deviation clause does not apply to that append; D2 entries for rule-1-surfaced blocking findings from valid receipts remain due before the convergence view is issued.**
4. **On fail or armed fix round** — per rules 3–5 at most one fix round is
   armed per round (a corroborated blocker supersedes warnings; an
   uncorroborated blocker arms one like a new warning): one fix round
   addressing the round's findings, authored per §8 step 5 (the phase's
   authoring agent — executor by default), **the dispatch (REVIEW-DISPATCH append and spawn) may proceed only after D2 is fully discharged for this round** (every non-corroborated `blocking: true` finding id **from valid sweep receipts** named in a notes.md adjudication entry, **secrets-security findings excluded — relayed per the Secrets paragraph, never adjudicated**), ordered corroborated blockers
   first and then corroborated non-blocking DEFECTs, then **two-phase re-review
   into the armed `n<NNN>-fix/` dir**: **Phase A** (resolution-confirmation,
   template T-A; receipts persist as `reviewer-<judge>-res.json`) completes
   before **Phase B** (blind new-defect sweep, template T-B; the normative
   `reviewer-<judge>.json` gate receipts) is dispatched — each phase's
   REVIEW-DISPATCH line is appended before that phase's spawn (one line per
   dispatch, before spawn); both phases write
   into the same pre-created `n<NNN>-fix/` dir; sequencing is `n001` → armed
   fix → `n002-fix` → `n003` (re-reviewing only the delta, REVIEW-CORE v1.4
   rule 19). **-fix HARD RULE:** a fix-round re-review dispatch MUST name an
   `n<NNN>-fix/` dir; a re-review receipt found in a plain `n<NNN>/` dir is a
   protocol violation surfaced to the captain. A corroborated blocker in the
   re-review escalates immediately (rule 4).

## 5. Verification rounds

Empirical verification is a separate round type: dispatch **`verify-executor`**
(read-only, model `mistral-5-0-nano`) to run the declared verification
commands and emit exactly one fenced **`verify-receipt-v1`** JSON receipt
(`skills/review/assets/verify-receipt-schema-v1.md`: `target`, `commands`,
`claims`, `execution_order`, `verdict` = `CONFIRMED` | `REFUTED` | `PARTIAL`).
Supply the verify-executor's results to the panel in later dispatches —
panelists use verification results supplied by the orchestrator and do not
re-run them (REVIEW-CORE v1.4 rule 9). Never claim a verification pass unless
a command was actually observed by the verify-executor.

## 6. Rollback

To roll back this change point series, `git revert` the CP shas. Reverting
**CP7** restores the retired reviewer tomls (`design-reviewer`, `plan-reviewer`,
`code-reviewer`, `doc-reviewer`, `empirical-reviewer`) that the 3-model panel
replaced; earlier reverts restore the pre-panel 2-agent tandem behavior of
this skill.

Reverting **CP8** restores the 3-model panel: reviewer-m5f leaves the dispatch and collection sets, quorum returns to 2-of-3, the trial-telemetry paragraph is removed, and `agents/reviewer-m5f.toml` (added by CP8) is deleted. Manual teardown (NOT accomplished by `git revert` — `workspaces/` is gitignored): after the notes.md summary block is appended, `rm workspaces/vibe/panel-trial.jsonl` per the panel-trial telemetry paragraph under Synthesis.

Reverting **CP10** restores the 4-model panel (reviewer-glm, reviewer-ml4, reviewer-ds, reviewer-m5f): quorum returns to 3-of-4, agents/reviewer-nano.toml and agents/reviewer-glmf.toml are deleted, and agents/retired/reviewer-ml4.toml is moved back to agents/reviewer-ml4.toml. Manual teardown (workspaces/ is gitignored): the trial-telemetry file keeps its historical lines; no deletion required.

Reverting **CP11** reverts every site the CP touches: **(1)** skill §3 rule 3 corroboration key wording (edit b) and divergence-count wording (edit c) revert to "anchors within the step-3 tolerance"; **(2)** the §3 State paragraph loses the adjudication-lines enumeration (edit d); **(3)** the §3 D2 duty paragraph, its timing/HOLD carve-out, consequences (including the one-sentence refuted-disarm pin and the per-refutation inform-only captain line), record format and parse rule, excluded-receipts scope, deviation clause, and rule-10 clarification are deleted (edits e, o; §3 v5); **(4)** the anchor-tolerance paragraph and the inserted canonicalization spec (split/trim/rejoin, pinned whitespace class, S1–S4+S7, regex, disclosures, de-contextualized examples table) are removed (edit f), restoring the pre-CP11 normalization (trim, collapse internal whitespace, case-insensitive, leading `#` prefixes ignored, `>`/`/` segments compared one by one); **(5)** the title-anchor backstop loses the one added raw-anchor sentence and reverts to the pre-CP11 paragraph verbatim (edit g — the v4 predicate machinery was already deleted in v5 and never lands); **(6)** rule 5's markdown and claim lines revert (edit h); **(7)** §4 steps 3–4 lose the D2 ordering sentences and the step-4 dispatch-precondition insertion, including its secrets-security exclusion (edit i); **(8)** §8 step 6 loses the CP11-canonicalization parenthetical (edit j); **(9)** the Synthesis convergence-view bullet loses the D2 clause (edit k); **(10)** the Synthesis telemetry anchor wording reverts (edit l); **(11)** the T-B dispatch template loses the verbatim-heading sentence (edit m); **(12)** rule 3's arming clause loses the refuted-disarm sentence and the valid-receipts-only scope clause (edit o); **(13)** the "6-rule" gloss fixes in `prompts/orchestrator.md`, `skills/design/SKILL.md` step 7, and `skills/plan/SKILL.md` step 6 revert to "apply the manual 6-rule corroboration gate" (design §5). No manual teardown: CP11 adds no files, no log-line types, and no schema fields; historical notes.md adjudication, landing, and hand-audit lines and pre-CP11 panel-trial.jsonl anchor strings remain as historical records (`workspaces/` is gitignored). REVIEW-GATE lines emitted under CP11 keep their as-emitted counts — history is never recomputed. (The skill title's CP number is bumped only when the CP lands, and reverts with it.) Deleted-machinery references (emission-defect record, consumption clauses, total predicate) are absent because that machinery never lands. Mechanical rollback = `git revert` of the CP11 commit sha.

Reverting **CP12** removes the pre-dispatch citation check: the tracked tool `skills/review/assets/check_citations.py` is deleted, **the skill header CP number reverts from (CP12) to its pre-CP12 value ((CP11) if CP11 landed first, else (CP10))**, the §3 State enumeration amendment (citation-check decision lines) is removed, the §4 step 1 sub-step (0a) paragraph is removed, the §8 step 5 citation-check sentence **including its interpreter-unavailable waiver sentence** is removed, and the one-sentence references in `skills/plan/SKILL.md` Phase 3 step 6 and `skills/design/SKILL.md` Phase 3 step 7 are removed, restoring the prior dispatch checkpoint exactly. No gate rule, log-line grammar, receipt schema, or round-dir layout changes are involved, so no teardown of existing round dirs, SESSION markers, REVIEW-GATE lines, or notes.md records is required — notes.md citation-check decision lines remain as historical records. Manual teardown (`workspaces/` is gitignored): none required; `.scratch/citation-check/` copies may be deleted or left — no rule reads them.

Reverting **CP13** reverts every site the CP touches, via the per-chunk revert sequence F → E → D2 → D1 → C → B → A (seven reverts, one per landed chunk commit on `cp13`; reverting the chunk F commit alone is never a CP13 rollback — it inverse-applies only the `prompts/orchestrator.md` paragraph and leaves the other six chunk commits live): the skill header CP number, the §1 AR-1 block and template pointer sentences, the §2 fenced pin block and id-format norm, the §3 State enumeration amendment, the rule-1 and rule-3 amendments, the convergence pass paragraph, the anchor-tolerance granularity guidance, the title-anchor backstop carve-out removal, the §4 step 2 collect-time read-back/validation ordering and receipt-validation grammar, the §4 step 3 convergence-pass invocation, the §8 step 1 `cp=` dispatch-record field, the Synthesis telemetry read-back and convergence-view reference, and the Constraints RELAY-NOTE extension are removed; the review-core rename and the check_citations v1.3 change revert via git (tracked files); overlay-plan reverts to v1 with the §2 pin row and the title-anchor backstop carve-out restored. Precondition (non-destructive): reverts run only from a clean index with unrelated worktree changes stashed and restored afterwards (or as path-scoped reverts limited to the CP13 paths); a conflict aborts the sequence, keeping the last good recovery point. Manual teardown (NOT accomplished by `git revert` — `workspaces/` is gitignored): convergence lines and receipt-validation lines in `workspaces/vibe/notes.md` remain as historical records (CP11/CP12 precedent — history is never recomputed); validator-extended RELAY-NOTE.md content remains historical; no log-grammar, schema, or round-dir teardown (none changed); `workspaces/vibe/panel-trial.jsonl` untouched. **Annotation duty:** at revert time write `revert CP13 sha=<sha>` to notes.md (the final revert commit sha of the completed sequence, written only after the full sequence verifies); post-revert overlay-pin comparisons skip round dirs whose dispatch-record HEAD predates the recorded revert sha; CP13-era receipts recording overlay.version values against reverted pin rows are recorded historical state, never re-written; re-applying CP13 requires an explicit `grandfather CP13 sha=<sha>` notes.md line to re-include specific dirs. Mechanical rollback = the per-chunk revert sequence above.

## 7. Merge precondition

A ticket target may not merge unless the latest gated round dir for
`review-receipts/<target-slug>-code/` (per the steps below) carries exactly
one REVIEW-GATE line reading `verdict=ACCEPT` AND `armed=none`.

1. **Latest gated round dir** = among the round dirs (`n<NNN>/`,
   `n<NNN>-fix/`) of `review-receipts/<target-slug>-code/` with
   `NNN >= SESSION` THAT HAVE a REVIEW-GATE line, the highest numeric NNN;
   at equal NNN, `-fix` sorts above plain. Ungated/Phase-A-only dirs are
   invisible.
2. **Permit** iff that dir has exactly one REVIEW-GATE line IN TOTAL,
   reading `verdict=ACCEPT` AND `armed=none`, AND the artifact carries no
   delta since that round's recorded dispatch HEAD (same dispatch-record
   target-path check as §8 step 1). Any other line count or reading blocks
   (step 3).
3. **Block** — one captain surface line with reason; no fix-loop state
   changes (the recovery dispatch is a fresh plain round, not a fix round):
   - SESSION marker missing for a slug with existing round dirs ⇒ HOLD
     (never improvise), same as gate-time rule 1; a brand-new slug with no
     round dirs takes the no-gated-round path below;
   - no gated round with `NNN >= SESSION` ⇒ also dispatch a code round
     (that dispatch appends its REVIEW-DISPATCH line before its spawn);
   - latest gated verdict NEEDS_WORK/HOLD/ESCALATE;
   - the artifact carries a delta since the latest gated round's dispatch
     record;
   - no dispatch record exists for the latest gated round (HOLD per §8 step 1);
   - latest gated line `armed=fix` (an earlier ACCEPT never carries the
     merge). Recovery: the `armed=fix` block ALSO dispatches a fresh
     PLAIN code review round (new NNN, not a `-fix` dir),
     dispatched ONLY IF the armed `n<NNN>-fix` dir is concluded with no
     delta and no gate line (that dispatch appends its REVIEW-DISPATCH
     line before its spawn); while that dir is in flight the block stands
     with reason `armed=fix-inflight` and NO second round is dispatched.
     Once the plain round gates it is the latest gated dir by step 1 and
     its line carries the merge decision — an outstanding lower-NNN fix
     round never silently loses. If that plain recovery round completes
     Phase-A-only (no delta ⇒ no gate line), the block persists as reason
     `armed=fix-undischarged` with the armed dir named, and only captain
     direction discharges it (no gate-semantics change);
   - more than one REVIEW-GATE line for the latest gated dir.
4. No new persistent state beyond the one-line notes.md dispatch
   record per round (§8 step 1); no new log line types; no git hooks; no
   retroactive review.

This adds no new persistent state
beyond the one-line notes.md dispatch record per round (§8 step 1) — the
check reads existing round dirs, the SESSION marker, REVIEW-GATE lines,
the notes.md dispatch record (§8 step 1), and git state only; there are
no git hooks and no retroactive review of already-merged tickets.

## 8. Phase completion and loop contract

The review loop serves phase transitions (design -> plan -> code -> merge). A
phase ends only by completion or by an orchestrator loop judgment surfaced
per step 3 — never silently.

1. **Completion test.** Phase P of target <t> (round dirs under
   `review-receipts/<t>-<P>/`, P one of `design`, `plan`, `code`) is
   **COMPLETE** iff the latest gated round dir of that slug — computed exactly
   per §7 steps 1-3 (round dirs with `NNN >= SESSION` that have a REVIEW-GATE
   line; highest numeric NNN, `-fix` above plain at equal NNN; ungated and
   Phase-A-only dirs invisible; SESSION missing for a slug with existing round
   dirs => HOLD, never improvise) — carries exactly one REVIEW-GATE line
   reading `verdict=ACCEPT` AND `armed=none`, AND the artifact carries
   no delta since that round's recorded dispatch HEAD. At dispatch time
   the orchestrator records one notes.md line
   `dispatch HEAD <sha> fingerprint <h> paths <p1,p2,...> for <slug> <round> cp=<CPNN>`
   for EVERY round, where <sha> is the HEAD at dispatch, <p1,p2,...> are
   the reviewed target paths, and <h> is the sha256 of the output of
   `find <paths> -type f -print0 | sort -z | xargs -0 sha256sum` — a
   content fingerprint of every file under the target paths
   (tracked, untracked, and ignored alike, names and contents). `cp=<CPNN>` is placed immediately after the round token and before any trailing prose (live records carry trailing parenthetical prose after the round token, so the position is pinned relative to the round token, not as a final field); the REVIEW-DISPATCH log line is unchanged. No delta
   means recomputing that fingerprint at check time over the same recorded
   paths yields the recorded <h> — changes outside the target paths do not
   affect it. Where a round has multiple dispatch records (rule-1 respawn),
   the check uses the EARLIEST dispatch record for that round; if no
   dispatch record exists for the latest gated round (rounds dispatched
   before this rule), the completion test is HOLD — never improvise.
   This post-gate modification check is
   distinct from rule 2's input-freshness bypass, which compares HEAD
   equality and a clean status at re-review time. A phase is COMPLETE only
   if the reviewed artifact is unchanged since its gating ACCEPT round. For
   the code phase the §8 step 1 completion test and the §7 permit test
   are the same test — one REVIEW-GATE line reading `verdict=ACCEPT` AND
   `armed=none` plus the unchanged-artifact clause; code -> merge stays
   governed by §7 alone (step 2).
2. **Transition gate.** The orchestrator may dispatch a downstream phase
   (plan after design, code after plan) only when the upstream phase is
   COMPLETE, or when a captain-recorded accept-with-documented-residual
   stands in notes.md; code -> merge stays governed by §7 alone.
   Accept-with-documented-residual is a captain-direction concept recorded
   in notes.md: the captain may accept a phase with named residual findings,
   which are carried as an inherited constraint into the downstream artifact.
   **Pre-authorization covers only clean transitions:** an earlier
   instruction to proceed authorizes the dispatch only if the upstream phase
   is COMPLETE at dispatch time. A downstream dispatch attempted against a
   non-COMPLETE upstream phase with no captain-recorded
   accept-with-documented-residual standing in notes.md is refused and
   surfaced to the captain as a protocol violation (one line).
3. **Loop contract.** The orchestrator runs review rounds on a slug until it
   JUDGES the review done — continuing, stopping, or
   changing the revision approach are orchestrator judgments, not captain
   decisions. The orchestrator stops and surfaces to the captain ONLY on:
   ESCALATE (secrets relay per §3, plus the rule-2 Phase-A-only escalation
   and the rule-3 and rule-4 immediate escalations), HOLD (quorum failure
   or any other mandated HOLD — missing SESSION, missing dispatch record,
   pre-dispatch missing dir), the step-4 non-convergence judgment, or
   genuine undecidability (it cannot determine a continuation or
   termination it may make unilaterally). Every
   loop decision (continue / stop / approach-change) is recorded as ONE line
   in notes.md —
   durable across context compaction — and surfaced as ONE captain line per
   round; the captain may interject at any line.
4. **Soft stop-and-think.** At 2 session fix-rounds on a slug (a session
   fix-round = a `-fix` round dir with NNN >= SESSION on this slug), and
   again every 2 further fix-rounds, the orchestrator performs ONE mandatory
   self-assessment — are the new findings revision-introduced or fundamental?
   is the loop manufacturing findings? — recorded in notes.md and surfaced as
   one captain line. If the assessment judges non-convergence (the loop is
   manufacturing findings), the orchestrator surfaces to the captain with
   that judgment (one line plus notes.md record). Otherwise judgment resumes
   freely: no fixed option set, no persistent stop, no captain decision
   required.
5. **Revision authorship.** Every artifact revision, in-loop or off-loop, is
   authored by the phase's authoring agent (planner for plan artifacts,
   designer for design artifacts, executor by default) via a fix brief naming
   the findings AND the interlinked invariants they cascade into (counts,
   citations, step numbering, verbatim quotes); the artifact is RE-DERIVED,
   not patched. Every revised artifact re-enters review as a gated round
   (Phase-B sweep, never Phase-A-only) before its phase can complete.
   For markdown artifact types (`design`, `plan`, `prose`) — not `code` or `claim` — the fix brief must carry the pre-dispatch citation-check output (§4 step 1 sub-step 0a) verbatim: flagged entries as required fixes, advisory entries as adjudication input; the re-derived artifact re-enters review only after an exit-0 or adjudicated-clean check run.
   If the designated interpreter is unavailable, the check is waived rather than failed: the re-derived artifact re-enters review without a check run, recorded via the exit=unavailable decision line (§4 step 1 sub-step (0a)).
6. **Churn judgment input.** If each round's significant findings
   (corroborated or uncorroborated blockers, and
   warnings the orchestrator judges significant, stating the criterion in
   the notes.md record) are NEW defects introduced by the revision itself
   rather than survivors of prior rounds — NEW per rule-5 matching (which inherits the CP11 canonicalization),
   extended to blockers — the orchestrator
   stops re-issuing same-brief fix rounds and instead re-derives the
   artifact off-loop from the invariants the recurring findings cascade
   into (step 5), then re-enters a gated round.

## Synthesis

After each gate, return one convergence view:

- target, intent, artifact type, round id, panelists spawned
- corroborated blockers (path, defect_class, anchors, which judges concurred)
- ESCALATE-class secrets findings (reported to captain)
- what this adds / what this replaces (or "nothing added") — never dropped,
  same standing as the ESCALATE-class secrets bullet
- divergent / single-judge findings, which judge raised each, and the
  orchestrator's adjudication outcome for each conflict and for each non-corroborated blocker per the rule-3 D2 duty (evidence,
  decision, rationale recorded in notes.md), plus the §3 convergence pass's judgments for the groups it examined (same-/distinct-substance/unsure, with evidence and rationale recorded in notes.md convergence lines)
- style/readability findings (recorded, non-gating, cap 5)
- round verdict (ACCEPT / NEEDS_WORK) and, on failure, the fix + re-dispatch plan
- whether another round is warranted, per the orchestrator's loop judgment (§8 step 3)

In addition, the orchestrator appends the following fixed-format lines to
`workspaces/vibe/review-gate.log` (session-scoped, orchestrator-appended
only — `logs/vibe.log` is a runtime warning log and is never grepped or
edited for this):

- `REVIEW-DISPATCH` — one per dispatch, every dispatch emits exactly one:
  `REVIEW-DISPATCH: target=<slug> round_dir=<nNNN[-fix]> phase=<sweep|resolution|sweep-only> core=REVIEW-CORE-v1.4 classes=defect-classes-v1 overlay=<name> dir_precreated=true`
- `REVIEW-GATE` — exactly one per gate evaluation over an EXISTING round
  dir, HOLD outcomes included; Phase-A-only dirs emit no REVIEW-GATE line;
  the per-target REVIEW-GATE count equals the gated round dirs:
  `REVIEW-GATE: target=<slug> round_dir=<nNNN[-fix]> n_collected=<k> n_valid=<j> verdict=<ACCEPT|NEEDS_WORK|HOLD|ESCALATE> corroborated_blockers=<n> uncorroborated_blockers=<m> classification_divergences=<d> armed=<fix|none> cap_used=<i>/2 relays=<r> escalations=<e>`
  Field note: `cap_used=<i>/2` — informational count of session `-fix` round
  dirs on this slug; carries no normative force (the former fix-round cap is
  retired); i may exceed 2.
- `REVIEW-HOLD` — one per pre-dispatch missing-dir HOLD, excluded from the
  REVIEW-GATE count identity:
  `REVIEW-HOLD: target=<slug> round_dir=<nNNN[-fix]> reason=<missing-dir> mkdir_verified=<true|false> rearmed=<nNNN> core=REVIEW-CORE-v1.4`
- Log-line grammar is closed: each log line ends at the final field shown
  (REVIEW-GATE ends at `escalations=<e>`); no additional fields, no
  parenthetical or contextual annotations after any value, no extra line
  types; finding detail, warning lists, and phase markers go to notes.md and
  captain surface lines, never into the log line; verification greps match
  exact substrings, so inserted text between fields breaks them.

Every REVIEW-DISPATCH line is appended before the spawn it describes; every
gate evaluation over an existing round dir appends exactly one REVIEW-GATE
line; every pre-dispatch missing-dir HOLD appends one REVIEW-HOLD line. Any
deviation from the append-before-spawn ordering — a REVIEW-DISPATCH line
observed after the spawn it describes — is surfaced as a deviation in the
synthesis.

**Panel trial telemetry (non-normative).** During the 5-judge trial the orchestrator appends exactly one JSON line to `workspaces/vibe/panel-trial.jsonl` immediately after each REVIEW-GATE line append (HOLD included; Phase-A-only dirs emit none). **Read-back (CP13):** after each REVIEW-GATE append, scan the last 5 lines of `workspaces/vibe/panel-trial.jsonl` for a record whose slug AND round_dir both equal this round's; if absent because the tail holds no record for this round_dir, record kind=missing; if absent because the tail holds a record whose round_dir matches but slug differs, record kind=mismatch; in both cases append the missing telemetry line once, and record the deviation in notes.md as `telemetry read-back deviation: slug=<slug> round_dir=<nNNN[-fix]> kind=<missing|mismatch>`. The read-back assumes a single writer per session (the orchestrator) and is idempotent under an interleaved append — no duplicate line is written. The file is trial-scoped, non-normative, and read by no gate rule; a missing or unwritable file never affects any verdict. An append failure also appends one failure-only line to `workspaces/vibe/notes.md` (`trial append failure: round_dir=<nNNN[-fix]> kind=<gate|telemetry>`), counted at aggregation before totals are compared. Judge identity in the record comes from the orchestrator's spawn record (config_name → receipt path for that round), never from the receipt's self-reported `reviewer` field. At trial end (captain decision): one aggregation pass over the file, one summary block appended to `workspaces/vibe/notes.md`, then the file is deleted and this paragraph removed (trial-end teardown on captain decision; the section-6 rollback paragraphs govern CP reverts only, not trial end). Each record appended during the 5-judge trial has exactly the top-level fields "slug" (target slug), "round_dir", "receipts" (an object mapping each of the five judge tokens glm/ds/m5f/nano/glmf to its receipt path, taken from the orchestrator's spawn record), and "findings" (an array of objects with fields judge, id, path, defect_class, anchor, blocking, concur, concur_blocking); "anchor" is the CP11 canonical form of the finding's anchor — **the canonical segment list, serialized for display as the segments joined with their original separator characters** — or the line number / `GLOBAL` for line-anchored findings — never the raw receipt object. **One comparison object is pinned: the canonical segment list.** Rule-3 corroboration, rule-5 NEW matching, and divergence counting compare canonical segment lists element-wise with separator identity not compared (section 3); **matching is NOT string equality** — two anchors whose serialized strings differ (e.g. `a/b` vs `a>b`) can still match, and the serialization is a display form only. The same canonical segment lists underlie rule-3 corroboration, rule-5 NEW matching, divergence counting, and this telemetry field, **with one named exception: the title-anchor backstop, which is evaluated on the RAW anchor before canonicalization (canonicalization never applies to title-anchored findings)**; cross-reference-id findings carry concur=1 and concur_blocking=1 and never corroborate; no other top-level fields. Records appended before CP10 in the same trial-scoped file map the earlier four judge tokens glm/ml4/ds/m5f and are aggregated as historical lines. Records appended before CP11 carry their as-emitted anchor strings and are aggregated as historical lines (same treatment as the pre-CP10 four-judge-token records).

## Constraints

- Panelists perform **NO writes** (no file-write capability — a hard ceiling
  deny that holds under auto-approve); review output travels only via the
  fenced `review-v1.1` JSON receipt emitted in-band in the panelist's final
  message.
- The orchestrator never authors or edits receipt bytes; it extracts the
  fenced `review-v1.1` JSON from each panelist's final message and persists it
  byte-identical to the dispatched receipt path, and adds one `RELAY-NOTE.md`
  per round dir recording the slug, the round dir, and that persistence was
  byte-identical from the panelists' fenced emissions — never a `.json`
  sibling, so it is never collected as a receipt. The same per-round-dir `RELAY-NOTE.md` also records validator emission-defect records (id-format, overlay-pin, style-cap) with their receipt-validation line references; the mandate is unchanged — one `RELAY-NOTE.md` per round dir, never a `.json` sibling, never collected as a receipt.
- Absent or malformed fenced output ⇒ the normal rule-1 respawn → exclusion →
  HOLD path (unchanged).
- Documented residual: reviewer `bash` remains available and shell redirection
  is not blocked at the profile layer — behavioral only, documented, not
  enforced; do not use it to write files.
- One dispatch per panelist per PHASE; do not re-spawn a panelist mid-phase —
  except that a panel slot silently evicted by the harness's live-child limit
  **is respawned fresh** (REVIEW-CORE v1.4 rule 20). Never keep idle
  non-review children alive while a panel is live (REVIEW-CORE v1.4 rule 20).
- The panel size is 5 spawns per round; the harness enforces its own
  live-child limit (silently closing the longest-finished idle child; respawn
  evicted panel slots fresh, wait-and-retry once on a blocked spawn then
  report). New skills/profiles need a session restart to register.
- Dispatches never contain `mkdir` language and never instruct a panelist to
  create any directory — the round dir is always pre-created and verified
  orchestrator-side (§4 step 1).
- If a panelist fails to produce a valid receipt, record it as a quorum
  reduction in the gate — do not silently substitute another subagent.
- Do not use `ask_user_question` for review topics — discuss inline in the
  conversation.
