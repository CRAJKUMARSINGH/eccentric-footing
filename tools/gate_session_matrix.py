"""R26: OPERATIONS.md's matrix matches session.RECOVERY exactly."""
from __future__ import annotations

import re
import sys

from tools._gate import ROOT, fail, ok
from tools.gate_session import _scan_recovery  # shared parser, week 13

DOC = ROOT / "docs" / "OPERATIONS.md"
ROW = re.compile(r"^\|\s*([A-Z_]+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|"
                 r"\s*([^|]+?)\s*\|\s*`([^`]+)`\s*\|\s*$")


def scan_doc() -> dict[str, tuple[str, str, str]]:
    rows = {}
    for line in DOC.read_text(encoding="utf-8").splitlines():
        if m := ROW.match(line):
            rows[m.group(1)] = (m.group(2), m.group(3), m.group(4))
    return rows


def scan() -> list[str]:
    code = _scan_recovery()
    doc = scan_doc()
    problems = [f"R26 {s}: in code, absent from OPERATIONS.md" for s in code.keys() - doc.keys()]
    problems += [f"R26 {s}: in OPERATIONS.md, absent from code" for s in doc.keys() - code.keys()]
    for state in sorted(code.keys() & doc.keys()):
        for i, name in enumerate(("detect", "recover", "abort")):
            if code[state][i].strip() != doc[state][i].strip():
                problems.append(f"R26 {state}: {name} differs — "
                                f"code {code[state][i]!r}, doc {doc[state][i]!r}")
    return problems


def main() -> int:
    problems = scan()
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    return fail(f"{len(problems)} drift(s)") if problems else ok("matrix matches code")


if __name__ == "__main__":
    sys.exit(main())