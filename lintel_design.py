#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RAJAT VILLA lintels — design records, schedules and B&W A4 drawing sets.

Wraps :func:`struds.components.lintel.design` with the same record/schedule
shape as :mod:`staircase_design`, and renders an elevation, a section and a
reinforcement sheet per lintel with :mod:`design_pdf`.

Opening sizes come from the architectural door/window schedule; the wall height
above each opening is the masonry actually available to load the lintel, capped
by the component at the 60-degree load triangle.

Modes:
    python lintel_design.py                       # all variants to LINTEL DESIGN
    python lintel_design.py --mark L-2            # one variant
    python lintel_design.py --from-due due.json   # only if lintel is due
    python lintel_design.py --run-id <id> --register design-projects/rajat-villa/output/components.json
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
from struds.components import lintel  # noqa: E402
import project_components  # noqa: E402

from design_pdf import (View, Footer, build_doc, schedule_table,  # noqa: E402
                        H2, NOTE, GREY, WHT, mm, PageBreak, Paragraph, Spacer)

PROJECT = project_root()
OUT = project_output_dir() / "LINTEL DESIGN"
RUN_ROOT = Path("output") / "runs"
KIND = "lintel"
DWG_PREFIX = "RV-LINT-01"

RCC_KN_M3 = 25.0
STEEL_KG_M3 = 7850.0

VARIANTS = [
    {"mark": "L-1", "clear_span_mm": 900.0, "bearing_mm": 230.0,
     "opening_height_mm": 2100.0, "wall_height_above_mm": 2400.0,
     "wall_thickness_mm": 230.0, "b_mm": 230.0, "D_mm": 230.0, "bar_dia": 12.0},
    {"mark": "L-2", "clear_span_mm": 1200.0, "bearing_mm": 230.0,
     "opening_height_mm": 2100.0, "wall_height_above_mm": 2700.0,
     "wall_thickness_mm": 230.0, "b_mm": 230.0, "D_mm": 300.0, "bar_dia": 12.0},
    {"mark": "L-3", "clear_span_mm": 1800.0, "bearing_mm": 300.0,
     "opening_height_mm": 1500.0, "wall_height_above_mm": 2700.0,
     "wall_thickness_mm": 230.0, "b_mm": 230.0, "D_mm": 450.0, "bar_dia": 16.0},
]

ASSUMED = [
    "opening widths/heights from the architectural schedule; bearings 230 mm into "
    "230 mm masonry, 300 mm for the 1800 mm opening",
    "masonry 20 kN/m3 over a 60-degree load triangle, capped at the clear span",
    "live load 0 on lintels (no floor loads delivered to the lintel)",
    "M25 / Fe415, 30 mm moderate-exposure cover, 150 mm minimum bearing",
]


def _bar_area(dia_mm: float) -> float:
    return math.pi / 4.0 * dia_mm ** 2


def build(variant: dict) -> dict:
    """Run the lintel design for one variant and package the record."""
    result = lintel.design(
        clear_span_mm=variant["clear_span_mm"], bearing_mm=variant["bearing_mm"],
        wall_height_above_mm=variant["wall_height_above_mm"],
        wall_thickness_mm=variant["wall_thickness_mm"],
        D_mm=variant["D_mm"], b_mm=variant["b_mm"],
        fck=variant.get("fck", 25.0), fy=variant.get("fy", 415.0),
        cover_mm=variant.get("cover_mm", 30.0), bar_dia=variant["bar_dia"],
        live_kNm=variant.get("live_kNm", 0.0),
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
        "clear_span_mm": g["clear_span_mm"],
        "effective_span_mm": g["effective_span_mm"],
        "bearing_mm": g["bearing_mm"],
        "section_mm": f"{g['b_mm']:.0f} x {g['D_mm']:.0f}",
        "effective_depth_mm": g["d_mm"],
        "opening_height_mm": variant["opening_height_mm"],
        "wall_height_above_mm": variant["wall_height_above_mm"],
        "load_height_used_mm": g["load_height_used_mm"],
        "concrete_grade": f"M{int(variant.get('fck', 25.0))}",
        "steel_grade": f"Fe{int(variant.get('fy', 415.0))}",
        "cover_mm": variant.get("cover_mm", 30.0),
        "main_steel": f"{steel['n']} - {steel['dia_mm']:.0f} mm dia, "
                      f"{steel['provided_mm2']:.0f} mm2 provided",
        "stirrups": result["stirrups"],
        "service_load_kNm": result["loads"]["service_kNm"],
        "ultimate_load_kNm": result["loads"]["ultimate_kNm"],
        "Mu_kNm": result["actions"]["Mu_kNm"],
        "span_depth": f"{checks['span_depth_actual']:.1f} vs {checks['span_depth_basic']:.0f}",
        "design_summary": "Feasible per IS 456" if result["feasible"] else "Review required",
    }


