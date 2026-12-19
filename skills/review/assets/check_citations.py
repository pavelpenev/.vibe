#!/usr/bin/env python3
"""Mechanical citation checker for review-panel markdown artifacts (CP13, tool_version 1.3).

Usage: python3 check_citations.py <artifact.md> <repo-root>

Scope guard (verbatim): A clean citation-check run is a necessary precondition for dispatch, never evidence of review-readiness. The checker verifies citation mechanics only — file existence, line bounds, range extents, heading anchors, quote fidelity — and is blind to whether a citation supports the claim built on it, and to all semantic defects. The panel remains the quality gate. Flags are mechanical inputs to orchestrator adjudication, not verdicts.

Not checked (fixed strings; mirrored in the JSON "not_checked" field):
"""

import json
import os
import re
import sys

TOOL = "check_citations"
TOOL_VERSION = "1.3"

# DEV-01 (captain-mandated strict decode): the artifact is opened with
# encoding="utf-8", errors="strict". On UnicodeDecodeError the tool exits 2,
# names the decode failure on stderr, and emits a schema-valid JSON receipt on
# stdout in which no counts are computed (all null, empty results arrays) and
# not_checked carries this fixed string.
DECODE_ERROR_STRING = "decode-error: artifact bytes are not valid UTF-8; artifact not checked"

# Not-checked list (design v3 §1, fixed strings; docstring + JSON not_checked).
NOT_CHECKED = [
    "whether a citation supports the claim built on it",
    "enumerated counts in prose",
    "runtime semantics, exportedness, test-design soundness",
    "whether a range is the right range",
    "style",
    "single-line citations to blank lines",
    'qualifier tails on section anchors ("Chunk 5", "step 5")',
    "section anchors by heading name",
    "setext headings",
    "backtick and single-token quote spans",
    "quote spans on lines with no pass-A citation",
    "quote spans crossing a paragraph or fence boundary are not checked (v1.3 paragraph/fence bounding)",
    "quote checks when the attributed file is missing/unreadable (no E entry)",
    "bare-anchor attribution correctness",
    "bare anchors with no in-clause path mention are not attributed (v1.3 clause-scoped attribution)",
    "line-count formats other than path = N lines (backticked path and bold-number forms are detected)",
    "citations inside fenced blocks",
    "lint codes (CL-150:17)",
    "bare filenames (no slash) are detected only for extensions {lisp, cl, asd, md, py} — other bare filenames (Makefile:3, reviewer-glm.toml:14, run-felis.sh:3) are not detected and do not update pass-B attribution; slashed paths of any extension are detected",
    "citations embedded in URL-like or mid-token text are rejected by the left token-boundary guard and not detected",
    'slashed prose tokens (e.g. "and/or", "24/7") are detected as path mentions but only mentions resolving to existing regular files update pass-B attribution; slashed prose followed by :N still flags MISSING_FILE in pass A — out of scope for v1',
    "section anchors in negated clauses (NEG_RE tokens anywhere in the anchor's clause, either direction) are suppressed, not checked — a deliberate false-negative bias; residual: a negation token separated from the anchor by a sentence delimiter (e.g. \"no. §13\") is outside the clause and not suppressed, and guard-rejected URL text is not masked, so its dots still delimit clauses on such lines (anchors there degrade to self/advisory)",
    "doc-qualification forms other than <path> §N / §N of <path> (path must end .md, immediately adjacent, guard-passing) are treated as bare/self",
    'HEADING_RE token extraction includes parenthesized suffixes in its lookahead — "## 10.2(e) Scope" yields token "10.2", and "## 12(3)"-style headings yield token "12" (behavior change from v2, disclosed)',
    "multi-form extent check compares the maximum form extent against the cited end (v1.3 union check)",
]

__doc__ += "\n".join("- " + s for s in NOT_CHECKED) + "\n"

