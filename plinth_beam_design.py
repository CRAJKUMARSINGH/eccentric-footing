#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RAJAT VILLA plinth beams — design records, schedules and A4 sets.

Wraps :func:`struds.components.plinth_beam.design`. A plinth beam carries the
infill wall over the plinth and ties adjacent footings; it is designed for the
continuous-end moment and for 40 mm buried cover.

Modes:
    python plinth_beam_design.py                  # all variants
    python plinth_beam_design.py --from-due due.json
    python plinth_beam_design.py --run-id <id> --register design-projects/rajat-villa/output/components.json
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
from struds.components import plinth_beam  # noqa: E402
import project_components  # noqa: E402

from design_pdf import (View, Footer, build_doc, schedule_table,  # noqa: E402
                        H2, NOTE, GREY, WHT, mm, PageBreak, Paragraph, Spacer)

PROJECT = project_root()
OUT = project_output_dir() / "PLINTH BEAM DESIGN"
RUN_ROOT = Path("output") / "runs"
KIND = "plinth_beam"
DWG_PREFIX = "RV-PB-01"

STEEL_KG_M3 = 7850.0

VARIANTS = [
    {"mark": "PB-1", "span_mm": 2400.0, "b_mm": 230.0, "D_mm": 400.0,
     "wall_height_mm": 2700.0, "wall_thickness_mm": 230.0, "bar_dia": 12.0},
    {"mark": "PB-2", "span_mm": 3000.0, "b_mm": 230.0, "D_mm": 450.0,
     "wall_height_mm": 2700.0, "wall_thickness_mm": 230.0, "bar_dia": 12.0},
    {"mark": "PB-3", "span_mm": 3600.0, "b_mm": 250.0, "D_mm": 500.0,
     "wall_height_mm": 2700.0, "wall_thickness_mm": 230.0, "bar_dia": 16.0},
]

ASSUMED = [
    "spans taken between footing faces on the decoded grid; confirm against "
    "fg_boundary_map.json before issue",
    "infill wall 230 mm at 20 kN/m3 full height over the beam",
    "M25 / Fe415, 40 mm buried cover, 200 mm minimum width, 230 mm minimum depth",
    "relative footing settlement is not modelled — check separately",
]


def _bar_area(dia_mm: float) -> float:
    return math.pi / 4.0 * dia_mm ** 2


def spans_from_map(path: Path) -> dict[str, float]:
    """mark -> span_mm from fg_boundary_map.json.

    Accepts either an explicit ``span_mm`` per entry or a coordinate pair
    (``x1``/``x2`` or ``y1``/``y2``) that the span is derived from. Entries
    without a mark are skipped.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("components", data.get("footings", []))
    if isinstance(rows, dict):
        rows = [{"mark": k, **v} for k, v in rows.items() if isinstance(v, dict)]
    spans: dict[str, float] = {}
    for row in rows:
        mark = row.get("mark") or row.get("id")
        if not mark:
            continue
        if row.get("span_mm"):
            spans[str(mark)] = float(row["span_mm"])
            continue
        for a, b in (("x1", "x2"), ("y1", "y2")):
            if row.get(a) is not None and row.get(b) is not None:
                spans[str(mark)] = abs(float(row[b]) - float(row[a])) * 1000.0
                break
    return spans


def apply_spans(variants: list[dict], spans: dict[str, float]) -> list[dict]:
    """Override each variant's span from the map; keep the rest untouched."""
    patched, unmatched = [], []
    for variant in variants:
        span = spans.get(variant["mark"])
        if span:
            patched.append({**variant, "span_mm": span,
                            "span_source": "fg_boundary_map.json"})
        else:
            unmatched.append(variant["mark"])
            patched.append(variant)
    if unmatched:
        print(f"no mapped span for {', '.join(unmatched)} — variant value kept")
    return patched


def build(variant: dict) -> dict:
    """Run the plinth-beam design for one variant and package the record."""
    result = plinth_beam.design(
        span_mm=variant["span_mm"], b_mm=variant["b_mm"], D_mm=variant["D_mm"],
        wall_height_mm=variant["wall_height_mm"],
        wall_thickness_mm=variant["wall_thickness_mm"],
        fck=variant.get("fck", 25.0), fy=variant.get("fy", 415.0),
        cover_mm=variant.get("cover_mm", 40.0), bar_dia=variant["bar_dia"],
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
        "span_mm": g["span_mm"],
        "span_source": variant.get("span_source", "variant table"),
        "section_mm": f"{g['b_mm']:.0f} x {g['D_mm']:.0f}",
        "effective_depth_mm": g["d_mm"],
        "wall_height_mm": g["wall_height_mm"],
        "concrete_grade": f"M{int(variant.get('fck', 25.0))}",
        "steel_grade": f"Fe{int(variant.get('fy', 415.0))}",
        "cover_mm": variant.get("cover_mm", 40.0),
        "main_steel_top": f"{steel['n']} - {steel['dia_mm']:.0f} mm dia, "
                          f"{steel['provided_mm2']:.0f} mm2",
        "main_steel_bottom": f"{max(steel['n'] - 1, 2)} - {steel['dia_mm']:.0f} mm dia",
        "stirrups": ("2-legged 8 mm @ 150 c/c near supports, 200 c/c mid-span"
                     if checks["stirrups_required"] else "2-legged 8 mm @ 200 c/c"),
        "service_load_kNm": result["loads"]["service_kNm"],
        "ultimate_load_kNm": result["loads"]["ultimate_kNm"],
        "Mu_kNm": result["actions"]["Mu_kNm"],
        "span_depth": f"{checks['span_depth_actual']:.1f} vs {checks['span_depth_basic']:.0f}",
        "design_summary": "Feasible per IS 456" if result["feasible"] else "Review required",
    }


