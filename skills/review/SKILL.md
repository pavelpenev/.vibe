---
name: review
description: "Review designs, plans, code, and docs with the 3-model parallel review panel: spawn reviewer-ds, reviewer-m5f, and reviewer-nano concurrently per round, collect one review-v1.1 receipt per judge, apply the manual corroboration gate, and iterate bounded fix/re-review cycles with merged re-review receipts (template T-F) and terminal accept-with-residuals rounds. Verification rounds use verify-executor with verify-receipt-v1 or verify-receipt-v2 per the CP20 boundary. CP history: see `skills/review/assets/rollback-log.md`."
user-invocable: true
allowed-tools:
  - read_file
  - write_file
  - edit
  - bash
  - agents_spawn
  - skill
---

# Review — 3-model parallel review panel (CP20)

Review is an orchestrator procedure that expands the review steps of the system
prompt (design review, plan review, per-chunk verification, final review). It
replaces the old 2-agent tandem (domain reviewer + empirical-reviewer) with a
**3-model parallel panel**: three independent judge profiles review the same
artifact concurrently, each emitting one fenced `review-v1.1` JSON receipt, and
the orchestrator — not any aggregator code — applies a manual corroboration
gate to decide the round verdict. Reviewers are strictly read-only with no
write capability (a hard ceiling deny that holds under auto-approve); the
orchestrator persists each receipt byte-identical from the in-band fenced
emission and owns dispatch, gate, synthesis, and the fix/re-review loop.

## Panel profiles

The panel is three agent profiles identical except in judge name and
`active_model` only (no per-judge write allowlist exists anymore), plus
one verifier profile:

| Profile | Model | Role |
|---|---|---|
| `reviewer-ds` | `deepseek-v4-1-flash-1017` | panelist (judge ds) |
| `reviewer-m5f` | `mistral-5-0-flash` | panelist (judge m5f) |
| `reviewer-nano` | `mistral-5-0-nano` | panelist (judge nano) |
| `verify-executor` | `mistral-5-0-nano` | verification rounds only |

Profiles live in `~/.vibe/agents/reviewer-ds.toml`,
`~/.vibe/agents/reviewer-m5f.toml`, `~/.vibe/agents/reviewer-nano.toml`, and
`~/.vibe/agents/verify-executor.toml`. Each panelist embeds REVIEW-CORE v1.4
verbatim (`skills/review/assets/review-core-v1.4.md`) and is strictly
read-only with no write capability (a hard ceiling deny that holds under
auto-approve), and non-interactive.

**Harness rules.**

- The panel size is **3** — dispatch all three panelists in one parallel
  block. The harness enforces its own live-child limit: when exceeded it
  silently closes the longest-finished idle child. If a panel slot is evicted
  this way, **respawn** it fresh per REVIEW-CORE v1.4 rule 20; if a spawn is
  blocked, wait and retry once, then report to the captain.
- New skills or agent profiles require a **session restart to register**; if a
  spawn fails with "unknown profile/skill", restart the session before retrying.
- No CP clause is ever added to the frontmatter `description:`. Forward rule
  (no hook exists): the orchestrator runs the description char-count check
  (≤1024 chars) itself before each commit that touches the frontmatter; if the
  description exceeds 1024 chars the commit is refused and the description is
  shortened before retrying.

## 1. Panel dispatch

Every review round dispatches all three panelists in parallel — 3 spawns,
one per profile, in a single parallel block:

```text
// Harness signature: agents.spawn({ name, config_name, message }) — name must be unique per spawn
agents.spawn({ name: "<slug>-n<NNN>[-fix]-reviewer-ds", config_name: "reviewer-ds", message: "..." })
agents.spawn({ name: "<slug>-n<NNN>[-fix]-reviewer-m5f", config_name: "reviewer-m5f", message: "..." })
agents.spawn({ name: "<slug>-n<NNN>[-fix]-reviewer-nano", config_name: "reviewer-nano", message: "..." })
```

Spawn names embed the slug — `<slug>-n<NNN>[-fix]-reviewer-<judge>` (verify-executor: `<slug>-n<NNN>-verify`) — with the slug sanitized to one path segment (characters outside `[A-Za-z0-9._-]` are replaced with `-`), fixing session-global name collisions at project pivot.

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
- **merged re-review declaration** — a fix-round re-review is dispatched as
  one phase per judge (template T-F), never two;
- **version pins** — every dispatch names **REVIEW-CORE v1.4** and
  **defect-classes-v1** explicitly.

Ordering and bans (all rounds). The unchanged-input branch is evaluated FIRST:
if HEAD equals the prior round's HEAD AND `git status --porcelain`
is empty for the target paths, the round is a **resolution-only round** —
template T-F with the STEP 1 sweep clause replaced by the resolution-only
notice; receipts persist as `reviewer-<judge>.json` carrying `resolved:`
lines; no REVIEW-GATE line is emitted; the receipts are excluded from
rule-1 collection and from the rule-4 prior set per the rule-4 prior-set
sentence (§3), serving D1c only; the verdict is ACCEPT iff D1c confirms
every prior corroborated blocker resolved, else escalate per E2. No dispatch
ever contains "judge whether corroborated" — corroboration is exclusively
the orchestrator's gate job. Dispatches never instruct a panelist to create
any directory.

Dispatch template — one template for all rounds (first rounds use T-F with
the STEP 2 block omitted):

Template T-F (merged round receipt; first rounds omit the STEP 2 block;
resolution-only rounds replace STEP 1 with "resolution check only — unchanged
input: HEAD equals the prior round's HEAD and the working tree is clean for the
target paths; no new-defect sweep"):

```text
agents.spawn({ name: "<slug>-n<NNN>[-fix]-reviewer-ds", config_name: "reviewer-ds", message: "Review round <N>, artifact_type: <design|plan|code|prose|claim>. REVIEW-CORE v1.4 and defect-classes-v1 apply. Load the overlay skill `overlay-<type>` via the skill tool. Target: <files/diff/range>. Intent: <goal>. HEAD: <sha>. STEP 1 — blind sweep FIRST: review the current artifact at HEAD as a first-round review, before using anything in STEP 2; quote every section anchor verbatim from the artifact's own heading text — copy the heading line including its numbering, punctuation, and casing; do not rephrase or reformat it. Apply anchor-rules block AR-1 (reproduced verbatim in this dispatch immediately after this sentence). STEP 2 — resolution check (fix-round re-reviews only): your OWN prior finding ids from prior round dir <abs-prior-round-dir>, as a bare list: <id>, <id>; the fix chunk's claimed status per id: <id>: claimed-resolved | not-claimed. Read your OWN prior receipt from that dir and verify each claim against the current tree at HEAD <sha>. For each prior id you judge UNRESOLVED, re-file it as a finding in the findings array (fresh class and anchor at current HEAD, blocking flag per your judgment). For each prior id you judge RESOLVED, do not re-file it; list it in the receipt notes field on one line exactly as: resolved: <id>[, <id>...]. An id both re-filed and listed as resolved is a contradiction — treat it as unresolved. Include NO path, line, class, rationale, or quotes from the prior round beyond the bare ids and claimed status above; include NO other judge's ids. Never read any other round's receipts; never read other judges' receipts; never re-file a prior finding verbatim. Emit exactly one fenced review-v1.1 JSON receipt in-band — the orchestrator persists it byte-identical to <abs-pre-created-round-dir>/reviewer-<judge>.json." })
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

(repeat the template with `reviewer-ds` / `reviewer-m5f` / `reviewer-nano` and their
receipt filenames)

Template T-F optional STEP 3 block (CP16) — optional, included iff the slug has undischarged standing findings at dispatch time, omitted from resolution-only dispatches, each finding passed to its filing judge's dispatch only, appended to that judge's spawn message after the STEP 2 block: "STEP 3 — standing-finding re-test: the following finding ids from prior round dirs are undischarged standing blockers on this slug: <round-dir-qualified id>, <id>... Re-test each against the current artifact at HEAD <sha> (read the cited location in your own prior receipt from the named round dir). If you judge the claim still present, re-file it as a fresh finding (fresh id, fresh class and anchor at current HEAD, blocking per your judgment). If you judge it no longer present, do not re-file it; list it in the receipt notes field on one line exactly as: resolved: <id>[, <id>...]. An id both re-filed and listed as resolved is a contradiction — treat it as still present. Include NO path, line, class, rationale, or quotes from the prior round beyond the bare ids."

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
   `<vibe-root>/workspaces/<project>/review-receipts/<target-slug>/n<NNN>/reviewer-<judge>.json`
   (absolute path, e.g. `<vibe-root>/workspaces/<project>/review-receipts/<target-slug>/n<NNN>/{reviewer-ds,reviewer-m5f,reviewer-nano}.json`).
   The destination covers both `n<NNN>/` and `n<NNN>-fix/` — `-fix` dirs hold
   the re-review receipts of the fix round they belong to; the receipt path is
   `reviewer-<judge>.json` in `n<NNN>/` or `n<NNN>-fix/` only. Fix-round
   re-review receipts carry the `resolved:` line in `notes` per template T-F
   (§1).
   Persistence mechanism (CP20): the orchestrator stages the panelist's
   fenced block verbatim via `write_file` to the gitignored scratch path
   `workspaces/<project>/.scratch/emissions/<slug>-n<NNN>-<judge>.md` and
   invokes `python3 skills/review/assets/persist_receipt.py persist
   <emission-file> <round-dir> <judge-token>`, which extracts the fenced
   bytes and writes them verbatim to the round-dir receipt path; the
   byte-identical-from-fenced-emission requirement stands unchanged.
   Panelists never write anywhere — review output travels only via the fenced
   receipt.

## 3. Manual corroboration gate — rules 1-4 (orchestrator-executed, no aggregator code)

There is deliberately **no aggregator code**: the orchestrator executes
rules 1-4 verbatim on the collected receipts.

### State (receipts are the state)

Receipts are the only normative loop state.
Exception: notes.md transition and decision records and round-dir RELAY-NOTE persist lines — the accept-with-documented-residual record (§8 step 2), the residual-accept record (§8 step 7), loop-decision lines (§8 step 3), dispatch records (§8 step 1), adjudication lines (§3 rule 3, duty D2 and duty D3 (CP16)), divergence-aggregate lines (§3 rule 3), captain-direction lines (§8 step 7, enum extended with kind `finding-discharged` (CP16), with `branch-cleanup-authorized` / `gate-duplicate-resolved` (CP19), and with the `revisit=` token mandate inside `kind=further-round-directed` `detail=` (CP20)), deviation lines (§4 step 2; kinds `receipt-content-not-emission`, `record-mutated`, `skill-file-read` (non-exempt reads only), `cp-rollback`), the polish verification records (`polish-check` lines per the §5 polish verification paths and polish-scoped verify-receipts (v1 or v2 per the CP20 boundary)), the duplicate-line adjudication records (`gate-duplicate` lines and `kind=gate-duplicate-resolved` captain-direction lines per §7 step 2), and the RELAY-NOTE `persist` line kind (`persist judge=<token> sha256=<h|-> compare=<match|mismatch> source=fenced-emission`, appended per persistence to the round dir's RELAY-NOTE.md by `skills/review/assets/persist_receipt.py`) — are normative for phase transitions and loop decisions; the polish verification records are additionally normative for the §7 step 2 / §8 step 1 polish exemption tests, and the duplicate-line adjudication records for the §7 step 2 / §7 step 3 / §8 step 1 REVIEW-GATE count tests; citation-check decision lines for exit ≠ 0 (§4 step 1 sub-step 0a) are normative for the dispatch precondition they record; verify-precondition decision lines (§5) are normative for the verify-dispatch precondition they record; receipt `resolved:` lines carry two normative consumers — D1c and CP16 standing-finding discharge (§7 step 2a) — with attribution by id population, not by list membership: a `resolved:` listing is consumed by D1c iff the id is a prior corroborated blocker id, and by CP16 step 2a iff the id is an undischarged standing finding; the populations are disjoint (corroborated blockers are never in-scope for step 2a), so each listing has exactly one consumer; an id in neither population is an emission defect; STEP 2 vs STEP 3 membership carries no consumer attribution (CP16 ids share STEP 2 lists with D1c ids); receipts remain the only normative REVIEW state. Divergence-aggregate lines are normative inputs to the §8 step 3 loop judgment, the §8 step 6 churn judgment, and fix-brief scoping; deviation lines record protocol deviations; neither alters gate counts, verdicts, or rule-4 arming. Rounds live in
`review-receipts/<target-slug>/n<NNN>/` (`reviewer-*.json` inside), where
`NNN` is one monotonic numeric counter per target, shared by review rounds
and fix rounds (fix rounds carry a `-fix` suffix: `n<NNN>-fix`); `NNN` is
compared numerically, never lexically. The one persistent session marker is
`review-receipts/<target-slug>/SESSION`, holding the session's first `NNN`,
written by the orchestrator as its first act. A receipt is **fresh** iff its
round dir's `NNN >= SESSION`; `NNN < SESSION` is **stale**. `gate.json` is
dropped as normative loop state (an optional free-form audit note may still
be written). Transition: v2 introduces this layout; existing flat round-id
dirs are out of scope — no migration. Cross-references inside this skill use section anchors, never line numbers (line numbers drift on every edit). Exemption: historical as-emitted citations — e.g. the `workspaces/vibe/review-gate.log:106` citation in the gate-line emission rule below — are exempt from this rule; they quote history verbatim and are never converted, mirroring the rollback-log header note (`skills/review/assets/rollback-log.md`).

**SESSION marker spec.** Writer: the orchestrator via `write_file`, exactly
once PER SESSION per target-slug, as the session's first act on that slug
(a later session rewrites it; a continuing session never touches it; never
mid-loop). Value: `001` if no round dirs exist under the slug, else
max(NNN over all `n*`/`n*-fix` dirs) + 1; max+1 > 999 ⇒ HOLD. Format: ASCII
zero-padded 3 digits, no trailing newline. Missing SESSION at gate time for a
slug with existing round dirs ⇒ HOLD (never improvise). Resume: max+1
marks all pre-session receipts stale. **Allocation rule (fresh plain
rounds):** the next NNN = the smallest integer > every NNN in any existing
`n*`/`n*-fix` dir AND >= SESSION; an armed fix round instead reuses its
parent round's NNN with the `-fix` suffix (n001 → n001-fix, per §4 step
1(a)); the first round of a session uses NNN = SESSION (do not conflate
with the SESSION value rule). A **round dir** is `n<NNN>` OR `n<NNN>-fix`,
so the rule-1 collection covers fix-round re-reviews. **Historical `-res`
files:** pre-CP14 `reviewer-<judge>-res.json` advisory receipts are inert —
collection is by exact filename and round-dir phase key, so they are never
collected.

1. **Validity (ordered tests).** Collect the 3 receipts from
   `workspaces/<project>/review-receipts/<target-slug>/n<NNN>/{reviewer-ds,reviewer-m5f,reviewer-nano}.json`
   only. Index all `kind: "DEFECT"` findings across all collected
   receipts (valid and excluded alike) by `(normalized path, defect_class)`,
   where the **normalized path** strips the repo-root prefix and any leading
   `./`, converts backslashes to slashes, and is otherwise case-sensitive
   (`GLOBAL` matches only `GLOBAL`). A receipt is valid iff it
   parses as `review-v1.1` (required fields present with correct types per
   the frozen schema asset `skills/review/assets/review-receipt-schema-v1.1.md`
   are part of parsing — a clarification, outcomes preserved), is verdict-consistent under REVIEW-CORE v1.4
   rule 10 (`NEEDS_WORK` iff >= 1 `blocking: true` finding; `ACCEPT` iff 0
   blocking findings), and its round dir's `NNN >= SESSION`. The orchestrator
   consumes the emission-validation results (the RELAY-NOTE validation
   section) at collect time as record-consumption-for-inform — the orchestrator
   reads the lines when collecting; this is not a gate-time precondition
   (§4 step 2's no-gate-time-precondition clause governs) and the tests below
   remain the normative gate; id-format and overlay-pin defects are RELAY-NOTE
   emission defects only, never automatic exclusion. A receipt not produced
   by the persistence helper (`skills/review/assets/persist_receipt.py`)
   from the in-band fenced emission — nor persisted via the AGENTS.md
   `## Degraded mode` write_file fallback (exact fenced-extraction bytes +
   read-back byte-compare, when python3 is unavailable) — is treated as
   missing for rule 1 and recorded as a notes.md deviation line with
   `kind=receipt-content-not-emission` — reconstruction of receipt content
   from a compaction summary is a named instance of this deviation. The tests
   are ordered: **staleness is tested FIRST, from the round dir's `NNN` alone**,
   and wins over the other two.
   - **Stale** (`NNN < SESSION`): exclude immediately, **no respawn** — a
     respawn into the same dir cannot change the dir's `NNN`. If this drops
     `n_valid` below 2, rule 2 HOLDs the round.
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
   only; only rule 2's quorum HOLDs the round. **CP16 pointer (rule-1 surface timing):** fresh-round excluded-receipt surface lines are emitted post-D3 as the D3 aggregate line; stale receipts keep the collect-time per-finding line.
