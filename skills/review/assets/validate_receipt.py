#!/usr/bin/env python3
"""Collect-time review-receipt validator (CP14; TOOL_VERSION 1.3).

Two modes:

  Review mode (checks 1-7 unchanged since TOOL_VERSION 1.1 and byte-compatible
  with TOOL_VERSION 1.2; check 8 core-pin new in TOOL_VERSION 1.3, CP22):
    python3 <vibe-root>/skills/review/assets/validate_receipt.py [--core-version <v>] <receipt.json> <slug> <vibe-root>

  Verify mode (new in TOOL_VERSION 1.2, CP20 chunk C):
    python3 <vibe-root>/skills/review/assets/validate_receipt.py --verify <receipt.json> <slug> <vibe-root>

Invoked by the orchestrator at collect time, only on receipts whose round's
earliest notes.md dispatch record carries cp=<CP13> or later (applicability is
orchestrator-determined; this tool does not read notes.md).

Declared inputs:
  <receipt.json>  path to one review-v1.1 receipt. The tool parses <project>
                  from this path (the project segment of
                  workspaces/<project>/review-receipts/<slug>/...), never by
                  globbing workspaces/*/.
  <slug>          target slug; round-dir identifiers are enumerated on disk
                  under <vibe-root>/workspaces/<project>/review-receipts/<slug>/
                  for the check-5 cross-reference exemption.
  <vibe-root>     reads the §2 fenced overlay-pin block from
                  <vibe-root>/skills/review/SKILL.md (check 6).
  --core-version <v>  optional (TOOL_VERSION 1.3, check 8): the
                  dispatch-declared core version token, sourced from the
                  dispatch record's pins= field (the core:v<version>
                  token). Absent ⇒ check 8 does not run (not applicable).

Read-only guarantee: the receipt is opened "rb" only; this tool writes nothing
anywhere. Drill: sha256 of the receipt identical before/after every run.

Checks (in order) and consequence classes:
  1  strict UTF-8 decode + JSON parse             exit 1  defects=parse
  2  schema_version == "review-v1.1" literal      exit 1  defects=schema-version
  3  required fields present, correct types       exit 1  defects=schema-fields
  4  verdict consistency, both directions         exit 1  defects=verdict-inconsistency
  5  finding-id format per the §2 id-format norm  exit 0  defects=id-format
  6  overlay-pin match vs the §2 fenced pin block exit 0  defects=overlay-pin
  7  STYLE_READABILITY count <= 5                 exit 0  defects=style-cap
  8  core-pin: dispatch-declared core version vs  exit 0  defects=core-pin
     the on-disk core asset's version: field (only
     when --core-version is given and the mapped
     asset exists on disk; see the check-8 section
     below)

Checks 1-4 short-circuit: the first failing check determines the exit-1 defect
token. Checks 5-8 are emission-defect classes (RELAY-NOTE-only, never
exclusion); they are evaluated in order and their tokens are joined with ";".

Exit codes: 0 = valid for rule-1 purposes (emission defects, if any, listed in
defects=); 1 = malformed (checks 1-4); 2 = validator execution error (usage
error: wrong argument count, unknown option, or missing, duplicate, or empty
--core-version value; empty slug; receipt missing/unreadable; pin block
unparseable; <project> unparseable from the receipt path; unexpected
exception). On exit 2 the orchestrator retries the invocation once; if the
error persists it records defects=validator-error, treats the receipt as
unvalidated (rule-1 gate tests still apply), and writes one inform-only
captain line.

Stdout: exactly one machine-parseable line
    judge=<token> exit=<0|1|2> defects=<none|class;...|validator-error>
from which the orchestrator writes the round dir's RELAY-NOTE.md validation
section (the record line itself is written by the orchestrator, not by this
tool), one line per receipt inside the round dir's existing RELAY-NOTE:
    validation judge=<token> exit=<0|1|2> defects=<none|class;...|validator-error>
Fixed defects vocabulary: parse, schema-version, schema-fields,
verdict-inconsistency, id-format, overlay-pin, style-cap, core-pin,
validator-error (exit=2 only; exit-2 lines never read defects=none). judge=<token> is derived
from the receipt's reviewer field (a leading "reviewer-" prefix is stripped),
falling back to the receipt filename (reviewer-<token>.json), else "unknown".
Diagnostics go to stderr.

Check 8 core-pin (TOOL_VERSION 1.3, CP22 chunk P2.2) — mandatory semantics:

  --core-version <v> is an optional orchestrator-passed argument, sourced
  from the dispatch record's pins= field (the core:v<version> token). When
  the argument is ABSENT, check 8 does not run at all (not applicable); the
  §8 step 1 default "lacking pins= ⇒ check 8 not applicable" is therefore
  fail-open, and the §3 State "fail-closed defaults" wording overclaims for
  pins= — flagged for P2.3, which amends that wording honestly.

  Normalization rule (one rule; both declared forms normalize identically):
  a single leading "v" is stripped from the declared token (v1.5 and 1.5
  both normalize to 1.5). The normalized version maps to the asset path
  <vibe-root>/skills/review/assets/review-core-v<version>.md, and the
  comparison is against the asset's internal UNPREFIXED version: field
  (review-core-v1.4.md carries "version: 1.4"). An asset whose version:
  field is missing or ambiguous (conflicting values) is treated as a pin
  mismatch and flagged.

  Absent-asset semantics (n001/m5f:F7): if the mapped asset does not exist
  on disk, check 8 is NOT APPLICABLE — no core-pin flag is emitted. This
  prevents false flags during parallel chunk windows (e.g. the P2.1 ∥ P2.2
  window, when the declared v1.5 asset may not exist yet). Honest
  consequence: a declared-but-never-created version passes unflagged
  (fail-open by design).

  Honest scoping: check 8 detects orchestrator-side drift only; it CANNOT
  detect panelist read-drift (review-v1.1 carries no core field; the schema
  is frozen). Consequence class: emission defect (defects=core-pin), exit 0,
  RELAY-NOTE-only, never exclusion. The defects vocabulary is extended with
  core-pin; the validation-line field grammar is unchanged; checks 1-7 are
  byte-compatible with TOOL_VERSION 1.2.

Verify mode (--verify) contract (TOOL_VERSION 1.2):

  Validates one empirical verification receipt against the frozen schema
  assets skills/review/assets/verify-receipt-schema-v1.md and
  skills/review/assets/verify-receipt-schema-v2.md (dual-version consumer).

  Version detection is BY FIELDS, NEVER a schema_version literal: presence
  of the top-level `git` key identifies a v2 receipt (v2 rules apply: the
  git object with git.head string and git.tree enum clean|dirty is
  required); absence identifies a v1 receipt. No schema_version field is
  defined, required, or checked in verify mode — a review-v1.1 receipt fed
  to --verify therefore fails the v1 field checks with exit 1
  defects=schema-fields (mode/version mismatch).

  <slug> and <vibe-root> are accepted for interface symmetry with review
  mode; verify-mode schema checks do not consult them (the verify schema
  assets carry no round-dir or overlay-pin-block references) — <slug> is
  consulted only for the entry check that it is non-empty (an empty slug is
  a usage error, exit 2), and <vibe-root> is not consulted at all.

  Checks (in order; the first failing check determines the exit-1 defect
  token):
    1  strict UTF-8 decode + JSON parse                exit 1  defects=parse
    2  schema fields — top-level required fields + types (target, commands,
       claims, execution_order, verdict), command-object required fields,
       claim-object required fields per the asset tables (full object-table
       depth), and, for v2, the git object      exit 1  defects=schema-fields
    3  top-level verdict enum {CONFIRMED, REFUTED, PARTIAL}
                                                exit 1  defects=verdict-enum
    4  execution_order completeness vs commands[].label (multiset equality:
       every label exactly once, no extras) exit 1  defects=execution-order

  Exit codes: 0 = valid (defects=none); 1 = schema/validation defect
  (defects token from {parse, schema-fields, verdict-enum, execution-order});
  2 = usage/IO error (defects=usage: wrong argument count, empty slug,
  receipt missing/unreadable, or unexpected exception).

  Verify-mode defects vocabulary: parse, schema-fields, verdict-enum,
  execution-order, usage (exit 2 only). This vocabulary is separate from,
  and does not alter, the review-mode vocabulary above.

  Stdout: the same single machine-parseable line format as review mode,
  judge=<token> exit=<0|1|2> defects=<...>. Verify receipts carry no
  reviewer field, so judge=<token> is "unknown" unless a reviewer field or
  a reviewer-<token>.json filename is present. Diagnostics go to stderr.

  CP14 boundary / known limitation: verify mode is a tool-robustness
  validator. It does NOT evaluate the live-protocol freshness condition
  (round NNN >= SESSION); historical receipts fed to it are regression
  inputs only — never live-validator input, never protocol validation.

Normative homes (lockstep): frozen schema asset review-receipt-schema-v1.1.md
(checks 1-3, 7, and check 4's forward direction — its Constraints state only
"Any blocking: true finding forces verdict: NEEDS_WORK"), REVIEW-CORE v1.4
rule 10 in the review-core asset (check 4's reverse direction — "NEEDS_WORK is
reserved for >=1 blocking finding"), the §2 fenced pin block (check 6), the §2
id-format norm (check 5). Verify mode normative homes (lockstep): frozen
assets verify-receipt-schema-v1.md and verify-receipt-schema-v2.md (the v2
asset is mandate-revertible but never deleted on revert). Check 8 normative
home (lockstep with P2.3): the dispatch record's pins= field (§8 step 1) and
the pinned core asset's version: field. TOOL_VERSION rides
receipt-schema bumps, pin-block / id-norm changes, and REVIEW-CORE changes
that alter any declared check.
"""

