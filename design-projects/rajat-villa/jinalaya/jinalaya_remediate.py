#!/usr/bin/env python3
"""Apply the Jinalaya remediation plan to a STAAD deck, deterministically.

Answers the nine FAIL members and the two systemic findings:
  * FAIL columns upsize along a 25 mm practical ladder (jinly2.std sizes);
  * column steel below 0.8 % raises to 0.8 % (Cl 26.5.3.1 minimum);
  * beam cover 25 -> 30 mm on every beam (moderate exposure, Cl 26.4);
  * the outer grid line shifts by the measured 0.84 m shortfall.

Writes a unified diff plus remediation.json. Never touches the source deck
unless --write is given.

Usage:
    python jinalaya_remediate.py --deck RAJAT VILLA/jinly2.std \\
        --sizes output/jinalaya/sizes.json --dry-run
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path

LADDER_MM = (230, 300, 380, 450, 525, 600, 700, 800)
MIN_COLUMN_STEEL_PCT = 0.8
BEAM_COVER_MM = 30
GRID_SHORTFALL_M = 0.840

PROPERTY = re.compile(r"^(\s*)([\d\sTtOo]+?)\s+PRI\s+([\d.]+)\s+([\d.]+)\s*$")
COVER_LINE = re.compile(r"(COVER\s+)(\d+(?:\.\d+)?)")
JOINT_BLOCK = re.compile(r"(JOINT COORDINATES\s*\n)(.*?)(\n\s*(?:MEMBER|ELEMENT|END|SUPPORTS))",
                         re.S)


def next_size(b_mm: int, d_mm: int) -> tuple[int, int]:
    """Next practical section: each dimension up one ladder rung."""
    depth = next((rung for rung in LADDER_MM if rung > max(b_mm, d_mm)), LADDER_MM[-1])
    width = next((rung for rung in LADDER_MM if rung > b_mm), LADDER_MM[-1])
    return width, depth


def raise_steel(pct: float) -> float:
    return max(pct, MIN_COLUMN_STEEL_PCT)


def raise_cover(cover_mm: float) -> float:
    return max(cover_mm, BEAM_COVER_MM)


def parse_range(text: str) -> list[int]:
    """'1 TO 3 5 7 TO 9' -> [1, 2, 3, 5, 7, 8, 9]."""
    ids: list[int] = []
    tokens = text.replace("TO", " TO ").split()
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token == "TO" and ids and i + 1 < len(tokens):
            start, end = ids.pop(), int(tokens[i + 1])
            ids.extend(range(start, end + 1))
            i += 2
            continue
        ids.append(int(token))
        i += 1
    return ids


def format_ranges(ids: list[int]) -> str:
    """[1, 2, 3, 5] -> '1 TO 3 5'."""
    ordered = sorted(ids)
    parts, start, prev = [], ordered[0], ordered[0]
    for current in ordered[1:] + [None]:
        if current != prev + 1:
            parts.append(str(start) if start == prev else f"{start} TO {prev}")
            start = current
        prev = current
    return " ".join(parts)


def plan_beam_cover(beams: dict) -> list[dict]:
    """Cover actions, one per under-cover beam, carrying its finding."""
    return [{"member": int(member), "kind": "raise_beam_cover",
             "from_mm": data["cover_mm"], "to_mm": BEAM_COVER_MM,
             "finding": data.get("finding", "cover below minimum")}
            for member, data in beams.items()
            if float(data["cover_mm"]) < BEAM_COVER_MM]


def plan(sizes: dict, findings: dict, beams: dict | None = None) -> list[dict]:
    """Build the action list from the sizes map, the beams and the finding codes."""
    actions = plan_beam_cover(beams or {})
    for member, data in sizes.items():
        b_mm, d_mm = int(round(float(data["b_mm"]))), int(round(float(data["d_mm"])))
        new_b, new_d = next_size(b_mm, d_mm)
        if (new_b, new_d) != (b_mm, d_mm):
            actions.append({"member": int(member), "kind": "upsize_column",
                            "from_mm": [b_mm, d_mm], "to_mm": [new_b, new_d],
                            "finding": findings.get(str(member), "review")})
        pct = float(data.get("steel_pct", MIN_COLUMN_STEEL_PCT))
        if pct < MIN_COLUMN_STEEL_PCT:
            actions.append({"member": int(member), "kind": "raise_column_steel",
                            "from_pct": pct, "to_pct": raise_steel(pct),
                            "finding": "steel below 0.8 % minimum"})
    return sorted(actions, key=lambda a: (a["member"], a["kind"]))


def patch_properties(text: str, actions: list[dict]) -> tuple[str, int]:
    """Rewrite PRI lines so changed members carry their new section."""
    new_size = {a["member"]: tuple(a["to_mm"]) for a in actions if a["kind"] == "upsize_column"}
    if not new_size:
        return text, 0
    out, changed = [], 0
    for line in text.splitlines():
        match = PROPERTY.match(line)
        if not match:
            out.append(line)
            continue
        indent, ids_text, b_text, d_text = match.groups()
        ids = parse_range(ids_text)
        default_size = (int(round(float(b_text) * 1000)),
                        int(round(float(d_text) * 1000)))
        runs: list[tuple[tuple[int, int], list[int]]] = []
        for member in sorted(ids):
            size = new_size.get(member, default_size)
            if runs and runs[-1][0] == size and member == runs[-1][1][-1] + 1:
                runs[-1][1].append(member)
            else:
                runs.append((size, [member]))
        if len(runs) == 1 and runs[0][0] == default_size and runs[0][1] == sorted(ids):
            out.append(line)
            continue
        changed += 1
        for (b_mm, d_mm), members in runs:
            out.append(f"{indent}{format_ranges(members)} PRI "
                       f"{b_mm / 1000:.3f} {d_mm / 1000:.3f}")
    return "\n".join(out) + ("\n" if text.endswith("\n") else ""), changed


def patch_cover(text: str) -> tuple[str, int]:
    count = 0

    def swap(match):
        nonlocal count
        value = float(match.group(2))
        if raise_cover(value) > value:
            count += 1
            return f"{match.group(1)}{BEAM_COVER_MM}"
        return match.group(0)

    return COVER_LINE.sub(swap, text), count


def patch_grid(text: str, delta_m: float = GRID_SHORTFALL_M) -> tuple[str, int]:
    """Shift the outermost ordinate of the first joint block by delta."""
    match = JOINT_BLOCK.search(text)
    if not match:
        return text, 0
    rows = [row for row in match.group(2).splitlines() if row.strip()]
    columns = [row.split() for row in rows]
    if not columns or len(columns[0]) < 3:
        return text, 0
    xs = [float(cells[1]) for cells in columns]
    target = max(xs)
    shifted = 0
    rebuilt = []
    for cells in columns:
        if abs(float(cells[1]) - target) < 1e-9:
            cells[1] = f"{float(cells[1]) + delta_m:.4f}"
            shifted += 1
        rebuilt.append("  ".join([cells[0]] + [f"{float(c):.4f}" for c in cells[1:]]))
    block = match.group(1) + "\n".join(rebuilt) + match.group(3)
    return text[:match.start()] + block + text[match.end():], shifted


def remediate(deck_text: str, actions: list[dict]) -> tuple[str, dict]:
    text, property_lines = patch_properties(deck_text, actions)
    text, cover_lines = patch_cover(text)
    text, grid_nodes = patch_grid(text)
    return text, {"property_lines": property_lines, "cover_lines": cover_lines,
                  "grid_nodes": grid_nodes}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--deck", type=Path, required=True)
    ap.add_argument("--sizes", type=Path, required=True,
                    help='JSON: {"44": {"b_mm": 230, "d_mm": 450, "steel_pct": 0.37}}')
    ap.add_argument("--findings", type=Path, default=None,
                    help="optional JSON map of member -> finding text")
    ap.add_argument("--beams", type=Path, default=None,
                    help="beam_cover.json from jinalaya_sizes.py; records cover fixes")
    ap.add_argument("-o", "--outdir", type=Path, default=Path("output/jinalaya"))
    ap.add_argument("--write", action="store_true", help="write the patched deck")
    args = ap.parse_args(argv)

    deck = args.deck.read_text(encoding="utf-8")
    sizes = json.loads(args.sizes.read_text(encoding="utf-8"))
    findings = json.loads(args.findings.read_text(encoding="utf-8")) if args.findings else {}

    beams = json.loads(args.beams.read_text(encoding="utf-8")) if args.beams else {}
    actions = plan(sizes, findings, beams)
    patched, stats = remediate(deck, actions)
    diff = "".join(difflib.unified_diff(
        deck.splitlines(keepends=True), patched.splitlines(keepends=True),
        fromfile=str(args.deck), tofile=f"{args.deck} (remediated)"))

    args.outdir.mkdir(parents=True, exist_ok=True)
    (args.outdir / "remediation.diff").write_text(diff, encoding="utf-8")
    (args.outdir / "remediation.json").write_text(json.dumps(
        {"deck": str(args.deck), "actions": actions, "stats": stats}, indent=2) + "\n",
        encoding="utf-8")
    if args.write:
        args.deck.write_text(patched, encoding="utf-8")

    upsized = sum(1 for a in actions if a["kind"] == "upsize_column")
    steeled = sum(1 for a in actions if a["kind"] == "raise_column_steel")
    covered = sum(1 for a in actions if a["kind"] == "raise_beam_cover")
    print(f"{upsized} column(s) upsized, {steeled} steel raise(s), "
          f"{covered} beam(s) cover-recorded ({stats['cover_lines']} cover line(s) "
          f"patched), {stats['grid_nodes']} grid node(s)")
    print(f"diff -> {args.outdir / 'remediation.diff'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
