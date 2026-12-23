#!/usr/bin/env python3
"""Compute-only gate script (CP23 chunk P3.1-fix; TOOL_VERSION 1.2).

Deterministic computations of the §3 manual corroboration gate (normalization,
canonicalization, key matching, divergence and NEWness counting) are delegated
to this versioned script. It emits counts, rosters, and flags only and writes
nothing anywhere. ALL judgment remains the orchestrator's (see Out-of-scope
judgments below). Normative homes (lockstep): skills/review/SKILL.md §3 rules
1-4 (collection, validity, quorum input counts, corroboration key, classification
divergence, rule-4 NEW matching), §3 anchor-tolerance and the CP11 anchor
canonicalization pipeline (implemented here, version-locked
`canonicalization=v1`, re-checked in P6.1 against
skills/review/assets/gate-canonicalization-v1.md), §2 finding-id norm (id-format
and cross-reference tests), §8 step 6 (churn NEW-count over the
orchestrator-declared significant-ids population), and the Synthesis
`gate-compute` notes.md record kind (appended by the orchestrator via
record.py, never by this tool).

Invocation:
  python3 <vibe-root>/skills/review/assets/gate_compute.py \\
      <round-dir-path> <slug> <vibe-root> [--significant-ids <id,id,...>]

Declared inputs (all read-only, all hashed before/after every run):
  <round-dir-path>  the round dir (<vibe-root>/workspaces/<project>/
                    review-receipts/<slug>/n<NNN>[-fix]). <project> is parsed
                    from this path (last workspaces/<project>/review-receipts/
                    segment, the same rule validate_receipt.py uses), never by
                    globbing.
  <slug>            target slug (cross-reference slug-containment test and
                    prior-set enumeration).
  <vibe-root>       vibe root; also the repo root for the vibe project itself
                    (see the path-normalization honest-scoping note below).
  SESSION marker    read from <slug-dir>/SESSION (derived from the round-dir
                    path: dirname(round-dir)/SESSION). Value: exactly ASCII
                    zero-padded 3 digits, compared raw with no stripping —
                    any surrounding whitespace or trailing newline (ASCII or
                    non-ASCII) yields session=missing, per the §3 SESSION
                    marker spec (no trailing newline). Missing/unreadable/
                    unparseable ⇒ flag session=missing (see below).
  the round dir's rule-1 receipts — collected by exact filename, §3 rule 1
                    "only": reviewer-ds.json, reviewer-m5f.json,
                    reviewer-nano.json (the three panel-judge sweep
                    receipts). Any other reviewer-*.json present in the dir
                    (legacy glm/glmf receipts, pre-CP14 reviewer-<judge>-res.json
                    advisories, reviewer-verify.json verify receipts) is never
                    collected. The judge token is the filename token; the
                    receipt's self-attested reviewer field is not used for
                    identity. The wider JUDGE_TOKENS vocabulary
                    (glm/ds/m5f/nano/glmf) is kept solely for
                    cross-reference and member-token parsing.
  the round dir's RELAY-NOTE.md validation lines — consumed for inform only
                    (rule 1: emission-validation results are record-consumption-
                    for-inform, never a gate-time precondition; id-format and
                    overlay-pin defects are RELAY-NOTE emission defects only,
                    never automatic exclusion). Emitted back as the inform
                    count relay_validation=<lines>/<lines-with-defects>.
  the round dir's RELAY-NOTE.md persist lines — `persist judge=<token>
                    sha256=<h|-> compare=<match|mismatch>
                    source=fenced-emission`, appended per persistence by
                    persist_receipt.py (or the AGENTS.md degraded-mode shell
                    fallback; the latest line per judge wins). Consumed for
                    the rule-1 provenance cross-check on the current round
                    dir's collected receipts: a collected receipt counts as
                    produced by the persistence helper from the in-band
                    fenced emission iff its judge's persist line has
                    compare=match and, when the line carries a hash
                    (sha256 != '-'), a hash equal to the recomputed sha256 of
                    the receipt bytes. An absent line, compare=mismatch, or a
                    hash disagreement ⇒ the receipt is treated as missing for
                    rule 1 (excluded from n_valid and from every
                    valid-receipt-gated computation); the orchestrator
                    records the kind=receipt-content-not-emission deviation.
                    sha256=- (degraded mode, no hash tool) relies on compare=
                    alone. Provenance-failed receipts' findings remain
                    indexed for the E1 secrets scan (E1 spans any receipt on
                    disk, valid or excluded alike). The cross-check does not
                    apply to rule-4 prior-set receipts.
  prior fresh round dirs' receipts — the rule-4 prior set: round dirs of the
                    slug that PRECEDE the current round dir in the §7 step-1
                    ordering (numeric NNN, `-fix` above plain at equal NNN),
                    with NNN >= SESSION, excluding resolution-only dirs.
                    Resolution-only exclusion derives from the REVIEW-DISPATCH
                    phase= lines (phase=resolution-only, historical
                    phase=resolution) in workspaces/<project>/review-gate.log
                    (parse_project-derived path; latest dispatch per
                    target/round_dir wins). If the gate log is absent or
                    unparseable, no dir is treated as resolution-only — the
                    orchestrator's direct read prevails for the prior set.
                    Prior-set population semantics: rule 4's prior set is
                    "prior same-target sweep receipts", so each prior dir
                    contributes exactly its three rule-1 sweep receipts
                    (reviewer-ds.json, reviewer-m5f.json, reviewer-nano.json)
                    — resolution-only dirs are excluded from the prior set
                    (their receipts serve the D1c prior-blocker duty only),
                    while fix-round re-review receipts are ordinary sweep
                    receipts and prior-set members. Only kind:"DEFECT"
                    findings from prior receipts enter rule-4 matching (rule
                    1 indexes only DEFECT findings); non-DEFECT prior
                    findings never suppress new_corroborated/churn_new.
  --significant-ids <id,id,...>  optional; the orchestrator-declared
                    significant-findings population for the §8 step 6 churn
                    NEW-count. Significance is an INPUT, never derived. Members
                    are `<judge>:<id>` tokens, parsed at the first known
                    judge-token prefix (so n003-fix/ds:F4 parses as judge ds,
                    id F4, per the §3 parse rule); duplicates are deduplicated.

Read-only guarantee: every input file is opened "rb" only; this tool writes
nothing anywhere (no tempfiles, no logs, no records). Internally, the sha256 of
every input file is computed before processing and again after all computation;
a mismatch ⇒ exit 2 error=input-mutated; an unreadable re-read ⇒ exit 2
error=internal-error. External drill (same pattern as
validate_receipt.py): sha256 of all inputs identical before/after every run.

Stdout: exactly one machine-parseable line. On success (exit 0):
  gate-compute slug=<slug> round=<round-dir-basename> session=<NNN|missing>
    canonicalization=v1 tool_version=<v> n_collected=<n> n_valid=<n>
    groups=<roster|none> classification_divergences=<n> new_corroborated=<n|->
    crossref=<list|none> global=<list|none> title_anchor=<list|none>
    secrets_relay_required=<0|1> churn_new=<n|-> significant_missing=<n|->
    relay_validation=<n/n|->
(field order fixed; values contain no spaces — rosters join members with "+"
and groups with ";", flag lists with ",". Recorded finding ids are
schema-valid arbitrary strings, so output tokens percent-escape the
grammar-structural characters — '%' itself, the pinned ASCII whitespace
class, ';', '+', and ',' — each as %<HEX> (two uppercase hex digits; all are
below 0x80, so decoding %XX reverses the escaping unambiguously); every other
character passes through raw and an emitted id decodes back to the recorded
id exactly).
Rosters and flag lists are sorted (members by judge then id) so output is
deterministic. On exit 2 the single stdout line is `gate-compute error=<token>`
(tokens: usage, round-dir-missing, round-dir-name, input-mutated —
reserved for the hash-disagreement branch — and internal-error).
Diagnostics go to stderr.

Field semantics (counts/rosters/flags only — no verdicts):
  n_collected              number of collected reviewer-<judge>.json receipts
                           in the current round dir.
  n_valid                  count of valid receipts (rule 1, ordered tests:
                           staleness FIRST from the round dir's NNN alone
                           (NNN < SESSION ⇒ excluded), then parse as
                           review-v1.1 (strict UTF-8, JSON, schema_version
                           literal, required fields/types per the frozen schema
                           asset — a JSON-valid doc that is not an object, or
                           whose findings is not a list, is schema-invalid and
                           excluded, never an abort), then verdict consistency
                           (REVIEW-CORE rule 10: NEEDS_WORK iff >= 1
                           blocking:true finding), then the rule-1 provenance
                           cross-check against the RELAY-NOTE persist line
                           (absent line, compare=mismatch, or hash
                           disagreement ⇒ treated as missing).
                           Emitted as a COUNT ONLY — the quorum/HOLD decision
                           (n_valid < 2 ⇒ HOLD) stays with the orchestrator.
                           session=missing caveat: when the SESSION marker is
                           missing, the freshness test is uncomputable, n_valid
                           counts receipts passing the other tests, and the
                           orchestrator HOLDs per §3 (missing SESSION) regardless
                           of the count; prior-set-dependent counts are `-`.
  groups                   candidate key-match groups (rosters): connected
                           components of the pairwise anchor-match graph within
                           each (normalized path, defect_class) bucket over
                           DEFECT findings of VALID receipts, keeping components
                           with members from >= 2 distinct receipts. Members are
                           `<judge>:<id>` (the id in output-escaped form; it
                           decodes to the recorded, unstripped id).
                           NOTE: line-anchor tolerance (|Δline| <= 5) is not
                           transitive, so a component may contain pairs that do
                           not directly match — the orchestrator confirms each
                           candidate group by direct read of the persisted
                           receipt bytes (the canonical confirmation split).
                           No exclusion is applied at formation: cross-reference
                           ids, GLOBAL-anchored findings, and title-anchored
                           findings remain in candidate groups and are identified
                           by the flag fields for the orchestrator's mapping.
  classification_divergences  count of unordered pairs of findings from
                           DISTINCT VALID receipts whose normalized paths are
                           equal, anchors match under the step-3 tolerance (CP11
                           canonicalization for markdown section anchors), at
                           least one member is kind DEFECT, and the pair's kind
                           or defect_class differ (rule 3). Count only; the
                           divergence-aggregate line is orchestrator-written.
  new_corroborated         count of individual non-blocking findings
                           (members with blocking == false of ANY candidate
                           group — mixed blocking/non-blocking groups included;
                           only members whose blocking flag is not False are
                           skipped) that match NOTHING in the rule-4 prior set
                           under rule-4 matching (per
                           artifact type: code = (normalized path, defect_class)
                           only; markdown = (path, defect_class) + section anchor
                           equal after CP11 canonicalization; claim = (path,
                           defect_class) + anchor under the step-3 tolerance).
                           `-` when session=missing (prior set uncomputable).
                           Before the orchestrator's cross-reference/GLOBAL/
                           title-anchor exclusions; the flags identify affected
                           members and the orchestrator's direct read prevails.
  crossref                 `<judge>:<id>` list of findings of VALID receipts
                           whose id is a cross-reference per rule 3: after the
                           CP13 self-prefix strip (an id beginning with the
                           emitting receipt's own judge token plus one
                           non-alphanumeric delimiter is tested without that
                           prefix), the id contains a judge token
                           (glm/ds/m5f/nano/glmf) OTHER THAN the emitting
                           receipt's own judge token (anchor-rules sub-rule
                           (f); validate_receipt.py id_format_ok does the
                           same), delimited by non-alphanumerics,
                           OR contains a round-dir identifier on disk for this
                           slug (case-insensitive containment), OR contains the
                           slug (case-insensitive containment).
  global                   `<judge>:<id>` list of findings of VALID receipts
                           that are GLOBAL-anchored (normalized path == GLOBAL,
                           or anchor section == the literal GLOBAL). The GLOBAL
                           discriminator (GLOBAL-anchored findings never form a
                           corroboration group) is applied by the orchestrator.
  title_anchor             `<judge>:<id>` list of findings of VALID receipts in
                           markdown rounds whose RAW anchor's first segment
                           (split at `>`/`/`, pinned-whitespace-trimmed) carries
                           exactly one leading `#` (the H1 marker form; a first
                           segment that is exactly `#` — the degenerate
                           single-`#` H1 marker — counts as well). The
                           backstop is evaluated on the raw anchor before
                           canonicalization. Honest scoping: anchors citing a
                           title without the `#` marker, or with the title in a
                           non-first segment, are not mechanically detectable —
                           the orchestrator's direct read prevails.
  secrets_relay_required   1 iff any finding with defect_class
                           secrets-security appears in ANY receipt read by this
                           run (current round dir, valid or excluded alike, plus
                           the rule-4 prior-set receipts). Honest scoping: E1's
                           target-wide duty spans EVERY round dir of the target
                           (stale and resolution-only dirs included), which are
                           outside this script's declared inputs — the
                           orchestrator's direct read prevails for those dirs.
  churn_new                count of --significant-ids members resolvable to a
                           current-round finding (judge token + recorded id,
                           any collected receipt) that match nothing in the
                           rule-4 prior set under rule-4 matching extended to
                           blockers (§8 step 6). `-` when the option is absent
                           or session=missing.
  significant_missing      count of --significant-ids members not resolvable to
                           a current-round finding (`-` when the option is
                           absent or session=missing).
  relay_validation         inform count <validation-lines>/<lines-with-defects>
                           from the round dir's RELAY-NOTE.md validation
                           section; `-` when RELAY-NOTE.md is absent.
  tool_version            the script's own version (the TOOL_VERSION
                           constant), emitted for record correlation; the
                           orchestrator copies it verbatim into the
                           gate-compute notes.md record's `tool_v=` field
                           (§4 step 3).

Anchor matching (step-3 tolerance, round artifact type = artifact_type of the
first VALID collected receipt; fallback, crash-guarded: the artifact_type
of the first collected receipt whose parsed doc is a JSON object — a
JSON-valid non-object doc is skipped, never an abort — so the fallback
yields None when every collected doc is a non-object or the first object
doc carries no artifact_type; with artifact_type None the unknown-type
rules apply: section anchors match on raw equality (CP11 is markdown-only),
claim path:line forms are not recognized, and rule-4 matching yields no
matches — the orchestrator's direct read prevails):
  modes: line {line:n} / section {section:s} / GLOBAL (section == "GLOBAL") /
  claim path:line (claim rounds only: a {line:n} anchor with the finding's
  path, or a section string of the form `<path>:<digits>`). Different modes
  never match. GLOBAL matches only GLOBAL. line anchors match with
  |line_a - line_b| <= 5 (code and headingless-prose tolerance; claim
  path:line additionally requires identical normalized path). markdown section
  anchors match when the canonical segment lists are equal element-wise
  (separator identity `>` vs `/` is NOT compared — the pinned comparison
  object); non-markdown section anchors match on raw string equality (CP11
  applies to markdown section anchors only).

Path normalization (rule 1): backslashes → slashes; leading "./" stripped;
`GLOBAL` matches only `GLOBAL`; otherwise case-sensitive. Honest scoping: the
repo-root prefix strip is implemented against <vibe-root> (the declared root
input — the repo root for the vibe project itself); absolute paths outside
<vibe-root> keep their absolute form, so receipts citing the same file in
different roots may not key-match — the orchestrator's direct read prevails on
any resulting key divergence.

CP11 canonicalization pipeline (version-locked canonicalization=v1) — applies
to markdown section anchors only; defect_class labels and blocking flags are
never canonicalized. Split the raw section string at each `>` and `/`
separator; trim each segment's leading/trailing whitespace BEFORE any step;
canonicalize each trimmed segment by S1-S4+S7 in order; the canonical segment
list is the pinned comparison object (element-wise; separator identity not
compared) and the rejoined string (canonical segments joined by the original
separator characters) is a display serialization only. Pinned whitespace class
everywhere: exactly ASCII space (U+0020), TAB (U+0009), LF (U+000A), CR
(U+000D), FF (U+000C), VT (U+000B); non-ASCII whitespace (NBSP U+00A0, U+3000)
passes through unchanged. Steps per trimmed segment, in order:
  S1  case-fold: ASCII-only lowercase; non-ASCII characters pass through.
  S2  leading-`#` strip: remove a maximal run of leading `#` characters plus
      any pinned-class whitespace immediately following that run
      (regex ^#+[pinned-ws]*). Interpretation note: interleaved `#`/whitespace
      prefixes (e.g. `# # A`) are not re-stripped — not evidenced in the
      worked-examples table; orchestrator direct read prevails.
  S3  separator unification: replace every maximal run of ASCII `-`, `_`, or
      Unicode dashes U+2010-U+2015 with one ASCII space (lookalikes outside the
      class, e.g. U+2212 MINUS SIGN, pass through unchanged).
  S4  whitespace collapse: replace every run of pinned-class whitespace with
      one ASCII space; trim ends.
  S7  ordinal alias: if the segment matches ^(?:step )?(?:chunk|c) ?(\\d+)$
      (compiled with re.ASCII so \\d is ASCII digits only), replace the whole
      segment with chunk<N> (N = captured digits as a decimal integer, leading
      zeros stripped); otherwise unchanged. S5/S6 are not part of the pipeline.
The worked-examples table in SKILL.md §3 (17 rows) is the normative check;
the executor's scratch unit checks (gitignored, not committed) verify every
row's canonical forms and match/no-match result against this implementation.

Out-of-scope judgments (ALL remain the orchestrator's; this tool emits counts,
rosters, and flags only — never verdicts, arming, or adjudications):
  validity exceptions, respawn decisions, D2/D3 adjudication, conflict
  investigation, quorum/HOLD decisions, group confirmation and blocker mapping
  (blocking-flag conjunct, cross-reference exclusion, GLOBAL discriminator,
  title-anchor backstop), verdict, arming, escalation, and significance
  judgments (the --significant-ids population is an orchestrator input).

Degraded mode: when python3 is unavailable, the orchestrator records one
per-session notes.md line "helpers unavailable reason=interpreter-unavailable"
plus one inform-only captain line, and performs the gate computation manually
for the rest of the session (per the repo-root AGENTS.md ## Degraded mode
section); the byte-identical provenance requirements are unchanged.

Exit codes: 0 = success (single counts line emitted); 2 = execution error
(usage error: wrong argument count, unknown option, empty --significant-ids
value, empty slug; round dir missing; round-dir basename not n<NNN>[-fix];
input mutated during the run (hash disagreement; an unreadable re-read is
internal-error); unexpected exception). On exit 2 the orchestrator
retries the invocation once; if the error persists it records the defect and
falls back to manual computation.
"""

