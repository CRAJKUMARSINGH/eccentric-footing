#!/usr/bin/env python3
"""RCC sunshade / chhajja — cantilever slab, IS 456:2000.

Root moment on a 1 m wide strip under ultimate load; deflection governed by the
Cl 23.2.1 cantilever span/depth ratio of 7. The supporting floor beam must be
checked separately for the torsion the shade applies to it.
"""
from __future__ import annotations

from . import is456

MIN_THICKNESS_MM = 75.0
MILD_COVER_MM = 20.0
CANTILEVER_BASIC = 7.0


def design(projection_mm=750.0, band_length_mm=1200.0, thickness_mm=150.0,
           finish_kNm2=1.5, live_kNm2=0.75, fck=25.0, fy=415.0,
           cover_mm=MILD_COVER_MM, bar_dia=10.0):
    """Design a 1 m wide cantilever strip of the shade; returns checks."""
    proj_m = projection_mm / 1000.0
    d = thickness_mm - cover_mm - bar_dia / 2.0

    w_self = 25.0 * (thickness_mm / 1000.0)
    w_service = w_self + finish_kNm2 + live_kNm2
    w_u = 1.5 * w_service

    Mu = w_u * proj_m ** 2 / 2.0
    Vu = w_u * proj_m
    mu_lim = is456.mu_lim(1000.0, d, fck, fy)
    doubly_reinforced = Mu > mu_lim

    try:
        ast_req = is456.flexure_ast(Mu, 1000.0, d, fck, fy)
        flexure_error = None
    except ValueError as exc:
        ast_req = is456.flexure_ast(mu_lim, 1000.0, d, fck, fy)
        flexure_error = str(exc)

    ast_min = is456.min_steel_slab(1000.0, thickness_mm, fy)
    ast = max(ast_req, ast_min)
    main_bars = is456.choose_bars(ast, 1000.0, bar_dia, cover_mm, max_spc=150.0)

    tv = Vu * 1000.0 / (1000.0 * d)
    tc_max = is456.tau_c_max(fck)
    deflection_ok, basic = is456.span_depth_ok(projection_mm, d, "cantilever", fy)

    checks = {
        "thickness_ok": thickness_mm >= MIN_THICKNESS_MM,
        "cover_ok": cover_mm >= MILD_COVER_MM,
        "shear_tv": round(tv, 3), "shear_tc_max": round(tc_max, 3),
        "shear_ok": tv <= tc_max,
        "deflection_ok": deflection_ok, "span_depth_basic": basic,
        "span_depth_actual": round(projection_mm / d, 1),
        "doubly_reinforced": doubly_reinforced,
        "flexure_error": flexure_error,
        "beam_torsion_note": "check the supporting floor beam for the shade torsion",
    }
    feasible = all((
        checks["thickness_ok"], checks["cover_ok"], checks["shear_ok"],
        checks["deflection_ok"], not doubly_reinforced,
    ))

    return {
        "type": "sunshade",
        "geometry": {"projection_mm": projection_mm, "band_length_mm": band_length_mm,
                     "thickness_mm": thickness_mm, "d_mm": round(d, 0),
                     "design_strip_mm": 1000.0},
        "loads": {"self_kNm2": round(w_self, 3), "finish_kNm2": finish_kNm2,
                  "live_kNm2": live_kNm2, "ultimate_kNm2": round(w_u, 3)},
        "actions": {"Mu_kNm_per_m": round(Mu, 2), "Vu_kN_per_m": round(Vu, 2),
                    "Mu_lim_kNm_per_m": round(mu_lim, 2)},
        "main_steel": main_bars, "Ast_required_mm2": round(ast_req, 0),
        "Ast_min_mm2": round(ast_min, 0),
        "checks": checks,
        "feasible": feasible,
    }