2. **Quorum.** `n_valid < 2` => **HOLD** for the captain.
   A quorum HOLD surfaces exactly one captain line: `HOLD — quorum: n_valid=<k>/3 valid sweep receipts (< 2 required); round not gated, no verdict improvised. Rule-1 respawn leg exhausted or inapplicable; options: re-dispatch a fresh round, captain direction, or abandon.` A 1-valid round is never improvised into an ACCEPT/NEEDS_WORK gate.
   **Unchanged-input bypass:** if HEAD equals the prior round's HEAD AND
   `git status --porcelain` is empty for the target paths, the round is a
   **resolution-only round** — rules 1-4 do not run and no REVIEW-GATE line
   is emitted for that dir; the verdict is ACCEPT only if every prior
   corroborated blocker is confirmed resolved by all originally concurring
   judges' resolution-only receipts (D1c), else escalate per E2 with no
   verdict. Any non-empty
   working-tree delta at the same HEAD is a normal delta round.
3. **Fail, arming, escalation.** A round **fails** (NEEDS_WORK) iff a **corroborated
   blocker** exists among the collected receipts: at least **min(2, n_valid)** valid sweep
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
   finding. **Self-prefix strip (CP13):** before the cross-reference test, an id that begins with the emitting receipt's own judge token followed by a non-alphanumeric delimiter is stripped of that prefix (ds:F1 in a reviewer-ds receipt is tested as F1); the unstripped id is what the receipt records and what the validator format-checks. A cross-reference id is written round-dir-qualified as `<round-dir>/<judge>:<id>` (e.g. `n003-fix/ds:F4`); wherever a `<judge>:<id>` member token is parsed — a D2 adjudication entry's member list included — the member is parsed at the first known-judge-token prefix (so `n003-fix/ds:F4` parses as judge `ds`, id `F4`). **`GLOBAL` discriminator (CP13):** `GLOBAL`-anchored findings never form a corroboration group with each other — each is treated as a single-judge finding (surface + D2 adjudication per finding). **Classification divergence:** a DEFECT paired with a different
   kind OR a different `defect_class` at the same normalized path+anchor
   (within tolerance) in another valid receipt does NOT corroborate and NEVER counts toward
   `corroborated_blockers`; the divergence count is recomputed
   deterministically from the receipts — one classification divergence per
   unordered pair of findings from DISTINCT valid receipts whose normalized
   paths are equal, anchors matching under the step-3 tolerance, with markdown section anchors compared after the CP11 canonicalization (line anchors unchanged), at least one
   member is `kind: "DEFECT"`, and the pair's kind or `defect_class`
   differ. **Conflict adjudication (orchestrator duty):** every
   classification divergence, every divergent blocking-flag group, and
   any other direct contradiction between valid receipts the orchestrator
   detects (e.g. contradictory claims about the same anchor with equal
   classifications) that touches a `blocking: true` finding is a reviewer conflict that the ORCHESTRATOR must investigate and adjudicate itself — never surfaced to the captain as options. Divergences with no `blocking: true` member get no per-pair direct read — one aggregate line per round instead, recorded in notes.md: `divergence-aggregate <slug>/<round-dir> count=<n> note=<free text>` (`count` = divergences with no blocking member; a divergence touching a `blocking: true` finding can never be aggregated). **Substantive-agreement note (CP18, inform-only):** when the orchestrator's direct read finds substantive multi-judge agreement on the same underlying issue that mechanical grouping scored as divergences or as single-judge findings (anchor scatter beyond the step-3 tolerance, kind or class differences), it records that agreement in the round's divergence-aggregate line `note=`, naming the finding ids — emitting the line with `count=0` when no mechanical divergence exists. Inform-only: it never alters gate counts, verdicts, corroboration, or arming; it serves the §8 step 3 loop judgment, the §8 step 6 churn judgment, and fix-brief scoping like any divergence-aggregate line. Investigation: read the cited artifact locations and the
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
   adjudication never rewrites gate-line grammar. **Prior-blocker duty (D1c):** every originally concurring judge's re-review receipt must confirm each prior corroborated blocker resolved by listing its id on that receipt's `resolved:` line. A judge that instead **re-files** the id as a finding — blocking or non-blocking — has judged it unresolved ⇒ **escalate per E2 immediately**. A judge whose receipt neither lists nor re-files the id is **unknown**; unknown after one respawn ⇒ **escalate per E2**. A re-filed prior corroborated blocker is never silently downgraded: the re-file itself is the escalation trigger, and E2 and normal gating both apply to it (E2 is the fail-closed interlock for this class specifically). Resolution-only rounds are included — their receipts carry the same `resolved:` line. Unresolved prior corroborated *non-blocking* findings (warnings) get one surface line each, no escalation. The v1 gate's second
   verdict-mapping clause is **dropped entirely**. A `blocking: true` finding
   that is NOT a corroborated blocker (single-judge, or a corroborated group
   with divergent blocking flags) does not fail the round: it surfaces to
   the captain (one line) AND arms one fix round, like a new warning,
   iff its duty-D2 adjudication is `confirmed` (`inconclusive` does not arm
   — it becomes a standing blocker under §7 step 2a; `refuted` drops),
   unless the round is terminal (§8 step 7) — then it becomes a documented
   residual and does not arm; a
   divergent blocking-flag group is adjudicated per the conflict-
   adjudication duty above and reported in the same single captain line. **A `refuted` D2 adjudication does not arm — decided within the gate evaluation, before the REVIEW-GATE line is appended.** This arming clause applies to valid sweep receipts only: blocking findings in excluded or stale receipts surface only (rule 1: one captain surface line only) and never arm. A round whose only blocking finding is uncorroborated is ACCEPT with that finding surfaced and one fix round armed iff its D2 adjudication is `confirmed` (an `inconclusive` adjudication leaves the round ACCEPT and unarmed — the finding a standing blocker under §7 step 2a), unless the round is terminal (§8 step 7) — then D2-confirmed/inconclusive uncorroborated blockers become documented residuals and do not arm. An ACCEPT round with an armed fix round is presented to the captain immediately; the fix round runs alongside — a corroborated blocker in that fix-round re-review **escalates immediately** per E3.
