#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared IS 456:2000 limit-state helpers for the component designers.

Only the small, well-known pieces the components need: τc (Table 19), τc,max
(Table 20 for M25), Mu,lim, singly-reinforced Ast (Cl 38.1), bar selection and
the deflection span/depth rule (Cl 23.2.1). Kept deliberately small so every
component module reads as pure design logic.
"""
from __future__ import annotations

import math

GAMMA_F = 1.5  # partial safety factor, DL+LL (IS 456 Cl 36.4.1)

# τc (N/mm²) vs pt % — IS 456 Table 19
_TC = [(0.15, 0.29), (0.25, 0.36), (0.50, 0.49), (0.75, 0.57), (1.00, 0.64),
       (1.25, 0.70), (1.50, 0.74), (1.75, 0.78), (2.00, 0.82), (2.50, 0.86), (3.00, 0.86)]

# τc,max (N/mm²) — IS 456 Table 20
_TC_MAX = {15: 2.5, 20: 2.8, 25: 3.1, 30: 3.5, 35: 3.7, 40: 4.0}


def tau_c(pt):
    """Design shear strength of concrete τc (N/mm²), IS 456 Table 19."""
    if pt <= _TC[0][0]:
        return _TC[0][1]
    for (p1, t1), (p2, t2) in zip(_TC, _TC[1:]):
        if p1 <= pt <= p2:
            return t1 + (t2 - t1) * (pt - p1) / (p2 - p1)
    return _TC[-1][1]


def tau_c_max(fck):
    """Maximum shear stress τc,max (N/mm²), IS 456 Table 20."""
    if fck in _TC_MAX:
        return _TC_MAX[fck]
    keys = sorted(_TC_MAX)
    lo = max((k for k in keys if k <= fck), default=keys[0])
    hi = min((k for k in keys if k >= fck), default=keys[-1])
    if lo == hi:
        return _TC_MAX[lo]
    return _TC_MAX[lo] + (_TC_MAX[hi] - _TC_MAX[lo]) * (fck - lo) / (hi - lo)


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
    """Minimum tension steel for slabs (0.12 % for HYSD, IS 456 Cl 26.5.2.1)."""
    return (0.0012 if fy >= 415 else 0.0015) * b_mm * D_mm


def bar_area(dia_mm):
    return math.pi * dia_mm ** 2 / 4.0


def round_up(x, step=0.025):
    return math.ceil(x / step) * step


def round_down(x, step=0.025):
    return math.floor(x / step) * step


def choose_bars(Ast_mm2, width_mm, dia_mm, cover_mm=40.0, max_spc=200.0, min_spc=75.0):
    """Pick a bar count/spacing that provides at least ``Ast_mm2`` over ``width_mm``.

    Returns a dict (dia_mm, n, spacing_mm, provided_mm2). Spacing is capped at
    ``max_spc`` and floored at ``min_spc`` for constructibility.
    """
    a = bar_area(dia_mm)
    clear = width_mm - 2 * cover_mm
    n = max(2, math.ceil(Ast_mm2 / a))
    n = max(n, math.ceil(clear / max_spc) + 1)
    spc = round_down(clear / (n - 1), 10.0) if n > 1 else clear
    if spc < min_spc:
        spc = math.ceil(min_spc / 10.0) * 10.0
        n = math.ceil(clear / spc) + 1
    return {"dia_mm": dia_mm, "n": n, "spacing_mm": spc,
            "provided_mm2": round(n * a, 0)}


def span_depth_ok(L_mm, d_mm, support="continuous", fy=415):
    """Vertical deflection rule IS 456 Cl 23.2.1 (basic span/eff-depth).

    ``support`` ∈ {cantilever(7), simply(20), continuous(26)}. No modification
    factor is applied, so the result is conservative.
    """
    basic = {"cantilever": 7.0, "simply": 20.0, "continuous": 26.0}[support]
    return L_mm / d_mm <= basic, basic