# ---------------------------------------------------------------------------
# Regexes (design v3 §1, verbatim).
# ---------------------------------------------------------------------------
PATH_GRP = r"(~/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+|/?(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+|[A-Za-z0-9_.-]+\.(?:lisp|cl|asd|md|py))"
CITE_RE  = re.compile(PATH_GRP + r"((?:/?:\d+(?:-\d+)?)+)")
SEG_RE   = re.compile(r":(\d+)(?:-(\d+))?")
PATH_RE  = re.compile(PATH_GRP)
BARE_RE  = re.compile(r"(?<![\w/.]):(\d+(?:-\d+)?)((?:/:\d+(?:-\d+)?)*)")
COUNT_RE = re.compile(r"`?" + PATH_GRP + r"`?\s*=\s*\*{0,2}(\d[\d,]*)\*{0,2}\s*lines")
DOCQUAL_PRE_RE  = re.compile(PATH_GRP + r"[ \t]+(?:§|[Ss]ections?\.?)[ \t]*(\d+(?:\.\d+)*)")
DOCQUAL_POST_RE = re.compile(r"(?:§|[Ss]ections?\.?)[ \t]*(\d+(?:\.\d+)*)[ \t]+of[ \t]+" + PATH_GRP)
SECTION_RE = re.compile(r"(?:§|[Ss]ections?\.?)[ \t]*(\d+(?:\.\d+)*)")
HEADING_RE = re.compile(r"^#{1,6}\s+(\d+(?:\.\d+)*)(?=[\s.:(]|$)")
NEG_RE = re.compile(r"\b(?:no|not|never|none|without|zero|absent|lack|lacks|lacking)\b", re.IGNORECASE)
DQUOTE_RE = re.compile(r'"([^"\n]+)"')

# Keyword+number span extractor (used to locate a doc-qualified anchor's span
# inside a DOCQUAL_PRE_RE match tail).
_KW_NUM_RE = re.compile(r"(?:§|[Ss]ections?\.?)[ \t]*\d+(?:\.\d+)*")

# Left token-boundary guard (design v3 §1, glm F2): a path (sub-)match is
# accepted only if the character immediately before it is not in this set;
# the guard invalidates the containing match (CITE/PATH/COUNT/DOCQUAL).
_GUARD_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-~/:")

# Entry assembly (design v3 §1, ds F4): status precedence and the reconciled
# (via, status) classification table.
_STATUS_PRECEDENCE = ["MISSING_FILE", "OUT_OF_BOUNDS", "BLANK_RANGE_END", "FLAG"]
_FLAGGED_STATUSES = frozenset(
    ["MISSING_FILE", "OUT_OF_BOUNDS", "BLANK_RANGE_END", "FLAG",
     "COUNT_MISMATCH", "HEADING_NOT_FOUND"])
_FLAGGED_VIAS = frozenset(["path", "count", "doc-qualified"])


def _guard_ok(text, start):
    """Left token-boundary guard for a path sub-match starting at `start`."""
    return start <= 0 or text[start - 1] not in _GUARD_CHARS


def _resolve(path, repo_root):
    """Path resolution (design v3 §1): ~ → expanduser; absolute → as-is;
    else strip leading ./ and join with repo-root."""
    if path.startswith("~"):
        return os.path.expanduser(path)
    if os.path.isabs(path):
        return path
    p = path
    if p.startswith("./"):
        p = p[2:]
    return os.path.join(repo_root, p)


class _FileCache:
    """Cited-file reader. Line model (design v3 §1): encoding="utf-8",
    errors="replace", splitlines(); 1-based line numbers into the result.
    (DEV-01 pins errors="strict" for the artifact only; cited files keep the
    design line model.) Returns (lines, None) | (None, "missing") |
    (None, "unreadable")."""

    def __init__(self):
        self._cache = {}

    def lines_of(self, full):
        if full not in self._cache:
            if not os.path.isfile(full):
                self._cache[full] = (None, "missing")
            else:
                try:
                    with open(full, "r", encoding="utf-8", errors="replace") as f:
                        self._cache[full] = (f.read().splitlines(), None)
                except OSError:
                    self._cache[full] = (None, "unreadable")
        return self._cache[full]


# ---------------------------------------------------------------------------
# Language modules (design v3 §1): MODULES = {".lisp": LispExtents,
# ".cl": LispExtents}; interface opens_form(line), form_extent(lines,
# start_idx). The Lisp module ports the felis-tui precedent verbatim;
# universal fallback = bounds + blank-range-end (no extent check).
# ---------------------------------------------------------------------------
FORM_OPEN_RE = re.compile(
    r"^\((defun|defmethod|defgeneric|defmacro|defclass|define-test|defparameter"
    r"|defconst|define-condition|defstruct|defsetf|defpackage)\b")


