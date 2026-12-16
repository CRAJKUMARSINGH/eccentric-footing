#!/usr/bin/env python3
"""Shared IS 456:2000 limit-state helpers for the component designers.

Only the small, well-known pieces the components need: τc (Table 19), τc,max
(Table 20 for M25), Mu,lim, singly-reinforced Ast (Cl 38.1), bar selection and
the deflection span/depth rule (Cl 23.2.1). Kept deliberately small so every
component module reads as pure design logic.
"""
from __future__ import annotations

import math

from ..codes.tables import PT_BREAKS, TAU_C, TAU_C_MAX

GAMMA_F = 1.5  # partial safety factor, DL+LL (IS 456 Cl 36.4.1)


def _grade_row(fck):
    """Nearest Table 19 row at or below ``fck``; clamps to the ends."""
    grade = int(round(fck))
    if grade in TAU_C:
        return TAU_C[grade]
    keys = sorted(TAU_C)
    return TAU_C[max((k for k in keys if k <= grade), default=keys[0])]


def tau_c(pt, fck):
    """Design shear strength of concrete τc (N/mm²), IS 456 Table 19.

    ``fck`` is required — a grade-blind τc understates M20 and M30+.
    """
    row = _grade_row(fck)
    if pt <= PT_BREAKS[0]:
        return row[0]
    for i, (p1, p2) in enumerate(zip(PT_BREAKS, PT_BREAKS[1:], strict=False)):
        if p1 <= pt <= p2:
            return row[i] + (row[i + 1] - row[i]) * (pt - p1) / (p2 - p1)
    return row[-1]


def tau_c_max(fck):
    """Maximum shear stress τc,max (N/mm²), IS 456 Table 20. Snapped low."""
    keys = sorted(TAU_C_MAX)
    return TAU_C_MAX[max((k for k in keys if k <= fck), default=keys[0])]


def xu_max_ratio(fy):
    """xu,max/d — IS 456 Cl 38.1 (0.53 Fe250 · 0.48 Fe415 · 0.46 Fe500)."""
    if fy <= 250:
        return 0.53
    if fy <= 415:
        return 0.48
    return 0.46


def mu_lim(b_mm, d_mm, fck, fy):
    """Limiting moment capacity Mu,lim (kN·m), IS 456 Cl 38.1."""
    k = xu_max_ratio(fy)
    return 0.36 * k * (1 - 0.42 * k) * fck * b_mm * d_mm ** 2 / 1e6


def flexure_ast(M_kNm, b_mm, d_mm, fck=25, fy=415):
    """Singly-reinforced steel area Ast (mm²), IS 456 Cl 38.1 (Annex G-1.1)."""
    if M_kNm <= 0:
        return 0.0
    disc = 1 - 4.6 * M_kNm * 1e6 / (fck * b_mm * d_mm ** 2)
    if disc < 0:
        raise ValueError(f"Mu {M_kNm:.1f} kN·m exceeds Mu,lim — deepen the section")
    return 0.5 * fck / fy * (1 - math.sqrt(disc)) * b_mm * d_mm


def min_steel_slab(b_mm, D_mm, fy=415):
    """Minimum tension steel for slabs, IS 456 Cl 26.5.2.1(b).

    0.12 % of b*D for HYSD (Fe415/Fe500); 0.15 % for mild steel (Fe250).
    D is the total slab thickness, not the effective depth d.
    """
    return (0.0012 if fy >= 415 else 0.0015) * b_mm * D_mm


def min_steel_beam(b_mm, d_mm, fy):
    """Minimum tension steel (mm2) for a rectangular beam — IS 456 Cl 26.5.1.1(a):
    Ast/bd not less than 0.85/fy.

    Distinct from the slab rule (Cl 26.5.2.1, 0.12% of b*D): a beam carries its
    moment in one direction with no transverse redistribution, and the slab
    figure under-specifies it by ~1.7x at 415.
    """
    return 0.85 * b_mm * d_mm / fy


