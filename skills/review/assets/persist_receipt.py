#!/usr/bin/env python3
"""Record-write helper: persist a review receipt from a staged fenced emission.

Usage:
    python3 persist_receipt.py persist <emission-file> <round-dir> <judge-token>
    python3 persist_receipt.py compare <receipt-path> <emission-file>

persist: extracts the bytes between the opening/closing fence lines of the
single fenced JSON block in <emission-file> (fence lines and language tag
excluded, no re-encoding), writes them verbatim to
<round-dir>/reviewer-<judge-token>.json, reads back and byte-compares, and
appends to <round-dir>/RELAY-NOTE.md the line

    persist judge=<token> sha256=<h|-> compare=<match|mismatch> source=fenced-emission

Exit 0 iff the read-back byte-compare matches, 1 on mismatch, 2 on
usage/IO error.

compare: READ-ONLY comparison entry point. Re-extracts the fenced block from
<emission-file>, byte-compares against <receipt-path>, prints

    compare=<match|mismatch> sha256_persisted=<h> sha256_extraction=<h>

and writes NOTHING anywhere. Exit 0 iff match, 1 on mismatch, 2 on
usage/IO error. (Re-running `persist` would rewrite and re-match; `compare`
cannot, which makes the tamper drill operable.)

No verdict/gate logic: this helper only moves bytes verbatim and records the
integrity evidence.
"""

import hashlib
import os
import re
import sys

TOOL = "persist_receipt"

# Fence line: up to 3 leading spaces, then 3+ backticks or tildes, then an
# optional info string (the language tag). Matched on the line body with the
# trailing line terminator removed.
FENCE_RE = re.compile(rb"^ {0,3}(`{3,}|~{3,})(.*)$")
TOKEN_RE = re.compile(r"[A-Za-z0-9_-]+")


def _lines_keepends(data):
    """Split bytes on LF only, keeping the terminator on each line."""
    parts = data.split(b"\n")
    lines = [p + b"\n" for p in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return lines


def _fence(line):
    """Return (fence_run, rest) if line is a fence line, else None."""
    body = line.rstrip(b"\r\n")
    m = FENCE_RE.match(body)
    if not m:
        return None
    return m.group(1), m.group(2)


def extract_fenced_block(data):
    """Return the verbatim bytes between the single fenced block's fence lines.

    The opening fence line (with its language tag) and the closing fence line
    are excluded; the content bytes are returned exactly as they appear, with
    no re-encoding. Raises ValueError unless the data carries exactly one
    well-formed fenced block (one opening fence, one matching closing fence,
    no other fence lines) whose extracted content is non-empty and not
    whitespace-only.
    """
    lines = _lines_keepends(data)
    fences = []  # (line_index, fence_char, fence_len, rest)
    for i, line in enumerate(lines):
        info = _fence(line)
        if info is not None:
            run, rest = info
            fences.append((i, run[0:1], len(run), rest))
    if len(fences) != 2:
        raise ValueError(
            "expected exactly one fenced block, found %d fence line(s)"
            % len(fences))
    (oi, och, olen, _orest), (ci, cch, clen, crest) = fences
    if och != cch:
        raise ValueError("opening/closing fence characters differ")
    if clen < olen:
        raise ValueError("closing fence shorter than opening fence")
    if crest.strip():
        raise ValueError("closing fence carries an info string")
    if ci <= oi:
        raise ValueError("closing fence does not follow opening fence")
    block = b"".join(lines[oi + 1:ci])
    if not block.strip():
        raise ValueError("fenced block is empty or whitespace-only")
    return block


def _sha256(data):
    """Hex digest of data, or '-' when no hash tool is available."""
    try:
        return hashlib.sha256(data).hexdigest()
    except Exception:
        return "-"


def _read(path):
    with open(path, "rb") as fh:
        return fh.read()


def cmd_persist(emission_path, round_dir, token):
    if not TOKEN_RE.fullmatch(token or ""):
        sys.stderr.write("%s: invalid judge token %r\n" % (TOOL, token))
        return 2
    try:
        data = _read(emission_path)
    except OSError as e:
        sys.stderr.write("%s: cannot read emission %s: %s\n"
                         % (TOOL, emission_path, e))
        return 2
    try:
        block = extract_fenced_block(data)
    except ValueError as e:
        sys.stderr.write("%s: emission unparseable: %s\n" % (TOOL, e))
        return 2
    receipt_path = os.path.join(round_dir, "reviewer-%s.json" % token)
    try:
        with open(receipt_path, "wb") as fh:
            fh.write(block)
        back = _read(receipt_path)
    except OSError as e:
        sys.stderr.write("%s: receipt write/read-back failed: %s\n"
                         % (TOOL, e))
        return 2
    match = back == block
    line = ("persist judge=%s sha256=%s compare=%s source=fenced-emission\n"
            % (token, _sha256(block), "match" if match else "mismatch"))
    relay_path = os.path.join(round_dir, "RELAY-NOTE.md")
    try:
        with open(relay_path, "ab") as fh:
            fh.write(line.encode("utf-8"))
    except OSError as e:
        sys.stderr.write("%s: cannot append RELAY-NOTE %s: %s\n"
                         % (TOOL, relay_path, e))
        return 2
    return 0 if match else 1


def cmd_compare(receipt_path, emission_path):
    """Read-only comparison: writes nothing anywhere."""
    try:
        data = _read(emission_path)
    except OSError as e:
        sys.stderr.write("%s: cannot read emission %s: %s\n"
                         % (TOOL, emission_path, e))
        return 2
    try:
        block = extract_fenced_block(data)
    except ValueError as e:
        sys.stderr.write("%s: emission unparseable: %s\n" % (TOOL, e))
        return 2
    try:
        persisted = _read(receipt_path)
    except OSError as e:
        sys.stderr.write("%s: cannot read receipt %s: %s\n"
                         % (TOOL, receipt_path, e))
        return 2
    match = persisted == block
    sys.stdout.write("compare=%s sha256_persisted=%s sha256_extraction=%s\n"
                     % ("match" if match else "mismatch",
                        _sha256(persisted), _sha256(block)))
    sys.stdout.flush()
    return 0 if match else 1


def main(argv):
    if len(argv) == 5 and argv[1] == "persist":
        return cmd_persist(argv[2], argv[3], argv[4])
    if len(argv) == 4 and argv[1] == "compare":
        return cmd_compare(argv[2], argv[3])
    sys.stderr.write(
        "usage: python3 %s persist <emission-file> <round-dir> <judge-token>\n"
        "       python3 %s compare <receipt-path> <emission-file>\n"
        % (os.path.basename(argv[0]) if argv else TOOL,
           os.path.basename(argv[0]) if argv else TOOL))
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except SystemExit:
        raise
    except Exception as e:  # unexpected exception -> exit 2
        sys.stderr.write("%s: unexpected exception: %r\n" % (TOOL, e))
        sys.exit(2)
