#!/usr/bin/env python3
"""RCC lintel over an opening — IS 456:2000.

Masonry above an opening is carried on a 60° load triangle, so the design UDL
is ``w × min(clear span, wall height above the opening)``; beyond that height the
masonry arches and no longer loads the lintel. Pure design logic: geometry in,
checks and a feasible verdict out.
"""
from __future__ import annotations

from . import is456

MIN_BEARING_MM = 150.0
MIN_DEPTH_MM = 150.0
MODERATE_COVER_MM = 30.0
BEARING_STRESS_MAX = 0.45 * 25.0  # 0.45 fck at M25, Cl 34.4 without the A2/A1 lift


def design(clear_span_mm=1200.0, bearing_mm=230.0, wall_height_above_mm=2700.0,
           wall_thickness_mm=230.0, masonry_density_kNm3=20.0, D_mm=230.0,
           b_mm=230.0, fck=25.0, fy=415.0, cover_mm=MODERATE_COVER_MM,
           live_kNm=0.0, bar_dia=12.0):
    """Design one lintel; returns geometry, steel, checks and feasibility."""
    L_eff = clear_span_mm + bearing_mm            # Cl 22.2, bearing-to-bearing
    L_m = L_eff / 1000.0
    d = D_mm - cover_mm - bar_dia / 2.0
    h_eff_m = min(clear_span_mm, wall_height_above_mm) / 1000.0

    w_masonry = masonry_density_kNm3 * (wall_thickness_mm / 1000.0) * h_eff_m
    w_self = 25.0 * (b_mm / 1000.0) * (D_mm / 1000.0)
    w_service = w_masonry + w_self + live_kNm
    w_u = 1.5 * w_service

    Mu = w_u * L_m ** 2 / 8.0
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
    stirrup_needed = tv > tc

    deflection_ok, basic = is456.span_depth_ok(L_eff, d, "simply", fy)
    bearing_stress = Vu * 1000.0 / (bearing_mm * b_mm)
    checks = {
        "depth_ok": D_mm >= MIN_DEPTH_MM,
        "bearing_ok": bearing_mm >= MIN_BEARING_MM,
        "bearing_stress": round(bearing_stress, 3),
        "bearing_stress_ok": bearing_stress <= BEARING_STRESS_MAX,
        "cover_ok": cover_mm >= MODERATE_COVER_MM,
        "shear_tv": round(tv, 3), "shear_tc": round(tc, 3),
        "shear_tc_max": round(tc_max, 3), "shear_ok": tv <= tc_max,
        "stirrups_required": stirrup_needed,
        "deflection_ok": deflection_ok, "span_depth_basic": basic,
        "span_depth_actual": round(L_eff / d, 1),
        "doubly_reinforced": doubly_reinforced,
        "flexure_error": flexure_error,
    }
    feasible = all((
        checks["depth_ok"], checks["bearing_ok"], checks["bearing_stress_ok"],
        checks["cover_ok"], checks["shear_ok"], checks["deflection_ok"],
        not doubly_reinforced,
    ))

    return {
        "type": "lintel",
        "geometry": {"clear_span_mm": clear_span_mm, "effective_span_mm": L_eff,
                     "bearing_mm": bearing_mm, "b_mm": b_mm, "D_mm": D_mm,
                     "d_mm": round(d, 0), "wall_height_above_mm": wall_height_above_mm,
                     "load_height_used_mm": round(h_eff_m * 1000.0, 0)},
        "loads": {"masonry_kNm": round(w_masonry, 3), "self_kNm": round(w_self, 3),
                  "live_kNm": live_kNm, "service_kNm": round(w_service, 3),
                  "ultimate_kNm": round(w_u, 3)},
        "actions": {"Mu_kNm": round(Mu, 2), "Vu_kN": round(Vu, 2),
                    "Mu_lim_kNm": round(mu_lim, 2)},
        "main_steel": main_bars, "Ast_required_mm2": round(ast_req, 0),
        "Ast_min_mm2": round(ast_min, 0),
        "stirrups": ("2-legged 8 mm @ 150 c/c near supports, 200 c/c mid-span"
                     if stirrup_needed else "2-legged 8 mm @ 200 c/c (nominal)"),
        "checks": checks,
        "feasible": feasible,
    }
