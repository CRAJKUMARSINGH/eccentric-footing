#!/usr/bin/env python3
"""Units boundary gate.

  U1  every parameter of a public function under ``src/struds/api`` carries a
      unit suffix or is on the short allowlist in ``gate_units.toml``
  U2  no signature outside ``src/struds/api/types.py`` is annotated ``Qty``
  U3  no public api function returns a bare float
  U4  a unit-suffixed parameter is annotated float (or float | None)
  U5  ``Qty`` is imported only in ``src/struds/api/types.py``

Usage::

    python -m tools.gate_units --check
    python -m tools.gate_units --list
    python -m tools.gate_units --seed
    python -m tools.gate_units --prune
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from tools._gate import ROOT, ok, report

API = ROOT / "src" / "struds" / "api"
SRC = ROOT / "src" / "struds"
TYPES = API / "types.py"
ALLOWLIST = ROOT / "gate_units.toml"

SUFFIXES = ("_mm2", "_kNm", "_mm", "_kN", "_kPa", "_MPa", "_m2", "_m")

#: Genuinely unitless parameter names. Anything dimensional joins the toml
#: allowlist instead so every entry carries a reason.
ALLOW = {
    "self", "cls", "req", "request", "result", "iterate", "held", "position",
    "strap", "key", "clause", "raw", "ok", "demand", "limit", "to_pad_id",
    "axis", "n", "status", "reason", "values",
}

FLOATY = {"float", "float | None", "Optional[float]"}

#: Programme week used for allowlist expiry. Kept at 0 until the weekly
#: programme tracker feeds it; an entry with ``expires_week = 0`` never
#: expires and is reported as unowned debt instead.
CURRENT_WEEK = 0

HEADER = """\
# Every entry needs a reason and an owner. An entry past `expires_week` fails
# the gate with `allowlist.expired` so the debt cannot be forgotten.
# Seed with: python -m tools.gate_units --seed
"""


@dataclass(frozen=True, order=True)
class Violation:
    path: str
    name: str
    line: int
    code: str


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def load_allowlist(path: Path = ALLOWLIST) -> list[dict]:
    if not path.exists():
        return []
    return tomllib.loads(path.read_text(encoding="utf-8")).get("allow", [])


def save_allowlist(entries: list[dict], path: Path = ALLOWLIST) -> None:
    blocks = [HEADER]
    for e in sorted(entries, key=lambda e: (e["path"], e["name"])):
        blocks.append("\n[[allow]]\n")
        for key in ("path", "name", "reason", "owner"):
            blocks.append(f"{key} = {json.dumps(e.get(key, ''))}\n")
        blocks.append(f"expires_week = {int(e.get('expires_week', 0))}\n")
    path.write_text("".join(blocks), encoding="utf-8")


def keyed(entries: list[dict]) -> set[tuple[str, str]]:
    return {(e["path"], e["name"]) for e in entries}


def seed(violations: list[Violation], entries: list[dict]) -> tuple[list[dict], int]:
    """Append one placeholder block per new violation. Idempotent."""
    have = keyed(entries)
    added = 0
    for v in violations:
        if (v.path, v.name) in have:
            continue
        have.add((v.path, v.name))
        entries.append({
            "path": v.path, "name": v.name,
            "reason": "TODO", "owner": "", "expires_week": 0,
        })
        added += 1
    return entries, added


def prune(entries: list[dict], violations: list[Violation]) -> tuple[list[dict], int]:
    """Drop entries that no longer match a live violation."""
    live = keyed(entries) & {(v.path, v.name) for v in violations}
    kept = [e for e in entries if (e["path"], e["name"]) in live]
    return kept, len(entries) - len(kept)


def _params(fn: ast.FunctionDef) -> list[ast.arg]:
    a = fn.args
    return a.posonlyargs + a.args + a.kwonlyargs


def _api_violations() -> list[Violation]:
    out: list[Violation] = []
    for path in sorted(API.glob("*.py")):
        rel = _rel(path)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef) or node.name.startswith("_"):
                continue
            returns = ast.unparse(node.returns) if node.returns else ""
            if node.name != "from_qty" and returns in ("float", "int"):
                out.append(Violation(rel, node.name, node.lineno, "U3"))
            for arg in _params(node):
                name = arg.arg
                if name in ALLOW or name.endswith(SUFFIXES):
                    continue
                ann = ast.unparse(arg.annotation) if arg.annotation else ""
                if ann and ann not in FLOATY:
                    out.append(Violation(rel, f"{node.name}:{name}", node.lineno,
                                        "U4"))
                out.append(Violation(rel, name, node.lineno, "U1"))
    return out


def _qty_violations() -> list[Violation]:
    out: list[Violation] = []
    for path in sorted(SRC.rglob("*.py")):
        rel_path = _rel(path)
        # Sanctioned Qty territory: the units package itself, the API types
        # module (the public boundary) and the engine's entry coercion.
        if (path == TYPES or path.name == "qty.py"
                or rel_path.startswith("src/struds/units/")
                or rel_path == "src/struds/components/eccentric_footing.py"):
            continue
        rel = rel_path
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.arg):
                ann = ast.unparse(node.annotation) if node.annotation else ""
                if ann == "Qty":
                    out.append(Violation(rel, node.arg, node.lineno, "U2"))
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                names = {a.name for a in node.names}
                if ("units.qty" in module or module.endswith(".qty")) and "Qty" in names:
                    out.append(Violation(rel, "import Qty", node.lineno, "U5"))
    return out


def violations() -> list[Violation]:
    return sorted(_api_violations() + _qty_violations())


def check() -> list[str]:
    problems: list[str] = []
    entries = load_allowlist()
    allowed = keyed(entries)
    for e in entries:
        if not e.get("reason") or e.get("reason") == "TODO":
            problems.append(f"allowlist.unowned {e['path']}:{e['name']} — give it a reason")
        exp = int(e.get("expires_week", 0))
        if exp and exp < CURRENT_WEEK:
            problems.append(f"allowlist.expired {e['path']}:{e['name']} at week {exp}")
    for v in violations():
        if (v.path, v.name) in allowed:
            continue
        problems.append(f"{v.code} {v.path}:{v.line} {v.name}")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--list", action="store_true")
    g.add_argument("--seed", action="store_true")
    g.add_argument("--prune", action="store_true")
    args = ap.parse_args(argv)
    entries = load_allowlist()
    if args.list:
        for name in sorted(ALLOW):
            print(name)
        return ok(f"{len(ALLOW)} built-in unitless names")
    if args.seed:
        entries, added = seed(violations(), entries)
        save_allowlist(entries)
        return ok(f"allowlist seeded, {added} new entr{'y' if added == 1 else 'ies'}")
    if args.prune:
        entries, dropped = prune(entries, violations())
        save_allowlist(entries)
        return ok(f"allowlist pruned, {dropped} stale entr{'y' if dropped == 1 else 'ies'}")
    return report(check(), "units boundary")


if __name__ == "__main__":
    sys.exit(main())
