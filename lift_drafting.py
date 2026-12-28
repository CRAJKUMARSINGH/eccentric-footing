#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AutoCAD (DXF) drawings for the RAJAT VILLA lift.

Produces a single DXF with three views at 1 drawing unit = 1 mm:

* ``PLAN``      — shaft outline, clear opening and lift door gap;
* ``A-A``       — vertical section through the pit, base slab and shaft walls;
* ``RFT``       — a typical wall reinforcement elevation (both faces called out).

Geometry is drafting-only; sizes come from the IS 456 record built by
:mod:`lift_design`.
"""
from __future__ import annotations

from pathlib import Path

import ezdxf
from ezdxf import units

from struds_session import atomic_saveas

LAYERS = {
    "LIFT-WALL": 7, "LIFT-CLEAR": 3, "LIFT-BASE": 9, "LIFT-RFT": 1,
    "LIFT-TEXT": 7, "LIFT-DIM": 8, "LIFT-LEVEL": 4, "LIFT-HATCH": 253,
}
TEXT_H = 130.0


def _rect(msp, layer, x, y, w, h):
    msp.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)],
                       close=True, dxfattribs={"layer": layer})


def _line(msp, layer, a, b):
    msp.add_line(a, b, dxfattribs={"layer": layer})


def _text(msp, s, x, y, height=TEXT_H, layer="LIFT-TEXT"):
    msp.add_text(s, height=height, dxfattribs={"insert": (x, y), "layer": layer})


def _hatch(msp, boundary, pattern="ANSI31", scale=8.0):
    try:
        hatch = msp.add_hatch(color=253, dxfattribs={"layer": "LIFT-HATCH"})
        hatch.set_pattern_fill(pattern, scale=scale)
        hatch.paths.add_polyline_path(boundary, is_closed=True)
    except Exception:  # noqa: BLE001 - hatch is decorative, never fail the export
        pass


def _draw_plan(msp, basis, schedule):
    wall = basis["wall_mm"]
    clear = basis["clear_x_mm"]
    outer = clear + 2 * wall
    door = min(900.0, clear - 200.0)

    _rect(msp, "LIFT-CLEAR", wall, wall, clear, clear)
    for x, y, w, h in ((0, 0, wall, outer), (clear + wall, 0, wall, outer),
                       (wall, 0, clear, wall), (wall, clear + wall, clear, wall)):
        _rect(msp, "LIFT-WALL", x, y, w, h)
        _hatch(msp, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)])

    # Lift door opening in the lower wall.
    dx0 = wall + (clear - door) / 2
    _line(msp, "LIFT-CLEAR", (dx0, 0), (dx0, -wall))
    _line(msp, "LIFT-CLEAR", (dx0 + door, 0), (dx0 + door, -wall))
    _text(msp, f"LIFT DOOR {door:.0f}", dx0, -wall - 260)
    _text(msp, f"PLAN — {schedule['mark']}", 0, outer + 520, 190)
    _text(msp, f"CLEAR {clear:.0f} x {clear:.0f}", wall + 60, wall + clear / 2 - 80)
    _text(msp, f"WALL {wall:.0f}", -outer * 0.28, outer / 2)
    _text(msp, f"OUTER {outer:.0f} x {outer:.0f}", 0, -wall - 640)
    return outer


def _draw_section(msp, basis, origin_x):
    height = basis["floor_height_mm"] * basis["levels"]
    wall = basis["wall_mm"]
    clear = basis["clear_x_mm"]
    outer = clear + 2 * wall
    base_t = basis["base_thickness_mm"]
    pit = basis["pit_depth_mm"]

    # left / right walls (pit bottom to shaft top)
    _rect(msp, "LIFT-WALL", origin_x, -pit, wall, height + pit)
    _rect(msp, "LIFT-WALL", origin_x + clear + wall, -pit, wall, height + pit)
    _hatch(msp, [(origin_x, -pit), (origin_x + wall, -pit),
                 (origin_x + wall, height), (origin_x, height)])
    _hatch(msp, [(origin_x + clear + wall, -pit), (origin_x + outer, -pit),
                 (origin_x + outer, height), (origin_x + clear + wall, height)])
    # base slab
    _rect(msp, "LIFT-BASE", origin_x, -pit, outer, base_t)
    _hatch(msp, [(origin_x, -pit), (origin_x + outer, -pit),
                 (origin_x + outer, -pit + base_t), (origin_x, -pit + base_t)])

    _text(msp, "SECTION A-A", origin_x, height + 520, 190)
    for i in range(basis["levels"] + 1):
        y = i * basis["floor_height_mm"]
        _line(msp, "LIFT-LEVEL", (origin_x - 250, y), (origin_x + outer + 250, y))
        _text(msp, f"+{y / 1000:.2f} m", origin_x + outer + 330, y - 40, 120, "LIFT-LEVEL")
    _text(msp, f"PIT {pit:.0f}", origin_x + outer * 0.62, -pit + 60, 120, "LIFT-DIM")
    _text(msp, f"BASE {base_t:.0f}", origin_x + outer * 0.62, -pit + base_t + 60, 120, "LIFT-DIM")


def _draw_reinforcement(msp, record, origin_x, origin_y):
    wall = record["design"]["wall"]
    vertical, horizontal = wall["web_vertical"], wall["web_horizontal"]
    length = wall["geometry"]["length_mm"]          # developed wall width
    step = record["basis"]["floor_height_mm"]       # one storey of bars

    _rect(msp, "LIFT-WALL", origin_x, origin_y, length, step)
    # vertical bars across the panel width
    n_v = max(vertical["n"], 2)
    for i in range(n_v):
        x = origin_x + i * length / (n_v - 1)
        _line(msp, "LIFT-RFT", (x, origin_y), (x, origin_y + step))
    # horizontal bars up the storey
    n_h = max(int(step // horizontal["spacing_mm"]), 2)
    for i in range(n_h):
        y = origin_y + i * step / (n_h - 1)
        _line(msp, "LIFT-RFT", (origin_x, y), (origin_x + length, y))

    _text(msp, "TYPICAL WALL REINFORCEMENT (ONE FACE)", origin_x, origin_y + step + 420, 185)
    _text(msp, f"VERT {vertical['dia_mm']:.0f} dia @ {vertical['spacing_mm']:.0f} c/c each face",
          origin_x, origin_y - 300)
    _text(msp, f"HORIZ {horizontal['dia_mm']:.0f} dia @ {horizontal['spacing_mm']:.0f} c/c each face",
          origin_x, origin_y - 520)
    return step


def write_dxf(record: dict, path: Path) -> Path:
    """Write the three lift views to ``path`` and return it."""
    basis, schedule = record["basis"], record["schedule"]
    doc = ezdxf.new("R2010", setup=True)
    doc.units = units.MM
    for name, color in LAYERS.items():
        if name not in doc.layers:
            doc.layers.new(name, dxfattribs={"color": color})
    msp = doc.modelspace()

    outer = _draw_plan(msp, basis, schedule)
    _draw_section(msp, basis, outer + 3000.0)
    step = _draw_reinforcement(msp, record, 0.0, -(outer + 3000.0))
    _text(msp, f"RAJAT VILLA {schedule['mark']} — {schedule['concrete_grade']}/{schedule['steel_grade']} "
               f"— feasibility: {'OK' if record['feasible'] else 'REVIEW'}",
          0.0, -(outer + 3000.0 + step + 2400.0), 200)

    if doc.audit().errors:
        raise ValueError("Generated lift DXF failed its integrity audit.")
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_saveas(doc, path)
    return path


if __name__ == "__main__":
    import lift_design

    record = lift_design.build()
    out = lift_design.OUT / "RAJAT_VILLA_LIFT.dxf"
    print(write_dxf(record, out))