**Pre-arm adjudication duty (D2, CP11):** every `blocking: true` finding in a VALID sweep receipt that is NOT a corroborated blocker — single-judge blockers and members of divergent blocking-flag groups alike, **excluding `secrets-security` findings** (ESCALATE-class, relayed verbatim per the Secrets paragraph, never adjudicated) — must be covered by a recorded investigate-and-adjudicate entry in notes.md. **Timing:** D2 completes within the rule-3 gate evaluation, before the REVIEW-GATE line is appended and before the convergence view is issued; **for rounds that HOLD at rule 2 or otherwise do not run rule 3, the REVIEW-GATE line is appended without prior D2 coverage (no arming decision is made; the line reads `armed=none`) and the deviation clause below does not apply to that append**, while entries for rule-1-surfaced blocking findings from valid receipts remain due before the convergence view. **Investigation:** read the cited artifact location and the finding's quote and rationale; verify the claim against the artifact. **Adjudication and consequences:** `confirmed` → named in the armed fix round's brief; arms per rules 3-4. `refuted` → excluded from the brief; **does not arm** (one-sentence pin, decided within the gate evaluation before the REVIEW-GATE line is appended); carried in the Synthesis as refuted with its rationale; surfaces as **one inform-only captain line per refutation, REPLACING the finding's single-judge surface line** (the D2 record and the Synthesis line carry the evidence); `inconclusive` → **does not arm**; becomes a **standing blocker** under §7 step 2a (fail-closed at the merge/completion gate, which blocks until discharged per that step) — the round verdict is unchanged (only `armed=` changes); all `inconclusive` findings of the round are **aggregated into ONE inform-only captain line per round** listing each finding with its evidence. CP16 extends the armed fix round's existing STEP 2 list population to include the round's undischarged D2-class standing findings. **Terminal-round carve-out (CP14):** unless the round is terminal (§8 step 7) — then `confirmed` and `inconclusive` become documented residuals and do not arm; `refuted` still drops. **Record:** one line per finding id, or one line per explicitly named group listing all member ids; every in-scope finding id must be named in exactly one entry — coverage is checkable mechanically. A single line satisfies both D2 and the conflict-adjudication duty when the finding belongs to a divergent-flag group already adjudicated under that duty (no dual records). **Format (one line, fixed field order):** `adjudication <round-dir> <judge>:<id>[, <judge>:<id>...] decision=<confirmed|refuted|inconclusive> evidence=<free text> rationale=<free text>`. **Parse rule:** `decision=` is the first key=value field and takes a single token; `evidence` is everything between ` evidence=` and the FIRST ` rationale=` marker following it; `rationale` is everything after that marker to end of line; free text in both fields must not contain any of the marker strings ` decision=`, ` evidence=`, ` rationale=` (rephrase if needed). **Excluded receipts:** blocking findings in excluded receipts of **fresh** round dirs keep the rule-1 surface-only treatment — they surface only and **never arm** — and are covered by duty D3 below instead of D2 (CP16); blocking findings in **stale** receipts (`NNN < SESSION`) keep the rule-1 surface-only treatment with no verification duty. D2 adds no log line, no REVIEW-GATE field, and no verdict state. A REVIEW-GATE line appended (except the HOLD-round append carved out above), a convergence view issued, or a fix round dispatched without full D2 coverage is a protocol deviation, surfaced to the captain as one line (inform, not ask).
**Excluded-receipt verification duty (D3, CP16):** every `blocking: true` finding in an **excluded** receipt of a **fresh** round dir (`NNN >= SESSION`) — `secrets-security` findings excluded (E1-relayed, never adjudicated) — must be covered by a recorded investigate-and-verify entry in notes.md, **using the D2 adjudication record format and parse rule verbatim**: `adjudication <round-dir> <judge>:<id>[, <judge>:<id>...] decision=<confirmed|refuted|inconclusive> evidence=<free text> rationale=<free text>`, naming the excluded receipt's round dir and the finding's own `<judge>:<id>`. **Timing (pinned, CP16):** D3 entries are due before the convergence view is issued in **every** fresh round, **including rounds that HOLD at rule 2 or otherwise do not run rule 3** — the CP15 HOLD carve-out (the §3 rule 3 — Pre-arm adjudication duty (D2, CP11): Timing carve-out sentence) excuses only the gate-line append and arming decisions, never D3 entries (D2's own carve-out text is untouched). An excluded-receipt blocking finding of a no-rule-3 round is therefore standing per D3 exactly as any other fresh-round excluded receipt: via its entry (step 2a clause (i)) if recorded, or via D3's deviation clause **and** step 2a clause (ii) if not — **both fail-closed; the two texts never give opposite outcomes**. **Investigation:** read the cited artifact location and the finding's quote and rationale; verify the claim against the artifact — the same direct-read duty as D2. **Consequences (deliberately different from D2):** `confirmed` and `inconclusive` → the finding **never arms** (surface-only treatment unchanged) and is a **standing blocker** for the §7 step 2a / §8 step 1 tests until discharged per that step; in a terminal round it is additionally listed in the round's `residual-accept` line `residuals=`. `refuted` → drops with its recorded rationale. **Surface handling (pinned):** for fresh-round excluded receipts, the per-finding rule-1 surface lines are **replaced by ONE aggregate inform-only captain line per round**, emitted after D3 completes, listing every such finding with its D3 decision and evidence (`confirmed`, `inconclusive`, and `refuted` alike) — each finding surfaces exactly once; stale receipts keep the per-finding collect-time surface line. An in-scope finding with no entry is a protocol deviation (one captain line, inform not ask) and counts as standing (fail-closed) at §7 step 2a. D3 adds no log line, no REVIEW-GATE field, and no verdict state.
**Rule-10 clarification:** REVIEW-CORE v1.4 rule 10 governs each panelist's RECEIPT verdict (a receipt containing any blocking finding must read NEEDS_WORK — tested at rule 1 for receipt validity); the ROUND verdict is a separate object and fails only on a corroborated blocker (this rule). The two NEEDS_WORKs are different verdicts and do not conflict. **Verdict-split surface (CP16):** if the valid sweep receipts' verdicts are **not unanimous among themselves**, or **any valid receipt's verdict differs from the round's verdict field** (ACCEPT / NEEDS_WORK / ESCALATE / HOLD) — this covers every reachable split, including receipt NEEDS_WORK behind a round ESCALATE (single-judge E1 secrets rounds under the CP16 emission rule) and any split in a HOLD round — the orchestrator surfaces one inform-only captain line per round stating the tally and the round verdict (e.g. `verdict-split <slug>/<round-dir> receipts=ACCEPT:2,NEEDS_WORK:1 round=ACCEPT`). The persisted receipts are the durable record; no additional notes.md record is required.
4. **Warnings, delta, stop.** All non-blocking findings => **ACCEPT**, carried verbatim
   into the synthesis (`STYLE_READABILITY` findings are recorded but never
   gating, cap 5 per receipt, per REVIEW-CORE v1.4 rule 14). A corroborated non-blocking finding ("corroborated
   warning" = rule-3 matching minus the all-blocking requirement) is **NEW**
   iff it matches nothing in prior same-target sweep receipts with
   `NNN >= SESSION`, and the NEW
   matching path comparison uses the rule-1 normalized path. Resolution-only round dirs (REVIEW-DISPATCH `phase=resolution-only`) emit no REVIEW-GATE line; their receipts serve the D1c prior-blocker duty only and are excluded from rule-1 collection and from the rule-4 prior set for NEW matching — fix-round re-review receipts (`phase=re-review`) are ordinary sweep receipts: collected, gated, and prior-set members. Matching is
   per artifact type, because a fix round
   rewrites the artifact and line anchors drift:
   - `code`: `(path, defect_class)` agree, with prior finding ids passed per
     REVIEW-CORE v1.4 rule 19;
   - markdown types (`design`, `plan`, `prose`): `(path, defect_class)` agree
     + section anchor equal after the CP11 canonicalization;
   - `claim`: `(path, defect_class)` agree + anchor equal (`path:line` or
     `GLOBAL`) under the same step-3 tolerance (line-anchored; CP11 canonicalization does not apply).
   Zero new corroborated findings => **stop as ACCEPT** with warnings
   carried. At most **one fix round is armed per round**, unless the round is
   terminal (§8 step 7) — then NEW corroborated warnings become documented
   residuals and do not arm; a corroborated
   blocker supersedes the warning trigger. The stop condition only prevents
   arming NEW fix rounds — a fix round already armed still runs,
   even in a round that would otherwise stop.

**Escalation triggers (E1–E4, CP14).** Single list, referenced by ID from the rules instead of restated in each rule:

- **E1** — `secrets-security` finding in any receipt in any round dir of the target — valid or excluded, fresh or stale, any round type (sweep, re-review, resolution-only) ⇒ relay verbatim to the captain before anything else, never dropped or downgraded (coverage identical to the Secrets paragraph below).
- **E2** — prior corroborated blocker not confirmed resolved by every originally concurring judge — re-filed (in any form, blocking or not) by any originally concurring judge, or unknown after one respawn ⇒ escalate immediately; a re-filed prior corroborated blocker is never silently downgraded (canonical full text: the rule-3 D1c duty above, referenced verbatim).
- **E3** — corroborated blocker in a fix-round re-review ⇒ escalate immediately.
- **E4** — corroborated blocker in a terminal round ⇒ escalate, no auto-arm, captain directs continuation.

**Gate-line emission rule (CP16, Cii):** the REVIEW-GATE `verdict=` field follows the emission rule re-derived from rule 3's iff: HOLD per any mandated gate-time HOLD — rule-2 quorum, missing SESSION per the §3 State — SESSION marker spec paragraph, UNVERIFIABLE-only per the §3 — Holds paragraph — > NEEDS_WORK ⟺ corroborated blocker, E3/E4 rounds included, never ESCALATE > ESCALATE iff this round's own E1/E2 trigger fired (E1 scoped to this round's collected receipts; target-wide relay duty per the §3 — Secrets (all receipts) paragraph unchanged, no latching) > ACCEPT; precedence HOLD > NEEDS_WORK > ESCALATE > ACCEPT; historical lines as-emitted (live CP15 usage was inconsistent — felis-130-design n002-fix vs `workspaces/vibe/review-gate.log:106`).

**Anchor tolerance and canonicalization (step 3).** Receipt bytes are persisted byte-identical (§2); canonicalization affects only comparison, never stored receipts. Check anchor tolerance per artifact type: for `code`, two anchors match when `|line_a - line_b| <= 5`; for markdown artifacts (`design`, `plan`, `prose`), when the `section` paths are equal after the CP11 anchor canonicalization below — except **headingless `prose` artifacts**, which may anchor by `{line}` and then match with the same tolerance as `code` (`|line_a - line_b| <= 5`); anchors in different modes (`section` vs `line`) never match; for `claim`, when both are `GLOBAL`, or when both are anchored as `path:line`, in which case they match on identical `path` with `|line_a - line_b| <= 5`. Line anchors, `path:line` claim anchors, and `GLOBAL` are NOT canonicalized. **Granularity adjudication (CP13):** when two findings' anchors differ in granularity (a section vs a subsection or step within it) and the divergence touches a `blocking: true` finding, the orchestrator adjudicates by direct read under the rule-3 conflict-adjudication duty, comparing scope containment, not string equality; granularity divergences with no blocking member are summarized by the divergence-aggregate line, not adjudicated per pair.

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

**Title-anchor backstop (rules 3/4).** For markdown types a title (H1)
anchor matches nothing for rule-3 corroboration or rule-4 NEW matching;
each title-anchored finding surfaces as one captain line that REPLACES
(not duplicates) its single-judge surface line. The backstop is evaluated on the RAW anchor before canonicalization; canonicalization never applies to title-anchored findings.

**Holds.** Holds take precedence over ACCEPT: a round whose only substantive
findings are `UNVERIFIABLE` (no corroborated blocker) and any round with
quorum < 2 both **HOLD** for the captain — never ACCEPT.

**Secrets (all receipts).** Any `secrets-security` finding in ANY receipt in ANY round dir of this target — valid or excluded, fresh or stale, collected or not, in sweep, re-review, or resolution-only rounds — is ESCALATE-class: relay it verbatim to the captain before anything else in that round, never dropped or downgraded, regardless of corroboration (REVIEW-CORE v1.4 must-not-fail rule 1).

## 4. Round protocol

1. **Dispatch** — ordered checkpoint, in this exact order: **(0) §8
   pre-dispatch gate — before any state change:** every dispatch on a
   downstream-phase slug first runs the §8 step 2 transition gate on the
   upstream slug (the §8 step 1 completion test, or a captain-recorded
   accept-with-documented-residual standing in notes.md); if it fails: no
   NNN allocation, no mkdir, no SESSION write, no REVIEW-DISPATCH line, no
   spawn — surface one protocol-violation line to the captain (§8 step 2); the
   refusal appends nothing to the project gate log (per the Synthesis path pin).
**(0a) Pre-dispatch citation check — markdown artifacts, before any NNN allocation.** The round's target paths are the orchestrator's dispatch-brief target list for this round — the same list sub-step (d) records in the notes.md dispatch record; no pre-(a) persistent record is read or created. If that list includes one or more markdown artifacts (artifact types `design`, `plan`, `prose`; `code` and `claim` rounds skip this sub-step), the orchestrator runs, before (a), one invocation per markdown artifact, in dispatch-brief target order: `python3 <vibe-root>/skills/review/assets/check_citations.py <artifact.md> <repo-root>` (orchestrator-run; `<repo-root>` is the reviewed project's root; absolute and `~`-prefixed citations resolve as-is / expanded). This sub-step runs at every dispatch whose target list includes a markdown artifact, first round and resolution-only dispatches included. An artifact that exists only inline is first persisted verbatim to `<vibe-root>/workspaces/<project>/.scratch/citation-check/<target-slug>-<i>.md` (i = the artifact's index in dispatch-brief target order; gitignored derived scratch, overwritten per run, read by no gate rule) and that file is checked. Every run with exit ≠ 0 appends exactly one notes.md citation-check decision line per artifact (one per session for exit=unavailable); exit-0 runs append no line. Grammar (unchanged): `citation-check artifact=<path|-> sha256=<h|-> exit=<0|1|2|unavailable> flagged=<n|-> advisory=<n|-> suppressed=<n|-> flagged_list=<cite:status;...|-> advisory_list=<cite:status;...|-> [reason=<text>]` (<h> = sha256 of the checked artifact's bytes; exit 0/1: all fields computed; exit 2: fields that could not be computed are `-`, reason=<error class>; exit=unavailable: artifact=- sha256=- all counts and lists `-`, reason=interpreter-unavailable); these decision lines are an enumerated notes.md record kind (§3 State).
- **Exit 0 (every artifact clean)** ⇒ proceed to (0b). The round is dispatchable iff every artifact's run is exit 0 or adjudicated-clean and sub-step (0b) does not refuse.
- **Exit 1 (any artifact flagged)** ⇒ no NNN allocation, no round-dir mkdir, no SESSION write, no REVIEW-DISPATCH line, no spawn — excepted: the mandated decision line, and the pre-check inline-artifact scratch persistence (gitignored `.scratch/citation-check/` mkdir + verbatim copy), which must happen before any check can run: fold that artifact's flagged entries verbatim into a fix brief to the phase's authoring agent (§8 step 5) and re-run this sub-step on the re-derived artifact(s); the round dispatches only when every artifact is exit-0 or adjudicated-clean (each overridden flag recorded in notes.md with its evidence, mirroring the rule-3 conflict-adjudication duty).
- **Exit 2 (tool executed but errored)** ⇒ record via the decision line (uncomputable fields `-`), retry once; persistent exit 2 is genuine undecidability (§8 step 3). **Interpreter unavailable (the invocation fails to execute at all)** ⇒ record the exit=unavailable decision line (one per session), continue dispatches without the check for the rest of the session, and surface one inform-only captain line per session.
- **Fix rounds** ⇒ the armed `n<NNN>-fix/` dir already exists from arm time, so an exit-1 run there means no re-review spawn and no REVIEW-DISPATCH line until every artifact is exit-0 or adjudicated-clean; flags persistent across fix briefs are churn input per §8 step 6 — no new escalation path.
- **Citation-flag recurrence (CP20):** a flagged citation entry (artifact path, citation string, status) in the current dispatch's citation-check decision line is **recurrent** iff the same triple appears as flagged in the decision lines of **the two immediately preceding dispatches on the same slug S that ran the check** — current plus two preceding = **three consecutive dispatches**, the same threshold shape as the panel-finding population of `skills/review/SKILL.md §8 step 6`. Actual consequence of citation-flag recurrence: (a) recurrent citation flags are folded into the fix brief as **required fixes** (the `skills/review/SKILL.md §8 step 5` fix-brief clause); (b) they are recorded as **CHURN INPUT** to the `skills/review/SKILL.md §8 step 6` churn judgment per the persistent-flags clause above — citation flags are notes.md decision-line entries, not significant findings, so their persistence does **not** itself fire the off-loop re-derivation consequence.
- **Scope guard** ⇒ a clean run is a necessary precondition for dispatch, never evidence of review-readiness: the checker verifies citation mechanics only — file existence, line bounds, range extents, heading anchors, quote fidelity — and is blind to whether a citation supports the claim built on it and to all semantic defects; flags are mechanical inputs to orchestrator adjudication, not verdicts.
- **Output bans** ⇒ checker output never enters the project gate log (per the Synthesis path pin) (closed grammar) or any panel dispatch — the panel never sees it and remains free to file citation findings.
**(0b) Loop-state guard — before (a), at every review-panel dispatch.** Refuse a review-panel dispatch on slug S (no NNN allocation, no mkdir, no SESSION write, no REVIEW-DISPATCH line, no spawn) iff ALL of: (1) S has >= 1 fresh gated round dir (`NNN >= SESSION` with a REVIEW-GATE line — the same session bound as §8 step 7 terminality); (2) **loop-closed**: the latest fresh gated round's line reads `verdict=ACCEPT` (any `armed=`), OR S has reached terminality per §8 step 7; (3) no exemption applies; (4) no override stands. **Exemptions (any one suffices):** (i) re-review into an already-armed `n<NNN>-fix/` dir (`armed=fix` on any prior gate line), whenever recorded — including arms predating this sub-step and its resolution-only form, since D1c confirmation must never be blocked; (ii) resolution-only dispatches (unchanged input per §3 rule 2 bypass) — they emit no gate line, arm nothing, and clear nothing per §7 step 3; (iii) verify-executor dispatches — out of scope, governed by §5 preconditions; (iv) the sanctioned recovery round named in §7 step 3 (fresh plain round for an `armed=fix`, delta, or standing-blocker block). **Override — ONE condition:** a notes.md `captain-direction` line naming S with `kind=further-round-directed` standing in the current session (recorded after S's SESSION marker write); it authorizes further dispatches on S for the remainder of the session and must be re-recorded each session; when the dispatch exceeds a fix-round budget or cap, that line's `detail=` **must** carry `revisit=<condition>`. **Record vehicle:** one notes.md loop-decision line (per §8 step 3) recording `decision=refused`, the guard state, the latest gated round dir, and the exemption or override claimed; plus one captain surface line (inform, not ask). **Nothing is appended to the project gate log** — REVIEW-HOLD grammar is not used (its `reason=` enum is closed at `<missing-dir>`).
   (a) allocate the
   next NNN per the State paragraph in section 3 — for a fresh plain round
   (smallest integer > every existing NNN, >= SESSION); an armed fix round
   instead reuses its parent round's NNN with the `-fix` suffix
   (n001 → n001-fix), consistent with §7 step 1's equal-NNN
   `-fix`-sorts-above-plain ordering; (b) `mkdir -p` the round
   dir — `n<NNN>/` for a review round, `n<NNN>-fix/` for a fix round (the
   `-fix` dir is created AT ARM TIME); (c) verify the dir exists by listing
   it (`ls` / `test -d` / `find` on the round-dir path) — only then (d)
   append this dispatch's REVIEW-DISPATCH line to the project gate log (per the Synthesis path pin) (one line
   per dispatch, appended BEFORE the spawn it describes) and
   record the dispatch line in notes.md per §8 step 1 (dispatch HEAD,
   content fingerprint, target paths) — and only then
   (e) spawn; the dispatch quotes the round-dir path verbatim. A missing
   expected dir at the verify step ⇒ HOLD (a protocol precondition, not a
   gate rule): emit a REVIEW-HOLD line (Synthesis), abort that NNN
   allocation, and arm a fresh NNN after mkdir + verify of the new dir
   (re-run steps b–c). Pre-dispatch missing-dir HOLDs are excluded from
   the REVIEW-GATE count identity. Then spawn reviewer-ds + reviewer-m5f +
   reviewer-nano in parallel (section 1) — the REVIEW-DISPATCH line is
   already appended.
2. **Collect** — gather the 3 receipts from the round dir per the section-3
   round-dir definition (`n<NNN>/` OR `n<NNN>-fix/`):
   `workspaces/<project>/review-receipts/<target-slug>/n<NNN>/` (section 2).
   **Persist each receipt byte-identical to its round-dir path
   (`workspaces/<project>/review-receipts/<target-slug>/n<NNN>/reviewer-<judge>.json`
   — `n<NNN>-fix/` dirs included) IMMEDIATELY on arrival, before any verification, adjudication,
   or gate computation. A receipt not yet persisted does not exist for quorum
   purposes.**
   **Ordering (CP13): persist → collect-time read-back → validate.** The persist step of this ordering is helper-mediated (CP20): the orchestrator stages the panelist's fenced block verbatim via `write_file` to the gitignored scratch path `workspaces/<project>/.scratch/emissions/<slug>-n<NNN>-<judge>.md` and then invokes `python3 skills/review/assets/persist_receipt.py persist <emission-file> <round-dir> <judge-token>` — the exact staging CLI — which writes the fenced extraction bytes verbatim to the round-dir receipt path, reads them back and byte-compares, and appends the round dir's RELAY-NOTE.md the line `persist judge=<token> sha256=<h|-> compare=<match|mismatch> source=fenced-emission`. **Degraded-mode fallback (interpreter-unavailable):** when python3 is unavailable, the AGENTS.md `## Degraded mode` fallback governs receipt persistence instead — receipts are persisted via `write_file` with the exact fenced-extraction bytes as content, then read back and byte-compared; such a write_file-persisted receipt satisfies the persistence requirement (the byte-identical-from-emission provenance requirement is unchanged — only the producing mechanism gains this sanctioned fallback), while a missing or mismatched file keeps the `kind=claimed-persisted-but-absent` deviation and treated-as-missing behavior unchanged. Immediately after persisting, read the persisted file back and hash-compare `sha256(persisted file bytes)` against `sha256(extraction bytes)` — the in-band fenced extraction is the exact bytes between the opening and closing fence lines of the panelist's single fenced `review-v1.1` JSON block (fence lines and language tag excluded, no re-encoding, no newline added or removed); a missing or mismatched file mandatorily writes `deviation <slug>/<round-dir> kind=claimed-persisted-but-absent judge=<token>` to notes.md plus the existing captain surface line (one line) — no judgment call — and the receipt is treated as missing for rule-1 purposes until re-persisted. Then validate read-only: `python3 <vibe-root>/skills/review/assets/validate_receipt.py <receipt.json> <slug> <vibe-root>`, invoked only on review-v1.1 panel receipts whose round's EARLIEST notes.md dispatch record carries `cp=<CP13>` or later — the earliest dispatch record governs the applicability boundary (a round first dispatched without `cp=` and respawned with it is not a validator input); a fresh round (`NNN >= SESSION`) whose earliest dispatch record lacks `cp=` is a protocol deviation — one notes.md deviation line plus one inform-only captain line; rounds with `NNN < SESSION` are historical and never validator inputs. **Interpreter unavailable** (the invocation fails to execute at all) ⇒ write the per-session notes.md line `validation unavailable reason=interpreter-unavailable` once per session and record-and-continue for the rest of the session; rule-1 gate-time validity tests remain fully in force. Validation results are recorded as one line per receipt inside the round dir's existing `RELAY-NOTE.md` validation section (orchestrator-written, appended immediately after each run, successes included):
   ```text
   validation judge=<token> exit=<0|1|2> defects=<none|class;...|validator-error>
   ```
   `judge=<token>` ∈ {glm, ds, m5f, nano, glmf}; fixed defects vocabulary: `parse`, `schema-version`, `schema-fields`, `verdict-inconsistency`, `id-format`, `overlay-pin`, `style-cap`, `validator-error` (`validator-error` is emitted only with `exit=2`; exit-2 lines never read `defects=none`); per-receipt exit tokens are exactly `0|1|2`. These RELAY-NOTE validation lines are normative for the collect-time validation step — the step is incomplete until each line is written; **no gate-time precondition consumes them** (rule 1 remains the normative gate).
3. **Gate** — run the manual corroboration gate (rules 1-4) verbatim (section 3), **including the rule-3 D2 adjudications, which complete within the gate evaluation and before the REVIEW-GATE line is appended**; the appended line's `armed=` field reflects the post-D2 state (a non-corroborated blocker arms iff adjudicated `confirmed`; `inconclusive` does not arm — standing blocker under §7 step 2a; `refuted` drops — see rule 3); D2 coverage counts only non-corroborated `blocking: true` findings **from valid sweep receipts** (excluded receipts keep the rule-1 surface-line treatment and never arm; `secrets-security` findings are relayed, never adjudicated). Then issue the convergence view (Synthesis). **For rounds that HOLD at rule 2 or otherwise do not run rule 3, the REVIEW-GATE line is appended without prior D2 coverage (no arming decision is made; the line reads `armed=none`) and the deviation clause does not apply to that append; D2 entries for rule-1-surfaced blocking findings from valid receipts remain due before the convergence view is issued.**
4. **On fail or armed fix round** — per rules 3–4 at most one fix round is
   armed per round (a corroborated blocker supersedes warnings; an
   uncorroborated blocker arms one like a new warning iff its duty-D2
   adjudication is `confirmed` — `inconclusive` does not arm, standing
   blocker under §7 step 2a; `refuted` drops), unless the round is
   terminal (§8 step 7) — then no fix round is armed and findings become
   documented residuals per §8 step 7. When a fix round is armed: one fix round
   addressing the round's findings, authored per §8 step 5 (the phase's
   authoring agent — executor by default), **the dispatch (REVIEW-DISPATCH append and spawn) may proceed only after D2 is fully discharged for this round** (every non-corroborated `blocking: true` finding id **from valid sweep receipts** named in a notes.md adjudication entry, **secrets-security findings excluded — relayed per the Secrets paragraph, never adjudicated**), ordered corroborated blockers
   first and then corroborated non-blocking DEFECTs, then **one merged re-review
   dispatch per judge (template T-F) into the armed `n<NNN>-fix/` dir** — the
   REVIEW-DISPATCH line is appended before the spawn (one line per
   dispatch, before spawn); the receipts are the normative gate receipts
   (`reviewer-<judge>.json`); sequencing is `n001` → armed
   fix → `n002-fix` → `n003` (re-reviewing only the delta, REVIEW-CORE v1.4
   rule 19). **-fix HARD RULE:** a fix-round re-review dispatch MUST name an
   `n<NNN>-fix/` dir; a re-review receipt found in a plain `n<NNN>/` dir is a
   protocol violation surfaced to the captain. A corroborated blocker in the
   re-review escalates immediately (E3).

## 5. Verification rounds

Empirical verification is a separate round type: dispatch **`verify-executor`**
(read-only, model `mistral-5-0-nano`) to run the declared verification
commands and emit exactly one fenced **verify-receipt** JSON receipt —
`verify-receipt-v1` per `skills/review/assets/verify-receipt-schema-v1.md`
(`target`, `commands`, `claims`, `execution_order`, `verdict` = `CONFIRMED` |
`REFUTED` | `PARTIAL`) or `verify-receipt-v2` per
`skills/review/assets/verify-receipt-schema-v2.md` (version pin below).
Supply the verify-executor's results to the panel in later dispatches —
panelists use verification results supplied by the orchestrator and do not
re-run them (REVIEW-CORE v1.4 rule 9). Never claim a verification pass unless
a command was actually observed by the verify-executor.

**Verify precondition (CP20).** Before any verify-executor dispatch, the
orchestrator records HEAD and `git status --porcelain` for the target paths as
one notes.md `verify-precondition` decision line —
`verify-precondition <slug> head=<sha|-> tree=<clean|dirty|-> result=<pass|refused|unavailable> detail=<free text>` —
appended before the verify-executor spawn it governs, one line per dispatch,
passes included, so compliance is measurable per dispatch. No gate-log line is
appended (REVIEW-HOLD grammar is not misused). Governance: `result=refused` ⇒
no spawn + one captain surface line; `result=unavailable` ⇒ record-and-continue
governs the dispatch decision — unavailable-covered dispatches are counted
separately per session (target 0) from the per-dispatch records, and any merge
permit or phase-completion test relying on verification dispatched under an
unavailability record is captain-surfaced as relying on waived-precondition
evidence. No session-line record kind is defined for verify unavailability;
the per-session count is derived from the per-dispatch records.

**Verify receipt schema versions (CP20).** Dispatches whose earliest dispatch
record carries the package's `cp=CP20` tag or later emit/validate as
`verify-receipt-v2` against `skills/review/assets/verify-receipt-schema-v2.md`
(the v1 fields plus the required `git` object);
`skills/review/assets/verify-receipt-schema-v1.md` remains frozen for
historical receipts; the validator and all consumers resolve both paths and
accept both versions (receipt-path citations in briefs and permits name the
versioned path the dispatch emitted). Package-internal verify dispatches
before this chunk carry no `cp=CP20` tag and remain `verify-receipt-v1`
as-emitted (never rewritten).

**Verify receipt validation (CP20).** The orchestrator validates each
arriving verify receipt (v1 or v2 per the CP20 boundary) read-only via
`python3 skills/review/assets/validate_receipt.py --verify <receipt.json> <slug> <vibe-root>`
and records the result as one line in the round dir's RELAY-NOTE.md:
`validation-verify target=<receipt-path> exit=<0|1|2> defects=<none|parse|schema-fields|verdict-enum|execution-order|usage>`
(exit 0 reads `defects=none`; `usage` only with exit=2, per the validator's
verify-mode defects vocabulary). These lines mirror §4 step 2's validation
lines — normative for the validation step, no gate-time precondition
consumes them.

**Verify dispatch prompt and receipt handling (CP20).** The verify-executor
dispatch prompt instructs the first commands `git rev-parse HEAD` and
`git status --porcelain <target paths>`, with the results recorded in the
receipt's `git` object; verify receipts are persisted immediately on arrival
via `skills/review/assets/persist_receipt.py` from the staged emission (R6
staging per §2 and §4 step 2), PARTIAL rounds included; a PARTIAL verdict
never counts as CONFIRMED for permit/completion inputs (§7, §8 step 1).

**Verify-executor mandate (CP14).** Inline (orchestrator-run) verification is forbidden for anything feeding a merge permit (§7), the phase-completion test (§8 step 1), gate input, or a fix-brief claim — verify-executor is mandatory, no exceptions, subject to the declared CP19 polish carve-out below (which covers only the merge-permit and phase-completion-test contexts, and only for verified mechanical-polish deltas). Briefs claiming verification must cite the verify-receipt path the dispatch emitted (verify-receipt-v1 or verify-receipt-v2 per the CP20 boundary); an unverifiable claim is recorded as a deviation line in notes.md.

**Verification batching mandate (CP19).** The batching unit is one chunk: one verify-executor dispatch covers one chunk's full declared command list, and a declared list above the cap is dispatched as a sequence of chunk-scoped batched dispatches (each covering a subset of the same chunk's list), each emitting exactly one verify-receipt (v1 or v2 per the CP20 boundary) — one dispatch per individual command is the protocol deviation, recorded as `deviation <slug>/<round-dir> kind=verify-per-command-spawn detail=<chunk>` plus one captain surface line. Mitigations (unchanged): the verify-receipt schema already batches — `commands[]`, `execution_order`, `log_path` give per-command attribution, so attribution survives batching; a REFUTED/PARTIAL verdict identifies the failing command via `execution_order`. Hard cap (established by this mandate, not a schema property): 20 commands per receipt — a declared list above the cap splits into sequential chunk-scoped batched dispatches as above.

