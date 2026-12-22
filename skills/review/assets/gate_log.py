#!/usr/bin/env python3
"""Append-only gate-log writer with parse_project path derivation.

Usage:
    python3 gate_log.py <round-dir-path> <line>

Derives workspaces/<project>/review-gate.log from <round-dir-path> using the
same parse_project rule as skills/review/assets/validate_receipt.py (the
project is the segment of the LAST workspaces/<project>/review-receipts
occurrence in the path; the log lives at the workspaces/<project> prefix of
that same occurrence) and appends <line> followed by a single newline.

Unparseable round-dir path => exit 2, stdout
"ws=unknown reason=unparseable-round-dir", and nothing is written anywhere
(the orchestrator records the deviation). IO error on the derived path =>
exit 2 with a diagnostic on stderr. The line must be a single line.

No verdict/gate logic: this helper only derives a path and appends a line;
the orchestrator never types a log path.
"""

import os
import re
import sys

TOOL = "gate_log"


def parse_project(round_dir_path):
    """Same rule as validate_receipt.py parse_project.

    Returns the project segment of the LAST workspaces/<project>/
    review-receipts occurrence in the path, or None if the path carries no
    such segment (never by globbing workspaces/*/).
    """
    segs = [s for s in re.split(r"[/\\]", round_dir_path)
            if s not in ("", ".")]
    project = None
    for i in range(len(segs) - 2):
        if segs[i] == "workspaces" and segs[i + 2] == "review-receipts":
            project = segs[i + 1]
    return project


def derive_gate_log(round_dir_path):
    """Return the derived review-gate.log path, or None if unparseable.

    Consistent with parse_project on every input shape it accepts: the
    project is the segment of the LAST workspaces/<project>/review-receipts
    occurrence under parse_project's normalization ('' and '.' segments
    dropped, both '/' and '\\' accepted as separators, doubled separators
    collapsed), and the gate log lives at the workspaces/<project> prefix of
    that same occurrence, preserving the original separator characters.
    Returns None exactly when parse_project returns None.
    """
    project = parse_project(round_dir_path)
    if project is None:
        return None
    # Tokenize the raw path into segments with the raw separator run
    # preceding each and the raw start offset of each, then apply
    # parse_project's normalization (drop '' and '.' segments) to locate
    # the LAST workspaces/<project>/review-receipts occurrence — the same
    # occurrence parse_project keys on.
    parts = re.split(r"([/\\]+)", round_dir_path)
    segs = []  # (sep_before, segment, raw_start)
    offset = 0
    for k in range(0, len(parts), 2):
        seg = parts[k]
        sep = parts[k - 1] if k > 0 else ""
        start = offset
        offset += len(seg)
        if k + 1 < len(parts):
            offset += len(parts[k + 1])
        if seg not in ("", "."):
            segs.append((sep, seg, start))
    cut = None
    for i in range(len(segs) - 2):
        if (segs[i][1] == "workspaces" and segs[i + 1][1] == project
                and segs[i + 2][1] == "review-receipts"):
            cut = i
    if cut is None:
        return None  # unreachable: parse_project succeeded above
    return (round_dir_path[:segs[cut][2]] + "workspaces"
            + segs[cut + 1][0] + project + segs[cut + 2][0]
            + "review-gate.log")


def main(argv):
    if len(argv) != 3:
        sys.stderr.write(
            "usage: python3 %s <round-dir-path> <line>\n"
            % (os.path.basename(argv[0]) if argv else TOOL))
        return 2
    round_dir, line = argv[1], argv[2]
    if "\n" in line or "\r" in line:
        sys.stderr.write("%s: line must be a single line\n" % TOOL)
        return 2
    log_path = derive_gate_log(round_dir)
    if log_path is None:
        sys.stdout.write("ws=unknown reason=unparseable-round-dir\n")
        sys.stdout.flush()
        return 2
    try:
        fd = os.open(log_path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o644)
        try:
            data = (line + "\n").encode("utf-8")
            written = 0
            while written < len(data):
                n = os.write(fd, data[written:])
                if n <= 0:
                    raise OSError("short write (%d of %d bytes)"
                                  % (written, len(data)))
                written += n
        finally:
            os.close(fd)
    except OSError as e:
        sys.stderr.write("%s: append failed at %s: %s\n"
                         % (TOOL, log_path, e))
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except SystemExit:
        raise
    except Exception as e:  # unexpected exception -> exit 2
        sys.stderr.write("%s: unexpected exception: %r\n" % (TOOL, e))
        sys.exit(2)
