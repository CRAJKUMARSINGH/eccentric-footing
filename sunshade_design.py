#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RAJAT VILLA sunshades (chhajja) — design records, schedules and A4 sets.

Wraps :func:`struds.components.sunshade.design` with the standard record shape
and renders a plan, a section and a reinforcement sheet per shade. The shade is
a cantilever slab on the floor beam; the beam torsion is called out on every
sheet because the component cannot check it.

Modes:
    python sunshade_design.py                     # all variants
    python sunshade_design.py --from-due due.json # only if sunshade is due
    python sunshade_design.py --run-id <id> --register design-projects/rajat-villa/output/components.json
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
_SRC = str(BASE / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from tools.project_paths import project_output_dir, project_root  # noqa: E402
from struds.components import sunshade  # noqa: E402
import project_components  # noqa: E402

from design_pdf import (View, Footer, build_doc, schedule_table,  # noqa: E402
                        H2, NOTE, GREY, WHT, mm, PageBreak, Paragraph, Spacer)

PROJECT = project_root()
OUT = project_output_dir() / "SUNSHADE DESIGN"
RUN_ROOT = Path("output") / "runs"
KIND = "sunshade"
DWG_PREFIX = "RV-SHADE-01"

STEEL_KG_M3 = 7850.0

VARIANTS = [
    {"mark": "SH-1", "projection_mm": 600.0, "band_length_mm": 1200.0,
     "thickness_mm": 125.0, "bar_dia": 10.0},
    {"mark": "SH-2", "projection_mm": 750.0, "band_length_mm": 1500.0,
     "thickness_mm": 150.0, "bar_dia": 10.0},
    {"mark": "SH-3", "projection_mm": 900.0, "band_length_mm": 1800.0,
     "thickness_mm": 175.0, "bar_dia": 12.0},
]

ASSUMED = [
    "projections 600 / 750 / 900 mm; the 900 mm case is a deep chhajja and needs "
    "an edge beam if the supporting beam torsion is not acceptable",
    "finish 1.5 kN/m2, live 0.75 kN/m2 (IS 875 Part 2, accessible shade)",
    "M25 / Fe415, 20 mm mild-exposure cover, 75 mm minimum thickness",
    "drip groove and 1:50 outward fall detailed on the architectural sheet",
]


def _bar_area(dia_mm: float) -> float:
    return math.pi / 4.0 * dia_mm ** 2


def build(variant: dict) -> dict:
    """Run the sunshade design for one variant and package the record."""
    result = sunshade.design(
        projection_mm=variant["projection_mm"],
        band_length_mm=variant["band_length_mm"],
        thickness_mm=variant["thickness_mm"],
        finish_kNm2=variant.get("finish_kNm2", 1.5),
        live_kNm2=variant.get("live_kNm2", 0.75),
        fck=variant.get("fck", 25.0), fy=variant.get("fy", 415.0),
        cover_mm=variant.get("cover_mm", 20.0), bar_dia=variant["bar_dia"],
    )
    basis = {**variant, "assumed": variant.get("assumed", ASSUMED)}
    return {
        "project": "design-projects/rajat-villa/input",
        "component": variant["mark"],
        "kind": KIND,
        "basis": basis,
        "design": result,
        "schedule": _schedule(variant, result),
        "quantities": _quantities(variant, result),
        "feasible": result["feasible"],
    }


def _schedule(variant: dict, result: dict) -> dict:
    g, steel, checks = result["geometry"], result["main_steel"], result["checks"]
    return {
        "mark": variant["mark"],
        "type": result["type"],
        "projection_mm": g["projection_mm"],
        "band_length_mm": g["band_length_mm"],
        "thickness_mm": g["thickness_mm"],
        "effective_depth_mm": g["d_mm"],
        "concrete_grade": f"M{int(variant.get('fck', 25.0))}",
        "steel_grade": f"Fe{int(variant.get('fy', 415.0))}",
        "cover_mm": variant.get("cover_mm", 20.0),
        "main_steel": f"{steel['n']} - {steel['dia_mm']:.0f} mm dia @ "
                      f"{steel['spacing_mm']:.0f} c/c, top",
        "distribution": "8 mm dia @ 200 c/c, top, both ways",
        "finish_kNm2": result["loads"]["finish_kNm2"],
        "live_kNm2": result["loads"]["live_kNm2"],
        "Mu_kNm_per_m": result["actions"]["Mu_kNm_per_m"],
        "span_depth": f"{checks['span_depth_actual']:.1f} vs {checks['span_depth_basic']:.0f}",
        "beam_torsion": checks["beam_torsion_note"],
        "design_summary": "Feasible per IS 456" if result["feasible"] else "Review required",
    }


def _quantities(variant: dict, result: dict) -> dict:
    g, steel = result["geometry"], result["main_steel"]
    proj = g["projection_mm"] / 1000.0
    band = g["band_length_mm"] / 1000.0
    t = g["thickness_mm"] / 1000.0
    concrete = proj * band * t

    main_bars = int(band / (steel["spacing_mm"] / 1000.0)) + 1
    main_kg = main_bars * proj * _bar_area(steel["dia_mm"]) * 1e-6 * STEEL_KG_M3
    dist_bars = int(proj / 0.2) + 1
    dist_kg = dist_bars * band * _bar_area(8.0) * 1e-6 * STEEL_KG_M3
    total = main_kg + dist_kg
    return {
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(proj * band + band * t, 2),
        "steel_kg": round(total, 1),
        "steel_kg_per_m3": round(total / max(concrete, 1e-9), 1),
    }


# ── Drawing views ────────────────────────────────────────────────────────────
class _PlanView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        super().__init__((-800, -900, b["band_length_mm"] + 800,
                          b["projection_mm"] + 900),
                         f"{b['mark']} — PLAN",
                         "Chhajja band on the wall face, outward fall noted · mm")

    def body(self, c):
        b = self.b
        band, proj = b["band_length_mm"], b["projection_mm"]
        self._rect(c, 0, 0, band, proj, lw=0.8, fill=None)
        self._hatch(c, 0, proj, band, proj + 120)                       # wall face
        self._line(c, 0, 0, band, 0, lw=1.0)                            # outer edge

        x = 200.0
        while x < band - 100:
            self._arrow(c, x, proj - 200, x, 250)                       # fall arrows
            x += 300

        self._text(c, f"PROJECTION {proj:.0f}", band / 2, proj / 2 + 150, 8,
                   bold=True, anchor="c")
        self._text(c, f"BAND {band:.0f}", band / 2, -300, 7, anchor="c")
        self._text(c, "WALL FACE", band / 2, proj + 320, 7, color=GREY, anchor="c")
        self._text(c, "FALL 1:50 OUTWARD", band / 2, proj / 2 - 200, 7,
                   color=GREY, anchor="c")
        self._text(c, "DRIP GROOVE ON OUTER EDGE", band / 2, -520, 7,
                   color=GREY, anchor="c")


class _SectionView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        self.steel = record["design"]["main_steel"]
        super().__init__((-900, -1400, b["projection_mm"] + 1600,
                          b["thickness_mm"] + 1400),
                         f"{b['mark']} — SECTION",
                         "Cantilever off the wall, top main steel · mm")

    def body(self, c):
        b, steel = self.b, self.steel
        proj, t = b["projection_mm"], b["thickness_mm"]
        self._rect(c, 0, -t, 220, 0, lw=0.8)                            # wall
        self._hatch(c, 0, -t, 220, 0)
        self._rect(c, 220, -t, 220 + proj, 0, lw=0.8)                   # slab
        self._hatch(c, 220, -t, 220 + proj, 0)
        self._rect(c, 220, -t, 220 + proj, 0, lw=0.8, fill=None)

        y = -b.get("cover_mm", 20.0) - steel["dia_mm"] / 2.0
        self._line(c, 260, y, 220 + proj - 60, y, lw=0.8)
        self._text(c, f"{steel['n']} - {steel['dia_mm']:.0f} dia @ "
                      f"{steel['spacing_mm']:.0f} c/c TOP", 220 + proj / 2,
                   t + 420, 8, anchor="c")
        self._text(c, f"{t:.0f} THK", 220 + proj / 2, -t - 320, 8, anchor="c")
        self._text(c, f"{proj:.0f} CANTILEVER", 220 + proj / 2, -t - 520, 7,
                   color=GREY, anchor="c")
        self._text(c, "WALL", 110, -t - 700, 7, color=GREY, anchor="c")
        self._text(c, "CHECK BEAM TORSION", 220 + proj / 2, t + 900, 7,
                   color=GREY, anchor="c")


class _RftView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        self.steel = record["design"]["main_steel"]
        super().__init__((-900, -1400, b["band_length_mm"] + 900,
                          b["projection_mm"] + 900),
                         f"{b['mark']} — REINFORCEMENT (TOP)",
                         "Main bars plus distribution mesh, seen from below · mm")

    def body(self, c):
        b, steel = self.b, self.steel
        band, proj = b["band_length_mm"], b["projection_mm"]
        self._rect(c, 0, 0, band, proj, lw=0.8, fill=None)

        x = 100.0
        while x <= band - 100:
            self._line(c, x, 60, x, proj - 60, lw=0.6)
            x += steel["spacing_mm"]
        y = 100.0
        while y <= proj - 100:
            self._line(c, 60, y, band - 60, y, lw=0.3, color=GREY, dash=[4, 3])
            y += 200.0

        self._text(c, f"MAIN {steel['dia_mm']:.0f} dia @ {steel['spacing_mm']:.0f} c/c",
                   band / 2, proj + 320, 8, anchor="c")
        self._text(c, "DISTRIBUTION 8 dia @ 200 c/c", band / 2, proj + 160, 7,
                   color=GREY, anchor="c")
        self._text(c, f"{band:.0f} BAND", band / 2, -300, 7, anchor="c")


def _footer(record: dict) -> Footer:
    s = record["schedule"]
    return Footer(
        left=f"RAJAT VILLA — {record['component']} — RCC SUNSHADE DRAWINGS",
        centre=f"IS 456:2000 | {s['concrete_grade']}/{s['steel_grade']} | "
               "A4 LANDSCAPE | B&W | N.T.S.",
        right=f"DWG {DWG_PREFIX} | Sheet {{page}}")


def write_pdf(record: dict, path: Path) -> Path:
    """Write the A4-landscape, black-and-white sunshade drawing set."""
    story = [
        _PlanView(record), PageBreak(),
        _SectionView(record), PageBreak(),
        _RftView(record), PageBreak(),
        Paragraph(f"{record['component']} — SCHEDULE", H2),
        Spacer(1, 2 * mm),
        schedule_table(record["schedule"]),
        Spacer(1, 4 * mm),
        Paragraph("<b>Assumptions to confirm before construction:</b> "
                  + "; ".join(record["basis"]["assumed"])
                  + ". The supporting beam must be checked for the shade torsion "
                  "before the shade is issued.", NOTE),
        Spacer(1, 1 * mm),
        Paragraph("NOT a construction document — qualified structural engineer "
                  "sign-off required. IS 456:2000 Cl 22.2 / 23.2.1 (cantilever).", NOTE),
    ]
    return build_doc(path, story, _footer(record),
                     title=f"RAJAT VILLA — {record['component']} sunshade drawings")


def write_json(record: dict, path: Path) -> None:
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def write_schedule_csv(schedule: dict, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Item", "Value"])
        for key, value in schedule.items():
            writer.writerow([key, value if not isinstance(value, list)
                             else " x ".join(map(str, value))])


def write_all(record: dict, out: Path = OUT) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    mark = record["component"]
    files = {
        "json": out / f"{mark}_DESIGN.json",
        "schedule_csv": out / f"{mark}_SCHEDULE.csv",
        "pdf": out / f"{mark}_DRAWINGS.pdf",
    }
    write_json(record, files["json"])
    write_schedule_csv(record["schedule"], files["schedule_csv"])
    write_pdf(record, files["pdf"])
    return files


def run_all(variants: list[dict] | None = None, out: Path = OUT,
            register: Path | None = None, run_id: str | None = None) -> dict:
    """Design every selected variant, write it, and record it where asked."""
    out.mkdir(parents=True, exist_ok=True)
    records = {}
    for variant in variants or VARIANTS:
        record = build(variant)
        files = write_all(record, out)
        if register:
            entry = project_components.add(register, KIND, record["component"],
                                           record["basis"], record["design"])
            record["registered"] = bool(entry)
        if run_id:
            from tools import run_state
            run_state.append_evidence(run_id, "design",
                                      [str(p) for p in files.values()])
        records[record["component"]] = record
    return records


def due_kinds(path: Path) -> set[str]:
    """Kinds the LIST step marked as due."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {row["kind"] for row in data.get("due", [])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=None,
                        help="output folder (default: design-projects/rajat-villa/output/SUNSHADE DESIGN, "
                             "or output/runs/<id>/design with --run-id)")
    parser.add_argument("--mark", action="append", default=[],
                        help="design only this mark; repeatable")
    parser.add_argument("--from-due", type=Path, default=None,
                        help="skip when 'sunshade' is not in this due-elements JSON")
    parser.add_argument("--register", type=Path, default=None,
                        help="append each record to this component register")
    parser.add_argument("--run-id", default=None,
                        help="write into output/runs/<id>/design and append evidence")
    parser.add_argument("--stdout", action="store_true",
                        help="print the records instead of writing files")
    args = parser.parse_args(argv)

    if args.from_due and KIND not in due_kinds(args.from_due):
        print(f"{KIND}: not due — nothing to design")
        return 0

    variants = [v for v in VARIANTS if not args.mark or v["mark"] in args.mark]
    if not variants:
        print(f"{KIND}: no variant matched {args.mark}")
        return 1

    if args.stdout:
        print(json.dumps({v["mark"]: build(v) for v in variants},
                         indent=2, ensure_ascii=False))
        return 0

    out = args.out or (RUN_ROOT / args.run_id / "design" if args.run_id else OUT)
    records = run_all(variants, out=out, register=args.register, run_id=args.run_id)
    for mark, record in records.items():
        s = record["schedule"]
        print(f"{mark}: feasible={record['feasible']}  "
              f"({s['projection_mm']:.0f} projection, {s['thickness_mm']:.0f} thk, "
              f"{s['main_steel']})")
    print(f"  wrote {len(records)} shade record(s) to {out}")
    return 0 if all(r["feasible"] for r in records.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