import hashlib
import json
import os
import re
import sys

TOOL = "gate_compute"
# Changelog 1.0 (CP23 chunk P3.1): initial version — compute-only gate script
# implementing the CP11 canonicalization pipeline (canonicalization=v1) and the
# §3 rules 1-4 deterministic computations; emits counts/rosters/flags only.
# Changelog 1.1 (CP23 chunk P3.1-fix, review slug flowspeed-gatecode n001-fix):
# adjudicated fixes — findings-access guards so a JSON-valid but
# schema-invalid receipt is excluded from n_valid instead of aborting the run
# (rule 1); rule-1 collection pinned to the exact three sweep-receipt
# filenames; RELAY-NOTE persist-line provenance cross-check (treated as
# missing for rule 1); own-token exclusion in the cross-reference scan
# (anchor-rules sub-rule (f)); DEFECT-only prior-set findings for rule-4
# matching; re.ASCII on the SESSION/ROUND_DIR/PATHLINE/VALIDATION regexes with
# the ASCII zero-padded 3-digit SESSION form pinned; dead canon_anchor_string
# removed; degenerate single-"#" title anchor handled. Output grammar, receipt
# schema, and gate-log grammar unchanged; canonicalization=v1 unchanged.
# Changelog 1.2 (CP23 chunk P3.2, flowspeed-gatecode/n001-fix residuals
# R1-R5, orchestrator-directed): R1 rule-4 new_corroborated counts per
# member — only members whose blocking flag is not False are skipped, so
# mixed blocking/non-blocking candidate groups are no longer skipped
# whole; R2 an OSError on the read-only re-hash re-read emits
# error=internal-error (error=input-mutated is reserved for the
# hash-disagreement branch); R3 recorded finding ids in output tokens are
# percent-escaped for the grammar-structural characters ('%' itself, the
# pinned ASCII whitespace class, ';', '+', ',') so a schema-valid
# space-containing id cannot break the single-line output grammar; R4 the
# SESSION marker is compared raw with no str.strip(), so any
# whitespace-padded marker yields session=missing per the §3 marker spec
# (ASCII zero-padded 3 digits, no trailing newline); R5 the docstring pin
# for the artifact_type fallback is updated to match the crash-guard
# behavior (JSON-valid non-object receipts are skipped; artifact_type may
# stay None and the unknown-type rules apply). Output grammar, receipt
# schema, and gate-log grammar unchanged; canonicalization=v1 unchanged.
TOOL_VERSION = "1.2"
CANONICALIZATION = "v1"