def _clean_line(line, in_block, in_str):
    out = []
    i, n = 0, len(line)
    while i < n:
        c = line[i]
        if in_block:
            if c == '#' and i + 1 < n and line[i+1] == '|':
                depth = 1; i += 2
                while i < n and depth:
                    if line[i] == '#' and i+1 < n and line[i+1] == '|':
                        depth += 1; i += 2; continue
                    if line[i] == '|' and i+1 < n and line[i+1] == '#':
                        depth -= 1; i += 2; continue
                    i += 1
                in_block = depth > 0
                continue
            i += 1; continue
        if in_str:
            if c == '\\':
                i += 2; continue
            if c == '"':
                in_str = False
            i += 1; continue
        if c == ';':
            break
        if c == '"':
            in_str = True; i += 1; continue
        if c == '#' and i + 1 < n and line[i+1] == '|':
            in_block = True; i += 2; continue
        if c == '#' and i + 1 < n and line[i+1] == '\\':
            i += 3; continue
        out.append(c); i += 1
    return ''.join(out), in_block, in_str


def _form_extent(lines, start_idx):
    bal, opened = 0, False
    in_block = in_str = False
    for idx in range(start_idx, len(lines)):
        code, in_block, in_str = _clean_line(lines[idx], in_block, in_str)
        for ch in code:
            if ch == '(':
                bal += 1; opened = True
            elif ch == ')':
                bal -= 1
        if opened and bal <= 0:
            return idx + 1
    return None


class LispExtents:
    @staticmethod
    def opens_form(line):
        return FORM_OPEN_RE.match(line) is not None

    @staticmethod
    def form_extent(lines, start_idx):
        return _form_extent(lines, start_idx)


MODULES = {".lisp": LispExtents, ".cl": LispExtents}


def _new_entry(pass_letter, cite, via, target, start, end):
    return {"pass": pass_letter, "cite": cite, "via": via, "target": target,
            "start": start, "end": end, "status": "OK", "flags": [], "detail": ""}


def _check_line_citation(path, start, end, via, pass_letter, cite, repo_root, files):
    """Passes A/B checks (design v3 §1): exists (MISSING_FILE);
    1 <= start <= end <= N (OUT_OF_BOUNDS); range only (end>start): end line
    non-blank (BLANK_RANGE_END); language-module extent (FLAG). Directory
    mentions are never citation targets (no entry). An entry carries all
    applicable conditions in flags[] with canonical strings; status is the
    highest-precedence condition."""
    full = _resolve(path, repo_root)
    if os.path.isdir(full):
        return None
    entry = _new_entry(pass_letter, cite, via, full, start, end)
    lines, err = files.lines_of(full)
    if err == "missing":
        entry["status"] = "MISSING_FILE"
        entry["flags"] = ["file not found: %s" % full]
        return entry
    if err == "unreadable":
        entry["status"] = "MISSING_FILE"
        entry["flags"] = ["unreadable: %s" % full]
        entry["detail"] = "unreadable"
        return entry
    n = len(lines)
    if not (1 <= start <= end <= n):
        entry["status"] = "OUT_OF_BOUNDS"
        entry["flags"] = ["out of bounds: file has %d lines" % n]
        return entry
    conditions = []
    if end > start and lines[end - 1].strip() == "":
        conditions.append(("BLANK_RANGE_END", "end line %d is blank" % end))
    module = MODULES.get(os.path.splitext(full)[1])
    if end > start and module is not None and module.opens_form(lines[start - 1]):
        # v1.3 multi-form extent union check: compute the extents of ALL
        # top-level forms opened within the cited range (lines start..end);
        # FLAG iff the maximum extent differs from the cited end line.
        # Trigger condition unchanged (the cited start line opens a
        # top-level form), so mid-form starts gain no new flags.
        extents = []
        for idx in range(start - 1, end):
            if module.opens_form(lines[idx]):
                fend = module.form_extent(lines, idx)
                if fend is not None:
                    extents.append(fend)
        if extents:
            fmax = max(extents)
            if fmax != end:
                conditions.append(("FLAG", "max form extent in cited range is :%d, cited :%d-%d"
                                   % (fmax, start, end)))
    if conditions:
        entry["status"] = min(conditions,
                              key=lambda c: _STATUS_PRECEDENCE.index(c[0]))[0]
        entry["flags"] = [flag for _, flag in conditions]
    return entry


