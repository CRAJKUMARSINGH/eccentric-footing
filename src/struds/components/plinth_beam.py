#!/usr/bin/env python3
"""RCC plinth beam (tie beam) between footings — IS 456:2000.

Carries the infill wall over the plinth and ties the footings against relative
settlement. Cover is 40 mm: the beam sits in soil-backed fill and sees damp
service. Continuous-end span/depth rule applies.
"""
from __future__ import annotations

from . import is456

MIN_WIDTH_MM = 200.0
MIN_DEPTH_MM = 230.0
BURIED_COVER_MM = 40.0


def design(span_mm=3000.0, b_mm=230.0, D_mm=450.0, wall_height_mm=2700.0,
           wall_thickness_mm=230.0, masonry_density_kNm3=20.0, fck=25.0,
           fy=415.0, cover_mm=BURIED_COVER_MM, live_kNm=0.0, bar_dia=12.0):
    """Design one plinth span; returns geometry, steel, checks and feasibility."""
    L_m = span_mm / 1000.0
    d = D_mm - cover_mm - bar_dia / 2.0

    w_wall = masonry_density_kNm3 * (wall_thickness_mm / 1000.0) * (wall_height_mm / 1000.0)
    w_self = 25.0 * (b_mm / 1000.0) * (D_mm / 1000.0)
    w_service = w_wall + w_self + live_kNm
    w_u = 1.5 * w_service

    Mu = w_u * L_m ** 2 / 12.0          # continuous-end moment, both ends fixed-ish
    Vu = w_u * L_m / 2.0
    mu_lim = is456.mu_lim(b_mm, d, fck, fy)
    doubly_reinforced = Mu > mu_lim

    try:
        ast_req = is456.flexure_ast(Mu, b_mm, d, fck, fy)
        flexure_error = None
    except ValueError as exc:
        ast_req = is456.flexure_ast(mu_lim, b_mm, d, fck, fy)
        flexure_error = str(exc)

    ast_min = is456.min_steel_beam(b_mm, d, fy)
    ast = max(ast_req, ast_min)
    main_bars = is456.choose_bars(ast, b_mm, bar_dia, cover_mm, max_spc=200.0)

    tv = Vu * 1000.0 / (b_mm * d)
    pt = main_bars["provided_mm2"] / (b_mm * d) * 100.0
    tc = is456.tau_c(pt, fck)
    tc_max = is456.tau_c_max(fck)
    deflection_ok, basic = is456.span_depth_ok(span_mm, d, "continuous", fy)

    checks = {
        "width_ok": b_mm >= MIN_WIDTH_MM,
        "depth_ok": D_mm >= MIN_DEPTH_MM,
        "cover_ok": cover_mm >= BURIED_COVER_MM,
        "shear_tv": round(tv, 3), "shear_tc": round(tc, 3),
        "shear_tc_max": round(tc_max, 3), "shear_ok": tv <= tc_max,
        "stirrups_required": tv > tc,
        "deflection_ok": deflection_ok, "span_depth_basic": basic,
        "span_depth_actual": round(span_mm / d, 1),
        "doubly_reinforced": doubly_reinforced,
        "flexure_error": flexure_error,
    }
    feasible = all((
        checks["width_ok"], checks["depth_ok"], checks["cover_ok"],
        checks["shear_ok"], checks["deflection_ok"], not doubly_reinforced,
    ))

    return {
        "type": "plinth_beam",
        "geometry": {"span_mm": span_mm, "b_mm": b_mm, "D_mm": D_mm,
                     "d_mm": round(d, 0), "wall_height_mm": wall_height_mm},
        "loads": {"wall_kNm": round(w_wall, 3), "self_kNm": round(w_self, 3),
                  "live_kNm": live_kNm, "service_kNm": round(w_service, 3),
                  "ultimate_kNm": round(w_u, 3)},
        "actions": {"Mu_kNm": round(Mu, 2), "Vu_kN": round(Vu, 2),
                    "Mu_lim_kNm": round(mu_lim, 2)},
        "main_steel": main_bars, "Ast_required_mm2": round(ast_req, 0),
        "Ast_min_mm2": round(ast_min, 0),
        "checks": checks,
        "feasible": feasible,
    }