SCHEMA_VERSION = "review-v1.1"
ARTIFACT_TYPES = frozenset({"design", "plan", "code", "prose", "claim"})
MARKDOWN_TYPES = frozenset({"design", "plan", "prose"})
VERDICTS = frozenset({"ACCEPT", "NEEDS_WORK"})
FINDING_KINDS = frozenset({"DEFECT", "UNVERIFIABLE", "STYLE_READABILITY", "NIT"})
# Closed enum from skills/review/assets/defect-classes-v1.md (frozen asset).
DEFECT_CLASSES = frozenset({
    "correctness", "error-handling", "secrets-security", "concurrency-race",
    "resource-lifecycle", "data-loss", "boundary-validation",
    "interface-contract", "state-consistency", "performance", "portability",
    "dependency", "factual-accuracy", "missing-requirement",
    "readability-blocker",
})
JUDGE_TOKENS = ("glm", "ds", "m5f", "nano", "glmf")
LINE_TOLERANCE = 5  # step-3 line-anchor tolerance |line_a - line_b| <= 5

# --- CP11 canonicalization pipeline (canonicalization=v1) -------------------
# Pinned whitespace class: exactly ASCII space, TAB, LF, CR, FF, VT.
PINNED_WS = " \t\n\r\f\v"
SEPARATOR_CHARS = ">/"
S2_RE = re.compile(r"^#+[ \t\n\r\f\v]*")          # S2 leading-# strip
S3_RE = re.compile(r"[-_\u2010-\u2015]+")          # S3 separator unification
S4_RE = re.compile(r"[ \t\n\r\f\v]+")              # S4 whitespace collapse
S7_RE = re.compile(r"^(?:step )?(?:chunk|c) ?(\d+)$", re.ASCII)  # S7 ordinal alias

