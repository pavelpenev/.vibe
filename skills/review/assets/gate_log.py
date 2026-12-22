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
    """Return the derived review-gate.log path, or None if unparseable."""
    project = parse_project(round_dir_path)
    if project is None:
        return None
    # Locate the last workspaces/<project>/review-receipts occurrence in the
    # raw path and cut the prefix there, preserving the original separators.
    pat = re.compile(r"workspaces([/\\])" + re.escape(project)
                     + r"\1review-receipts")
    last = None
    for m in pat.finditer(round_dir_path):
        # Segment-boundary anchor: the match must start at the beginning of
        # the string or be preceded by a path separator, so a mid-segment
        # substring (e.g. a directory named 'myworkspaces') cannot match.
        if m.start() > 0 and round_dir_path[m.start() - 1] not in "/\\":
            continue
        last = m
    if last is None:
        return None
    sep = last.group(1)
    return (round_dir_path[:last.start()] + "workspaces" + sep + project
            + sep + "review-gate.log")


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