def _heading_tokens(lines):
    """HEADING_RE tokens of a document, in document order, deduplicated;
    fenced code blocks excluded."""
    tokens = []
    seen = set()
    in_f = False
    for line in lines:
        if line.lstrip().startswith("```"):
            in_f = not in_f
            continue
        if in_f:
            continue
        m = HEADING_RE.match(line)
        if m:
            t = m.group(1)
            if t not in seen:
                seen.add(t)
                tokens.append(t)
    return tokens


def _overlaps(a, b):
    return a[0] < b[1] and b[0] < a[1]


def _pass_d_line(line, artifact_arg, repo_root, files, add):
    """Pass D (design v3 §1 clause rule), one line outside fences.
    Returns the number of SUPPRESSED anchors on this line."""
    # Step 1: detect doc-qualified anchors (guard-passing path sub-match,
    # path ends .md, strict adjacency enforced by the regexes).
    dq = []
    for m in DOCQUAL_PRE_RE.finditer(line):
        if not _guard_ok(line, m.start(1)):
            continue
        path = m.group(1)
        if not path.endswith(".md"):
            continue
        tail = line[m.end(1):m.end()]
        km = _KW_NUM_RE.search(tail)
        kw_span = (m.end(1) + km.start(), m.end(1) + km.end())
        dq.append((kw_span, path, m.group(2), m.group(0)))
    for m in DOCQUAL_POST_RE.finditer(line):
        if not _guard_ok(line, m.start(2)):
            continue
        path = m.group(2)
        if not path.endswith(".md"):
            continue
        kw_span = (m.start(), m.end(1))
        dq.append((kw_span, path, m.group(1), m.group(0)))
    dq_spans = [d[0] for d in dq]
    anchors = []
    for kw_span, path, token, cite in dq:
        full = _resolve(path, repo_root)
        via = "doc-qualified"
        if os.path.abspath(full) == os.path.abspath(artifact_arg):
            via = "self"  # doc-qualified target resolving to the artifact itself
        anchors.append((kw_span, token, full, via, cite))
    # Bare anchors: SECTION_RE matches not overlapping any doc-qualified
    # (keyword+number) span → via self, target = the artifact.
    for m in SECTION_RE.finditer(line):
        span = m.span()
        if any(_overlaps(span, s) for s in dq_spans):
            continue
        anchors.append((span, m.group(1), artifact_arg, "self", m.group(0)))
    if not anchors:
        return 0
    anchors.sort(key=lambda a: (a[0][0], a[0][1]))
    # Step 2: mask every accepted (guard-passing) PATH_RE match with an
    # equal-length run of x → masked line M (positions preserved).
    chars = list(line)
    for m in PATH_RE.finditer(line):
        if not _guard_ok(line, m.start(1)):
            continue
        for i in range(m.start(1), m.end(1)):
            chars[i] = "x"
    M = "".join(chars)
    # Step 3: delimiters in M — . ! ? ; except intra-number dots (digits on
    # both sides); intra-path dots are already removed by masking.
    delims = [i for i, c in enumerate(M)
              if c in ".!?;" and not (c == "." and 0 < i < len(M) - 1
                                      and M[i - 1] in "0123456789"
                                      and M[i + 1] in "0123456789")]
    suppressed = 0
    for kw_span, token, full, via, cite in anchors:
        s, e = kw_span
        # Step 4: clause = M between the nearest delimiter before the anchor
        # span and the nearest delimiter after it (line edges count).
        before = [i for i in delims if i < s]
        after = [i for i in delims if i >= e]
        cs = (max(before) + 1) if before else 0
        ce = min(after) if after else len(M)
        clause = M[cs:ce]
        # Step 5: symmetric suppression — NEG_RE anywhere in the clause.
        if NEG_RE.search(clause):
            suppressed += 1
            continue
        # Step 6: checks.
        if os.path.isdir(full):
            continue  # directory mentions are never citation targets
        entry = _new_entry("D", cite, via, full, None, None)
        lines, err = files.lines_of(full)
        if err == "missing":
            entry["status"] = "MISSING_FILE"
            entry["flags"] = ["file not found: %s" % full]
        elif err == "unreadable":
            entry["status"] = "MISSING_FILE"
            entry["flags"] = ["unreadable: %s" % full]
            entry["detail"] = "unreadable"
        else:
            tokens = _heading_tokens(lines)
            if not tokens:
                entry["status"] = "HEADING_UNCHECKABLE"
                entry["flags"] = ["target has no numbered headings"]
            elif token in tokens:
                pass  # OK
            else:
                entry["status"] = "HEADING_NOT_FOUND"
                entry["flags"] = ["heading token %s not found in %s" % (token, full)]
                entry["detail"] = "heading tokens: " + ", ".join(tokens[:30])
        add(entry)
    return suppressed