# §3 rule 1 collects exactly these three sweep-receipt filenames ("only");
# the wider JUDGE_TOKENS vocabulary is kept solely for cross-reference and
# member-token parsing.
RULE1_RECEIPTS = (("ds", "reviewer-ds.json"), ("m5f", "reviewer-m5f.json"),
                  ("nano", "reviewer-nano.json"))
ROUND_DIR_RE = re.compile(r"^n(\d+)(-fix)?$", re.ASCII)
SESSION_RE = re.compile(r"\d{3}", re.ASCII)  # ASCII zero-padded 3 digits only
VALIDATION_LINE_RE = re.compile(
    r"^validation judge=(\S+) exit=(\d+) defects=(\S+)$", re.ASCII)
PERSIST_LINE_RE = re.compile(
    r"^persist judge=(\S+) sha256=(\S+) compare=(match|mismatch) "
    r"source=fenced-emission$", re.ASCII)
PATHLINE_RE = re.compile(r"^(.*):(\d+)$", re.ASCII)  # claim path:line form
TITLE_RE = re.compile(r"^#([^#]|$)")  # raw H1 title-anchor form, incl. the
                                      # degenerate single-"#" segment
MEMBER_TOKEN_RE = re.compile(r"(glm|ds|m5f|nano|glmf):")  # §3 member parse rule
RESOLUTION_PHASES = frozenset({"resolution-only", "resolution"})


def ascii_lower(s):
    """S1 case-fold: ASCII-only lowercase; non-ASCII characters pass through."""
    return "".join(
        chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s
    )


def canon_segment(seg):
    """S1-S4+S7 in order on an already pinned-whitespace-trimmed segment."""
    s = ascii_lower(seg)                            # S1
    s = S2_RE.sub("", s, count=1)                   # S2
    s = S3_RE.sub(" ", s)                           # S3
    s = S4_RE.sub(" ", s).strip(PINNED_WS)          # S4 (collapse + trim ends)
    m = S7_RE.match(s)                              # S7
    if m:
        s = "chunk%d" % int(m.group(1))
    return s


def split_anchor(raw):
    """Split a raw section string at each `>` and `/` separator.

    Returns (segments, separators): segments is the list of raw segment
    strings; separators[i] is the original separator character between
    segments[i] and segments[i+1].
    """
    segments = []
    separators = []
    cur = []
    for ch in raw:
        if ch in SEPARATOR_CHARS:
            segments.append("".join(cur))
            separators.append(ch)
            cur = []
        else:
            cur.append(ch)
    segments.append("".join(cur))
    return segments, separators


def canon_segments(raw):
    """The pinned comparison object: the canonical segment list of a raw
    section anchor (pre-step trim per segment, then S1-S4+S7 per segment)."""
    segments, _ = split_anchor(raw)
    return [canon_segment(seg.strip(PINNED_WS)) for seg in segments]


# --- Path normalization (rule 1) -------------------------------------------

def normalize_path(p, vibe_root):
    """Rule-1 normalized path: backslashes to slashes, leading "./" stripped,
    a leading <vibe-root>/ prefix stripped (honest scoping: the repo-root
    prefix strip is implemented against the declared vibe-root input; absolute
    paths outside it keep their absolute form), otherwise case-sensitive.
    `GLOBAL` matches only `GLOBAL`."""
    if p == "GLOBAL":
        return "GLOBAL"
    p = p.replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    root = vibe_root.rstrip("/") + "/"
    if p.startswith(root):
        p = p[len(root):]
    return p


# --- Anchor modes and step-3 matching ---------------------------------------

def anchor_mode(f, artifact_type):
    """Classify a finding's anchor. Returns (mode, path, line, section):
    mode in {line, section, global, pathline, none}; path/line/section carry
    the mode-specific payload (path for line/pathline, section string for
    section). Claim rounds treat {line:n} anchors and `<path>:<digits>`
    section strings as path:line anchors."""
    a = f.get("anchor")
    if not isinstance(a, dict):
        return ("none", None, None, None)
    if "section" in a and isinstance(a["section"], str):
        s = a["section"]
        if s == "GLOBAL":
            return ("global", None, None, s)
        if artifact_type == "claim":
            m = PATHLINE_RE.match(s)
            if m:
                return ("pathline", m.group(1), int(m.group(2)), s)
        return ("section", None, None, s)
    if "line" in a and _is_int(a["line"]):
        if artifact_type == "claim":
            return ("pathline", f.get("path"), a["line"], None)
        return ("line", f.get("path"), a["line"], None)
    return ("none", None, None, None)