import json
import os
import re
import sys

TOOL = "validate_receipt"
# Changelog 1.1 (CP14): record home moves from per-run notes.md validation lines to the round dir's RELAY-NOTE.md validation section; no logic or check changes.
# Changelog 1.2 (CP20 chunk C): add --verify mode validating verify-receipt v1/v2
# receipts against the frozen verify schema assets; version detected by fields
# (top-level git key presence), never a schema_version literal. Review mode
# (checks 1-7) is byte-compatible and unchanged.
# Changelog 1.3 (CP22 chunk P2.2): add the optional --core-version argument
# and check 8 core-pin comparing the dispatch-declared core version (from the
# dispatch record's pins= field) against the on-disk review-core asset's
# version: field, with v-prefix normalization and absent-asset not-applicable
# semantics. Review-mode checks 1-7 and verify mode are byte-compatible and
# unchanged.
TOOL_VERSION = "1.3"

SCHEMA_VERSION = "review-v1.1"
ARTIFACT_TYPES = frozenset({"design", "plan", "code", "prose", "claim"})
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
STYLE_CAP = 5

OWN_ID_RE = re.compile(r"F\d+")  # used with fullmatch: own ids are ^F\d+$
PIN_ROW_RE = re.compile(r"^overlay-pin\s+name=(\S+)\s+version=(\S+)\s*$")
FENCE_RE = re.compile(r"^(`{3,}|~{3,})")
REVIEWER_FILE_RE = re.compile(r"^reviewer-([A-Za-z0-9_-]+)\.json$")
CORE_ASSET_VERSION_RE = re.compile(r"^version:\s*(\S+)\s*$")  # check 8


