#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Applied moment and required steel. One formula family, used everywhere.

``mu_udl`` returns N·mm; the callers divide by 1e6 for kN·m. ``ast_required``
delegates the section capacity and the steel area to ``components.is456`` so the
limit cannot drift from the one the designers enforce.
"""
from __future__ import annotations

from struds.components import is456

FS = {"M20": 20, "M25": 25, "M30": 30, "M35": 35, "M40": 40, "M45": 45, "M50": 50}
FY = 415.0


def mu_udl(w_kn_m: float, span_mm: float) -> float:
    """N·mm. ``w`` already includes the 1.5 factor."""
    return w_kn_m * span_mm ** 2 / 8.0


def mu_lim(b: int, d: int, grade: str, fy: float = FY) -> float:
    """N·mm, IS 456 Cl 38.1."""
    return is456.mu_lim(b, d, FS[grade], fy) * 1e6


def ast_required(mu: float, b: int, d: int, grade: str, fy: float = FY) -> float:
    """mm², singly reinforced. Raises when Mu exceeds Mu,lim."""
    fck = FS[grade]
    lim = mu_lim(b, d, grade, fy)
    if mu > lim:
        raise ValueError(f"Mu {mu / 1e6:.1f} kNm exceeds singly-reinforced limit "
                         f"{lim / 1e6:.1f}")
    return is456.flexure_ast(mu / 1e6, b, d, fck, fy)


def slab_load(thick: int, dl: float, ll: float) -> float:
    return 1.5 * (25 * thick / 1000 + dl) + 1.5 * ll


def beam_load(b: int, d: int, udl: float) -> float:
    return 1.5 * (25 * b * d / 1e6 + udl)