**Committed-HEAD verification (CP17).** Verification commands feeding a merge permit (§7) or the phase-completion test (§8 step 1) must run at the committed HEAD with a clean working tree for the target paths, and the verify-receipt must record the `git.head` the commands ran at; receipts recorded at a parent HEAD on a dirty tree are REFUTED evidence for the permit (FELIS-135 r1 lesson, 2026-12-20).

**Polish verification class (CP19).** *Mechanical polish* is a narrow class: changes provably with no behavior change — docstring/comment text rewords, dead import removal verified by grep, whitespace — where correctness is verifiable mechanically (grep + compile + lint + affected tests still green). **Anything semantic is NOT polish** and goes through the full panel (strict re-review / fresh plain round). **Scope exclusion:** deltas in prompt/skill normative text (`prompts/*.md`, `skills/*/SKILL.md`, and agent-loaded skill assets) are **never polish** — rewords change agent behavior and mechanical checks cannot detect that — except changes on an explicitly enumerated formatting-only list (whitespace-only edits, line-ending normalization) maintained in this skill text.

**Polish verification paths (CP19).** Either path, on record:
- **(a) Orchestrator-direct mechanical checks** — grep + compile + lint + affected focused tests, no subagent spawn, near-zero cost. Recorded as `polish-check <slug>/<round-dir> check=<grep|compile|lint|focused-tests> result=<pass|fail> evidence=<free text> head=<sha> tree=<clean|dirty>` (the round-dir segment names the latest gated round dir whose ACCEPT the permit relies on). Path (a) emits no verify-receipt (no subagent runs).
- **(b) Scoped verify-executor round** (nano@low — captain-directed for this scoped path only; reviewer effort unchanged) with **polish-scoped claims only** (compile + lint + affected tests, not the full suite) — one verify-receipt (v1 or v2 per the CP20 boundary) recording `git.head` per CP17, dispatched per the batching mandate (one dispatch covers the polish-scoped command list).