class PinBlockError(Exception):
    """The §2 fenced overlay-pin block is missing, empty, or contradictory."""


_JUDGE = "unknown"
_MODE = "review"  # "review" (3-arg) or "verify" (--verify); selects the exit-2 token


def emit(exit_code, defects):
    """Print the single machine-parseable result line and exit.

    defects is a list of defect-class tokens in check order (empty/None means
    none). Exit 2 always reads a fixed token: "validator-error" in review
    mode, "usage" in verify mode; exit-2 lines never read defects=none
    (fixed vocabulary per mode).
    """
    if exit_code == 2:
        dstr = "validator-error" if _MODE == "review" else "usage"
    elif defects:
        dstr = ";".join(defects)
    else:
        dstr = "none"
    sys.stdout.write("judge=%s exit=%d defects=%s\n" % (_JUDGE, exit_code, dstr))
    sys.stdout.flush()
    sys.exit(exit_code)


def fail2(reason):
    sys.stderr.write("%s: validator execution error: %s\n" % (TOOL, reason))
    emit(2, None)


def note(msg):
    sys.stderr.write("%s: %s\n" % (TOOL, msg))


def judge_token(reviewer_field, receipt_path):
    """Derive the judge token: reviewer field first, filename fallback."""
    if isinstance(reviewer_field, str) and reviewer_field:
        tok = reviewer_field
        if tok.startswith("reviewer-"):
            tok = tok[len("reviewer-"):]
        if tok:
            return tok
    m = REVIEWER_FILE_RE.match(os.path.basename(receipt_path))
    if m:
        return m.group(1)
    return "unknown"


