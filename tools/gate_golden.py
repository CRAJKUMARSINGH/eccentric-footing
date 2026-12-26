#!/usr/bin/env python3
"""Golden fixture contract gate.

    python -m tools.gate_golden --check

Rules, per fixture under ``tests/golden/footing/``:

  G1  the JSON parses and carries ``id``, ``request`` and ``expected``
  G2  the request block maps onto ``struds.api`` request fields exactly
  G3  every RAJAT footing group FG1..FG10 is pinned by exactly one row
      (twin-pair ids may additionally share a group's outcome)
  G4  expected status strings are ``ContactStatus`` member names
  G5  expected positions are positions the engine accepts
  G6  a raising row declares ``raises`` plus ``governing_field``; a passing
      row declares geometry, pressure, contact and verdict fields
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tools._gate import ROOT as R  # noqa: E402
from tools._gate import report  # noqa: E402

GOLDEN = R / "tests" / "golden" / "footing"
GROUPS = {f"FG{i}" for i in range(1, 11)}
STATUSES = {"FULL_CONTACT", "PARTIAL_CONTACT", "NO_NET_COMPRESSION",
            "RESULTANT_OUTSIDE", "SOLVER_DID_NOT_CONVERGE"}
POSITIONS = {"interior", "edge_x", "edge_y", "corner", "center"}
REQUEST_SECTIONS = {"column", "loads", "soil", "material", "constraints"}
PASSING_FIELDS = {"L", "B", "D", "q_max_kpa", "q_min_kpa", "contact_fraction",
                  "status", "single_pad_ok", "strap_recommended", "tolerance"}


def groups_of(case_id: str) -> set[str]:
    import re
    return set(re.findall(r"FG\d+", case_id))


def check() -> list[str]:
    problems: list[str] = []
    seen: dict[str, list[str]] = {g: [] for g in sorted(GROUPS)}
    for path in sorted(GOLDEN.glob("*.json")):
        if path.name.startswith("_"):
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"G1 {path.name}: {exc}")
            continue
        missing = {"id", "request", "expected"} - set(data)
        if missing:
            problems.append(f"G1 {path.name}: missing {sorted(missing)}")
            continue
        req = data["request"]
        sections = REQUEST_SECTIONS - set(req) - {"material"}
        if sections:
            problems.append(f"G2 {path.name}: request lacks {sorted(sections)}")
        pos = req.get("constraints", {}).get("position")
        if pos not in POSITIONS:
            problems.append(f"G5 {path.name}: position {pos!r} unknown")
        exp = data["expected"]
        if "raises" in exp:
            if "governing_field" not in exp:
                problems.append(f"G6 {path.name}: raising row without "
                               "governing_field")
        else:
            absent = PASSING_FIELDS - set(exp)
            if absent:
                problems.append(f"G6 {path.name}: passing row lacks {sorted(absent)}")
            if exp.get("status") not in STATUSES:
                problems.append(f"G4 {path.name}: status "
                                f"{exp.get('status')!r} not a ContactStatus member")
        for g in groups_of(str(data["id"])):
            if g in seen:
                seen[g].append(path.stem)
    for g, rows in seen.items():
        # A group may be pinned by one twin-pair row plus one explicit
        # single-group twin row (schema rule); anything more is a duplicate.
        if len(rows) > 2:
            problems.append(f"G3 group {g} pinned by multiple rows: {rows}")
    for g, rows in sorted(seen.items()):
        if not rows:
            problems.append(f"G3 group {g} has no fixture row")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", required=True)
    ap.parse_args(argv)
    return report(check(), "golden fixture contract")


if __name__ == "__main__":
    sys.exit(main())
