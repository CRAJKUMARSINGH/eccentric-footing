#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RAJAT VILLA lift — design per the architectural floor-plan drawing.

The uploaded drawing (``Sh. ML VERMA JI 02 UDAIPUR (1)-Model (1).pdf``) shows a
``LIFT 5'-0" x 5'-0"`` shaft between the ``SHAFT``/``TOILET`` on both the ground
and first floor plans. That fixes the clear shaft at 1524 x 1524 mm.

This module:

* stores the lift basis in the project data (``RAJAT VILLA/project_basis.json``),
  which also surfaces it through ``rajat_project.project_review`` and ``GET /project``;
* runs the IS 456 lift-well designer (:mod:`struds.components.liftwell`);
* writes the design record, a schedule and a sketch into ``RAJAT VILLA/LIFT DESIGN``.

AutoCAD geometry is produced separately by :mod:`lift_drafting`.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
PROJECT = BASE / "RAJAT VILLA"
OUT = PROJECT / "LIFT DESIGN"
BASIS_FILE = PROJECT / "project_basis.json"

_SRC = str(BASE / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from struds.components import liftwell  # noqa: E402

SOURCE_DRAWING = "Sh. ML VERMA JI 02 UDAIPUR (1)-Model (1).pdf"
RCC_KN_M3 = 25.0
STEEL_KG_M3 = 7850.0

# Values transcribed from the drawing are exact; the rest are stated assumptions
# in ``assumed`` so they can be confirmed before sign-off.
LIFT_BASIS = {
    "mark": "LIFT-1",
    "source_drawing": SOURCE_DRAWING,
    "shaft": "5'-0\" x 5'-0\"",
    "clear_x_mm": 1524.0,
    "clear_y_mm": 1524.0,
    "wall_mm": 200.0,
    "levels": 2,
    "floor_height_mm": 3300.0,
    "rated_load_kg": 544.0,
    "car_kg": 700.0,
    "counterweight_kg": 950.0,
    "machine_kg": 500.0,
    "seismic_coeff": 0.10,
    "pit_depth_mm": 1500.0,
    "base_thickness_mm": 250.0,
    "fck": 25.0,
    "fy": 415.0,
    "assumed": [
        "wall_mm (200 mm RCC assumed; not dimensioned on the plan)",
        "floor_height_mm (3300 mm floor-to-floor; not shown on the plan)",
        "pit_depth_mm / base_thickness_mm (1500 / 250 mm typical residential pit)",
        "car / counterweight / machine masses (typical 6-8 person villa lift)",
    ],
}


def _bar_area(dia_mm: float) -> float:
    return math.pi / 4.0 * dia_mm ** 2


def store_basis(path: Path = BASIS_FILE, basis: dict | None = None) -> dict:
    """Merge the lift basis into the project basis file and return the result."""
    basis = basis or LIFT_BASIS
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    data["lift"] = basis
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return data


def load_basis(path: Path = BASIS_FILE) -> dict:
    """Return the stored lift basis, falling back to the transcribed defaults."""
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    stored = dict(data.get("lift") or {})
    merged = {**LIFT_BASIS, **stored}
    merged["assumed"] = LIFT_BASIS["assumed"]
    return merged


def build(basis: dict | None = None) -> dict:
    """Run the lift-well design and package the record with a schedule and quantities."""
    basis = basis or load_basis()
    result = liftwell.design(
        clear_x_mm=basis["clear_x_mm"], clear_y_mm=basis["clear_y_mm"], wall_mm=basis["wall_mm"],
        floor_height_mm=basis["floor_height_mm"], levels=basis["levels"],
        rated_load_kg=basis["rated_load_kg"], car_kg=basis["car_kg"],
        counterweight_kg=basis["counterweight_kg"], machine_kg=basis["machine_kg"],
        fck=basis["fck"], fy=basis["fy"], seismic_coeff=basis["seismic_coeff"],
        pit_depth_mm=basis["pit_depth_mm"], base_thickness_mm=basis["base_thickness_mm"],
    )
    schedule = _schedule(basis, result)
    record = {
        "project": "RAJAT VILLA",
        "component": basis["mark"],
        "source": {"drawing": SOURCE_DRAWING, "shaft": basis["shaft"],
                   "status": "drawing-derived geometric basis; structural sizes assumed"},
        "basis": basis,
        "design": result,
        "schedule": schedule,
        "quantities": _quantities(basis, result),
        "feasible": result["feasible"],
    }
    return record


def _schedule(basis: dict, result: dict) -> dict:
    wall = result["wall"]
    vert, horiz = wall["web_vertical"], wall["web_horizontal"]
    base = result["base_slab"]
    return {
        "mark": basis["mark"],
        "shaft_clear_mm": [basis["clear_x_mm"], basis["clear_y_mm"]],
        "shaft_outer_mm": [basis["clear_x_mm"] + 2 * basis["wall_mm"],
                           basis["clear_y_mm"] + 2 * basis["wall_mm"]],
        "wall_thickness_mm": basis["wall_mm"],
        "levels": basis["levels"],
        "floor_height_mm": basis["floor_height_mm"],
        "shaft_height_mm": result["geometry"]["total_height_mm"],
        "pit_depth_mm": basis["pit_depth_mm"],
        "base_thickness_mm": basis["base_thickness_mm"],
        "concrete_grade": f"M{int(basis['fck'])}",
        "steel_grade": f"Fe{int(basis['fy'])}",
        "wall_vertical": f"{vert['dia_mm']:.0f} mm dia @ {vert['spacing_mm']:.0f} c/c, "
                         f"{vert['n']} bars each face",
        "wall_horizontal": f"{horiz['dia_mm']:.0f} mm dia @ {horiz['spacing_mm']:.0f} c/c, "
                           f"{horiz['n']} bars each face",
        "base_mesh": f"{base['mesh']['dia_mm']:.0f} mm dia @ {base['mesh']['spacing_mm']:.0f} c/c, "
                     f"both ways",
        "design_summary": "Feasible per IS 456" if result["feasible"] else "Review required",
    }


def _quantities(basis: dict, result: dict) -> dict:
    geom = result["geometry"]
    wall = result["wall"]
    clear_x, clear_y = basis["clear_x_mm"] / 1000.0, basis["clear_y_mm"] / 1000.0
    t = basis["wall_mm"] / 1000.0
    height = geom["total_height_mm"] / 1000.0
    outer_x, outer_y = clear_x + 2 * t, clear_y + 2 * t
    base_t = basis["base_thickness_mm"] / 1000.0

    concrete_walls = geom["perimeter_m"] * t * height
    concrete_base = outer_x * outer_y * base_t
    concrete_total = concrete_walls + concrete_base

    vert = wall["web_vertical"]
    horiz = wall["web_horizontal"]
    wall_len = wall["geometry"]["length_mm"] / 1000.0
    vert_len = 4 * 2 * vert["n"] * height
    horiz_len = 4 * 2 * horiz["n"] * wall_len
    mesh = result["base_slab"]["mesh"]
    mesh_len = 2 * mesh["n"] * outer_x
    area_v = _bar_area(vert["dia_mm"]) * 1e-6
    area_h = _bar_area(horiz["dia_mm"]) * 1e-6
    area_m = _bar_area(mesh["dia_mm"]) * 1e-6
    steel_kg = (vert_len * area_v + horiz_len * area_h + mesh_len * area_m) * STEEL_KG_M3

    return {
        "concrete_m3": round(concrete_total, 2),
        "concrete_walls_m3": round(concrete_walls, 2),
        "concrete_base_m3": round(concrete_base, 2),
        "steel_kg": round(steel_kg, 0),
        "steel_kg_per_m3": round(steel_kg / max(concrete_total, 1e-9), 1),
        "plan_area_m2": round(outer_x * outer_y, 2),
    }


# ── Writers ───────────────────────────────────────────────────────────────────
def write_json(record: dict, path: Path) -> None:
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_schedule_csv(schedule: dict, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Item", "Value"])
        for key, value in schedule.items():
            writer.writerow([key, value if not isinstance(value, list) else " x ".join(map(str, value))])


def _svgs(record: dict) -> tuple[str, str]:
    """Return (plan_svg, section_svg) as standalone SVG strings (1 unit = 1 mm)."""
    b = record["basis"]
    g = record["design"]["geometry"]
    wall = b["wall_mm"]
    clear = b["clear_x_mm"]
    outer = clear + 2 * wall
    door = min(900.0, clear - 200.0)

    # Plan (mm, y grows downward): outer wall, clear opening, door gap, hatch ticks.
    pad = 700.0
    w = outer + 2 * pad
    h = outer + 2 * pad
    plan = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" role="img"
     aria-label="Lift shaft plan" font-family="Inter, Segoe UI, sans-serif">
  <rect x="0" y="0" width="{w:.0f}" height="{h:.0f}" fill="#eef2f6"/>
  <rect x="{pad:.0f}" y="{pad:.0f}" width="{outer:.0f}" height="{outer:.0f}" fill="#ffffff" stroke="#122a3a" stroke-width="10"/>
  <rect x="{pad+wall:.0f}" y="{pad+wall:.0f}" width="{clear:.0f}" height="{clear:.0f}" fill="#f4f8f9" stroke="#0f766e" stroke-width="8"/>
  <line x1="{pad+wall:.0f}" y1="{pad+outer/2:.0f}" x2="{pad+wall+door:.0f}" y2="{pad+outer/2:.0f}" stroke="#a5322a" stroke-width="14"/>
  <text x="{pad+wall+door/2:.0f}" y="{pad+outer/2-90:.0f}" font-size="140" fill="#a5322a" text-anchor="middle">LIFT DOOR {door:.0f}</text>
  <text x="{w/2:.0f}" y="{pad/2:.0f}" font-size="170" fill="#122a3a" text-anchor="middle">LIFT SHAFT — PLAN</text>
  <text x="{pad+wall/2:.0f}" y="{pad+outer+300:.0f}" font-size="130" fill="#546b79" text-anchor="middle">wall {wall:.0f}</text>
  <text x="{w/2:.0f}" y="{pad+wall+clear/2:.0f}" font-size="150" fill="#0f766e" text-anchor="middle">CLEAR {clear:.0f} x {clear:.0f}</text>
  <text x="{w/2:.0f}" y="{pad+outer+560:.0f}" font-size="150" fill="#122a3a" text-anchor="middle">outer {outer:.0f} x {outer:.0f} mm</text>
</svg>"""

    # Section A-A: pit + base slab + shaft walls to the top of the second floor.
    height = g["total_height_mm"]
    base_t = b["base_thickness_mm"]
    pit = b["pit_depth_mm"]
    total_h = pit + base_t + height
    wall_x0 = pad
    sec_w = outer + 2 * pad
    sec_h = total_h + 2 * pad
    top = pad
    base_top_y = pad + height
    pit_top_y = base_top_y + base_t
    floor_lines = "".join(
        f'<line x1="{wall_x0-120:.0f}" y1="{pad+ (i+1)*b["floor_height_mm"]:.0f}" '
        f'x2="{wall_x0+outer+120:.0f}" y2="{pad+(i+1)*b["floor_height_mm"]:.0f}" '
        f'stroke="#546b79" stroke-width="6" stroke-dasharray="40 30"/>'
        f'<text x="{wall_x0+outer+150:.0f}" y="{pad+(i+1)*b["floor_height_mm"]-40:.0f}" '
        f'font-size="130" fill="#546b79">LEVEL +{(i+1)*b["floor_height_mm"]/1000:.2f} m</text>'
        for i in range(b["levels"])
    )
    section = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {sec_w:.0f} {sec_h:.0f}" role="img"
     aria-label="Lift shaft section" font-family="Inter, Segoe UI, sans-serif">
  <rect x="0" y="0" width="{sec_w:.0f}" height="{sec_h:.0f}" fill="#eef2f6"/>
  <rect x="{wall_x0:.0f}" y="{top:.0f}" width="{wall:.0f}" height="{height:.0f}" fill="#d9f0ec" stroke="#122a3a" stroke-width="7"/>
  <rect x="{wall_x0+wall+clear:.0f}" y="{top:.0f}" width="{wall:.0f}" height="{height:.0f}" fill="#d9f0ec" stroke="#122a3a" stroke-width="7"/>
  <rect x="{wall_x0:.0f}" y="{base_top_y:.0f}" width="{outer:.0f}" height="{base_t:.0f}" fill="#cfdde4" stroke="#122a3a" stroke-width="7"/>
  <path d="M{wall_x0:.0f} {base_top_y+base_t:.0f} L{wall_x0:.0f} {base_top_y+base_t+pit:.0f} L{wall_x0+outer:.0f} {base_top_y+base_t+pit:.0f} L{wall_x0+outer:.0f} {base_top_y+base_t:.0f}" fill="none" stroke="#a5322a" stroke-width="7"/>
  {floor_lines}
  <text x="{sec_w/2:.0f}" y="{pad/2:.0f}" font-size="170" fill="#122a3a" text-anchor="middle">LIFT SHAFT — SECTION A-A</text>
  <text x="{wall_x0+wall/2:.0f}" y="{base_top_y+height/2:.0f}" font-size="130" fill="#0f766e" text-anchor="middle" transform="rotate(-90 {wall_x0+wall/2:.0f} {base_top_y+height/2:.0f})">wall {wall:.0f} thick</text>
  <text x="{sec_w/2:.0f}" y="{base_top_y+base_t/2+40:.0f}" font-size="140" fill="#122a3a" text-anchor="middle">BASE SLAB {base_t:.0f}</text>
  <text x="{sec_w/2:.0f}" y="{base_top_y+base_t+pit/2:.0f}" font-size="140" fill="#a5322a" text-anchor="middle">PIT {pit:.0f}</text>
</svg>"""
    return plan, section


def write_sketch_html(record: dict, path: Path) -> None:
    plan, section = _svgs(record)
    s = record["schedule"]
    q = record["quantities"]
    row = lambda k, v: f"<tr><th>{k}</th><td>{v}</td></tr>"  # noqa: E731
    path.write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RAJAT VILLA — Lift sketch &amp; schedule</title>
<style>
body{{margin:0;background:#eef2f6;color:#122a3a;font:16px/1.55 Inter,'Segoe UI',sans-serif}}
header{{background:#fff;border-bottom:3px solid #0f766e;padding:16px 26px}}
header small{{color:#546b79}}
main{{max-width:1100px;margin:0 auto;padding:22px 26px 60px}}
h1{{font-size:26px;margin:0}}h2{{font-size:19px;margin:26px 0 8px}}
svg{{width:100%;height:auto;border:1px solid #cfdde4;border-radius:12px;background:#fff;margin-top:8px}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #cfdde4;border-radius:12px;overflow:hidden}}
th,td{{text-align:left;padding:9px 12px;border-bottom:1px solid #e4edf1}}
th{{width:42%;color:#546b79;font-weight:600}}td{{font-variant-numeric:tabular-nums}}
.feas{{display:inline-block;background:#dff3e9;color:#1c7a51;border-radius:999px;padding:4px 12px;font-weight:700}}
.warn{{background:#fbe9cf;color:#9a5b12;border-radius:8px;padding:10px 14px;margin-top:10px}}
</style></head><body>
<header><h1>RAJAT VILLA — {s['mark']}</h1>
<small>Lift shaft from {record['source']['drawing']} &middot; IS 456:2000</small></header>
<main>
<p><span class="feas">{s['design_summary']}</span></p>
<div class="warn"><strong>Assumptions to confirm:</strong> {'; '.join(record['basis']['assumed'])}.</div>
<h2>Plan</h2>{plan}
<h2>Section A-A</h2>{section}
<h2>Schedule</h2>
<table>{''.join(row(k.replace('_',' ').title(), s[k]) for k in s)}</table>
<h2>Quantities</h2>
<table>{''.join(row(k.replace('_',' ').title(), q[k]) for k in q)}</table>
</main></body></html>
""", encoding="utf-8")


def write_all(record: dict, out: Path = OUT) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "json": out / "RAJAT_VILLA_LIFT_DESIGN.json",
        "schedule_csv": out / "RAJAT_VILLA_LIFT_SCHEDULE.csv",
        "sketch_html": out / "RAJAT_VILLA_LIFT_SKETCH.html",
    }
    write_json(record, files["json"])
    write_schedule_csv(record["schedule"], files["schedule_csv"])
    write_sketch_html(record, files["sketch_html"])
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-store", action="store_true",
                        help="do not write the lift basis into project_basis.json")
    parser.add_argument("--stdout", action="store_true", help="print the record instead of writing files")
    args = parser.parse_args(argv)

    if not args.no_store:
        store_basis()
    record = build()
    if args.stdout:
        print(json.dumps(record, indent=2, ensure_ascii=False))
        return 0
    files = write_all(record)
    try:
        import lift_drafting
        files["dxf"] = lift_drafting.write_dxf(record, OUT / "RAJAT_VILLA_LIFT.dxf")
    except ImportError as exc:  # ezdxf missing
        print(f"wrote schedule/sketch; DXF skipped ({exc})")
    print(f"{record['component']}: feasible={record['feasible']}")
    for kind, path in files.items():
        print(f"  {kind:13s} {path.relative_to(BASE)}")
    return 0 if record["feasible"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