def _pass_e_paragraph_map(L, in_fence):
    """v1.3: paragraph map. A paragraph is a maximal run of non-blank lines
    outside fences (blank lines and fence lines break runs). Returns the
    paragraph id per line index; None for blank, fenced, and fence lines."""
    para = [None] * len(L)
    pid = -1
    in_run = False
    for idx, line in enumerate(L):
        if in_fence[idx] or line.strip() == "":
            in_run = False
            continue
        if not in_run:
            pid += 1
            in_run = True
        para[idx] = pid
    return para


def _pass_e(L, in_fence, line_cites, repo_root_arg, files, add):
    """Pass E (v1.3 paragraph/fence bounding): double-quoted multi-word spans
    extracted at paragraph granularity (v1.2's per-line DQUOTE_RE missed
    quotes wrapping a line break). Quote pairing is sequential over the
    outside-fence quote stream (fenced lines contribute no quotes, as in
    v1.2). A span whose two endpoints lie in the same paragraph is checked
    (whitespace-normalized substring of the cited content, as in v1.2); a
    span crossing a paragraph boundary or a fence boundary is not checked
    (disclosed in NOT_CHECKED). Attribution rule (v1.3): a checked span is
    attributed to the last pass-A citation on the line where the span
    STARTS; a span starting on a line with no pass-A citation is not
    checked. Missing/unreadable attributed file -> no E entry (as v1.2).
    Always advisory (via same-line)."""
    para = _pass_e_paragraph_map(L, in_fence)
    quotes = []
    for idx, line in enumerate(L):
        if in_fence[idx]:
            continue
        for col, c in enumerate(line):
            if c == '"':
                quotes.append((idx, col))
    for k in range(0, len(quotes) - 1, 2):
        (li, ci), (lj, cj) = quotes[k], quotes[k + 1]
        if para[li] is None or para[li] != para[lj]:
            continue  # crosses a paragraph or fence boundary -> not checked
        if li == lj:
            text = L[li][ci + 1:cj]
        else:
            parts = [L[li][ci + 1:]] + L[li + 1:lj] + [L[lj][:cj]]
            text = "\n".join(parts)
        if len(text.split()) < 2:
            continue  # single-token quote spans are not checked
        cites = line_cites.get(li)
        if not cites:
            continue  # span starts on a line with no pass-A citation
        last = cites[-1]
        segs = SEG_RE.findall(last.group(2))
        a, b = segs[-1]
        start = int(a)
        end = int(b) if b else start
        full = _resolve(last.group(1), repo_root_arg)
        if os.path.isdir(full):
            continue
        lines, err = files.lines_of(full)
        if err is not None:
            continue
        n = len(lines)
        if end > start:
            lo = max(start - 1, 0)
            hi = min(end, n)
            cited = "\n".join(lines[lo:hi])
        else:
            cited = "\n".join(lines)
        norm_content = " ".join(cited.split())
        entry = _new_entry("E", '"' + text + '"', "same-line", full, start, end)
        if " ".join(text.split()) not in norm_content:
            entry["status"] = "QUOTE_NOT_FOUND"
            entry["flags"] = ["quote not found in cited content"]
        add(entry)


