"""R24: every ``# pragma: no cover`` carries a reason."""
from __future__ import annotations

import re
import sys

from tools._gate import ROOT, fail, ok

PRAGMA = re.compile(r"#\s*pragma:\s*no cover(?P<rest>.*)$")
TARGETS = list((ROOT / "src").rglob("*.py"))


def scan() -> list[str]:
    problems = []
    for path in TARGETS:
        for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            m = PRAGMA.search(line)
            if m and "—" not in m.group("rest"):
                problems.append(f"R24 {path.relative_to(ROOT)}:{i} no reason")
    return problems


def main() -> int:
    problems = scan()
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    return fail(f"{len(problems)} bare pragma(s)") if problems else ok("pragmas reasoned")


if __name__ == "__main__":
    sys.exit(main())
