#!/usr/bin/env python3
"""R23: every pytest.approx in a property file cites a TOLERANCE.md section."""
from __future__ import annotations

import re
import sys

from tools._gate import ROOT, fail, ok

CALL = re.compile(r"pytest\.approx\(")
CITE = re.compile(r"§\d+")
FILES = sorted((ROOT / "tests").glob("test_props_*.py"))


def scan() -> list[str]:
    problems = []
    for path in FILES:
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if not CALL.search(line):
                continue
            window = " ".join(lines[i:i + 3])
            if not CITE.search(window):
                problems.append(f"R23 {path.name}:{i + 1} approx with no §citation")
    return problems


def main() -> int:
    problems = scan()
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    return fail(f"{len(problems)} uncited tolerance(s)") if problems else ok(
        f"{len(FILES)} property file(s) cited")


if __name__ == "__main__":
    sys.exit(main())