Cost note: the polish path costs no panel round — path (a) is near-zero (no spawn); path (b) is one scoped verify-executor spawn, not a 3-reviewer panel round; trivial/mechanical changes must not cost a full round.

**Declared CP14 carve-out (CP19).** The CP14 mandate above forbids inline (orchestrator-run) verification in **four** contexts — feeding a merge permit (§7), the phase-completion test (§8 step 1), gate input, or a fix-brief claim. The carve-out applies **only to the first two contexts** (merge permit, phase-completion test) and **only for deltas consisting solely of verified mechanical polish** recorded per path (a); **gate input and fix-brief claims remain verify-executor-mandatory with no carve-out**.

**Declared CP17 amendment (CP19).** For polish-class deltas only, the `polish-check` line's `head=<sha>` plus recorded `tree=<clean|dirty>` state **stands in for** the verify-receipt's `git.head` and clean-tree requirement — but only when the record carries `result=pass` AND `tree=clean`. A `polish-check` record with `result=fail` or `tree=dirty` grants no exemption anywhere (not at §7 step 2, §7 step 3, or §8 step 1) and CP17 applies strictly: the delta requires verify-executor verification at a committed HEAD with a clean working tree. Path (b) receipts record `git.head` per CP17 unchanged.

## 6. Rollback

Rollback instructions per change point: see `skills/review/assets/rollback-log.md`

## 7. Merge precondition

A ticket target may not merge unless the latest gated round dir for
`review-receipts/<target-slug>-code/` (per the steps below) carries exactly
one REVIEW-GATE line reading `verdict=ACCEPT` AND `armed=none`.

1. **Latest gated round dir** = among the round dirs (`n<NNN>/`,
   `n<NNN>-fix/`) of `review-receipts/<target-slug>-code/` with
   `NNN >= SESSION` THAT HAVE a REVIEW-GATE line, the highest numeric NNN;
   at equal NNN, `-fix` sorts above plain. Ungated/resolution-only dirs are
   invisible.
2. **Permit** iff that dir has exactly one REVIEW-GATE line IN TOTAL, reading `verdict=ACCEPT` AND `armed=none`, AND the artifact carries no delta since that round's recorded dispatch HEAD (same dispatch-record target-path check as §8 step 1), **AND the slug has zero undischarged standing blockers (step 2a)**. Any other line count or reading blocks (step 3). **Polish exemption (CP19):** the unchanged-artifact clause is exempt for a delta consisting solely of verified mechanical polish (per the §5 polish verification class and its scope exclusion), with a passing polish verification record on file — a `polish-check` line (path (a)) carrying `result=pass` and `tree=clean`, or a verify-receipt (path (b); v1 or v2 per the CP20 boundary); a `polish-check` record with `result=fail` or `tree=dirty` grants no exemption and CP17 applies strictly (per the §5 Declared CP17 amendment). **Duplicate-line disposition (CP19):** per slug, byte-identical duplicate REVIEW-GATE lines (re-emissions) for the same round dir count once — the count test runs on distinct lines — recorded as one notes.md line `gate-duplicate <slug>/<round-dir> disposition=dedup-identical distinct=<n>`; distinct lines for the same round dir are surfaced to the captain as one inform-only line per affected round dir, with the captain's direction recorded as `captain-direction <slug>/<round-dir> kind=gate-duplicate-resolved detail=<authoritative-line|block-accepted>`; until a disposition is recorded the count test fails closed (the block stands); no log line is ever rewritten.

