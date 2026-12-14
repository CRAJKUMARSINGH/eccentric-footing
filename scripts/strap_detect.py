#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Single-pad vs. strap screening (starter).

A single eccentric pad is acceptable only when **all three** conditions hold on
every axis:

1. eccentricity inside the kern — ``e <= L/6``  → trapezoidal pressure, no uplift
2. peak pressure inside SBC — ``q_max <= SBC``
3. contact fraction ``>= 2/3`` of the base

If any fails, a strap beam (transferring the out-of-balance moment to a stiffer
interior / opposite-edge footing) is required. This is a *screening* check using
the uniaxial closed form per axis; the full biaxial compression-only contact
solver lives in the design engine (src/struds/components/eccentric_footing.py).
"""
from __future__ import annotations

import sys
from pathlib import Path

# repo-root path shim (run from repo root or scripts/ subfolder)
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dataclasses import dataclass, field

CONTACT_MIN = 2.0 / 3.0


@dataclass
class AxisCheck:
    axis: str
    e: float
    kern: float
    q_max: float
    q_min: float
    contact: float
    ok: bool
    reason: str = ""


@dataclass
class StrapDecision:
    required: bool
    reasons: list[str] = field(default_factory=list)
    axes: list[AxisCheck] = field(default_factory=list)

    @property
    def governing(self) -> AxisCheck | None:
        if not self.axes:
            return None
        return max(self.axes, key=lambda a: a.e / a.kern if a.kern else float("inf"))


def _axis(name: str, p: float, m: float, length: float, breadth: float,
          sbc: float, contact_min: float) -> AxisCheck:
    """Uniaxial screening for one axis. ``length`` opposes the moment.

    ``p`` kN, ``m`` kN·m, ``length``/``breadth`` mm, ``sbc`` kN/m². ``e`` is
    reported in mm and pressures in kN/m², matching the ``sbc`` basis.
    """
    area_m2 = (length / 1000.0) * (breadth / 1000.0)
    kern = length / 6.0
    if p <= 0:
        return AxisCheck(name, float("inf"), kern, float("inf"), 0.0, 0.0, False,
                         "no axial load")
    e = abs(m) * 1000.0 / p
    if e <= kern:
        q_max = (p / area_m2) * (1 + 6 * e / length)
        q_min = (p / area_m2) * (1 - 6 * e / length)
        contact = 1.0
    else:
        lc = 3 * (length / 2 - e)
        if lc <= 0:
            q_max, q_min, contact = float("inf"), 0.0, 0.0
        else:
            q_max = 2 * p / ((breadth / 1000.0) * (lc / 1000.0))
            q_min, contact = 0.0, lc / length
    reason = ""
    if e > kern:
        reason = f"e={e:.0f} mm outside kern (L/6={kern:.0f} mm)"
    elif q_max > sbc:
        reason = f"q_max={q_max:.1f} > SBC {sbc:.0f} kN/m²"
    elif contact < contact_min:
        reason = f"contact {contact:.0%} < {contact_min:.0%}"
    return AxisCheck(name, e, kern, q_max, q_min, contact, reason == "", reason)


def strap_required(p: float, m_x: float, m_y: float, length: float, breadth: float,
                   sbc: float, contact_min: float = CONTACT_MIN) -> StrapDecision:
    """Screen a pad for strap requirement.

    ``length`` is the pad dimension along X (opposing ``m_x``); ``breadth`` is the
    dimension along Y (opposing ``m_y``). All lengths in mm, loads in kN / kN·m,
    ``sbc`` in kN/m².
    """
    checks = [
        _axis("X", p, m_x, length, breadth, sbc, contact_min),
        _axis("Y", p, m_y, breadth, length, sbc, contact_min),
    ]
    reasons = [f"{a.axis}: {a.reason}" for a in checks if not a.ok]
    return StrapDecision(required=bool(reasons), reasons=reasons, axes=checks)


if __name__ == "__main__":  # pragma: no cover - manual demo
    # FG1 / FG3 corner footing screening demo
    decision = strap_required(694.227, 7.330, 5.814, 1400, 1300, sbc=250)
    print("strap required:", decision.required)
    for a in decision.axes:
        print(f"  {a.axis}: e={a.e:.0f} q_max={a.q_max:.1f} contact={a.contact:.0%} {a.reason}")
