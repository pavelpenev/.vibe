#!/usr/bin/env python3
"""Collect-time review-receipt validator (CP14, TOOL_VERSION 1.1).

Usage:
    python3 <vibe-root>/skills/review/assets/validate_receipt.py <receipt.json> <slug> <vibe-root>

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

Checks 1-4 short-circuit: the first failing check determines the exit-1 defect
token. Checks 5-7 are emission-defect classes (RELAY-NOTE-only, never
exclusion); they are evaluated in order and their tokens are joined with ";".

Exit codes: 0 = valid for rule-1 purposes (emission defects, if any, listed in
defects=); 1 = malformed (checks 1-4); 2 = validator execution error (usage
error, receipt missing/unreadable, pin block unparseable, <project>
unparseable from the receipt path, unexpected exception). On exit 2 the
orchestrator retries the invocation once; if the error persists it records
defects=validator-error, treats the receipt as unvalidated (rule-1 gate tests
still apply), and writes one inform-only captain line.

Stdout: exactly one machine-parseable line
    judge=<token> exit=<0|1|2> defects=<none|class;...|validator-error>
from which the orchestrator writes the round dir's RELAY-NOTE.md validation
section (the record line itself is written by the orchestrator, not by this
tool), one line per receipt inside the round dir's existing RELAY-NOTE:
    validation judge=<token> exit=<0|1|2> defects=<none|class;...|validator-error>
Fixed defects vocabulary: parse, schema-version, schema-fields,
verdict-inconsistency, id-format, overlay-pin, style-cap, validator-error
(exit=2 only; exit-2 lines never read defects=none). judge=<token> is derived
from the receipt's reviewer field (a leading "reviewer-" prefix is stripped),
falling back to the receipt filename (reviewer-<token>.json), else "unknown".
Diagnostics go to stderr.

Normative homes (lockstep): frozen schema asset review-receipt-schema-v1.1.md
(checks 1-3, 7, and check 4's forward direction — its Constraints state only
"Any blocking: true finding forces verdict: NEEDS_WORK"), REVIEW-CORE v1.4
rule 10 in the review-core asset (check 4's reverse direction — "NEEDS_WORK is
reserved for >=1 blocking finding"), the §2 fenced pin block (check 6), the §2
id-format norm (check 5). TOOL_VERSION rides receipt-schema bumps, pin-block /
id-norm changes, and REVIEW-CORE changes that alter any declared check.
"""

import json
import os
import re
import sys

TOOL = "validate_receipt"
# Changelog 1.1 (CP14): record home moves from per-run notes.md validation lines to the round dir's RELAY-NOTE.md validation section; no logic or check changes.
TOOL_VERSION = "1.1"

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


class PinBlockError(Exception):
    """The §2 fenced overlay-pin block is missing, empty, or contradictory."""


_JUDGE = "unknown"


def emit(exit_code, defects):
    """Print the single machine-parseable result line and exit.

    defects is a list of defect-class tokens in check order (empty/None means
    none). Exit 2 always reads defects=validator-error; exit-2 lines never
    read defects=none (fixed vocabulary).
    """
    if exit_code == 2:
        dstr = "validator-error"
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
    for i in range(len(segs) - 3):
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


def main(argv):
    global _JUDGE
    if len(argv) != 4:
        sys.stderr.write(
            "usage: python3 %s <receipt.json> <slug> <vibe-root>\n"
            % os.path.basename(argv[0] if argv else TOOL))
        emit(2, None)

    receipt_path, slug, vibe_root = argv[1], argv[2], argv[3]
    _JUDGE = judge_token(None, receipt_path)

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