def _quantities(variant: dict, result: dict) -> dict:
    g, steel = result["geometry"], result["main_steel"]
    L = (g["span_mm"] + 2 * 300.0) / 1000.0
    concrete = (g["b_mm"] / 1000.0) * (g["D_mm"] / 1000.0) * L
    main_kg = steel["n"] * L * _bar_area(steel["dia_mm"]) * 1e-6 * STEEL_KG_M3
    stirrup_len = 2 * ((g["b_mm"] - 80.0) + (g["D_mm"] - 80.0)) / 1000.0
    stirrup_count = int(L / 0.175) + 1
    stirrup_kg = stirrup_count * stirrup_len * _bar_area(8.0) * 1e-6 * STEEL_KG_M3
    total = main_kg + stirrup_kg
    return {
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round((g["b_mm"] + 2 * g["D_mm"]) / 1000.0 * L, 2),
        "steel_kg": round(total, 1),
        "steel_kg_per_m3": round(total / max(concrete, 1e-9), 1),
    }


# ── Drawing views ────────────────────────────────────────────────────────────
class _ElevationView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        self.load = record["design"]["loads"]["ultimate_kNm"]
        super().__init__((-900, -1200, b["span_mm"] + 900, b["D_mm"] + 1900),
                         f"{b['mark']} — ELEVATION",
                         "Plinth beam between supports, wall over · 1 unit = 1 mm · N.T.S.")

    def body(self, c):
        b = self.b
        span, D = b["span_mm"], b["D_mm"]
        self._rect(c, 0, 0, span, D, lw=0.8)                            # beam
        self._hatch(c, 0, D, span, D + 1200)                            # wall
        self._rect(c, 0, D, span, D + 1200, lw=0.6, fill=None)

        for x in (0.0, span):                                           # supports
            self._hatch(c, x - 120, -260, x + 120, 0)
            self._rect(c, x - 120, -260, x + 120, 0, lw=0.8, fill=None)

        for i in range(6):                                              # UDL
            x = span * (i + 0.5) / 6
            self._arrow(c, x, D + 1460, x, D + 1240)
        self._text(c, f"WALL UDL {self.load:.1f} kN/m", span / 2,
                   D + 1540, 7, color=GREY, anchor="c")

        self._text(c, f"SPAN {span:.0f}", span / 2, D / 2, 8, bold=True, anchor="c")
        self._text(c, f"{b['b_mm']:.0f} x {D:.0f}", span / 2, -520, 8, anchor="c")
        self._text(c, "SUPPORT", 0, -560, 7, color=GREY, anchor="c")
        self._text(c, "SUPPORT", span, -560, 7, color=GREY, anchor="c")
        self._text(c, f"WALL {b['wall_height_mm']:.0f} HIGH", span / 2,
                   D + 1700, 7, color=GREY, anchor="c")


class _SectionView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        self.steel = record["design"]["main_steel"]
        super().__init__((-800, -800, b["b_mm"] + 800, b["D_mm"] + 1000),
                         f"{b['mark']} — SECTION",
                         "Section, top and bottom steel, stirrups · mm")

    def body(self, c):
        b, steel = self.b, self.steel
        cover = b.get("cover_mm", 40.0)
        self._rect(c, 0, 0, b["b_mm"], b["D_mm"], lw=0.8)
        self._hatch(c, 0, 0, b["b_mm"], b["D_mm"])
        self._rect(c, 0, 0, b["b_mm"], b["D_mm"], lw=0.8, fill=None)
        self._rect(c, cover - 12, cover - 12, b["b_mm"] - cover + 12,
                   b["D_mm"] - cover + 12, lw=0.4, fill=None)

        step = (b["b_mm"] - 2 * cover) / max(steel["n"] - 1, 1)
        for row_y in (b["D_mm"] - cover - steel["dia_mm"] / 2,
                      cover + steel["dia_mm"] / 2):
            for i in range(steel["n"]):
                x = cover + i * step
                self._rect(c, x - steel["dia_mm"] / 2, row_y - steel["dia_mm"] / 2,
                           x + steel["dia_mm"] / 2, row_y + steel["dia_mm"] / 2, lw=0.5)

        self._text(c, f"{steel['n']} - {steel['dia_mm']:.0f} dia TOP", b["b_mm"] / 2,
                   b["D_mm"] + 300, 7, anchor="c")
        self._text(c, f"{max(steel['n'] - 1, 2)} - {steel['dia_mm']:.0f} dia BOTTOM",
                   b["b_mm"] / 2, b["D_mm"] + 140, 7, anchor="c")
        self._text(c, "8 dia STIRRUPS", b["b_mm"] / 2, b["D_mm"] + 560, 7,
                   color=GREY, anchor="c")
        self._text(c, f"{b['b_mm']:.0f} x {b['D_mm']:.0f}", b["b_mm"] / 2, -300, 8,
                   anchor="c")


