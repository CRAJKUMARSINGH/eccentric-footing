#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RCC lift-well (shaft) designer — IS 456:2000.

The lift shaft is modelled as a closed RCC box: four 200 mm walls (checked as
shear-wall panels, IS 456 Cl 32, via :mod:`shear_wall`) carrying the shaft
self-weight plus the machine/car/counterweight loads, and a pit base slab
spanning between the walls. Lateral action (from an assumed seismic
coefficient) is carried in the plane of the walls as a cantilever from the base.
"""
from __future__ import annotations

from ..errors import CodeViolation
from . import is456, shear_wall

RCC = 25.0


def design(clear_x_mm=1800.0, clear_y_mm=1800.0, wall_mm=200.0,
           floor_height_mm=3300.0, levels=2, rated_load_kg=544.0,
           car_kg=700.0, counterweight_kg=950.0, machine_kg=500.0,
           fck=25.0, fy=415.0, cover_mm=25.0, bar_dia=10.0,
           seismic_coeff=0.10, lift_factor=1.5,
           pit_depth_mm=1500.0, base_thickness_mm=250.0):
    """Design the shaft walls and pit base slab; returns sections and checks."""
    if wall_mm < shear_wall.MIN_THICKNESS_MM:
        raise CodeViolation(
            f"Lift-shaft wall must be ≥ {shear_wall.MIN_THICKNESS_MM:.0f} mm",
            field="wall_mm",
        )

    h = floor_height_mm / 1000.0
    wall_t = wall_mm / 1000.0
    total_height = h * levels
    # Wall centreline length: clear opening + one wall thickness at each return.
    lx = (clear_x_mm + wall_mm) / 1000.0
    ly = (clear_y_mm + wall_mm) / 1000.0
    perimeter = 2.0 * (lx + ly)

    # ── Gravity: shaft walls + lift equipment ─────────────────────────────────
    wall_sw = perimeter * wall_t * total_height * RCC          # kN, all 4 walls
    equipment = (rated_load_kg + car_kg + counterweight_kg + machine_kg) * 9.81 / 1000.0
    P_service = wall_sw + equipment
    P_wall = P_service / 4.0                                   # per wall (service)
    Pu_wall = lift_factor * P_wall

    # ── Lateral: in-plane shear and base moment per wall ──────────────────────
    v_base = seismic_coeff * P_service
    V_wall = v_base / 4.0
    Mu_wall = V_wall * total_height / 2.0                      # cantilever, resultant at mid-height
    wall_len_mm = lx * 1000.0
    wall = shear_wall.design(thickness_mm=wall_mm, wall_length_mm=wall_len_mm,
                             wall_height_mm=total_height * 1000.0, fck=fck, fy=fy,
                             Pu_kN=Pu_wall, Mu_kNm=Mu_wall, Vu_kN=V_wall,
                             cover_mm=cover_mm, bar_dia=bar_dia)

    # ── Pit base slab: one-way span between walls ─────────────────────────────
    span = (clear_x_mm + wall_mm) / 1000.0
    d_base = base_thickness_mm - cover_mm - bar_dia / 2.0
    shaft_area = (clear_x_mm / 1000.0) * (clear_y_mm / 1000.0) + perimeter * wall_t
    w_base = (base_thickness_mm / 1000.0) * RCC + equipment / max(shaft_area, 1e-6)
    wu_base = is456.GAMMA_F * w_base
    Mu_base = wu_base * span ** 2 / 8.0
    ast_base = max(is456.flexure_ast(Mu_base, 1000.0, d_base, fck, fy),
                   is456.min_steel_slab(1000.0, base_thickness_mm, fy))
    base_mesh = is456.choose_bars(ast_base, 1000.0, bar_dia, cover_mm, max_spc=200.0)

    checks = {
        "wall_thickness_ok": wall["checks"]["thickness_ok"],
        "wall_shear": wall["checks"]["shear_stress_tv"],
        "wall_shear_ok": wall["checks"]["shear_ok"],
        "wall_boundary_elements": wall["checks"]["boundary_elements_required"],
        "base_flexure_Mu": round(Mu_base, 2),
        "base_flexure_ok": Mu_base <= is456.mu_lim(1000.0, d_base, fck, fy),
        "base_span_depth": round(span * 1000.0 / d_base, 2),
        "base_span_depth_ok": span * 1000.0 / d_base <= 26.0,
    }
    feasible = (wall["feasible"] and checks["base_flexure_ok"] and checks["base_span_depth_ok"])

    return {
        "type": "lift_well",
        "geometry": {"clear_x_mm": clear_x_mm, "clear_y_mm": clear_y_mm, "wall_mm": wall_mm,
                     "levels": levels, "floor_height_mm": floor_height_mm,
                     "total_height_mm": round(total_height * 1000.0),
                     "pit_depth_mm": pit_depth_mm, "base_thickness_mm": base_thickness_mm,
                     "perimeter_m": round(perimeter, 2)},
        "loads": {"wall_self_weight_kN": round(wall_sw, 2),
                  "equipment_kN": round(equipment, 2),
                  "P_service_kN": round(P_service, 2), "P_wall_kN": round(P_wall, 2),
                  "Pu_wall_kN": round(Pu_wall, 2),
                  "seismic_coeff": seismic_coeff, "V_base_kN": round(v_base, 2),
                  "V_wall_kN": round(V_wall, 2), "Mu_wall_kNm": round(Mu_wall, 2)},
        "wall": wall,
        "base_slab": {"span_mm": round(span * 1000.0), "d_mm": round(d_base),
                      "w_service_kNm2": round(w_base, 2), "Mu_kNm": round(Mu_base, 2),
                      "Ast_req_mm2": round(ast_base, 0), "mesh": base_mesh},
        "checks": checks,
        "feasible": feasible,
    }