**Permit record (CP18).** A GRANTED permit's notes.md record must name the evaluation it performed — `section 7 step 2`, and `step 2a` when the standing-blocker test ran — and cite its evidence inputs: the latest gated round's REVIEW-GATE line, the dispatch record, the RELAY-NOTE carried lists and notes.md D2/D3 adjudication entries read for the standing-blocker test, and the pre-merge verify receipt with its `git.head`. A permit record omitting these is a protocol deviation (one inform-only captain line); it does not invalidate the permit. When the §7 step 2 polish exemption (CP19) is invoked, the permit record must additionally **cite the polish verification record** it relies on — the `polish-check` line (path (a)) or the verify-receipt (path (b); v1 or v2 per the CP20 boundary).

2a. **Standing-blocker test (CP16).** A **standing blocker** is a `blocking: true` finding from **any fresh gated round dir of the slug** (`NNN >= SESSION`, any round type carrying a REVIEW-GATE line — the population is all fresh gated rounds, not only the latest) that (i) is named in notes.md records with decision `confirmed` or `inconclusive` — a D2 adjudication entry (§3 rule 3) for a valid-receipt uncorroborated blocker, or a D3 verification entry (§3 rule 3, CP16) for an excluded-receipt blocking finding — or (ii) is an **in-scope** blocking finding of **any fresh gated round** of the slug with **no adjudication entry naming it at all** (unverified ⇒ standing, fail-closed; **no round is exempt**). **In-scope (pinned):** the D2/D3 duty populations exactly — a non-corroborated `blocking: true` finding from a valid sweep receipt (D2's population) or a `blocking: true` finding in an excluded receipt of a fresh round dir (D3's population), `secrets-security` findings excluded. **Corroborated blockers are never in-scope**: they fail the round (NEEDS_WORK) and are governed exclusively by D1c/E2 — a round carrying one blocks §7 via its verdict while latest, and its resolution tracking is D1c's, never step 2a's. The two populations are disjoint, which is also the consumer-attribution rule for `resolved:` lines (§3 State — receipts are the state, resolved:-lines consumer-attribution clause). Rounds that did not run rule 3 (the CP15 set per the §3 rule 3 — Pre-arm adjudication duty (D2, CP11): Timing carve-out sentence — "HOLD at rule 2 or otherwise do not run rule 3": rule-2 quorum HOLDs, missing-SESSION HOLDs, any other no-rule-3 round) are **not exempt from clause (ii)**: their in-scope no-entry findings are standing exactly as any other fresh gated round's. While such a round is the latest gated round its HOLD line blocks §7/§8.1 anyway (verdict=HOLD blocks) — consistency, not an exemption; while SESSION is missing, §7 step 1/3 HOLDs independently and this test is not reached. A standing blocker is **discharged** iff one of: **(a)** a captain record names it — a `captain-direction` line with `kind=finding-discharged` naming the finding as `<round-dir>/<judge>:<id>` in `detail=`; **(b)** its filing judge's receipt in a **later gated round** on the slug, satisfying **both** conjuncts — (i) its RELAY-NOTE carried list (below) records the id as carried to that judge, AND (ii) the receipt lists the id on a `resolved:` line — ⇒ discharged; a `resolved:` listing matching no carried line discharges nothing; **(c)** that receipt re-files it **with `blocking: true`** ⇒ the original finding leaves the standing population (**transferred**); the re-filed finding stands or drops per the later round's own rule-3/D2/D3 entries. A re-file **without** `blocking: true` is a **downgrade**: it does **not** discharge — the finding remains standing on its original entry until captain discharge or a `resolved:` listing — and the orchestrator surfaces the downgrade as one inform-only captain line naming both ids. A filing judge whose later receipt neither lists nor re-files the id leaves it standing (fail-closed; no escalation — E2/D1c escalation applies to corroborated blockers only); an id both re-filed and listed resolved is a contradiction ⇒ treated as still present (T-F rule). **Ground truth for carried ids:** each dispatch's STEP 2/STEP 3 carried id lists are persisted at dispatch time in the round dir's RELAY-NOTE.md, one line per judge per dispatch: `carried judge=<token> step=<2|3> ids=<round-dir-qualified-id>[, ...]|none`; the §7/§8.1 check reads these lines (never memory) to determine solicitedness — a `resolved:` listing matching no carried line is an unsolicited emission defect (recorded per the existing RELAY-NOTE resolved-line defect mandate) and **discharges nothing**; a dispatch that carried STEP 2/STEP 3 ids without writing the corresponding carried lines is a protocol deviation (one captain line, inform not ask). The check processes fresh gated rounds in **ascending NNN**, recomputing the standing set after each round's dispositions. CP16 extends the armed fix round's existing STEP 2 list population to include the round's undischarged D2-class standing findings, and adds the optional STEP 3 block (§1 — Template T-F optional STEP 3 block (CP16)) for any gated round dispatched on a slug with undischarged standing findings. A `residual-accept` line (§8 step 7) **documents** a standing blocker; it does not discharge it. Permit requires zero undischarged standing blockers.

3. **Block** — one captain surface line with reason; no fix-loop state
   changes (the recovery dispatch is a fresh plain round, not a fix round):
   - SESSION marker missing for a slug with existing round dirs ⇒ HOLD
     (never improvise), same as gate-time rule 1; a brand-new slug with no
     round dirs takes the no-gated-round path below;
   - no gated round with `NNN >= SESSION` ⇒ also dispatch a code round
     (that dispatch appends its REVIEW-DISPATCH line before its spawn);
   - latest gated verdict NEEDS_WORK/HOLD/ESCALATE;
   - the artifact carries a delta since the latest gated round's dispatch
     record — **polish exemption (CP19):** not a block reason when the
     delta consists solely of verified mechanical polish (per the §5
     polish verification class and its scope exclusion), with a passing
     polish verification record on file (`polish-check` line carrying
     `result=pass` and `tree=clean`, or a verify-receipt (path (b))); a
     `polish-check` record with `result=fail` or `tree=dirty` grants no
     exemption and CP17 applies strictly (per the §5 Declared CP17
     amendment); non-polish deltas still require a fresh plain round, and
     a captain merge decision remains an out-of-protocol, audit-only
     override (per the Constraints truth sentence);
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
     resolution-only (no delta ⇒ no gate line), the block persists as reason
     `armed=fix-undischarged` with the armed dir named, and only captain
     direction discharges it (no gate-semantics change);
   - more than one REVIEW-GATE line for the latest gated dir. **Duplicate-line disposition (CP19):** per slug, byte-identical duplicate REVIEW-GATE lines (re-emissions) for the same round dir count once — the count test runs on distinct lines — recorded as one notes.md line `gate-duplicate <slug>/<round-dir> disposition=dedup-identical distinct=<n>`; distinct lines for the same round dir are surfaced to the captain as one inform-only line per affected round dir, with the captain's direction recorded as `captain-direction <slug>/<round-dir> kind=gate-duplicate-resolved detail=<authoritative-line|block-accepted>`; until a disposition is recorded the count test fails closed (the block stands); no log line is ever rewritten.
   - one or more undischarged standing blockers (step 2a) ⇒ block reason `standing-blocker`, one captain surface line naming each finding with its record. Recovery: **(i)** captain discharge per step 2a; or **(ii)** an artifact delta since the latest gated round's recorded dispatch HEAD, followed by a fresh plain round whose dispatch carries the standing findings in the filing judges' STEP 3 lists. The delta is required: on an unchanged artifact the round hits the rule-2 unchanged-input bypass (§3 rule 2 — Unchanged-input bypass:), becomes resolution-only, emits no REVIEW-GATE line, is invisible to step 1, and **clears nothing — the block stands with the same reason**. The recovery round's receipts dispose of each carried finding per step 2a (resolved: ⇒ discharged; re-file with `blocking: true` ⇒ transfer; downgrade or silence ⇒ standing); **a clean gate without explicit disposition does not supersede a carried finding**. Discharge surface (CP20): the surface fires ONLY when merge/completion is blocked SOLELY by undischarged standing blockers on an UNCHANGED artifact (no delta since the latest gated round's recorded dispatch HEAD, so the delta + fresh-plain-round recovery (ii) is unavailable); on a delta-bearing artifact the existing delta + fresh-plain-round recovery governs and the surface does NOT fire. When it fires: one captain line per slug naming each standing finding (<round-dir>/<judge>:<id>), its duty-D2/D3 decision and evidence, and the two existing discharge options (captain discharge kind=finding-discharged per §7 step 2a(a), or authoring a delta + fresh plain round carrying the findings in STEP 3 lists per §7 step 3 recovery (ii)). No new round type, no new state.
4. No new persistent state is created by this check; no new log line types; no git hooks; no retroactive review. (CP16: the check reads the notes.md records enumerated in the closing paragraph — including CP16-era D3 adjudication entries, residual-accept lines, captain-direction `finding-discharged` lines, and RELAY-NOTE carried lists; those records are written at gate time, at dispatch time, or by captain direction per §3 rule 3, §1, and Constraints, never by this check.)

This adds no new persistent state beyond the records it reads — the check reads existing round dirs, the SESSION marker, REVIEW-GATE lines, the notes.md dispatch record (§8 step 1), **the fresh gated rounds' notes.md adjudication (D2/D3) entries, residual-accept lines, captain-direction lines, round-dir RELAY-NOTE carried lists (CP16), the polish verification records (`polish-check` lines and polish-scoped verify-receipts (v1 or v2 per the CP20 boundary) — written per the §5 polish verification paths, never by this check), and the duplicate-line adjudication records (`gate-duplicate` lines and `kind=gate-duplicate-resolved` captain-direction lines — written per the §7 step 2 duplicate-line disposition, never by this check)**, and git state only; there are no git hooks and no retroactive review of already-merged tickets.

## 8. Phase completion and loop contract

The review loop serves phase transitions (design -> plan -> code -> merge). A
phase ends only by completion or by an orchestrator loop judgment surfaced
per step 3 — never silently.

1. **Completion test.** Phase P of target <t> (round dirs under
   `review-receipts/<t>-<P>/`, P one of `design`, `plan`, `code`) is
   **COMPLETE** iff the latest gated round dir of that slug — computed exactly
   per §7 steps 1-3 (round dirs with `NNN >= SESSION` that have a REVIEW-GATE
   line; highest numeric NNN, `-fix` above plain at equal NNN; ungated and
   resolution-only dirs invisible; SESSION missing for a slug with existing round
   dirs => HOLD, never improvise) — carries exactly one REVIEW-GATE line
   reading `verdict=ACCEPT` AND `armed=none`, AND the artifact carries
   no delta since that round's recorded dispatch HEAD, **AND the slug
   has zero undischarged standing blockers per §7 step 2a (CP16)**. **Duplicate-line disposition (CP19):** per slug, byte-identical duplicate REVIEW-GATE lines (re-emissions) for the same round dir count once — the count test runs on distinct lines — recorded as one notes.md line `gate-duplicate <slug>/<round-dir> disposition=dedup-identical distinct=<n>`; distinct lines for the same round dir are surfaced to the captain as one inform-only line per affected round dir, with the captain's direction recorded as `captain-direction <slug>/<round-dir> kind=gate-duplicate-resolved detail=<authoritative-line|block-accepted>`; until a disposition is recorded the count test fails closed (the block stands); no log line is ever rewritten. **Polish exemption (CP19):** the unchanged-artifact clause is exempt for a delta consisting solely of verified mechanical polish (per the §5 polish verification class and its scope exclusion), with a passing polish verification record on file — a `polish-check` line (path (a)) carrying `result=pass` and `tree=clean`, or a verify-receipt (path (b); v1 or v2 per the CP20 boundary) — the same exemption as §7 step 2; a `polish-check` record with `result=fail` or `tree=dirty` grants no exemption and CP17 applies strictly (per the §5 Declared CP17 amendment). **Scope note (resolved):** §8 step 5's re-entry mandate governs revisions authored via fix briefs to address findings; a verified mechanical-polish delta is not a fix-brief revision and is expressly carved out of step 5's re-entry mandate (captain direction, cp19-edit-pass/n001) — it does not re-enter a gated round.
   At dispatch time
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
2. **Transition gate.** The orchestrator may dispatch a downstream phase (plan after design, code after plan) only when the upstream phase is COMPLETE, or when a captain-recorded accept-with-documented-residual stands in notes.md, or when an orchestrator-recorded `residual-accept` line (§8 step 7) stands in notes.md for the upstream slug — with `carried-to=<downstream-slug>` validated against the dispatch target (a mismatch is a protocol violation — refusal) and `carried-to=merge` permitted only for code-phase slugs (`<target>-code`), requiring the merge-time captain surface per §8 step 7; code -> merge stays governed by §7 alone.
   Accept-with-documented-residual is a captain-direction concept recorded in notes.md: the captain may accept a phase with named residual findings, which are carried as an inherited constraint into the downstream artifact. Residuals from a `residual-accept` line fold into the downstream brief as inherited constraints **by default**.
   **Pre-authorization covers only clean transitions:** an earlier
   instruction to proceed authorizes the dispatch only if the upstream phase
   is COMPLETE at dispatch time. A downstream dispatch attempted against a
   non-COMPLETE upstream phase with no captain-recorded
   accept-with-documented-residual standing in notes.md is refused and
   surfaced to the captain as a protocol violation (one line).