def _quantities(variant: dict, result: dict) -> dict:
    g, steel = result["geometry"], result["main_steel"]
    L = (g["effective_span_mm"] + 2 * 200.0) / 1000.0
    concrete = (g["b_mm"] / 1000.0) * (g["D_mm"] / 1000.0) * L
    main_kg = steel["n"] * L * _bar_area(steel["dia_mm"]) * 1e-6 * STEEL_KG_M3
    stirrup_len = 2 * ((g["b_mm"] - 60.0) + (g["D_mm"] - 60.0)) / 1000.0
    stirrup_count = int(L / 0.175) + 1
    stirrup_kg = stirrup_count * stirrup_len * _bar_area(8.0) * 1e-6 * STEEL_KG_M3
    total_steel = main_kg + stirrup_kg
    return {
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round((g["b_mm"] + 2 * g["D_mm"]) / 1000.0 * L, 2),
        "steel_kg": round(total_steel, 1),
        "steel_kg_per_m3": round(total_steel / max(concrete, 1e-9), 1),
    }


# ── Drawing views ────────────────────────────────────────────────────────────
class _ElevationView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        self.load = record["design"]["loads"]["ultimate_kNm"]
        top = b["wall_height_above_mm"] + b["D_mm"]
        clear, brg = b["clear_span_mm"], b["bearing_mm"]
        super().__init__((-brg - 700, -b["opening_height_mm"] - 500,
                          clear + 2 * brg + 700, top + 500),
                         f"{b['mark']} — ELEVATION",
                         "Lintel in masonry, 60-degree load triangle · 1 unit = 1 mm · N.T.S.")

    def body(self, c):
        b = self.b
        clear, brg, D = b["clear_span_mm"], b["bearing_mm"], b["D_mm"]
        top = b["wall_height_above_mm"] + D
        wall_x0, wall_x1 = -brg, clear + brg

        self._hatch(c, wall_x0, D, wall_x1, top)                       # masonry above
        self._rect(c, wall_x0, D, wall_x1, top, lw=0.6, fill=None)
        self._rect(c, wall_x0, -b["opening_height_mm"], wall_x1, 0,
                   lw=0.8, fill=None)                                  # opening void
        self._rect(c, wall_x0, 0, wall_x1, D, lw=0.8)                  # lintel

        self._line(c, 0, 0, 0, D, lw=1.0)                              # bearing faces
        self._line(c, clear, 0, clear, D, lw=1.0)
        self._line(c, wall_x0, 0, wall_x1, 0, lw=0.4, color=GREY, dash=[3, 2])

        apex_y = min(clear, b["wall_height_above_mm"]) + D              # load triangle
        self._line(c, 0, D, clear / 2, apex_y, lw=0.4, color=GREY, dash=[4, 3])
        self._line(c, clear, D, clear / 2, apex_y, lw=0.4, color=GREY, dash=[4, 3])

        for i in range(5):                                             # UDL arrows
            x = clear * (i + 0.5) / 5
            self._arrow(c, x, D + 260, x, D + 40)
        self._text(c, f"UDL {self.load:.1f} kN/m", clear / 2, D + 340, 7,
                   color=GREY, anchor="c")

        self._text(c, f"CLEAR {clear:.0f}", clear / 2, -220, 8, bold=True, anchor="c")
        self._text(c, f"OPENING H {b['opening_height_mm']:.0f}", clear / 2,
                   -b["opening_height_mm"] - 160, 7, color=GREY, anchor="c")
        self._text(c, f"BEARING {brg:.0f}", -brg / 2, D + 180, 7, anchor="c")
        self._text(c, f"BEARING {brg:.0f}", clear + brg / 2, D + 180, 7, anchor="c")
        self._text(c, f"LINTEL {b['b_mm']:.0f} x {D:.0f}", clear / 2, D / 2, 8,
                   bold=True, anchor="c")
        self._text(c, f"WALL ABOVE {b['wall_height_above_mm']:.0f}", clear / 2,
                   top + 180, 7, color=GREY, anchor="c")


class _SectionView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        self.steel = record["design"]["main_steel"]
        super().__init__((-700, -700, b["b_mm"] + 700, b["D_mm"] + 900),
                         f"{b['mark']} — SECTION",
                         "Lintel section, main bars and stirrups · mm")

    def body(self, c):
        b, steel = self.b, self.steel
        cover = b.get("cover_mm", 30.0)
        self._rect(c, 0, 0, b["b_mm"], b["D_mm"], lw=0.8)
        self._hatch(c, 0, 0, b["b_mm"], b["D_mm"])
        self._rect(c, 0, 0, b["b_mm"], b["D_mm"], lw=0.8, fill=None)
        self._rect(c, cover - 12, cover - 12, b["b_mm"] - cover + 12,
                   b["D_mm"] - cover + 12, lw=0.4, fill=None)

        y = cover + steel["dia_mm"] / 2.0
        step = (b["b_mm"] - 2 * cover) / max(steel["n"] - 1, 1)
        for i in range(steel["n"]):
            x = cover + i * step
            self._rect(c, x - steel["dia_mm"] / 2, y - steel["dia_mm"] / 2,
                       x + steel["dia_mm"] / 2, y + steel["dia_mm"] / 2, lw=0.5)

        self._text(c, f"{steel['n']} - {steel['dia_mm']:.0f} dia MAIN", b["b_mm"] / 2,
                   b["D_mm"] + 240, 7, anchor="c")
        self._text(c, "8 dia STIRRUPS @ 150 / 200 c/c", b["b_mm"] / 2,
                   b["D_mm"] + 90, 7, color=GREY, anchor="c")
        self._text(c, f"{b['b_mm']:.0f} x {b['D_mm']:.0f}", b["b_mm"] / 2,
                   -260, 8, anchor="c")


