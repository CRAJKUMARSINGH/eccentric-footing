#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dog-legged RCC staircase — design record, schedule and B&W A4 drawing set.

Wraps :func:`struds.components.staircase.design` with the same record/schedule
shape as :mod:`lift_design`, and renders a black-and-white A4-landscape drawing
set (STAIR PLAN, STAIR SECTION, SCHEDULE) with :mod:`design_pdf`.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
_SRC = str(BASE / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from tools.project_paths import project_output_dir, project_root  # noqa: E402
from struds.components import staircase  # noqa: E402

from design_pdf import (View, Footer, build_doc, schedule_table,  # noqa: E402
                        H2, NOTE, GREY, mm, PageBreak, Paragraph, Spacer)

PROJECT = project_root()
OUT = project_output_dir() / "STAIRCASE DESIGN"

# A small catalogue of residential stair variants (the "bunch of designs").
VARIANTS = [
    {"mark": "STAIR-1", "floor_to_floor_m": 3.30},
    {"mark": "STAIR-2", "floor_to_floor_m": 3.00},
    {"mark": "STAIR-3", "floor_to_floor_m": 3.60},
]

ASSUMED = [
    "riser / tread from the auto-struct catalogue (2R+T within 580-650 mm)",
    "waist thickness auto-deepened until Mu <= Mu,lim and L/d <= 26 apply",
    "live load 3.0 kN/m2 (IS 875 Part 2, residential)",
    "flight monolithic with the floor and mid-landing beams (end-restrained)",
]


def build(variant: dict) -> dict:
    """Run the staircase design for one variant and package the record."""
    result = staircase.design(
        floor_to_floor_m=variant["floor_to_floor_m"],
        riser_mm=variant.get("riser_mm", 150.0),
        tread_mm=variant.get("tread_mm", 300.0),
        flight_width_m=variant.get("flight_width_m", 1.20),
        waist_mm=variant.get("waist_mm", 150.0),
        landing_thk_mm=variant.get("landing_thk_mm", 150.0),
        fck=variant.get("fck", 25.0), fy=variant.get("fy", 415.0),
        cover_mm=variant.get("cover_mm", 20.0),
        live_kNm2=variant.get("live_kNm2", 3.0),
        finish_kNm2=variant.get("finish_kNm2", 0.6),
    )
    basis = {**variant, "assumed": variant.get("assumed", ASSUMED)}
    return {
        "project": "design-projects/rajat-villa/input",
        "component": variant["mark"],
        "basis": basis,
        "design": result,
        "schedule": _schedule(variant, result),
        "feasible": result["feasible"],
    }


def _schedule(variant: dict, result: dict) -> dict:
    g, f, land = result["geometry"], result["flight"], result["landing"]
    return {
        "mark": variant["mark"],
        "type": result["type"],
        "floor_to_floor_mm": g["floor_to_floor_mm"],
        "total_risers": g["total_risers"],
        "risers_per_flight": g["risers_per_flight"],
        "treads_per_flight": g["treads_per_flight"],
        "rise_mm": g["rise_mm"], "tread_mm": g["tread_mm"], "going_mm": g["going_mm"],
        "flight_width_mm": g["flight_width_mm"],
        "waist_mm": g["waist_mm"], "landing_thk_mm": g["landing_thk_mm"],
        "incline_deg": g["incline_deg"],
        "concrete_grade": f"M{int(variant.get('fck', 25.0))}",
        "steel_grade": f"Fe{int(variant.get('fy', 415.0))}",
        "flight_main": f"{f['main']['dia_mm']:.0f} mm dia @ {f['main']['spacing_mm']:.0f} c/c",
        "flight_dist": f"{f['dist']['dia_mm']:.0f} mm dia @ {f['dist']['spacing_mm']:.0f} c/c",
        "landing_main": f"{land['main']['dia_mm']:.0f} mm dia @ "
                        f"{land['main']['spacing_mm']:.0f} c/c",
        "service_load_kNm2": result["loads"]["service_kNm2"],
        "design_summary": "Feasible per IS 456" if result["feasible"] else "Review required",
    }


# ── Drawing views ────────────────────────────────────────────────────────────
class _PlanView(View):
    def __init__(self, record):
        g = record["design"]["geometry"]
        self.g = g
        w, going = g["flight_width_mm"], g["going_mm"]
        super().__init__((-700, -700, 2 * w + 700, going + w + 700),
                         f"{record['component']} — STAIR PLAN",
                         "Dog-legged two-flight plan · 1 unit = 1 mm · N.T.S. · mm")

    def body(self, c):
        g = self.g
        w, going, tread = g["flight_width_mm"], g["going_mm"], g["tread_mm"]
        n = max(g["treads_per_flight"], 1)
        for x0 in (0.0, w):
            self._rect(c, x0, 0, x0 + w, going, lw=0.8, fill=None)
        self._rect(c, 0, going, 2 * w, going + w, lw=0.8, fill=None)      # mid-landing
        for i in range(1, n):
            y = i * tread
            self._line(c, 0, y, w, y, lw=0.4)
            self._line(c, w, y, 2 * w, y, lw=0.4)
        self._arrow(c, w / 2, 150, w / 2, going - 150)
        self._arrow(c, 1.5 * w, going - 150, 1.5 * w, 150)
        self._text(c, "UP", w / 2, -350, 8, bold=True, anchor="c")
        self._text(c, "DN", 1.5 * w, going + w + 120, 8, bold=True, anchor="c")
        self._text(c, "MID-LANDING", w, going + w / 2, 7, anchor="c")
        self._text(c, f"FLIGHT {w:.0f} WIDE", w / 2, going / 2 + 250, 7, anchor="c")
        self._text(c, f"GOING {going:.0f}", w, -350, 7, color=GREY, anchor="c")


class _SectionView(View):
    def __init__(self, record):
        g = record["design"]["geometry"]
        self.g = g
        w = g["flight_width_mm"]
        x_end = 2 * g["going_mm"] + w
        super().__init__((-900, -1000, x_end + 900, g["floor_to_floor_mm"] + 900),
                         f"{record['component']} — STAIR SECTION",
                         "Two flights + mid-landing, monolithic · N.T.S. · mm")

    def _flight(self, c, x0, y0, n, tread, rise, going, waist):
        pts = [(x0, y0), (x0 + going, y0 + n * rise),
               (x0 + going, y0 + n * rise - waist), (x0, y0 - waist)]
        self._poly(c, pts, lw=0.6, fill=None)
        x, y = x0, y0
        for i in range(n):
            y2 = y + rise
            self._line(c, x, y, x, y2, lw=0.5)
            if i < n - 1:
                self._line(c, x, y2, x + tread, y2, lw=0.5)
                x += tread
            y = y2

    def body(self, c):
        g = self.g
        w, going, tread = g["flight_width_mm"], g["going_mm"], g["tread_mm"]
        rise_total = g["floor_to_floor_mm"]
        half = rise_total / 2.0
        n = max(g["risers_per_flight"], 1)
        rise = g["rise_mm"]
        waist, landing_t = g["waist_mm"], g["landing_thk_mm"]
        x2 = going + w
        x_end = x2 + going

        self._flight(c, 0, 0, n, tread, rise, going, waist)
        self._flight(c, x2, half, n, tread, rise, going, waist)
        self._rect(c, going, half - landing_t, x2, half, lw=0.8)          # mid-landing

        for y, label in ((0.0, "+0.00 m"), (half, f"+{half / 1000:.2f} m"),
                         (rise_total, f"+{rise_total / 1000:.2f} m")):
            self._line(c, -500, y, x_end + 500, y, lw=0.4, color=GREY, dash=[4, 3])
            self._text(c, label, x_end + 620, y - 40, 7, color=GREY)

        self._text(c, f"RISE {rise:.0f} / TREAD {tread:.0f}", going, -700, 7, anchor="c")
        self._text(c, f"WAIST {waist:.0f}", going / 2, half / 4, 7, color=GREY, anchor="c")
        self._text(c, "MID-LANDING", (going + x2) / 2, half + 180, 7, anchor="c")


def _footer(record: dict) -> Footer:
    s = record["schedule"]
    return Footer(
        left=f"RAJAT VILLA — {record['component']} — RCC STAIRCASE DRAWINGS",
        centre=f"IS 456:2000 | {s['concrete_grade']}/{s['steel_grade']} | "
               "A4 LANDSCAPE | B&W | N.T.S.",
        right="DWG RV-STAIR-01 | Sheet {page}")


def write_pdf(record: dict, path: Path) -> Path:
    """Write the A4-landscape, black-and-white staircase drawing set."""
    story = [
        _PlanView(record), PageBreak(),
        _SectionView(record), PageBreak(),
        Paragraph(f"{record['component']} — SCHEDULE", H2),
        Spacer(1, 2 * mm),
        schedule_table(record["schedule"]),
        Spacer(1, 4 * mm),
        Paragraph("<b>Assumptions to confirm before construction:</b> "
                  + "; ".join(record["basis"]["assumed"])
                  + ". Verify against the architectural drawing and the "
                  "floor-to-floor height.", NOTE),
        Spacer(1, 1 * mm),
        Paragraph("NOT a construction document — qualified structural engineer "
                  "sign-off required. IS 456:2000 Cl 23.2 / 26 (deflection).", NOTE),
    ]
    return build_doc(path, story, _footer(record),
                     title=f"RAJAT VILLA — {record['component']} stair drawings")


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


def write_all(record: dict, out: Path) -> dict:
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


def run_all(variants: list[dict] | None = None, out: Path = OUT) -> dict:
    """Design every variant and write its record, schedule and drawing set."""
    out.mkdir(parents=True, exist_ok=True)
    records = {}
    for variant in variants or VARIANTS:
        record = build(variant)
        write_all(record, out)
        records[record["component"]] = record
    return records


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT,
                        help="output folder (default: design-projects/rajat-villa/output/STAIRCASE DESIGN)")
    parser.add_argument("--stdout", action="store_true",
                        help="print the records instead of writing files")
    args = parser.parse_args(argv)

    if args.stdout:
        records = {v["mark"]: build(v) for v in VARIANTS}
        print(json.dumps(records, indent=2, ensure_ascii=False))
        return 0

    records = run_all(out=args.out)
    for mark, record in records.items():
        print(f"{mark}: feasible={record['feasible']}  "
              f"({record['schedule']['total_risers']} risers @ "
              f"{record['schedule']['rise_mm']:.0f}/{record['schedule']['tread_mm']:.0f})")
    print(f"  wrote {len(records)} stair record(s) to "
          f"{args.out.relative_to(BASE) if args.out.is_relative_to(BASE) else args.out}")
    return 0 if all(r["feasible"] for r in records.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