3. **Loop contract.** Continuation is decided exactly once per round, by the gate: the orchestrator runs review rounds on a slug until the gate stops arming them (rule-3 arming, rule-4 stop, §8 step 7 terminal) — the loop-contract judgment is demoted from an independent continuation decision to recording the gate's outcome. Orchestrator judgment is preserved as the exception path, not the default: approach-changes (churn, §8 step 6), early stops, and genuine undecidability still surface to the captain with a recorded judgment. The orchestrator stops and surfaces to the captain ONLY on: ESCALATE (per the §3 escalation triggers E1–E4), HOLD (quorum failure or any other mandated HOLD — missing SESSION, missing dispatch record, pre-dispatch missing dir), the step-4 non-convergence judgment, or genuine undecidability (it cannot determine a continuation or termination it may make unilaterally). Every loop decision (continue / stop / approach-change) is recorded as ONE line in notes.md — durable across context compaction — and surfaced as ONE captain line per round; the captain may interject at any line.
4. **Soft stop-and-think.** At 2 session fix-rounds on a slug (a session
   fix-round = a `-fix` round dir with NNN >= SESSION on this slug), and
   again every 2 further fix-rounds, the orchestrator performs ONE mandatory
   self-assessment — are the new findings revision-introduced or fundamental?
   is the loop manufacturing findings? — recorded in notes.md and surfaced as
   one captain line. If the assessment judges non-convergence (the loop is
   manufacturing findings), the orchestrator surfaces to the captain with
   that judgment (one line plus notes.md record). Otherwise judgment resumes
   freely: no fixed option set, no persistent stop, no captain decision required. **Note (CP14):** with terminal rounds (§8 step 7), the stop-and-think at 2 session fix-rounds fires at the mainline boundary — the first fix round is not itself terminal and may arm a second (terminal) fix round; a 3rd or later fix round requires captain direction (recorded via a `captain-direction` line).

   **Churn trigger (CP19):** each round's significant findings (population per §8 step 6, unchanged) carry a NEW-count — how many of them are NEW per rule-4 matching extended to blockers — recorded in the notes.md loop-decision line, **not** in the gate log (the gate-line grammar stays closed). The triggers below evaluate only at **≥4 significant findings** in the round; below the floor, the existing 2-fix-round stop-and-think above governs alone (small-N degeneration guard). **Trigger 1** — the first majority-NEW fix round (>50% of the round's significant findings NEW) at or above the floor makes this stop-and-think self-assessment **mandatory at that round** (it currently waits for 2 fix-rounds), recorded and surfaced as today. **Trigger 2** — two consecutive majority-NEW fix rounds (each at or above the floor) make off-loop re-derivation per §8 step 6 **mandatory, not judgment**. Backstop preserved: the existing 2-fix-round stop-and-think and the captain interjection at any line remain unchanged. The triggers **bind immediately**; the captain surface is **inform-only** — the captain can overrule at any line. **Recurrence note (CP20):** the significant findings and citation flags feeding this churn trigger carry recurrence status per the two-population, one-threshold clauses of `skills/review/SKILL.md §8 step 6` — the recurrence clauses are the fix-strategy layer, applied only after the gate and never changing whether a round arms.
5. **Revision authorship.** Every artifact revision, in-loop or off-loop, is
   authored by the phase's authoring agent (planner for plan artifacts,
   designer for design artifacts, executor by default) via a fix brief naming
   the findings AND the interlinked invariants they cascade into (counts,
   citations, step numbering, verbatim quotes); the artifact is RE-DERIVED,
   not patched. Every skill/asset reference in the fix brief carries the
   **full-repo-relative-path** form (e.g. `skills/review/SKILL.md §N`,
   `skills/review/assets/<file>`); a reference lacking the path prefix is
   what the pre-dispatch citation checker flags as MISSING_FILE at repo
   root. Every revised artifact re-enters review as a gated round
   (a full new-defect sweep, never resolution-only) before its phase can complete.
   Exception (captain-directed, cp19-edit-pass/n001): a delta consisting solely
   of verified mechanical polish (per the §5 polish verification class and its
   scope exclusion, with a passing polish verification record on file) is not
   a fix-brief revision and does not re-enter a gated round.
   For markdown artifact types (`design`, `plan`, `prose`) — not `code` or `claim` — the fix brief must carry the pre-dispatch citation-check output (§4 step 1 sub-step 0a) verbatim: flagged entries as required fixes; the re-derived artifact re-enters review only after an exit-0 or adjudicated-clean check run.
   If the designated interpreter is unavailable, the check is waived rather than failed: the re-derived artifact re-enters review without a check run, recorded via the exit=unavailable decision line (§4 step 1 sub-step (0a)).
6. **Churn judgment input.** Each round's significant findings
   (corroborated or uncorroborated blockers, and
   warnings the orchestrator judges significant, stating the criterion in
   the notes.md record — population unchanged) are tested for NEWness:
   NEW defects introduced by the revision itself rather than survivors of
   prior rounds — NEW per rule-4 matching (which inherits the CP11
   canonicalization), extended to blockers. The off-loop re-derivation
   consequence fires under either of two firing conditions. **Firing
   condition (a)** is the existing all-NEW condition: every significant
   finding of the round is NEW. **Firing condition (b)** is the new
   two-consecutive-majority-NEW condition of the §8 step 4 churn trigger:
   two consecutive fix rounds, each majority-NEW (>50% of the round's
   significant findings NEW) and each at or above the ≥4
   significant-findings floor. When either condition fires, the orchestrator
   stops re-issuing same-brief fix rounds and instead re-derives the
   artifact off-loop from the invariants the recurring findings cascade
   into (step 5), then re-enters a gated round. Firing conditions (a) and (b) are different and never read as contradictory: (a) is the existing **all-NEW** condition; (b) is a different, **weaker** condition — majority rather than all, evaluated over two consecutive fix rounds each at or above the floor; either one alone fires the off-loop re-derivation consequence.

   **Recurrence clauses (CP20) — two populations, one threshold.** For slug
   S, the *gated sequence* is the fresh gated round dirs of S (`NNN >=
   SESSION`, carrying a REVIEW-GATE line; resolution-only and ungated dirs
   invisible), ordered per `skills/review/SKILL.md §7 step 1`. A significant
   finding F in the current round R is **recurrent** iff in **each of the two
   gated rounds immediately preceding R** there exists a significant finding
   whose corroboration key matches F's — key = (normalized path per
   `skills/review/SKILL.md §3 rule 1`, `defect_class` enum-v1 literal, anchor
   under the `skills/review/SKILL.md §3` step-3 tolerance with CP11
   canonicalization for markdown section anchors); fewer than two preceding
   gated rounds ⇒ not recurrent. Recurrence status of the round's significant
   findings is churn judgment input to this step. **Citation-flag population:**
   a flagged citation entry (artifact path, citation string, status) in the
   current dispatch's citation-check decision line
   (`skills/review/SKILL.md §4 step 1 sub-step (0a)`) is recurrent iff the
   same triple appears as flagged in the decision lines of **the two
   immediately preceding dispatches on S that ran the check** — current plus
   two preceding = **three consecutive dispatches**, the same threshold shape
   as the panel-finding population. **Actual consequence of citation-flag
   recurrence:** (a) recurrent citation flags are folded into the fix brief as
   **required fixes** (the `skills/review/SKILL.md §8 step 5` fix-brief
   clause); (b) they are recorded as **CHURN INPUT** to this churn judgment per
   the persistent-flags clause of
   `skills/review/SKILL.md §4 step 1 sub-step (0a)` — citation flags are
   notes.md decision-line entries, not significant findings, so their
   persistence does **not** itself fire the off-loop re-derivation consequence
   above. **Explicit precedence:** the arming-reform gate layer
   (`skills/review/SKILL.md §3 rule 3`) has absolute precedence — verdicts,
   corroboration, gate-line counts, and arming decisions are computed exactly
   per `skills/review/SKILL.md §3` rules 1–4; recurrence is **not an input to
   this layer**; the recurrence clauses are the **fix-strategy layer**,
   applied only after the gate and never changing whether a round arms.
   **Fix-strategy consequences (CP20):** (a) **recurrent arming-trigger
   findings** — if an armed fix round's arming-trigger findings are recurrent
   per the definition above, the fix is authored as
   **mandatory off-loop re-derivation** per `skills/review/SKILL.md §8 step 6`
   instead of a same-brief fix; the artifact still re-enters as a gated round
   per `skills/review/SKILL.md §8 step 5`. This does not change whether a
   round arms — it changes only how the fix is authored. (b) **recurrent
   findings that did not arm** — surfaced once per round in one aggregate captain line
   and noted in the loop-decision line.
7. **Terminal rounds and accept-with-residuals (CP14).** Terminality is derived, not stored. A round on slug S in workspace W is *terminal* iff there exists a `-fix` round dir under `workspaces/<W>/review-receipts/<S>/` with `NNN >= SESSION` and NNN lower than this round's NNN whose REVIEW-GATE line in the project gate log (per the Synthesis path pin) reads `verdict=ACCEPT` or `verdict=NEEDS_WORK`. The lookup is the log line whose `target=<S>` and `round_dir` name that dir — on grammar-v2 lines additionally `ws=<W>`-matched; grammar-v1 lines carry no `ws=` and match on target+round_dir alone. A fix round that HOLDed or ESCALATEd does **not** confer terminality — no valid gate outcome existed. No marker file, no new state — computed from existing round dirs and log lines. Terminality is session-scoped (`NNN >= SESSION`, the same bound as receipt freshness): a loop persisting across sessions gets one fresh fix-round budget per session. The first fix round on a slug is not itself terminal (no lower-NNN `-fix` dir exists); it may arm one further fix round under the normal arming rules; that second fix round and every later round on the slug are terminal — so a slug converges in at most ~3 gated rounds per session (initial round, first fix round, terminal round).

   **No arming in terminal rounds — one blanket rule.** In a terminal round **no fix round is armed, for any trigger**: corroborated blocker (E4), uncorroborated blocker (D2), or NEW corroborated warning (delta rule). Every restated arming sentence in this skill carries the carve-out "unless the round is terminal (§8 step 7)": rule 3's arming clause, the absorbed uncorroborated-blocker arming sentence, rule 4's warning/delta arming, §4 step 4's restated arming, and D2's consequences (`confirmed` ⇒ arms; `inconclusive` ⇒ does not arm — standing blocker under §7 step 2a; in a terminal round `confirmed` and `inconclusive` both become `⇒ documented residual`; `refuted` still drops).

   **Escalation is not arming.** E2 and E4 still fire in terminal rounds. A corroborated blocker escalates per E4 — the captain directs any continuation, recorded via a `captain-direction` line; any captain-directed further round is also terminal. A prior corroborated blocker re-filed or unknown escalates per E2 — prior corroborated blockers therefore never fold into residuals silently. Every uncorroborated blocker still gets full D2 adjudication; `confirmed`/`inconclusive` findings become **documented residuals**, `refuted` findings drop with their recorded rationale. NEW corroborated warnings (which would otherwise arm) also become documented residuals. The orchestrator records one line per terminal round:

   ```text
   residual-accept <slug>/<round-dir> residuals=<judge>:<id>[, <judge>:<id>...|none] carried-to=<downstream-slug|merge> note=<free text>
   ```

   `residuals=` lists every finding folded downstream (D2-confirmed/inconclusive uncorroborated blockers, **D3-confirmed/inconclusive excluded-receipt blocking findings (CP16)**, and NEW corroborated warnings at minimum). `carried-to=<downstream-slug>` is validated at the §8 step 2 transition gate against the dispatch target; `carried-to=merge` is permitted **only for code-phase slugs** (`<target>-code`).

   **Terminal-round gate line and the merge/completion tests.** A terminal round emits exactly one REVIEW-GATE line in the existing grammar: verdict as the gate computes it **per the CP16 emission rule (§3, Escalation triggers)** — HOLD per any mandated gate-time HOLD; **NEEDS_WORK on a corroborated blocker (an E4 round reads NEEDS_WORK; its E4 escalation is counted in `escalations=` and surfaced per its trigger line)**; ESCALATE iff an E1/E2 trigger fired in the round with no corroborated blocker and no HOLD; ACCEPT otherwise — **armed=none always**, with E2/E4 escalations counted in the existing `escalations=` field and surfaced per their trigger lines. The gate line is unchanged in grammar (no new field): a terminal round carrying residuals but no corroborated blocker still reads `verdict=ACCEPT` (or ESCALATE per the CP16 emission rule), `armed=none`, and round-verdict loop semantics are untouched. The §7 permit test and §8 step 1 completion test are **not** passed automatically (CP16): each residual that is a D2-`confirmed`/`inconclusive` uncorroborated blocker or a D3-`confirmed`/`inconclusive` excluded-receipt blocking finding is a standing blocker under §7 step 2a and blocks merge/completion until discharged per that step. For `carried-to=merge`, the existing captain inform line quoting the standing `residual-accept` line's residuals remains, and the captain's merge acceptance must be **recorded** as a discharge (a `captain-direction` line with `kind=finding-discharged` naming each standing finding) before the ticket is reported merge-ready. Residuals fold into the downstream brief as inherited constraints **by default**. Stop-and-think (§8 step 4) stays as the escape hatch; the captain may interject at any line.