def anchors_match(m1, m2, artifact_type, vibe_root):
    """Step-3 anchor tolerance between two anchor modes (see docstring)."""
    if m1[0] != m2[0]:
        return False  # anchors in different modes never match
    mode = m1[0]
    if mode == "global":
        return True  # GLOBAL matches only GLOBAL
    if mode == "line":
        return abs(m1[2] - m2[2]) <= LINE_TOLERANCE
    if mode == "pathline":
        p1, p2 = m1[1], m2[1]
        if not isinstance(p1, str) or not isinstance(p2, str):
            return False
        return (normalize_path(p1, vibe_root) == normalize_path(p2, vibe_root)
                and abs(m1[2] - m2[2]) <= LINE_TOLERANCE)
    if mode == "section":
        if artifact_type in MARKDOWN_TYPES:
            # CP11 canonicalization: element-wise on the canonical segment
            # lists; separator identity is not compared.
            return canon_segments(m1[3]) == canon_segments(m2[3])
        return m1[3] == m2[3]  # non-markdown: raw equality (CP11 markdown-only)
    return False  # mode "none"


# --- Finding-id tests (rule 3 / §2 id norm) --------------------------------

def is_crossref(fid, own_token, rdirs_on_disk, slug):
    """Rule-3 cross-reference test with the CP13 self-prefix strip applied
    first: an id beginning with the emitting receipt's own judge token plus one
    non-alphanumeric delimiter is tested without that prefix. The judge-token
    scan skips the emitting receipt's own token (anchor-rules sub-rule (f)):
    only a FOREIGN judge token delimited by non-alphanumerics makes the id a
    cross-reference (validate_receipt.py id_format_ok does the same)."""
    if (own_token in JUDGE_TOKENS and fid.startswith(own_token)
            and len(fid) > len(own_token)
            and not fid[len(own_token)].isalnum()):
        fid = fid[len(own_token) + 1:]
    for tok in JUDGE_TOKENS:
        if tok == own_token:
            continue  # own judge token is not a cross-reference (sub-rule (f))
        if re.search(r"(?<![A-Za-z0-9])" + re.escape(tok) + r"(?![A-Za-z0-9])",
                     fid):
            return True
    low = fid.lower()
    if any(rd.lower() in low for rd in rdirs_on_disk):
        return True
    if slug and slug.lower() in low:
        return True
    return False


def is_title_anchor(f, artifact_type):
    """Title (H1) anchor backstop input: markdown rounds only; the RAW anchor's
    first segment (split at `>`/`/`, pinned-whitespace-trimmed) carries exactly
    one leading `#`. Evaluated on the raw anchor before canonicalization."""
    if artifact_type not in MARKDOWN_TYPES:
        return False
    a = f.get("anchor")
    if not isinstance(a, dict) or not isinstance(a.get("section"), str):
        return False
    first_segment, _ = split_anchor(a["section"])
    return bool(TITLE_RE.match(first_segment[0].strip(PINNED_WS)))


def is_global_finding(f, vibe_root):
    """GLOBAL-anchored: normalized path == GLOBAL, or anchor section == the
    literal GLOBAL."""
    p = f.get("path")
    if isinstance(p, str) and normalize_path(p, vibe_root) == "GLOBAL":
        return True
    a = f.get("anchor")
    return (isinstance(a, dict) and a.get("section") == "GLOBAL")


# --- Receipt parsing and rule-1 validity ------------------------------------

def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def finding_wellformed(f, index):
    """Per-finding required fields and types per the frozen schema asset
    (mirrors validate_receipt.py check_finding). Returns an error string, or
    None when the finding is well-formed."""
    if not isinstance(f, dict):
        return "finding %d is not an object" % index
    if not isinstance(f.get("id"), str):
        return "finding %d: id not a string" % index
    kind = f.get("kind")
    if kind not in FINDING_KINDS:
        return "finding %d: kind not in enum" % index
    dc = f.get("defect_class")
    if kind == "DEFECT":
        if not (isinstance(dc, str) and dc in DEFECT_CLASSES):
            return ("finding %d: DEFECT requires defect_class in the closed "
                    "enum" % index)
    elif dc is not None and not (isinstance(dc, str) and dc in DEFECT_CLASSES):
        return "finding %d: defect_class not in the closed enum" % index
    if not isinstance(f.get("path"), str):
        return "finding %d: path not a string" % index
    a = f.get("anchor")
    if not isinstance(a, dict):
        return "finding %d: anchor not an object" % index
    if "line" not in a and "section" not in a:
        return "finding %d: anchor has neither line nor section" % index
    if "line" in a and not _is_int(a["line"]):
        return "finding %d: anchor.line not an integer" % index
    if "section" in a and not isinstance(a["section"], str):
        return "finding %d: anchor.section not a string" % index
    if not isinstance(f.get("blocking"), bool):
        return "finding %d: blocking not a boolean" % index
    if not isinstance(f.get("quote"), str):
        return "finding %d: quote not a string" % index
    if not isinstance(f.get("rationale"), str):
        return "finding %d: rationale not a string" % index
    for opt in ("reader_impact", "rewrite"):
        if opt in f and f[opt] is not None and not isinstance(f[opt], str):
            return "finding %d: %s not a string" % (index, opt)
    return None


def receipt_schema_ok(doc):
    """Rule-1 validity tests other than freshness: parses as review-v1.1
    (schema_version literal + required fields/types per the frozen schema
    asset) and is verdict-consistent under REVIEW-CORE rule 10 (NEEDS_WORK iff
    >= 1 blocking:true finding; ACCEPT iff 0 blocking findings). Mirrors
    validate_receipt.py checks 1-4."""
    if not isinstance(doc, dict):
        return False
    if doc.get("schema_version") != SCHEMA_VERSION:
        return False
    if not _is_int(doc.get("round")):
        return False
    if doc.get("artifact_type") not in ARTIFACT_TYPES:
        return False
    if not isinstance(doc.get("reviewer"), str):
        return False
    ov = doc.get("overlay")
    if not (isinstance(ov, dict)
            and isinstance(ov.get("name"), str)
            and isinstance(ov.get("version"), str)):
        return False
    if doc.get("verdict") not in VERDICTS:
        return False
    findings = doc.get("findings")
    if not isinstance(findings, list):
        return False
    for i, f in enumerate(findings):
        if finding_wellformed(f, i):
            return False
    if doc.get("notes") is not None and not isinstance(doc.get("notes"), str):
        return False
    blocking = [f for f in findings if f["blocking"] is True]
    if doc["verdict"] == "ACCEPT" and blocking:
        return False
    if doc["verdict"] == "NEEDS_WORK" and not blocking:
        return False
    return True


def parse_receipt_bytes(raw):
    """Strict UTF-8 decode + JSON parse of receipt bytes. Returns the doc, or
    None when unparseable (excluded from n_valid; findings not indexed)."""
    try:
        text = raw.decode("utf-8")  # strict
    except UnicodeDecodeError:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


# --- Path helpers (same rules as validate_receipt.py) -----------------------

def parse_project(round_dir_path):
    """Parse <project> from the round-dir path (last
    workspaces/<project>/review-receipts/ segment), never by globbing."""
    segs = [s for s in re.split(r"[/\\]", round_dir_path) if s not in ("", ".")]
    project = None
    for i in range(len(segs) - 2):
        if segs[i] == "workspaces" and segs[i + 2] == "review-receipts":
            project = segs[i + 1]
    return project


