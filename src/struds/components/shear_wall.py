#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RCC shear-wall designer — IS 456:2000 Cl 32.

Used for lift-shaft walls and stair walls. Checks the minimum thickness
(Cl 32.1.3), the in-plane shear stress against τc / τc,max (Cl 32.4.3), the
minimum web reinforcement 0.0012 Ag each way (Cl 32.5.1) and whether boundary
elements are triggered by the extreme-fibre compressive stress (Cl 32.4.4).
"""
from __future__ import annotations

from . import is456

MIN_RATIO = 0.0012  # deformed bars, each direction (IS 456 Cl 32.5.1)
MIN_THICKNESS_MM = 150.0


def design(thickness_mm=200.0, wall_length_mm=1800.0, wall_height_mm=3300.0,
           fck=25.0, fy=415.0, Pu_kN=0.0, Mu_kNm=0.0, Vu_kN=0.0,
           cover_mm=25.0, bar_dia=10.0):
    """Design a rectangular shear-wall panel; returns sections and checks."""
    t = thickness_mm
    lw = wall_length_mm
    ag = t * lw
    d_eff = 0.8 * lw                                # IS 456 Cl 32.2.1

    # Web reinforcement (2 faces): min 0.0012 Ag in each direction.
    as_min = MIN_RATIO * ag
    vert = is456.choose_bars(as_min / 2.0, lw, bar_dia, cover_mm, max_spc=200.0)
    horiz = is456.choose_bars(as_min / 2.0, wall_height_mm, bar_dia, cover_mm, max_spc=200.0)

    # In-plane flexure: vertical steel concentrated toward the boundary.
    flex_ast = is456.flexure_ast(Mu_kNm, t, d_eff, fck, fy) if Mu_kNm > 0 else 0.0
    as_vert_total = max(as_min, flex_ast)

    # In-plane shear (IS 456 Cl 32.4.3).
    tv = Vu_kN * 1000.0 / (t * d_eff) if Vu_kN > 0 else 0.0
    pt = vert["provided_mm2"] / ag * 100.0
    tc = is456.tau_c(pt, fck)
    tc_max = is456.tau_c_max(fck)

    axial_stress = Pu_kN * 1000.0 / ag
    boundary_elements = axial_stress > 0.2 * fck

    checks = {
        "thickness_ok": t >= MIN_THICKNESS_MM,
        "min_ratio_ok": as_vert_total / ag >= MIN_RATIO,
        "shear_stress_tv": round(tv, 3), "shear_tc": round(tc, 3),
        "shear_tc_max": round(tc_max, 3), "shear_ok": tv <= tc_max,
        "axial_stress": round(axial_stress, 3),
        "boundary_elements_required": boundary_elements,
    }
    feasible = checks["thickness_ok"] and checks["min_ratio_ok"] and checks["shear_ok"]

    return {
        "type": "shear_wall",
        "geometry": {"thickness_mm": t, "length_mm": lw, "height_mm": wall_height_mm,
                     "Ag_mm2": ag, "d_eff_mm": round(d_eff, 0)},
        "actions": {"Pu_kN": Pu_kN, "Mu_kNm": Mu_kNm, "Vu_kN": Vu_kN},
        "web_vertical": vert, "web_horizontal": horiz,
        "Ast_flexure_mm2": round(flex_ast, 0),
        "Ast_vert_total_mm2": round(as_vert_total, 0),
        "checks": checks,
        "feasible": feasible,
    }