def run_checks(content, artifact_arg, repo_root_arg):
    """Run passes A–E; return (receipt, flagged_count)."""
    # Line model: L = content.splitlines(); 1-based line numbers into L.
    L = content.splitlines()
    # Global detection rule: fenced code blocks (``` fences) excluded from
    # all passes. A line whose left-stripped form starts with ``` toggles
    # fence state; fence lines and fenced lines are excluded. Passes A/B/C
    # run over the fence-sanitized text (fence lines blanked); passes D/E
    # run per line outside fences.
    in_fence = []
    san = []
    f = False
    for line in L:
        if line.lstrip().startswith("```"):
            f = not f
            in_fence.append(True)
            san.append("")
        else:
            in_fence.append(f)
            san.append("" if f else line)
    sanitized = "\n".join(san)

    files = _FileCache()
    entries = {}
    order = []

    def add(entry):
        if entry is None:
            return
        key = (entry["pass"], entry["cite"], entry["start"],
               entry["end"], entry["target"])
        if key not in entries:
            entries[key] = entry
            order.append(key)

    # Pass A: path-anchored citations (per line outside fences; CITE_RE
    # cannot span lines, so this equals a whole-text scan).
    line_cites = {}
    for idx, line in enumerate(L):
        if in_fence[idx]:
            continue
        accepted = []
        for m in CITE_RE.finditer(line):
            if not _guard_ok(line, m.start(1)):
                continue
            path = m.group(1)
            accepted.append(m)
            for a, b in SEG_RE.findall(m.group(2)):
                start = int(a)
                end = int(b) if b else start
                cite = "%s:%d%s" % (path, start,
                                    ("-%d" % end) if end != start else "")
                add(_check_line_citation(path, start, end, "path", "A", cite,
                                         repo_root_arg, files))
        if accepted:
            line_cites[idx] = accepted

    # Pass B (v1.3 clause-scoped attribution): bare :N/:N-M + /-chains,
    # attributed only to a path mention inside the anchor's own clause —
    # clause = the same line, delimited by the pass-D delimiter set (. ! ? ;
    # except intra-number dots) computed on the path-masked line (pass-D
    # steps 2-3). Path mentions outside the clause do not update attribution
    # for that anchor; among in-clause mentions before the anchor, the most
    # recent one resolving to an existing regular file attributes (v1.2
    # existence rule retained); a bare anchor with no in-clause path mention
    # emits no pass-B entry.
    for line in san:
        if not line:
            continue
        chars = list(line)
        path_spans = []
        for m in PATH_RE.finditer(line):
            if not _guard_ok(line, m.start(1)):
                continue
            path_spans.append((m.start(1), m.end(1), m.group(1)))
            for i in range(m.start(1), m.end(1)):
                chars[i] = "x"
        M = "".join(chars)
        delims = [i for i, c in enumerate(M)
                  if c in ".!?;" and not (c == "." and 0 < i < len(M) - 1
                                          and M[i - 1] in "0123456789"
                                          and M[i + 1] in "0123456789")]
        for m in BARE_RE.finditer(line):
            s, e = m.span()
            before = [i for i in delims if i < s]
            after = [i for i in delims if i >= e]
            cs = (max(before) + 1) if before else 0
            ce = min(after) if after else len(M)
            attributed = None
            for ps, pe, ptext in reversed(path_spans):
                if ps >= cs and pe <= ce and ps < s:
                    if os.path.isfile(_resolve(ptext, repo_root_arg)):
                        attributed = ptext
                        break
            if attributed is None:
                continue
            segs = ":" + m.group(1) + m.group(2)
            for a, b in SEG_RE.findall(segs):
                start = int(a)
                end = int(b) if b else start
                cite = ":%d%s" % (start, ("-%d" % end) if end != start else "")
                add(_check_line_citation(attributed, start, end, "bare", "B",
                                         cite, repo_root_arg, files))

    # Pass C: line-count claims (path = N lines; optional backticks around
    # the path, bold around the number).
    for m in COUNT_RE.finditer(sanitized):
        if not _guard_ok(sanitized, m.start(1)):
            continue
        path = m.group(1)
        claimed = int(m.group(2).replace(",", ""))
        full = _resolve(path, repo_root_arg)
        if os.path.isdir(full):
            continue
        entry = _new_entry("C", "%s = %d lines" % (path, claimed), "count",
                           full, None, None)
        lines, err = files.lines_of(full)
        if err == "missing":
            entry["status"] = "MISSING_FILE"
            entry["flags"] = ["file not found: %s" % full]
        elif err == "unreadable":
            entry["status"] = "MISSING_FILE"
            entry["flags"] = ["unreadable: %s" % full]
            entry["detail"] = "unreadable"
        else:
            actual = len(lines)
            if actual != claimed:
                entry["status"] = "COUNT_MISMATCH"
                entry["flags"] = ["actual line count is %d" % actual]
        add(entry)

    # Pass D: section anchors with the clause rule (per line outside fences).
    suppressed = 0
    for idx, line in enumerate(L):
        if in_fence[idx]:
            continue
        suppressed += _pass_d_line(line, artifact_arg, repo_root_arg, files, add)

    # Pass E (v1.3): quote fidelity at paragraph granularity (outside fences).
    _pass_e(L, in_fence, line_cites, repo_root_arg, files, add)

    # Entry assembly + reconciled (via, status) classification table:
    # flagged iff status in _FLAGGED_STATUSES and via in _FLAGGED_VIAS;
    # HEADING_UNCHECKABLE is always advisory; via in {bare, self, same-line}
    # is always advisory. citations_checked = distinct dedup keys across
    # passes A–E, OK and non-OK alike; SUPPRESSED anchors emit no entry.
    all_entries = [entries[k] for k in order]
    results = []
    advisory_results = []
    for e in all_entries:
        if e["status"] == "OK":
            continue
        if e["status"] in _FLAGGED_STATUSES and e["via"] in _FLAGGED_VIAS:
            results.append(e)
        else:
            advisory_results.append(e)
    receipt = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "artifact": artifact_arg,
        "repo_root": repo_root_arg,
        "citations_checked": len(all_entries),
        "flagged": len(results),
        "advisory": len(advisory_results),
        "suppressed": suppressed,
        "results": results,
        "advisory_results": advisory_results,
        "not_checked": NOT_CHECKED,
    }
    return receipt, len(results)


