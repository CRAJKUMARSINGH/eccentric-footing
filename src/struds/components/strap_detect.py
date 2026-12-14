#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Single-pad vs. strap screening — IS 456 / IS 1904.

A single eccentric pad is acceptable only when **all three** conditions hold on
every axis:

1. eccentricity inside the kern — ``e ≤ L/6``  → trapezoidal pressure, no uplift
2. peak pressure within SBC — ``q_max ≤ SBC``
3. contact fraction ≥ 2/3 of the base (IS 1904:2021 Cl 15)

If any fails, a strap beam is required. This is a *screening* check using the
uniaxial closed form per axis; the full biaxial compression-only contact solver
used for detailed design lives in :mod:`struds.components.eccentric_footing`.

Typical call::

    from struds.components.strap_detect import strap_required
    dec = strap_required(694.227, m_x=7.330, m_y=5.814, length=1400, breadth=1300, sbc=250)
    print(dec.required, dec.reasons)

The ``strap_required`` flag is also the basis for ``strap_required: true`` in the
``project_state.json`` accumulation (see ``docs/COMPONENT-ADDITION.md`` §2).
"""
from __future__ import annotations

from dataclasses import dataclass, field

CONTACT_MIN = 2.0 / 3.0  # IS 1904:2021 Cl 15


@dataclass
class AxisCheck:
    """Uniaxial screening result for one axis."""
    axis: str
    e: float          # eccentricity in mm
    kern: float       # kern limit L/6 in mm
    q_max: float      # peak pressure kN/m²
    q_min: float      # minimum pressure kN/m²
    contact: float    # contact fraction 0–1
    ok: bool
    reason: str = ""


@dataclass
class StrapDecision:
    """Combined screening decision over both axes."""
    required: bool
    reasons: list[str] = field(default_factory=list)
    axes: list[AxisCheck] = field(default_factory=list)

    @property
    def governing(self) -> AxisCheck | None:
        """The axis with the worst eccentricity-to-kern ratio."""
        if not self.axes:
            return None
        return max(self.axes, key=lambda a: a.e / a.kern if a.kern else float("inf"))


def _axis(name: str, p: float, m: float, length: float, breadth: float,
          sbc: float, contact_min: float) -> AxisCheck:
    """Uniaxial screening for one axis.

    Parameters
    ----------
    p : float
        Service axial load in kN (self-weight already included).
    m : float
        Service moment in kN·m about the axis (unsigned).
    length : float
        Pad dimension parallel to the moment in mm.
    breadth : float
        Pad dimension perpendicular to the moment in mm.
    sbc : float
        Net safe bearing capacity in kN/m².
    """
    area_m2 = (length / 1000.0) * (breadth / 1000.0)
    kern = length / 6.0          # mm
    if p <= 0:
        return AxisCheck(name, float("inf"), kern, float("inf"), 0.0, 0.0, False,
                         "no axial load")
    e = abs(m) * 1000.0 / p      # mm  (M kNm / P kN → m; × 1000 → mm)
    if e <= kern:
        q_max = (p / area_m2) * (1.0 + 6.0 * e / length)
        q_min = (p / area_m2) * (1.0 - 6.0 * e / length)
        contact = 1.0
    else:
        lc = 3.0 * (length / 2.0 - e)   # mm contact length
        if lc <= 0.0:
            q_max, q_min, contact = float("inf"), 0.0, 0.0
        else:
            q_max = 2.0 * p / ((breadth / 1000.0) * (lc / 1000.0))
            q_min = 0.0
            contact = lc / length
    reason = ""
    if e > kern:
        reason = f"e={e:.0f} mm outside kern (L/6={kern:.0f} mm)"
    elif q_max > sbc:
        reason = f"q_max={q_max:.1f} > SBC {sbc:.0f} kN/m²"
    elif contact < contact_min:
        reason = f"contact {contact:.0%} < {contact_min:.0%}"
    ok = not bool(reason)
    return AxisCheck(name, e, kern, q_max, q_min, contact, ok, reason)


def strap_required(p: float, m_x: float, m_y: float,
                   length: float, breadth: float, sbc: float,
                   contact_min: float = CONTACT_MIN) -> StrapDecision:
    """Screen a pad for strap requirement.

    Parameters
    ----------
    p : float
        Service axial load in kN (self-weight of the pad already included).
    m_x : float
        Service moment in kN·m about X axis (eccentricity along ``breadth``).
    m_y : float
        Service moment in kN·m about Y axis (eccentricity along ``length``).
    length : float
        Pad dimension along X in mm.
    breadth : float
        Pad dimension along Y in mm.
    sbc : float
        Net safe bearing capacity in kN/m².
    contact_min : float
        Minimum acceptable contact fraction (default 2/3).

    Returns
    -------
    StrapDecision
        ``required=True`` if any axis fails; ``reasons`` lists the failures.
    """
    checks = [
        _axis("X", p, m_y, length,  breadth, sbc, contact_min),
        _axis("Y", p, m_x, breadth, length,  sbc, contact_min),
    ]
    reasons = [f"{a.axis}: {a.reason}" for a in checks if not a.ok]
    return StrapDecision(required=bool(reasons), reasons=reasons, axes=checks)