def parse_project(receipt_path):
    """Parse <project> from the receipt path (never by globbing workspaces/*/).

    Returns the project segment of the LAST workspaces/<project>/review-receipts/
    occurrence in the path, or None if the path carries no such segment.
    """
    segs = [s for s in re.split(r"[/\\]", receipt_path) if s not in ("", ".")]
    project = None
    for i in range(len(segs) - 2):
        if segs[i] == "workspaces" and segs[i + 2] == "review-receipts":
            project = segs[i + 1]
    return project


def round_dirs_on_disk(vibe_root, project, slug):
    """Enumerate round-dir identifiers on disk for the slug (directories only)."""
    d = os.path.join(vibe_root, "workspaces", project, "review-receipts", slug)
    try:
        return sorted(
            e for e in os.listdir(d) if os.path.isdir(os.path.join(d, e))
        )
    except OSError:
        return []


def parse_pin_block(skill_md_path):
    """Parse the §2 fenced overlay-pin block from SKILL.md.

    Collects overlay-pin rows appearing inside fenced code blocks only.
    Raises PinBlockError (or OSError/UnicodeDecodeError) when unparseable:
    no rows found, or conflicting versions for the same overlay name.
    Returns {name: version}.
    """
    rows = {}
    fence = None  # (char, length) of the open fence
    with open(skill_md_path, "r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            m = FENCE_RE.match(s)
            if fence is None:
                if m:
                    fence = (m.group(1)[0], len(m.group(1)))
                continue
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= fence[1]:
                fence = None
                continue
            rm = PIN_ROW_RE.match(s)
            if rm:
                name, version = rm.group(1), rm.group(2)
                if name in rows and rows[name] != version:
                    raise PinBlockError(
                        "conflicting pin rows for %s (%s vs %s)"
                        % (name, rows[name], version)
                    )
                rows[name] = version
    if not rows:
        raise PinBlockError("no overlay-pin rows found inside any fenced block")
    return rows


def _is_int(x):
    return isinstance(x, int) and not isinstance(x, bool)


def check_finding(f, index):
    """Per-finding required fields and types per the frozen schema asset.

    Returns an error string, or None when the finding is well-formed.
    defect_class is required (and must be a member of the closed enum) for
    DEFECT findings; when present and non-null on any finding it must be a
    string member of the enum (type correctness). The schema's "absent or
    null for non-DEFECT kinds" note is not enforced as a presence rule:
    defect-classes-v1.md explicitly pairs readability-blocker with
    STYLE_READABILITY findings.
    """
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


def check_fields(doc):
    """Check 3: required fields present, correct types. Returns error or None."""
    if not isinstance(doc, dict):
        return "top-level JSON value is not an object"
    if not _is_int(doc.get("round")):
        return "round not an integer"
    if doc.get("artifact_type") not in ARTIFACT_TYPES:
        return "artifact_type not in enum"
    if not isinstance(doc.get("reviewer"), str):
        return "reviewer not a string"
    ov = doc.get("overlay")
    if not (isinstance(ov, dict)
            and isinstance(ov.get("name"), str)
            and isinstance(ov.get("version"), str)):
        return "overlay not an object with string name/version"
    if doc.get("verdict") not in VERDICTS:
        return "verdict not in {ACCEPT, NEEDS_WORK}"
    findings = doc.get("findings")
    if not isinstance(findings, list):
        return "findings not an array"
    for i, f in enumerate(findings):
        e = check_finding(f, i)
        if e:
            return e
    if doc.get("notes") is not None and not isinstance(doc.get("notes"), str):
        return "notes not a string"
    return None


def id_format_ok(fid, own_token, rdirs, slug):
    """Check 5, per the §2 id-format norm.

    Own ids are ^F\\d+$. A cross-reference id is exempt when it contains a
    foreign judge token (glm/ds/m5f/nano/glmf, i.e. any known token other than
    the emitting receipt's own) delimited by non-alphanumerics, OR a round-dir
    identifier on disk for this target, OR the target slug (case-insensitive
    containment for round dirs and slug). An id prefixed with the emitting
    receipt's own judge token followed by a non-alphanumeric delimiter is a
    format violation and is never exempt. Anything else that is not an own id
    and not exempt is a format violation.
    """
    if OWN_ID_RE.fullmatch(fid):
        return True
    if (own_token in JUDGE_TOKENS and fid.startswith(own_token)
            and len(fid) > len(own_token)
            and not fid[len(own_token)].isalnum()):
        return False  # own-token prefix: format violation (never exempt)
    for tok in JUDGE_TOKENS:
        if tok == own_token:
            continue
        if re.search(r"(?<![A-Za-z0-9])" + re.escape(tok) + r"(?![A-Za-z0-9])",
                     fid):
            return True  # foreign judge token, delimited
    low = fid.lower()
    if any(rd.lower() in low for rd in rdirs):
        return True  # round-dir identifier on disk (case-insensitive)
    if slug.lower() in low:
        return True  # target slug (case-insensitive)
    return False


# --- Verify mode (TOOL_VERSION 1.2) --------------------------------------
# Normative homes: skills/review/assets/verify-receipt-schema-v1.md (frozen)
# and skills/review/assets/verify-receipt-schema-v2.md (frozen; mandate
# revertible, asset never deleted on revert). Both assets share the same
# top-level fields and the same command-object / claim-object tables; v2
# additionally requires the git object.

VERIFY_VERDICTS = frozenset({"CONFIRMED", "REFUTED", "PARTIAL"})
VERIFY_CLASSIFICATIONS = frozenset({"PASS", "FAIL", "TIMEOUT", "ERROR"})
VERIFY_CLAIM_VERDICTS = frozenset({"CONFIRMED", "REFUTED"})
VERIFY_TREE_STATES = frozenset({"clean", "dirty"})


def _verify_check_top_level(doc, is_v2):
    """Verify-mode check 2a: top-level required fields + types per the
    resolved schema asset (v1 or v2). Returns an error string or None."""
    if not isinstance(doc, dict):
        return "top-level JSON value is not an object"
    if not isinstance(doc.get("target"), str):
        return "target missing or not a string"
    if not isinstance(doc.get("commands"), list):
        return "commands missing or not an array"
    if not isinstance(doc.get("claims"), list):
        return "claims missing or not an array"
    eo = doc.get("execution_order")
    if not (isinstance(eo, list)
            and all(isinstance(x, str) for x in eo)):
        return "execution_order missing or not an array of strings"
    if "verdict" not in doc:
        return "verdict missing"
    if not isinstance(doc["verdict"], str):
        return "verdict not a string"
    if is_v2:
        git = doc.get("git")
        if not isinstance(git, dict):
            return "git object missing or not an object"
        if not isinstance(git.get("head"), str):
            return "git.head missing or not a string"
        if git.get("tree") not in VERIFY_TREE_STATES:
            return "git.tree missing or not in {clean, dirty}"
    return None


def _verify_check_command_object(c, index):
    """Verify-mode check 2b: per-command required fields/types per the
    asset command-object table (identical in v1 and v2). Full object-table
    depth: every listed field is required."""
    if not isinstance(c, dict):
        return "command %d is not an object" % index
    for field in ("label", "command", "cwd", "log_excerpt", "log_path"):
        if not isinstance(c.get(field), str):
            return "command %d: %s missing or not a string" % (index, field)
    if not _is_int(c.get("timeout_s")):
        return "command %d: timeout_s missing or not an integer" % index
    if "exit_status" not in c:
        return "command %d: exit_status missing" % index
    es = c["exit_status"]
    if not (es is None or _is_int(es) or isinstance(es, str)):
        return "command %d: exit_status not integer/string/null" % index
    if c.get("classification") not in VERIFY_CLASSIFICATIONS:
        return ("command %d: classification missing or not in "
                "{PASS, FAIL, TIMEOUT, ERROR}" % index)
    return None


def _verify_check_claim_object(cl, index):
    """Verify-mode check 2c: per-claim required fields/types per the asset
    claim-object table (identical in v1 and v2). Full object-table depth."""
    if not isinstance(cl, dict):
        return "claim %d is not an object" % index
    for field in ("claim", "evidence"):
        if not isinstance(cl.get(field), str):
            return "claim %d: %s missing or not a string" % (index, field)
    if "verdict" not in cl:
        return "claim %d: verdict missing" % index
    if not isinstance(cl["verdict"], str):
        return "claim %d: verdict not a string" % index
    if cl["verdict"] not in VERIFY_CLAIM_VERDICTS:
        return "claim %d: verdict not in {CONFIRMED, REFUTED}" % index
    return None


def verify_main(argv):
    """Verify mode: validate one verify-receipt against the v1/v2 schema
    assets. argv = [prog, "--verify", receipt.json, slug, vibe-root].

    Version detection is by fields, never a schema_version literal: presence
    of the top-level `git` key => v2 rules; absence => v1 rules.
    """
    global _JUDGE
    if len(argv) != 5:
        sys.stderr.write(
            "usage: python3 %s --verify <receipt.json> <slug> <vibe-root>\n"
            % os.path.basename(argv[0] if argv else TOOL))
        emit(2, None)

    receipt_path = argv[2]
    # argv[3] (slug) and argv[4] (vibe_root) are accepted for interface
    # symmetry with review mode; verify-mode checks do not consult them.
    _JUDGE = judge_token(None, receipt_path)
    if not argv[3]:
        sys.stderr.write("%s: slug must be non-empty\n" % TOOL)
        emit(2, None)

    # Read-only: the receipt is opened "rb" only; nothing is written anywhere.
    try:
        with open(receipt_path, "rb") as fh:
            raw = fh.read()
    except OSError as e:
        fail2("receipt missing/unreadable: %s" % e)

    # Check 1 — strict UTF-8 decode + JSON parse.
    try:
        text = raw.decode("utf-8")  # strict
    except UnicodeDecodeError as e:
        note("verify check 1 (parse): receipt bytes are not valid UTF-8: %s"
             % e)
        emit(1, ["parse"])
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as e:
        note("verify check 1 (parse): JSON parse failed: %s" % e)
        emit(1, ["parse"])

    if isinstance(doc, dict):
        tok = judge_token(doc.get("reviewer"), receipt_path)
        if tok != "unknown":
            _JUDGE = tok

    # Version detection BY FIELDS, never a schema_version literal.
    is_v2 = isinstance(doc, dict) and "git" in doc

    # Check 2 — schema fields, full object-table depth.
    e = _verify_check_top_level(doc, is_v2)
    if e is None:
        for i, c in enumerate(doc["commands"]):
            e = _verify_check_command_object(c, i)
            if e:
                break
    if e is None:
        for i, cl in enumerate(doc["claims"]):
            e = _verify_check_claim_object(cl, i)
            if e:
                break
    if e:
        note("verify check 2 (schema-fields): %s" % e)
        emit(1, ["schema-fields"])

    # Check 3 — top-level verdict enum.
    if doc["verdict"] not in VERIFY_VERDICTS:
        note("verify check 3 (verdict-enum): verdict %r not in {CONFIRMED, "
             "REFUTED, PARTIAL}" % (doc["verdict"],))
        emit(1, ["verdict-enum"])

    # Check 4 — execution_order completeness vs commands[].label
    # (multiset equality: every label exactly once, no extras).
    labels = [c["label"] for c in doc["commands"]]
    if sorted(labels) != sorted(doc["execution_order"]):
        note("verify check 4 (execution-order): execution_order %r does not "
             "match commands labels %r" % (doc["execution_order"], labels))
        emit(1, ["execution-order"])

    emit(0, [])


# --- Check 8 core-pin (TOOL_VERSION 1.3, CP22) ----------------------------
# Normative homes (lockstep with P2.3): the dispatch record's pins= field
# (§8 step 1) and the pinned core asset's version: field.


def parse_review_args(argv):
    """Parse review-mode arguments: [--core-version <v>] <receipt> <slug>
    <vibe-root>. Returns (receipt_path, slug, vibe_root, core_version), where
    core_version is the raw declared token or None when the flag is absent
    (check 8 then does not run). Usage errors exit 2.
    """
    args = argv[1:]
    positional = []
    core_version = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--core-version":
            if core_version is not None:
                sys.stderr.write("%s: duplicate --core-version\n" % TOOL)
                emit(2, None)
            if i + 1 >= len(args):
                sys.stderr.write(
                    "%s: --core-version requires a value\n" % TOOL)
                emit(2, None)
            core_version = args[i + 1]
            i += 2
        elif a.startswith("--"):
            sys.stderr.write("%s: unknown option %r\n" % (TOOL, a))
            emit(2, None)
        else:
            positional.append(a)
            i += 1
    if len(positional) != 3:
        sys.stderr.write(
            "usage: python3 %s [--core-version <v>] <receipt.json> <slug> "
            "<vibe-root>\n" % os.path.basename(argv[0] if argv else TOOL))
        emit(2, None)
    return positional[0], positional[1], positional[2], core_version


def normalize_core_version(token):
    """Strip one leading "v" from the declared pins= token (v1.5 -> 1.5).

    Both the v-prefixed and unprefixed declared forms normalize identically;
    the core asset's internal version: field is unprefixed.
    """
    return token[1:] if token.startswith("v") else token


def core_pin_mismatch(vibe_root, core_version):
    """Check 8: True when the core-pin defect must be emitted, False when the
    check is not applicable or the declared pin matches the on-disk asset.

    The normalized declared version maps to
    <vibe-root>/skills/review/assets/review-core-v<version>.md; when that
    asset does not exist on disk the check is not applicable (no flag — a
    declared-but-never-created version passes unflagged, by design). The
    comparison is against the asset's internal unprefixed version: field; an
    asset whose version: field is missing or ambiguous is flagged.
    """
    version = normalize_core_version(core_version)
    if not version:
        fail2("--core-version value normalizes to an empty version")
    asset = os.path.join(vibe_root, "skills", "review", "assets",
                         "review-core-v%s.md" % version)
    if not os.path.isfile(asset):
        note("check 8 (core-pin): asset %s absent — check not applicable"
             % asset)
        return False
    rows = []
    try:
        with open(asset, "r", encoding="utf-8") as fh:
            for line in fh:
                m = CORE_ASSET_VERSION_RE.match(line.strip())
                if m:
                    rows.append(m.group(1))
    except (OSError, UnicodeDecodeError) as e:
        fail2("core asset unreadable: %s" % e)
    if len(set(rows)) != 1:
        note("check 8 (core-pin): asset %s has no unambiguous version: field"
             % asset)
        return True
    if rows[0] != version:
        note("check 8 (core-pin): asset %s version: %s != declared %s"
             % (asset, rows[0], version))
        return True
    return False


def main(argv):
    global _MODE, _JUDGE
    if len(argv) >= 2 and argv[1] == "--verify":
        _MODE = "verify"
        verify_main(argv)
        return
    _MODE = "review"
    receipt_path, slug, vibe_root, core_version = parse_review_args(argv)
    _JUDGE = judge_token(None, receipt_path)
    if not slug:
        sys.stderr.write("%s: slug must be non-empty\n" % TOOL)
        emit(2, None)

    # Read-only: the receipt is opened "rb" only; nothing is written anywhere.
    try:
        with open(receipt_path, "rb") as fh:
            raw = fh.read()
    except OSError as e:
        fail2("receipt missing/unreadable: %s" % e)

    # Check 1 — strict UTF-8 decode + JSON parse.
    try:
        text = raw.decode("utf-8")  # strict
    except UnicodeDecodeError as e:
        note("check 1 (parse): receipt bytes are not valid UTF-8: %s" % e)
        emit(1, ["parse"])
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as e:
        note("check 1 (parse): JSON parse failed: %s" % e)
        emit(1, ["parse"])

    if isinstance(doc, dict):
        tok = judge_token(doc.get("reviewer"), receipt_path)
        if tok != "unknown":
            _JUDGE = tok

    # Check 2 — schema_version == "review-v1.1" literal.
    if not (isinstance(doc, dict) and doc.get("schema_version") == SCHEMA_VERSION):
        note("check 2 (schema-version): schema_version is not the literal %r"
             % SCHEMA_VERSION)
        emit(1, ["schema-version"])

    # Check 3 — required fields present, correct types.
    e = check_fields(doc)
    if e:
        note("check 3 (schema-fields): %s" % e)
        emit(1, ["schema-fields"])

    findings = doc["findings"]

    # Check 4 — verdict consistency, both directions (schema asset Constraints
    # carry the forward direction; REVIEW-CORE v1.4 rule 10 the reverse).
    blocking = [f for f in findings if f["blocking"] is True]
    verdict = doc["verdict"]
    if verdict == "ACCEPT" and blocking:
        note("check 4 (verdict-inconsistency): ACCEPT with %d blocking "
             "finding(s)" % len(blocking))
        emit(1, ["verdict-inconsistency"])
    if verdict == "NEEDS_WORK" and not blocking:
        note("check 4 (verdict-inconsistency): NEEDS_WORK with zero blocking "
             "findings")
        emit(1, ["verdict-inconsistency"])

    # Check 5 — finding-id format per the §2 id-format norm (exit-0 class).
    project = parse_project(receipt_path)
    if project is None:
        fail2("cannot parse <project> from receipt path %r" % receipt_path)
    rdirs = round_dirs_on_disk(vibe_root, project, slug)
    defects = []
    bad_ids = [f["id"] for f in findings
               if not id_format_ok(f["id"], _JUDGE, rdirs, slug)]
    if bad_ids:
        note("check 5 (id-format): non-conforming finding id(s): %s"
             % ", ".join(bad_ids))
        defects.append("id-format")

    # Check 6 — overlay-pin match vs the §2 fenced pin block (exit-0 class).
    try:
        pins = parse_pin_block(os.path.join(vibe_root, "skills", "review",
                                            "SKILL.md"))
    except (OSError, UnicodeDecodeError, PinBlockError) as e:
        fail2("pin block unparseable: %s" % e)
    ov = doc["overlay"]
    if ov["name"] not in pins:
        note("check 6 (overlay-pin): no pin row for overlay %r" % ov["name"])
        defects.append("overlay-pin")
    elif pins[ov["name"]] != ov["version"]:
        note("check 6 (overlay-pin): overlay %s version %r != pin %r"
             % (ov["name"], ov["version"], pins[ov["name"]]))
        defects.append("overlay-pin")

    # Check 7 — STYLE_READABILITY count <= 5 (exit-0 class, record-only).
    n_style = sum(1 for f in findings if f["kind"] == "STYLE_READABILITY")
    if n_style > STYLE_CAP:
        note("check 7 (style-cap): %d STYLE_READABILITY findings > cap %d"
             % (n_style, STYLE_CAP))
        defects.append("style-cap")

    # Check 8 — core-pin: dispatch-declared core version vs the on-disk core
    # asset's version: field (TOOL_VERSION 1.3, exit-0 emission-defect
    # class). Absent --core-version or absent mapped asset => not applicable.
    if core_version is not None and core_pin_mismatch(vibe_root, core_version):
        defects.append("core-pin")

    emit(0, defects)


if __name__ == "__main__":
    try:
        main(sys.argv)
    except SystemExit:
        raise
    except Exception as e:  # unexpected exception -> exit 2
        sys.stderr.write("%s: validator execution error: unexpected "
                         "exception: %r\n" % (TOOL, e))
        emit(2, None)