## Synthesis

After each gate, return one convergence view:

- target, intent, artifact type, round id, panelists spawned
- corroborated blockers (path, defect_class, anchors, which judges concurred)
- ESCALATE-class secrets findings (reported to captain)
- what this adds / what this replaces (or "nothing added") — never dropped,
  same standing as the ESCALATE-class secrets bullet
- divergent / single-judge findings, which judge raised each, and the
  orchestrator's adjudication outcome for each blocking-touching conflict per rule 3, for each non-corroborated blocker per the rule-3 D2 duty, and for each excluded-receipt blocking finding per the rule-3 D3 duty (evidence,
  decision, rationale recorded in notes.md; D3 outcomes — confirmed / inconclusive / refuted — surface via the round's one aggregate inform-only captain line); non-blocking divergences are summarized by the divergence-aggregate line
- style/readability findings (recorded, non-gating, cap 5)
- round verdict (ACCEPT / NEEDS_WORK) and, on failure, the fix + re-dispatch plan
- whether another round is warranted, per the orchestrator's loop judgment (§8 step 3)

In addition, the orchestrator appends the following fixed-format lines to
the project gate log (session-scoped, orchestrator-appended only —
`logs/vibe.log` is a runtime warning log and is never grepped or edited
for this). **Synthesis path pin — the single normative path pin for this
skill:** the gate log lives at `workspaces/<project>/review-gate.log`,
where `<project>` is parsed from the round-dir path per `parse_project`
(the last `workspaces/<project>/review-receipts/` segment, the same rule
`validate_receipt.py` uses), never by globbing; unparseable ⇒
`ws=unknown` + one deviation line (existing clause unchanged).
Gate-log lines are appended via `python3 skills/review/assets/gate_log.py
<round-dir-path> <line>` (CP20), which derives the log path via
`parse_project` from the round-dir path — the orchestrator never types a
log path; unparseable ⇒ exit 2 with `ws=unknown reason=unparseable-round-dir`
and nothing written (the orchestrator records the deviation).

- `REVIEW-DISPATCH` — one per dispatch, every dispatch emits exactly one:
  `REVIEW-DISPATCH: target=<slug> ws=<ws> round_dir=<nNNN[-fix]> phase=<sweep|re-review|resolution-only> core=REVIEW-CORE-v1.4 classes=defect-classes-v1 overlay=<name> dir_precreated=true`
- `REVIEW-GATE` — exactly one per gate evaluation over an EXISTING round
  dir, HOLD outcomes included; resolution-only dirs emit no REVIEW-GATE line;
  the per-target REVIEW-GATE count equals the gated round dirs:
  `REVIEW-GATE: target=<slug> ws=<ws> round_dir=<nNNN[-fix]> n_collected=<k> n_valid=<j> verdict=<ACCEPT|NEEDS_WORK|HOLD|ESCALATE> corroborated_blockers=<n> uncorroborated_blockers=<m> classification_divergences=<d> armed=<fix|none> cap_used=<i>/2 relays=<r> escalations=<e>`
  Field note: `cap_used=<i>/2` — informational count of session `-fix` round
  dirs on this slug; carries no normative force (the former fix-round cap is
  retired); i may exceed 2; a terminal round (§8 step 7) always emits
  `armed=none`.
  Field note (CP16): `uncorroborated_blockers=<m>` is a **per-round, post-D2 count over this round's VALID sweep receipts only**: non-corroborated `blocking: true` findings whose D2 decision is `confirmed` or `inconclusive` (`refuted` not counted); HOLD-carve-out lines appended without D2 coverage count all non-corroborated `blocking: true` findings from valid receipts. **m is not the §7 step 2a standing-blocker count**: m covers one round's valid receipts, while the standing-blocker test spans all fresh gated rounds of the slug and includes D3-class and unverified findings; the two numbers are not expected to agree. Blocking findings in excluded or stale receipts are never counted in m. Applicability: rounds whose earliest dispatch record carries `cp=CP16` or later; earlier lines keep their as-emitted counts (never recomputed).
  Field note (CP16): `verdict=ESCALATE` is emitted only per the §3 Escalation triggers gate-line emission rule (CP16, Cii) — that rule is the normative emission condition for `verdict=ESCALATE`.
- `REVIEW-HOLD` — one per pre-dispatch missing-dir HOLD, excluded from the
  REVIEW-GATE count identity:
  `REVIEW-HOLD: target=<slug> ws=<ws> round_dir=<nNNN[-fix]> reason=<missing-dir> mkdir_verified=<true|false> rearmed=<nNNN> core=REVIEW-CORE-v1.4`
- Log-line grammar is closed and versioned: **grammar v1** (pre-CP14, as-emitted, never rewritten) and **grammar v2** (CP14 — adds `ws=<ws>` immediately after `target=<slug>` on REVIEW-DISPATCH/REVIEW-GATE/REVIEW-HOLD and the `phase=` enum `<sweep|re-review|resolution-only>`). Each log line ends at the final field shown (REVIEW-GATE ends at `escalations=<e>`); no additional fields, no parenthetical or contextual annotations after any value, no extra line types; finding detail, warning lists, and phase markers go to notes.md and captain surface lines, never into the log line. Consumers MUST accept both grammars, and verification greps must use version-invariant field anchors (e.g. `target=<slug>` followed by any `ws=` value), since exact-substring greps break on inserted text between fields. `ws` is parsed from the round-dir path (`workspaces/<project>/…`, the same rule as `validate_receipt.py`'s `parse_project`); unparseable ⇒ `ws=unknown` + one deviation line.

Every REVIEW-DISPATCH line is appended before the spawn it describes; every
gate evaluation over an existing round dir appends exactly one REVIEW-GATE
line; every pre-dispatch missing-dir HOLD appends one REVIEW-HOLD line. Any
deviation from the append-before-spawn ordering — a REVIEW-DISPATCH line
observed after the spawn it describes — is surfaced as a deviation in the
synthesis.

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
  sibling, so it is never collected as a receipt. The same per-round-dir `RELAY-NOTE.md` also carries the validation section (§4 step 2: one `validation judge=<token> exit=<0|1|2> defects=<...>` line per receipt) and records validator emission-defect records (id-format, overlay-pin, style-cap) plus orchestrator-detected resolved-line emission defects (malformed, absent, or contradictory `resolved:` lines — an id both re-filed and listed resolved is a contradiction, treated as unresolved); the mandate is unchanged — one `RELAY-NOTE.md` per round dir, never a `.json` sibling, never collected as a receipt. The same per-round-dir `RELAY-NOTE.md` also records, at dispatch time, each dispatch's carried id lists — one line per judge per dispatch: `carried judge=<token> step=<2|3> ids=<round-dir-qualified-id>[, ...]|none` — the durable ground truth for solicitedness of `resolved:` dispositions under §7 step 2a (readable post-compaction; a dispatch that carried ids without writing the lines is a protocol deviation).
- Helper mandate (CP20): receipt persistence goes through
  `skills/review/assets/persist_receipt.py` from the staged emission (§2,
  §4 step 2), notes.md lines through `skills/review/assets/record.py`
  (sole append writer, append-only), and gate-log lines through
  `skills/review/assets/gate_log.py` (path derived via `parse_project`);
  heredoc, echo, and edit/in-place writes are banned on round-dir receipt
  paths and record files — gitignored scratch inputs (e.g.
  `workspaces/<project>/.scratch/`) may use any write mechanism.
  **Degraded-mode carve-out (interpreter-unavailable):** when python3 is
  unavailable, the `## Degraded mode` section of the repo-root `AGENTS.md`
  is the sanctioned fallback for this mandate: receipt persistence via
  `write_file` with the exact fenced-extraction bytes followed by read-back
  byte-compare, and notes.md / gate-log / RELAY-NOTE lines via `>>` shell
  append redirection — with the heredoc/echo/edit-in-place ban on record
  files unchanged (degraded mode changes the mechanism, never the
  byte-identical provenance requirement).
- Absent or malformed fenced output ⇒ the normal rule-1 respawn → exclusion →
  HOLD path (unchanged).
- Documented residual: reviewer `bash` remains available and shell redirection
  is not blocked at the profile layer — behavioral only, documented, not
  enforced; do not use it to write files.
- One dispatch per panelist per round; do not re-spawn a panelist mid-phase —
  except that a panel slot silently evicted by the harness's live-child limit
  **is respawned fresh** (REVIEW-CORE v1.4 rule 20). Never keep idle
  non-review children alive while a panel is live (REVIEW-CORE v1.4 rule 20).
- The panel size is 3 spawns per round; the harness enforces its own
  live-child limit (silently closing the longest-finished idle child; respawn
  evicted panel slots fresh, wait-and-retry once on a blocked spawn then
  report). New skills/profiles need a session restart to register.
- Dispatches never contain `mkdir` language and never instruct a panelist to
  create any directory — the round dir is always pre-created and verified
  orchestrator-side (§4 step 1).
- Spawn names embed the slug: `<slug>-n<NNN>[-fix]-reviewer-<judge>` (verify-executor: `<slug>-n<NNN>-verify`); the slug is sanitized to one path segment — characters outside `[A-Za-z0-9._-]` are replaced with `-`.
- Captain-direction record: one notes.md line for any captain-discharged armed round, declined verification, captain-directed further round, or standing-finding discharge (CP16): `captain-direction <slug>/<round-dir> kind=<armed-round-discharged|verification-declined|further-round-directed|finding-discharged|branch-cleanup-authorized|gate-duplicate-resolved> detail=<free text>`; the discharge vehicle (CP16) is a `captain-direction` line with `kind=finding-discharged` naming the finding as `<round-dir>/<judge>:<id>` in `detail=`. Captain merge-decision lines for post-ACCEPT deltas are out-of-protocol overrides, recorded for audit only; they do not discharge §7 clause failures (`kind=finding-discharged` names standing findings only); recovery is a fresh plain round per §7 step 3.
- If a panelist fails to produce a valid receipt, record it as a quorum
  reduction in the gate — do not silently substitute another subagent.
- Do not use `ask_user_question` for review topics — discuss inline in the
  conversation.
