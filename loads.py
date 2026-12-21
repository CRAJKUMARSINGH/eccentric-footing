"""Jinalaya (JINLY) — automatic LOAD DERIVATION (IS 875 Parts 1 & 2).

Phase B of the app-versatility roadmap. Given a regular RCC frame *brief*
(see :mod:`building`), derive deterministic per-beam line loads and render the
STAAD/STRUDS ``LOAD 1`` (DEAD) / ``LOAD 2`` (LIVE) statements.

Method (simple tributary-area, one-way-slab approximation)
-----------------------------------------------------------
* Every BEAM member (a member whose two ends share the same ``y``) transfers a
  slab strip of width equal to its *tributary width*: half the adjacent
  perpendicular grid span on each side (an edge beam gets half of its single
  span).
* Floors carry ``floor_finish + partition`` (DL) and ``floor_ll`` (LL); the
  roof carries ``roof_finish`` (DL) and ``roof_ll`` (LL).
* A wall (DL only) is added to any beam sitting on a BOUNDARY grid line, on
  floor levels 1..storeys-1 (not the roof).  Wall line load =
  ``wall_thickness_m * (storey_height_m - beam_depth_m) * wall_density_kn_m3``.
* Self-weight is carried by ``SELFWEIGHT Y -1`` (DEAD case) — not a member load.

Downward loads are negative (``UNI GY -<w>``).  Members sharing the same load
value are grouped onto one statement (sorted ids); long statements are split
with the STAAD ``-`` continuation so no line exceeds ``INPUT WIDTH 79``.

CLI
    python design-projects/rajat-villa/jinalaya/loads.py --out load_block.txt
    python design-projects/rajat-villa/jinalaya/loads.py --brief brief.json --out load_block.txt
    python design-projects/rajat-villa/jinalaya/loads.py --report
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import building  # noqa: E402

INPUT_WIDTH = 79
_TOL = 1e-9


# ------------------------------------------------------------------- parameters

def default_loads() -> dict:
    """Canonical IS 875 load parameters (kPa / metres / kN per m3)."""
    return {
        "floor_ll_kpa": 2.0,
        "roof_ll_kpa": 1.5,
        "floor_finish_kpa": 1.5,
        "partition_kpa": 1.0,
        "roof_finish_kpa": 1.5,
        "wall_thickness_m": 0.23,
        "wall_density_kn_m3": 19.0,
        "parapet_height_m": 1.0,
        "beam_depth_m": 0.45,
        "storey_height_m": 3.0,
    }


# --------------------------------------------------------------- load derivation

def beam_loads(brief: dict, params: dict | None = None) -> dict:
    """Derive deterministic per-beam line loads (kN/m) for *brief*.

    Returns ``{"dl", "ll", "walls", "meta"}`` — all JSON-serialisable.
    ``dl`` already includes the wall contribution; ``walls`` isolates it.
    """
    p: dict = {**default_loads(), **(params or {})}
    spec = building.build_spec(brief)
    joints: dict[int, dict] = {int(j["id"]): j for j in spec["joints"]}

    grid_x: list[float] = sorted(float(v) for v in brief["grid_x"])
    grid_z: list[float] = sorted(float(v) for v in brief["grid_z"])
    levels: list[float] = building.level_heights(brief)
    storeys = len(levels) - 1

    beam_depth = float(p["beam_depth_m"])

    dl: dict[int, float] = {}
    ll: dict[int, float] = {}
    walls: dict[int, float] = {}
    beams: dict[int, dict] = {}

    def _level_index(y: float) -> int:
        """Index into ``levels`` for a beam at height *y* (1 = first floor)."""
        return min(range(len(levels)), key=lambda i: abs(levels[i] - y))

    for m in sorted(spec["members"], key=lambda m: int(m["id"])):
        a = joints[int(m["start"])]
        b = joints[int(m["end"])]
        if abs(a["y"] - b["y"]) > _TOL:
            continue  # vertical member -> column, not a beam

        mid = int(m["id"])

        # direction + span + perpendicular grid line
        if abs(a["x"] - b["x"]) > _TOL:
            direction = "X"
            span = abs(a["x"] - b["x"])
            perp, c = grid_z, float(a["z"])
        else:
            direction = "Z"
            span = abs(a["z"] - b["z"])
            perp, c = grid_x, float(a["x"])

        idx = min(range(len(perp)), key=lambda i: abs(perp[i] - c))
        left = perp[idx] - perp[idx - 1] if idx > 0 else 0.0
        right = perp[idx + 1] - perp[idx] if idx < len(perp) - 1 else 0.0
        trib = 0.5 * (left + right)
        boundary = idx == 0 or idx == len(perp) - 1

        level = _level_index(float(a["y"]))
        is_roof = level == storeys
        # wall of the storey below this beam level bears on these beams
        storey_h = levels[level] - levels[level - 1] if level >= 1 else 0.0
        wall_unit = (p["wall_thickness_m"] * (storey_h - beam_depth)
                     * p["wall_density_kn_m3"])

        if is_roof:
            slab_dl = p["roof_finish_kpa"] * trib
            slab_ll = p["roof_ll_kpa"] * trib
        else:
            slab_dl = (p["floor_finish_kpa"] + p["partition_kpa"]) * trib
            slab_ll = p["floor_ll_kpa"] * trib

        wall = wall_unit if (boundary and 1 <= level <= storeys - 1) else 0.0

        dl[mid] = round(slab_dl + wall, 6)
        ll[mid] = round(slab_ll, 6)
        walls[mid] = round(wall, 6)
        beams[mid] = {
            "span": round(span, 6),
            "trib_width": round(trib, 6),
            "level": level,
            "direction": direction,
            "boundary": boundary,
            "roof": is_roof,
        }

    return {
        "dl": dl,
        "ll": ll,
        "walls": walls,
        "meta": {
            "params": p,
            "beams": beams,
            "storeys": storeys,
            "levels": levels,
            "beam_depth_m": beam_depth,
        },
    }


# ------------------------------------------------------------------- rendering

def _fmt_load(v: float) -> str:
    """Compact fixed-notation load value (e.g. 15, 7.5, 11.1435)."""
    s = f"{float(v):.6f}".rstrip("0").rstrip(".")
    return s if s else "0"


def _wrap(tokens: list[str], width: int = INPUT_WIDTH) -> str:
    """Pack *tokens* into lines <= *width*, splitting with the STAAD ' -'."""
    limit = width - 2  # reserve room for the ' -' continuation
    lines: list[str] = []
    cur = ""
    for tok in tokens:
        cand = tok if not cur else f"{cur} {tok}"
        if not cur or len(cand) <= limit:
            cur = cand
        else:
            lines.append(cur)
            cur = tok
    if cur:
        lines.append(cur)
    out = [ln + " -" if i < len(lines) - 1 else ln
           for i, ln in enumerate(lines)]
    return "\n".join(out)


def _load_lines(loads: dict[int, float]) -> list[str]:
    """One grouped MEMBER LOAD statement per distinct (positive) load value."""
    groups: dict[float, list[int]] = {}
    for mid in sorted(loads):
        v = loads[mid]
        if v <= 0:
            continue
        groups.setdefault(v, []).append(mid)

    lines: list[str] = []
    for v in sorted(groups, reverse=True):
        ids = [str(i) for i in sorted(groups[v])]
        tokens = ids + ["UNI", "GY", f"-{_fmt_load(v)}"]
        lines.extend(_wrap(tokens).split("\n"))
    return lines


def load_block(brief: dict, params: dict | None = None,
               case_dl: int = 1, case_ll: int = 2) -> str:
    """Render the STAAD/STRUDS DEAD + LIVE load block for *brief*."""
    res = beam_loads(brief, params)
    out: list[str] = [
        f"LOAD {case_dl} LOADTYPE DEAD  TITLE DL",
        "SELFWEIGHT Y -1",
        "MEMBER LOAD",
    ]
    out.extend(_load_lines(res["dl"]))
    out.append(f"LOAD {case_ll} LOADTYPE LIVE REDUCIBLE TITLE LL")
    out.append("MEMBER LOAD")
    out.extend(_load_lines(res["ll"]))
    return "\n".join(out) + "\n"


# -------------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brief", type=Path, help="brief JSON file (default: built-in)")
    ap.add_argument("--out", type=Path, help="write the load block here")
    ap.add_argument("--report", action="store_true",
                    help="print a compact per-beam load table")
    args = ap.parse_args(argv)

    brief = (json.loads(args.brief.read_text(encoding="utf-8"))
             if args.brief else building.default_brief())

    if args.out:
        args.out.write_text(load_block(brief), encoding="utf-8")

    if args.report:
        res = beam_loads(brief)
        print(f"{'ID':>4} {'SPAN':>8} {'TRIB':>8} {'DL':>9} {'LL':>8} "
              f"{'WALL':>8}  DIR  LVL  BND")
        for mid in sorted(res["dl"]):
            bm = res["meta"]["beams"][mid]
            print(f"{mid:>4} {bm['span']:>8.3f} {bm['trib_width']:>8.3f} "
                  f"{res['dl'][mid]:>9.3f} {res['ll'][mid]:>8.3f} "
                  f"{res['walls'][mid]:>8.3f}  {bm['direction']:>3}  "
                  f"{bm['level']:>3}  {'B' if bm['boundary'] else '-'}")

    if not args.out and not args.report:
        print(load_block(brief), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
