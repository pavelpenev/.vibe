#!/usr/bin/env python3
"""Append-only record writer for notes.md (sole append writer).

Usage:
    python3 record.py append <notes-file> <line>

Opens <notes-file> with O_APPEND|O_CREAT|O_WRONLY and writes <line> followed
by a single newline. In-place mutation is refused by construction: this tool
has no mode other than append, and the line must be a single line (no embedded
CR/LF). Exit 0 on success, 2 on usage/IO error.

No verdict/gate logic: this helper only appends one record line.
"""

import os
import sys

TOOL = "record"


def main(argv):
    if len(argv) != 4 or argv[1] != "append":
        sys.stderr.write(
            "usage: python3 %s append <notes-file> <line>\n"
            % (os.path.basename(argv[0]) if argv else TOOL))
        return 2
    path, line = argv[2], argv[3]
    if "\n" in line or "\r" in line:
        sys.stderr.write("%s: line must be a single line\n" % TOOL)
        return 2
    try:
        fd = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o644)
        try:
            os.write(fd, (line + "\n").encode("utf-8"))
        finally:
            os.close(fd)
    except OSError as e:
        sys.stderr.write("%s: append failed at %s: %s\n" % (TOOL, path, e))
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
