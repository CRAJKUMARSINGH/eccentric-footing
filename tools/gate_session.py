"""R25: every non-terminal state has a complete RECOVERY row.

The table is parsed statically so the gate runs on Linux without importing the
package.
"""
from __future__ import annotations

import ast
import sys

from tools._gate import ROOT, fail, ok

SRC = ROOT / "src/struds/struds/session.py"
TERMINAL = {"IDLE", "DONE", "FAILED"}


def _scan_recovery() -> dict[str, tuple[str, str, str]]:
    """Parse ``RECOVERY`` into ``{STATE: (detect, recover, abort)}``.

    Shared by R25 (column count) and R26 (OPERATIONS.md drift); both rules must
    read the same table or they will disagree with each other.
    """
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    rows: dict[str, tuple[str, str, str]] = {}
    for node in ast.walk(tree):
        if (isinstance(node, ast.AnnAssign)
                and getattr(node.target, "id", "") == "RECOVERY"):
            for key, value in zip(node.value.keys, node.value.values, strict=True):
                if isinstance(key, ast.Attribute) and isinstance(value, ast.Tuple):
                    rows[key.attr] = tuple(
                        e.value for e in value.elts if isinstance(e, ast.Constant))
    return rows


def scan() -> list[str]:
    tree = ast.parse(SRC.read_text(encoding="utf-8"))
    states, rows = set(), {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "State":
            states = {t.targets[0].id for t in node.body
                      if isinstance(t, ast.Assign)
                      and isinstance(t.targets[0], ast.Name)}
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "RECOVERY":
            for key, value in zip(node.value.keys, node.value.values, strict=True):
                rows[key.attr] = len(value.elts)
    problems = [f"R25 {s} has no RECOVERY row"
                for s in sorted(states - TERMINAL - rows.keys())]
    problems += [f"R25 {s} row has {n} columns, expected 3"
                 for s, n in rows.items() if n != 3]
    return problems


def main() -> int:
    problems = scan()
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    return fail(f"{len(problems)} session problem(s)") if problems else ok(
        "session table complete")


if __name__ == "__main__":
    sys.exit(main())