class _RftView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        self.steel = record["design"]["main_steel"]
        super().__init__((-700, -1000, b["span_mm"] + 700, b["D_mm"] + 900),
                         f"{b['mark']} — REINFORCEMENT",
                         "Top/bottom runs, lap into supports, stirrup zones · mm")

    def body(self, c):
        b, steel = self.b, self.steel
        span, D = b["span_mm"], b["D_mm"]
        cover = b.get("cover_mm", 40.0)
        self._rect(c, 0, 0, span, D, lw=0.8, fill=None)

        self._line(c, 300, D - cover - 6, span - 300, D - cover - 6, lw=0.8)
        self._line(c, 300, cover + 6, span - 300, cover + 6, lw=0.6)
        for x in (0.0, span):                                           # laps
            self._line(c, max(x - 300, 0), D - cover - 6, min(x + 300, span),
                       D - cover - 6, lw=1.0)

        zone = min(span / 4.0, 900.0)
        for x0, step in ((0.0, 150.0), (zone, 200.0), (span - zone, 150.0)):
            x = x0
            limit = x0 + zone if x0 < span - zone else span
            while x < limit:
                self._rect(c, x, cover, x + 8, D - cover, lw=0.4, fill=None)
                x += step

        self._text(c, f"TOP {steel['n']} - {steel['dia_mm']:.0f} dia, "
                      f"{steel['provided_mm2']:.0f} mm2", span / 2, D + 300, 8,
                   anchor="c")
        self._text(c, "STIRRUPS 8 dia @ 150 IN SHEAR ZONES, 200 MID-SPAN",
                   span / 2, D + 140, 7, color=GREY, anchor="c")
        self._text(c, "LAP INTO SUPPORT 300", span / 2, -300, 7, anchor="c")


def _footer(record: dict) -> Footer:
    s = record["schedule"]
    return Footer(
        left=f"RAJAT VILLA — {record['component']} — RCC PLINTH BEAM DRAWINGS",
        centre=f"IS 456:2000 | {s['concrete_grade']}/{s['steel_grade']} | "
               "A4 LANDSCAPE | B&W | N.T.S.",
        right=f"DWG {DWG_PREFIX} | Sheet {{page}}")


def write_pdf(record: dict, path: Path) -> Path:
    """Write the A4-landscape, black-and-white plinth-beam drawing set."""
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
                  + ". Confirm the span against the footing map and the wall "
                  "layout before issue.", NOTE),
        Spacer(1, 1 * mm),
        Paragraph("NOT a construction document — qualified structural engineer "
                  "sign-off required. IS 456:2000 Cl 22.2 / 26.5.2.1 / 34.", NOTE),
    ]
    return build_doc(path, story, _footer(record),
                     title=f"RAJAT VILLA — {record['component']} plinth beam drawings")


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
                        help="output folder (default: design-projects/rajat-villa/output/PLINTH BEAM "
                             "DESIGN, or output/runs/<id>/design with --run-id)")
    parser.add_argument("--mark", action="append", default=[],
                        help="design only this mark; repeatable")
    parser.add_argument("--from-due", type=Path, default=None,
                        help="skip when 'plinth_beam' is not in this due-elements JSON")
    parser.add_argument("--spans", type=Path, default=None,
                        help="fg_boundary_map.json; overrides variant spans")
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
    if args.spans:
        variants = apply_spans(variants, spans_from_map(args.spans))

    if args.stdout:
        print(json.dumps({v["mark"]: build(v) for v in variants},
                         indent=2, ensure_ascii=False))
        return 0

    out = args.out or (RUN_ROOT / args.run_id / "design" if args.run_id else OUT)
    records = run_all(variants, out=out, register=args.register, run_id=args.run_id)
    for mark, record in records.items():
        s = record["schedule"]
        print(f"{mark}: feasible={record['feasible']}  "
              f"({s['span_mm']:.0f} span, {s['section_mm']} mm, {s['main_steel_top']})")
    print(f"  wrote {len(records)} plinth beam record(s) to {out}")
    return 0 if all(r["feasible"] for r in records.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