def bar_area(dia_mm):
    return math.pi * dia_mm ** 2 / 4.0


def round_up(x, step=0.025):
    return math.ceil(x / step) * step


def round_down(x, step=0.025):
    return math.floor(x / step) * step


def choose_bars(Ast_mm2, width_mm, dia_mm, cover_mm=40.0, max_spc=200.0, min_spc=75.0):
    """Pick a bar count/spacing that provides at least ``Ast_mm2`` over ``width_mm``.

    Steel governs the count, the spacing cap raises it, and the minimum spacing
    can only lower it while the area still clears ``Ast_mm2``. A width too tight
    for both raises instead of silently under-providing.
    """
    a = bar_area(dia_mm)
    clear = width_mm - 2 * cover_mm
    if clear <= 0:
        raise ValueError(f"{width_mm} mm less cover leaves no bar room")
    n = max(2, math.ceil(Ast_mm2 / a))
    n = max(n, math.ceil(clear / max_spc) + 1)
    while n > 2 and clear / (n - 1) < min_spc:
        n -= 1
    spc = min(clear / (n - 1), max_spc)
    provided = n * a
    if provided < Ast_mm2 - 1e-6:
        raise ValueError(
            f"{n} x {dia_mm} gives {provided:.0f} mm2 in {clear:.0f} mm clear, "
            f"need {Ast_mm2:.0f} mm2 — go up a bar size or widen"
        )
    return {"dia_mm": dia_mm, "n": n, "spacing_mm": round(spc, 1),
            "provided_mm2": round(provided, 0)}


_TAU_BD = {15: 0.8, 20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9}


def tau_bd(fck):
    """Design bond stress for deformed bars in tension (N/mm2), IS 456 Cl 26.2.1:
    Table 21 plain-bar values x 1.6 for deformed bars in tension."""
    key = min(40, max(15, int(round(fck / 5.0)) * 5))
    return 1.6 * _TAU_BD.get(key, _TAU_BD[40])


def dev_length(fck, fy, dia_mm):
    """Development length of a deformed tension bar (mm), IS 456 Cl 26.2.1."""
    return dia_mm * 0.87 * fy / (4.0 * tau_bd(fck))


def column_bearing(Pu_kn, col_l_mm, col_b_mm, footing_area_m2, fck):
    """Bearing stress at the column-footing interface (MPa) vs the IS 456
    Cl 34.4 capacity 0.45*fck*sqrt(A2/A1), factor capped at 2."""
    a1 = col_l_mm * col_b_mm / 1e6
    factor = min(2.0, math.sqrt(footing_area_m2 / a1)) if a1 > 0 else 2.0
    sigma = Pu_kn * 1000.0 / (col_l_mm * col_b_mm)
    allow = 0.45 * fck * factor
    return sigma, allow


def punch_capacity(col_l_m, col_b_m, d_m, fck):
    """Two-way shear capacity (N/mm2) with the IS 456 Cl 31.6.3 ks factor from
    the column side ratio, plus the full rectangular critical perimeter (m)."""
    beta = min(col_l_m, col_b_m) / max(col_l_m, col_b_m)
    ks = min(1.0, 0.5 + beta)
    tau_all = ks * min(0.25 * math.sqrt(fck), tau_c_max(fck))
    perimeter = 2.0 * ((col_l_m + d_m) + (col_b_m + d_m))
    return tau_all, perimeter


def span_depth_ok(L_mm, d_mm, support="continuous", fy=415):
    """Vertical deflection rule IS 456 Cl 23.2.1 (basic span/eff-depth).

    ``support`` ∈ {cantilever(7), simply(20), continuous(26)}. No modification
    factor is applied, so the result is conservative.
    """
    basic = {"cantilever": 7.0, "simply": 20.0, "continuous": 26.0}[support]
    return L_mm / d_mm <= basic, basic