def main(argv):
    if len(argv) != 3:
        sys.stderr.write("usage: check_citations.py <artifact.md> <repo-root>\n")
        return 2
    artifact_arg = argv[1]
    repo_root_arg = argv[2]
    if not os.path.isfile(artifact_arg):
        sys.stderr.write("check_citations: error: artifact not found or not a "
                         "regular file: %s\n" % artifact_arg)
        return 2
    if not os.path.isdir(repo_root_arg):
        sys.stderr.write("check_citations: error: repo-root not found or not a "
                         "directory: %s\n" % repo_root_arg)
        return 2
    # DEV-01: strict UTF-8 decode of the artifact (overrides the design §1
    # line model's errors="replace" for the artifact).
    try:
        with open(artifact_arg, "r", encoding="utf-8", errors="strict") as f:
            content = f.read()
    except UnicodeDecodeError as e:
        sys.stderr.write("check_citations: decode error: artifact bytes are not "
                         "valid UTF-8: %s: %s\n" % (artifact_arg, e))
        receipt = {
            "tool": TOOL,
            "tool_version": TOOL_VERSION,
            "artifact": artifact_arg,
            "repo_root": repo_root_arg,
            "citations_checked": None,
            "flagged": None,
            "advisory": None,
            "suppressed": None,
            "results": [],
            "advisory_results": [],
            "not_checked": [DECODE_ERROR_STRING] + NOT_CHECKED,
        }
        sys.stdout.write(json.dumps(receipt, indent=1) + "\n")
        return 2
    except OSError as e:
        sys.stderr.write("check_citations: error: cannot read artifact %s: %s\n"
                         % (artifact_arg, e))
        return 2
    receipt, flagged = run_checks(content, artifact_arg, repo_root_arg)
    sys.stdout.write(json.dumps(receipt, indent=1) + "\n")
    return 1 if flagged else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