def parse_gate_log_phases(gate_log_path):
    """Parse REVIEW-DISPATCH lines of the project gate log into
    {(target, round_dir): phase}; the latest dispatch per key wins.
    Absent or unparseable log ⇒ empty map (no resolution-only exclusion)."""
    phases = {}
    if not gate_log_path or not os.path.isfile(gate_log_path):
        return phases
    try:
        with open(gate_log_path, "rb") as fh:
            text = fh.read().decode("utf-8")  # strict
    except (OSError, UnicodeDecodeError):
        return phases
    for line in text.splitlines():
        if not line.startswith("REVIEW-DISPATCH:"):
            continue
        def field(name):
            m = re.search(r"(?:^| )" + name + r"=(\S+)", line)
            return m.group(1) if m else None
        target, rdir, phase = field("target"), field("round_dir"), field("phase")
        if target and rdir and phase:
            phases[(target, rdir)] = phase
    return phases


def parse_member_token(tok):
    """§3 parse rule: a `<judge>:<id>` member token is parsed at the first
    known-judge-token prefix (n003-fix/ds:F4 ⇒ judge ds, id F4). Returns
    (judge, id) or (None, None)."""
    m = MEMBER_TOKEN_RE.search(tok)
    if not m:
        return (None, None)
    return (m.group(1), tok[m.end():])


# --- Output formatting -------------------------------------------------------

# Output-token id escaping (residual R3): recorded finding ids are
# schema-valid arbitrary strings; a space-containing id would break the
# single-line, space-separated-field output grammar. Output tokens therefore
# percent-escape the grammar-structural characters — '%' itself, the pinned
# ASCII whitespace class, ';', '+', and ',' — each as %<HEX> (two uppercase
# hex digits; all are below 0x80, so decoding %XX is unambiguous). Every
# other character passes through raw; decoding reverses the escaping exactly.
OUTPUT_ID_ESCAPES = ";+,"


def escape_id(s):
    out = []
    for ch in s:
        if ch == "%" or ch in OUTPUT_ID_ESCAPES or ch in PINNED_WS:
            out.append("%%%02X" % ord(ch))
        else:
            out.append(ch)
    return "".join(out)


def fmt_id_list(items):
    return ",".join(sorted(items)) if items else "none"


def fmt_groups(groups):
    """groups: list of member lists of (judge, finding) tuples."""
    if not groups:
        return "none"
    rendered = []
    for g in groups:
        members = sorted("%s:%s" % (j, escape_id(f.get("id", "")))
                         for j, f in g)
        rendered.append("+".join(members))
    return ";".join(sorted(rendered))


def emit_error(token):
    sys.stdout.write("gate-compute error=%s\n" % token)
    sys.stdout.flush()
    sys.exit(2)


def note(msg):
    sys.stderr.write("%s: %s\n" % (TOOL, msg))


# --- Main ---------------------------------------------------------------------

