#!/usr/bin/env python3
"""Read a regeneration run and answer the two shape questions.

The run's job is the shape of the boundary pads, not the feasible count. A
green count over overhangs the plot cannot take is a failed run, so this
reports overhang, lever arm, depth and aspect per pad against bands, and exits
non-zero if any pad lands in a reject band.

Not in `make verify`: it consumes generated CSV, which does not exist on a
clean checkout.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

SUMMARY = Path("edge_corner_summary.csv")
BASIS = Path("design-projects/rajat-villa/input/project_basis.json")

# (upper limit inclusive, label). Reject bands are the plot talking, not the code.
OVERHANG_BANDS = ((450.0, "ok"), (600.0, "watch"), (math.inf, "reject"))
LEVER_BANDS = ((0.15, "ok"), (0.20, "watch"), (math.inf, "reject"))
ASPECT_MAX = 3.0


def band(value, bands):
    for limit, label in bands:
        if value <= limit:
            return label
    return "reject"


def rows():
    with SUMMARY.open(newline="") as fh:
        reader = csv.DictReader(fh)
        if "outer_mm" not in (reader.fieldnames or []):
            sys.exit("summary has no outer_mm column — regeneration predates 0004")
        return list(reader)


def plot_width():
    try:
        basis = json.loads(BASIS.read_text())
        return float(basis["plot_mm"][0])
    except (OSError, KeyError, ValueError, IndexError):
        return None


def main():
    data = rows()
    out = []
    rejects = []

    for row in data:
        pad = row.get("pad", "?")
        pos = row.get("pos", "center")
        L, B = float(row["L_mm"]), float(row["B_mm"])
        depth = float(row["D_mm"])
        outer = float(row["outer_mm"])
        lever = max(float(row.get("flexure_x_lever") or 0.0),
                    float(row.get("flexure_y_lever") or 0.0))
        aspect = max(L, B) / min(L, B)

        flags = []
        if pos != "center":
            flags.append(band(outer, OVERHANG_BANDS))
        if lever > 0.0:
            flags.append(band(lever, LEVER_BANDS))
        if aspect > ASPECT_MAX:
            flags.append("aspect")
        if pos == "edge_y" and (outer > 600.0 or aspect > ASPECT_MAX):
            flags.append("strap")

        worst = ("reject" if "reject" in flags or "aspect" in flags
                 else "watch" if "watch" in flags or "strap" in flags else "ok")
        if worst == "reject":
            rejects.append(pad)
        out.append((pad, pos, L, B, depth, outer, lever, aspect, worst, flags))

    out.sort(key=lambda r: (r[8] != "reject", r[8] != "watch", -r[5]))

    print(f"{'pad':<6}{'pos':<8}{'L':>6}{'B':>6}{'D':>6}{'outer':>7}"
          f"{'d2/d':>7}{'aspect':>7}  verdict")
    for pad, pos, L, B, depth, outer, lever, aspect, worst, flags in out:
        show = len(flags) > 1 or worst != "ok"
        marks = ",".join(
            f for f in flags if f in ("watch", "reject", "aspect", "strap"))
        print(f"{pad:<6}{pos:<8}{L:>6.0f}{B:>6.0f}{depth:>6.0f}{outer:>7.0f}"
              f"{lever:>7.3f}{aspect:>7.2f}  {worst}"
              f"{'  ' + marks if show else ''}")

    width = plot_width()
    if width:
        edge_y = [r for r in out if r[1] == "edge_y"]
        spent = sum(r[5] for r in edge_y)
        print(f"\nedge_y setback spend: {spent:.0f} mm against a {width:.0f} mm plot")
        if spent > width * 0.15:
            print("  over 15% of the plot — the derived setback is too dear to build")

    deep = [r for r in out if r[4] >= 1800.0]
    if deep:
        print(f"\n{len(deep)} pad(s) at the founding depth: "
              f"{', '.join(r[0] for r in deep)}")

    lever_watch = [r for r in out if r[6] > 0.15]
    if lever_watch:
        print(f"{len(lever_watch)} pad(s) with d'/d over 0.15: "
              f"{', '.join(r[0] for r in lever_watch)}")

    if rejects:
        print(f"\nREJECT: {', '.join(rejects)}")
        return 1
    print("\nno pad in a reject band")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
