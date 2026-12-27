#!/usr/bin/env python3
"""PEB gate: library provenance, holds, severity discipline.

    python -m tools.gate_peb --check

P01 new unverified section use · P02 generated files in sync · P03 CSV integrity
P04 spot-check completeness · P09 emitted severity matches HOLDS.md
P10 override file shape
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from tools._gate import ROOT, report

CSV_SECTIONS = ROOT / "peb" / "sections_is800.csv"
CSV_ANCHORS = ROOT / "peb" / "anchors.csv"
GEN = (ROOT / "peb" / "sections.py", ROOT / "peb" / "anchors.py")
BASELINE = ROOT / "peb" / "sections_baseline.txt"
HOLDS_DOC = ROOT / "docs" / "HOLDS.md"
OVERRIDES = ROOT / "docs" / "audit" / "overrides.json"
AUDIT = ROOT / "docs" / "audit" / "section-audit.md"
SEVERITY_MAP = ROOT / "peb" / "severity.py"
ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
ROW = re.compile(r"`([a-z_-]+)`")
# A CRITICAL carries a clause: an IS code reference, or an explicit library
# reference ("project library" — the designation has no source row).
CLI = re.compile(r"IS\s?\d{3,4}\s[\d.]+|project library")


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def rule_p01() -> list[str]:
    baseline = {ln.strip() for ln in BASELINE.read_text(encoding="utf-8").splitlines()
                if ln.strip() and not ln.startswith("#")}
    used = _issued_sections()
    if used is None:
        return []
    unverified = {r["designation"] for r in _rows(CSV_SECTIONS)
                  if not r["verified_by"].strip()}
    return [f"P01 {d}: used, unverified, not in baseline"
            for d in sorted((used & unverified) - baseline)]


def _issued_sections() -> set[str] | None:
    """Sections in issued decks. None when no local artefacts exist."""
    decks = sorted((ROOT / "output").glob("*/deck.json")) if (ROOT / "output").exists() else []
    if not decks:
        return None
    out: set[str] = set()
    for deck in decks:
        out |= set(json.loads(deck.read_text(encoding="utf-8")).get("sections", []))
    return out


def rule_p02() -> list[str]:
    from tools.gen_peb_sections import render_anchors, render_sections
    pairs = ((GEN[0], render_sections(_rows(CSV_SECTIONS))),
             (GEN[1], render_anchors(_rows(CSV_ANCHORS))))
    return [f"P02 {p.name} stale — run python -m tools.gen_peb_sections"
            for p, rendered in pairs
            if not p.exists() or p.read_text(encoding="utf-8") != rendered]


def rule_p03() -> list[str]:
    problems = []
    for path in (CSV_SECTIONS, CSV_ANCHORS):
        rows = _rows(path)
        if not rows:
            problems.append(f"P03 {path.name}: no rows")
            continue
        seen = set()
        key = "designation"
        for i, row in enumerate(rows, 2):
            if not row[key] or row[key] in seen:
                problems.append(f"P03 {path.name}:{i} blank or duplicate {key}")
            seen.add(row[key])
            if not row["source"].strip() or not row["page"].strip():
                problems.append(f"P03 {path.name}:{i} missing source or page")
            if row["verified_by"].strip():
                if not ISO.fullmatch(row["verified_on"].strip()):
                    problems.append(f"P03 {path.name}:{i} verified_on not ISO")
            elif row["verified_on"].strip():
                problems.append(f"P03 {path.name}:{i} date with no verifier")
    return problems


def rule_p04() -> list[str]:
    if not AUDIT.exists():
        return ["P04 no section-audit.md"]
    problems = []
    for i, line in enumerate(AUDIT.read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("| `"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 6:
            problems.append(f"P04 audit line {i}: too few columns")
            continue
        if not cells[4] or cells[4].lower() == "no":
            problems.append(f"P04 audit line {i}: {cells[0]} unread or disagrees")
    return problems


def rule_p09() -> list[str]:
    """Emitted severity must match HOLDS.md, in both directions."""
    problems: list[str] = []
    table: dict[str, tuple[str, str]] = {}          # id -> (band, line)
    band = ""
    for line in HOLDS_DOC.read_text(encoding="utf-8").splitlines():
        head = line.split("|")[0].strip()
        if head.startswith("## "):
            band = head[3:].split(" ")[0].split("—")[0].strip()
            band = band if band in ("CRITICAL", "MAJOR", "MINOR") else ""
            continue
        for m in ROW.finditer(line):
            hold = m.group(1)
            if hold in table and table[hold][0] != band:
                problems.append(f"P09 {hold}: in both {table[hold][0]} and {band}")
            table[hold] = (band, line)

    emitted = _emitted_severity()
    for name, sev in sorted(emitted.items()):
        if name not in table:
            problems.append(f"P09 {name}: emitted {sev}, absent from HOLDS.md")
        elif table[name][0] != sev:
            problems.append(f"P09 {name}: emitted {sev}, table says {table[name][0]}")
    for name in sorted(set(table) - set(emitted)):
        problems.append(f"P09 {name}: in HOLDS.md, absent from severity.py")
    for name, (sev, line) in sorted(table.items()):
        if sev == "CRITICAL" and not CLI.search(line):
            problems.append(f"P09 {name}: CRITICAL with no clause")
    return problems


def _emitted_severity() -> dict[str, str]:
    """{hold id: band} from peb/severity.py, read without importing it.

    Bands are written as `CRITICAL` / `MAJOR` / `MINOR` name references in the
    source, so a `Name` node resolves to its identifier — which is the band
    itself. A bare string literal resolves to its value.
    """
    import ast
    tree = ast.parse(SEVERITY_MAP.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        target = ""
        value = None
        if isinstance(node, ast.Assign):
            target = getattr(node.targets[0], "id", "")
            value = node.value
        elif isinstance(node, ast.AnnAssign):
            target = getattr(node.target, "id", "")
            value = node.value
        if target == "SEVERITY" and isinstance(value, ast.Dict):
            out: dict[str, str] = {}
            for k, v in zip(value.keys, value.values, strict=True):
                if isinstance(v, ast.Constant):
                    out[k.value] = v.value
                else:
                    out[k.value] = getattr(v, "id", "")
            return out
    return {}


def rule_p10() -> list[str]:
    if not OVERRIDES.exists():
        return ["P10 overrides.json missing"]
    problems = []
    for i, entry in enumerate(json.loads(OVERRIDES.read_text(encoding="utf-8")), 1):
        for field in ("hold_id", "by", "on", "reason", "clause"):
            if not str(entry.get(field, "")).strip():
                problems.append(f"P10 entry {i}: {field} empty")
        if entry.get("on") and not ISO.fullmatch(entry["on"]):
            problems.append(f"P10 entry {i}: on is not ISO")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", required=True)
    ap.parse_args(argv)
    return report(rule_p01() + rule_p02() + rule_p03() + rule_p04()
                  + rule_p09() + rule_p10(), "peb library and holds")


if __name__ == "__main__":
    sys.exit(main())