class _RftView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        self.steel = record["design"]["main_steel"]
        pad = b["bearing_mm"] + 500.0
        super().__init__((-pad, -900, b["clear_span_mm"] + 2 * b["bearing_mm"] + pad,
                          b["D_mm"] + 900),
                         f"{b['mark']} — REINFORCEMENT",
                         "Main bars, stirrup spacing and bearing embedment · mm")

    def body(self, c):
        b, steel = self.b, self.steel
        clear, brg, D = b["clear_span_mm"], b["bearing_mm"], b["D_mm"]
        x0, x1 = -brg, clear + brg
        cover = b.get("cover_mm", 30.0)
        self._rect(c, x0, 0, x1, D, lw=0.8, fill=None)

        y = cover + steel["dia_mm"] / 2.0
        self._line(c, x0 + 150, y, x1 - 150, y, lw=0.8)                 # main run
        step = (x1 - x0 - 300) / max(steel["n"] - 1, 1)
        for i in range(steel["n"]):
            x = x0 + 150 + i * step
            self._rect(c, x - steel["dia_mm"] / 2, y - steel["dia_mm"] / 2,
                       x + steel["dia_mm"] / 2, y + steel["dia_mm"] / 2, lw=0.5)

        x = x0 + 75
        while x < x1 - 60:                                              # stirrups
            self._rect(c, x, cover, x + 8, D - cover, lw=0.4, fill=None)
            x += 175
        self._line(c, 0, 0, 0, D, lw=0.4, color=GREY, dash=[3, 2])
        self._line(c, clear, 0, clear, D, lw=0.4, color=GREY, dash=[3, 2])

        self._text(c, f"MAIN {steel['n']} - {steel['dia_mm']:.0f} dia, "
                      f"{steel['provided_mm2']:.0f} mm2", (x0 + x1) / 2, D + 300, 8,
                   anchor="c")
        self._text(c, "STIRRUPS 8 dia @ 150 / 200 c/c", (x0 + x1) / 2,
                   D + 150, 7, color=GREY, anchor="c")
        self._text(c, f"EMBED {brg:.0f} EACH END", x0 / 2, -260, 7, anchor="c")


def _footer(record: dict) -> Footer:
    s = record["schedule"]
    return Footer(
        left=f"RAJAT VILLA — {record['component']} — RCC LINTEL DRAWINGS",
        centre=f"IS 456:2000 | {s['concrete_grade']}/{s['steel_grade']} | "
               "A4 LANDSCAPE | B&W | N.T.S.",
        right=f"DWG {DWG_PREFIX} | Sheet {{page}}")


def write_pdf(record: dict, path: Path) -> Path:
    """Write the A4-landscape, black-and-white lintel drawing set."""
    story = [
        _ElevationView(record), PageBreak(),
        _SectionView(record), PageBreak(),
        _RftView(record), PageBreak(),
        Paragraph(f"{record['component']} — SCHEDULE", H2),
        Spacer(1, 2 * mm),
        schedule_table(record["schedule"]),
        Spacer(1, 4 * mm),
        Paragraph("<b>Assumptions to confirm before construction:</b> "
                  + "; ".join(record["basis"]["assumed"])
                  + ". Confirm the opening against the architectural schedule and "
                  "the masonry type before issuing.", NOTE),
        Spacer(1, 1 * mm),
        Paragraph("NOT a construction document — qualified structural engineer "
                  "sign-off required. IS 456:2000 Cl 22.2 / 26.5 / 34.4.", NOTE),
    ]
    return build_doc(path, story, _footer(record),
                     title=f"RAJAT VILLA — {record['component']} lintel drawings")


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
                        help="output folder (default: design-projects/rajat-villa/output/LINTEL DESIGN, "
                             "or output/runs/<id>/design with --run-id)")
    parser.add_argument("--mark", action="append", default=[],
                        help="design only this mark; repeatable")
    parser.add_argument("--from-due", type=Path, default=None,
                        help="skip when 'lintel' is not in this due-elements JSON")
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
              f"({s['clear_span_mm']:.0f} clear, {s['section_mm']} mm, "
              f"{s['main_steel']})")
    print(f"  wrote {len(records)} lintel record(s) to {out}")
    return 0 if all(r["feasible"] for r in records.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