def main(argv):
    # --- argument parsing (mirrors validate_receipt.py parse_review_args) ---
    args = argv[1:]
    positional = []
    significant_raw = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--significant-ids":
            if significant_raw is not None:
                note("duplicate --significant-ids")
                emit_error("usage")
            if i + 1 >= len(args) or not args[i + 1]:
                note("--significant-ids requires a non-empty value")
                emit_error("usage")
            significant_raw = args[i + 1]
            i += 2
        elif a.startswith("--"):
            note("unknown option %r" % a)
            emit_error("usage")
        else:
            positional.append(a)
            i += 1
    if len(positional) != 3:
        note("usage: python3 %s <round-dir-path> <slug> <vibe-root> "
             "[--significant-ids <id,id,...>]" % os.path.basename(argv[0]))
        emit_error("usage")
    round_dir, slug, vibe_root = positional
    if not slug:
        note("slug must be non-empty")
        emit_error("usage")

    round_name = os.path.basename(round_dir.rstrip("/"))
    m = ROUND_DIR_RE.match(round_name)
    if not m:
        note("round-dir basename %r is not n<NNN>[-fix]" % round_name)
        emit_error("round-dir-name")
    round_nnn = int(m.group(1))
    round_is_fix = m.group(2) is not None
    if not os.path.isdir(round_dir):
        note("round dir missing: %s" % round_dir)
        emit_error("round-dir-missing")
    slug_dir = os.path.dirname(round_dir.rstrip("/"))

    # --- SESSION marker (derived from the round-dir path) -------------------
    session_path = os.path.join(slug_dir, "SESSION")
    session = None
    if os.path.isfile(session_path):
        try:
            with open(session_path, "rb") as fh:
                sval = fh.read().decode("utf-8")  # strict
            # Raw comparison, no stripping (residual R4): the §3 SESSION
            # marker spec pins the value to exactly ASCII zero-padded 3
            # digits with no trailing newline, so any whitespace padding
            # (ASCII or non-ASCII) — which a bare str.strip() would silently
            # normalize away — yields session=missing.
            if SESSION_RE.fullmatch(sval):
                session = int(sval)
            else:
                note("SESSION value %r is not exactly zero-padded 3 digits"
                     % sval)
        except (OSError, UnicodeDecodeError) as e:
            note("SESSION unreadable: %s" % e)

    # --- gate log (resolution-only dir exclusion for the prior set) ---------
    project = parse_project(round_dir)
    gate_log_path = None
    if project:
        gate_log_path = os.path.join(vibe_root, "workspaces", project,
                                     "review-gate.log")
    phases = parse_gate_log_phases(gate_log_path)

    # --- collect the current round dir's panel receipts ---------------------
    try:
        entries = sorted(os.listdir(round_dir))
    except OSError as e:
        note("round dir unreadable: %s" % e)
        emit_error("round-dir-missing")
    # §3 rule 1: collect exactly the three sweep-receipt filenames, "only".
    entry_set = set(entries)
    collected = []  # (judge, path)
    for judge, fn in RULE1_RECEIPTS:
        if fn in entry_set:
            collected.append((judge, os.path.join(round_dir, fn)))
    n_collected = len(collected)

    # --- rule-4 prior set: preceding fresh non-resolution-only round dirs ---
    current_key = (round_nnn, 1 if round_is_fix else 0)
    prior_dirs = []
    if session is not None:
        try:
            slug_entries = sorted(os.listdir(slug_dir))
        except OSError:
            slug_entries = []
        for entry in slug_entries:
            if entry == round_name:
                continue
            em = ROUND_DIR_RE.match(entry)
            if not em or not os.path.isdir(os.path.join(slug_dir, entry)):
                continue
            nnn = int(em.group(1))
            if nnn < session:
                continue  # stale
            key = (nnn, 1 if em.group(2) else 0)
            if key >= current_key:
                continue  # not prior (later round)
            if phases.get((slug, entry)) in RESOLUTION_PHASES:
                continue  # resolution-only dirs are excluded from the prior set
            prior_dirs.append(entry)

    # --- enumerate every input file, read bytes once, hash "before" ---------
    input_paths = []
    for _, p in collected:
        input_paths.append(p)
    relay_note_path = os.path.join(round_dir, "RELAY-NOTE.md")
    if os.path.isfile(relay_note_path):
        input_paths.append(relay_note_path)
    if os.path.isfile(session_path):
        input_paths.append(session_path)
    prior_receipts = []  # (dir, judge, path) — the three rule-1 sweep
                         # receipts per prior dir (rule 4: prior sweep
                         # receipts only)
    for d in prior_dirs:
        try:
            pentry_set = set(os.listdir(os.path.join(slug_dir, d)))
        except OSError:
            continue
        for judge, fn in RULE1_RECEIPTS:
            if fn in pentry_set:
                prior_receipts.append((d, judge,
                                       os.path.join(slug_dir, d, fn)))
    for _, _, p in prior_receipts:
        input_paths.append(p)
    if gate_log_path and os.path.isfile(gate_log_path):
        input_paths.append(gate_log_path)

    data = {}
    hashes_before = {}
    for p in input_paths:
        try:
            with open(p, "rb") as fh:
                data[p] = fh.read()
        except OSError as e:
            note("input unreadable: %s (%s)" % (p, e))
            emit_error("internal-error")
        hashes_before[p] = hashlib.sha256(data[p]).hexdigest()

    # --- RELAY-NOTE.md: parse once (validation lines for inform + persist
    # lines for the rule-1 provenance cross-check) ---------------------------
    relay_text = None
    if os.path.isfile(relay_note_path):
        try:
            relay_text = data[relay_note_path].decode("utf-8")  # strict
        except UnicodeDecodeError:
            note("RELAY-NOTE.md is not valid UTF-8; relay_validation=- and no "
                 "persist lines parsed")
    persist_lines = {}  # judge -> (sha256 field, compare); latest line wins
    if relay_text is not None:
        for line in relay_text.splitlines():
            pm = PERSIST_LINE_RE.match(line.strip())
            if pm:
                persist_lines[pm.group(1)] = (pm.group(2), pm.group(3))

    def provenance_ok(judge, path):
        """Rule-1 provenance cross-check against the RELAY-NOTE persist
        line: the collected receipt counts as produced by the persistence
        helper from the in-band fenced emission iff its judge's persist line
        has compare=match and, when the line carries a hash (sha256 != '-'),
        a hash equal to the recomputed sha256 of the receipt bytes. An absent
        line, compare=mismatch, or a hash disagreement ⇒ treated as missing
        for rule 1 (excluded from n_valid); the orchestrator records the
        kind=receipt-content-not-emission deviation. sha256=- (degraded
        mode, no hash tool) relies on compare= alone."""
        entry = persist_lines.get(judge)
        if entry is None:
            return False
        sha_field, compare = entry
        if compare != "match":
            return False
        if sha_field != "-":
            return sha_field == hashes_before[path]
        return True

    # --- parse current receipts; rule-1 validity (staleness first) ----------
    # Findings are indexed from every PARSEABLE collected receipt (rule 1:
    # findings across all collected receipts, valid and excluded alike, are
    # indexed); validity gates n_valid, groups, divergences, and the flags.
    # Staleness is tested FIRST from the round dir's NNN alone. When the
    # SESSION marker is missing the freshness test is uncomputable: receipts
    # are counted on the other tests, the session=missing flag is emitted,
    # and the orchestrator HOLDs per §3 (missing SESSION) regardless.
    # Rule-1 validity additionally requires schema-validity (a JSON-valid
    # non-object doc or non-list findings is schema-invalid — excluded, never
    # an abort) and the RELAY-NOTE persist-line provenance cross-check
    # (absent line / compare=mismatch / hash disagreement ⇒ treated as
    # missing). Excluded receipts keep their findings indexed for the E1
    # secrets scan.
    fresh = True if session is None else round_nnn >= session
    receipts = []  # dicts: judge, path, doc, valid, findings
    for judge, p in collected:
        doc = parse_receipt_bytes(data[p])
        schema_ok = doc is not None and receipt_schema_ok(doc)
        # Guard every findings access: a JSON-valid doc that is not an object,
        # or whose findings is not a list, is schema-invalid — excluded from
        # n_valid per rule 1 — with an empty findings index, so the E1 secrets
        # scan and every other loop stay safe on malformed receipts.
        findings = doc.get("findings") if isinstance(doc, dict) else None
        if not isinstance(findings, list):
            findings = []
        receipts.append({
            "judge": judge, "path": p, "doc": doc,
            "valid": bool(fresh and schema_ok and provenance_ok(judge, p)),
            "findings": findings,
        })
    n_valid = sum(1 for r in receipts if r["valid"])
    valid_receipts = [r for r in receipts if r["valid"]]

    # round artifact type (first valid receipt; crash-guarded fallback: the
    # first collected receipt whose parsed doc is a JSON object — may stay
    # None; see the docstring pin)
    artifact_type = None
    for r in valid_receipts:
        artifact_type = r["doc"].get("artifact_type")
        break
    if artifact_type is None:
        for r in receipts:
            if isinstance(r["doc"], dict):
                artifact_type = r["doc"].get("artifact_type")
                break

    # round-dir identifiers on disk for the slug (cross-reference test)
    rdirs_on_disk = []
    try:
        for entry in sorted(os.listdir(slug_dir)):
            if ROUND_DIR_RE.match(entry) and os.path.isdir(
                    os.path.join(slug_dir, entry)):
                rdirs_on_disk.append(entry)
    except OSError:
        pass

    # --- flags over VALID receipts' findings --------------------------------
    crossref, global_anchored, title_anchored = [], [], []
    for r in valid_receipts:
        for f in r["findings"]:
            fid = f.get("id")
            if not isinstance(fid, str):
                continue
            ref = "%s:%s" % (r["judge"], escape_id(fid))
            if is_crossref(fid, r["judge"], rdirs_on_disk, slug):
                crossref.append(ref)
            if is_global_finding(f, vibe_root):
                global_anchored.append(ref)
            if is_title_anchor(f, artifact_type):
                title_anchored.append(ref)

    # --- candidate key-match groups (rosters) --------------------------------
    # DEFECT findings of VALID receipts, bucketed by (normalized path,
    # defect_class); edges between distinct-receipt members whose anchors
    # match under the step-3 tolerance; connected components with >= 2
    # distinct receipts are candidate groups.
    buckets = {}
    for r in valid_receipts:
        for f in r["findings"]:
            if f.get("kind") != "DEFECT":
                continue
            key = (normalize_path(f.get("path", ""), vibe_root),
                   f.get("defect_class"))
            buckets.setdefault(key, []).append((r["judge"], f))
    groups = []
    for key, members in buckets.items():
        n = len(members)
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb

        modes = [anchor_mode(f, artifact_type) for _, f in members]
        for a in range(n):
            for b in range(a + 1, n):
                if members[a][0] == members[b][0]:
                    continue  # same receipt: no corroboration edge
                if anchors_match(modes[a], modes[b], artifact_type, vibe_root):
                    union(a, b)
        comps = {}
        for idx in range(n):
            comps.setdefault(find(idx), []).append(idx)
        for comp in comps.values():
            judges = {members[idx][0] for idx in comp}
            if len(judges) < 2:
                continue
            groups.append([(members[idx][0], members[idx][1])
                           for idx in comp])

    # --- classification divergences (rule 3) --------------------------------
    valid_findings = [(r["judge"], f, anchor_mode(f, artifact_type))
                      for r in valid_receipts for f in r["findings"]]
    divergences = 0
    for a in range(len(valid_findings)):
        for b in range(a + 1, len(valid_findings)):
            ja, fa, ma = valid_findings[a]
            jb, fb, mb = valid_findings[b]
            if ja == jb:
                continue  # distinct valid receipts only
            if normalize_path(fa.get("path", ""), vibe_root) != \
                    normalize_path(fb.get("path", ""), vibe_root):
                continue
            if not anchors_match(ma, mb, artifact_type, vibe_root):
                continue
            if fa.get("kind") != "DEFECT" and fb.get("kind") != "DEFECT":
                continue  # at least one member must be kind DEFECT
            if fa.get("kind") != fb.get("kind") or \
                    fa.get("defect_class") != fb.get("defect_class"):
                divergences += 1

    # --- prior-set findings (rule-4 prior set) -------------------------------
    prior_findings = []
    secrets_any = False
    for r in receipts:
        for f in r["findings"]:
            if isinstance(f, dict) and f.get("defect_class") == "secrets-security":
                secrets_any = True
    for d, judge, p in prior_receipts:
        doc = parse_receipt_bytes(data[p])
        if not isinstance(doc, dict):
            continue
        pfindings = doc.get("findings")
        if not isinstance(pfindings, list):
            continue
        for f in pfindings:
            if not isinstance(f, dict):
                continue
            if f.get("defect_class") == "secrets-security":
                secrets_any = True  # E1 spans any receipt, valid or not
            if f.get("kind") == "DEFECT":
                # Rule-4 prior set carries DEFECT findings only (rule 1
                # indexes only DEFECT findings); non-DEFECT prior findings
                # must not suppress new_corroborated/churn_new.
                prior_findings.append(f)

    def rule4_match(f_cur, f_prior):
        """Rule-4 NEW matching for the current round's artifact type (extends
        to blockers: the match rule does not involve the blocking flag)."""
        p1 = f_cur.get("path")
        p2 = f_prior.get("path")
        if not isinstance(p1, str) or not isinstance(p2, str):
            return False
        if normalize_path(p1, vibe_root) != normalize_path(p2, vibe_root):
            return False
        if f_cur.get("defect_class") != f_prior.get("defect_class"):
            return False
        if artifact_type == "code":
            return True  # code: (path, defect_class) agree, anchor ignored
        if artifact_type in MARKDOWN_TYPES:
            m1 = anchor_mode(f_cur, artifact_type)
            m2 = anchor_mode(f_prior, artifact_type)
            return (m1[0] == "section" and m2[0] == "section"
                    and canon_segments(m1[3]) == canon_segments(m2[3]))
        if artifact_type == "claim":
            return anchors_match(anchor_mode(f_cur, artifact_type),
                                 anchor_mode(f_prior, artifact_type),
                                 artifact_type, vibe_root)
        return False  # unknown artifact type: no rule-4 match

    # --- new_corroborated (rule 4) -------------------------------------------
    if session is None:
        new_corroborated = None  # prior set uncomputable
    else:
        new_corroborated = 0
        for group in groups:
            for _, f in group:
                if f.get("blocking") is not False:
                    continue  # only non-blocking members count as warnings
                if not any(rule4_match(f, p) for p in prior_findings):
                    new_corroborated += 1

    # --- churn NEW-count over --significant-ids (§8 step 6) ------------------
    churn_new = None
    significant_missing = None
    if significant_raw is not None and session is not None:
        tokens = list(dict.fromkeys(significant_raw.split(",")))
        churn_new = 0
        significant_missing = 0
        for tok in tokens:
            judge, fid = parse_member_token(tok)
            found = None
            if judge is not None:
                for r in receipts:
                    if r["judge"] != judge or r["doc"] is None:
                        continue
                    for f in r["findings"]:
                        if isinstance(f, dict) and f.get("id") == fid:
                            found = f
                            break
                    if found is not None:
                        break
            if found is None:
                significant_missing += 1
                continue
            if not any(rule4_match(found, p) for p in prior_findings):
                churn_new += 1

    # --- RELAY-NOTE validation lines (inform only) ---------------------------
    relay_validation = None
    if relay_text is not None:
        total = 0
        with_defects = 0
        for line in relay_text.splitlines():
            vm = VALIDATION_LINE_RE.match(line.strip())
            if vm:
                total += 1
                if vm.group(3) != "none":
                    with_defects += 1
        relay_validation = "%d/%d" % (total, with_defects)

    # --- read-only internal drill: sha256 of all inputs before/after ---------
    for p in input_paths:
        try:
            with open(p, "rb") as fh:
                after = hashlib.sha256(fh.read()).hexdigest()
        except OSError as e:
            note("input unreadable at re-hash: %s (%s)" % (p, e))
            emit_error("internal-error")
        if after != hashes_before[p]:
            note("input mutated during run: %s" % p)
            emit_error("input-mutated")

    # --- emit the single machine-parseable line ------------------------------
    session_field = "%03d" % session if session is not None else "missing"
    parts = [
        "gate-compute",
        "slug=%s" % slug,
        "round=%s" % round_name,
        "session=%s" % session_field,
        "canonicalization=%s" % CANONICALIZATION,
        "tool_version=%s" % TOOL_VERSION,
        "n_collected=%d" % n_collected,
        "n_valid=%d" % n_valid,
        "groups=%s" % fmt_groups(groups),
        "classification_divergences=%d" % divergences,
        "new_corroborated=%s" % ("%d" % new_corroborated
                                 if new_corroborated is not None else "-"),
        "crossref=%s" % fmt_id_list(crossref),
        "global=%s" % fmt_id_list(global_anchored),
        "title_anchor=%s" % fmt_id_list(title_anchored),
        "secrets_relay_required=%d" % (1 if secrets_any else 0),
        "churn_new=%s" % ("%d" % churn_new if churn_new is not None else "-"),
        "significant_missing=%s" % ("%d" % significant_missing
                                    if significant_missing is not None else "-"),
        "relay_validation=%s" % (relay_validation if relay_validation
                                 is not None else "-"),
    ]
    sys.stdout.write(" ".join(parts) + "\n")
    sys.stdout.flush()
    sys.exit(0)


if __name__ == "__main__":
    try:
        main(sys.argv)
    except SystemExit:
        raise
    except Exception as e:  # unexpected exception -> exit 2
        sys.stderr.write("%s: internal error: unexpected exception: %r\n"
                         % (TOOL, e))
        emit_error("internal-error")
