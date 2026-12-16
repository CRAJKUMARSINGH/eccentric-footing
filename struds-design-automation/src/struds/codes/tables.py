"""IS 456:2000 Table 19 / Table 20 — grade-aware lookups.

Txt.txt PATCH-W02: extracted from strap_footing._tau_c() and corrected.

Previous single-row M25 table had two defects:
  1. M40 concrete got M25 shear strength (unsafe for high-grade mixes).
  2. Tail wrong: 2.00→0.82, 2.50→0.86, 3.00→0.86 — Table 19 M25 is
     0.82 / 0.88 / 0.92 with intermediate steps at 2.25 and 2.75.

This module is the single source of truth; strap_footing imports from here.
"""
from __future__ import annotations

# ── Table 19 — design shear strength of concrete τc (N/mm²) ─────────────────
# Keys are nominal fck grades; lookup clamps to the floor grade.
# Format: ((pt_percent, tau_c_MPa), ...)  — prefer="low" interpolation.
_TAU_C_TABLE: dict[float, tuple] = {
    20.0: (
        (0.15, 0.28), (0.25, 0.36), (0.50, 0.48), (0.75, 0.56),
        (1.00, 0.62), (1.25, 0.67), (1.50, 0.72), (1.75, 0.75),
        (2.00, 0.79), (2.25, 0.81), (2.50, 0.82), (2.75, 0.82), (3.00, 0.82),
    ),
    25.0: (
        (0.15, 0.29), (0.25, 0.36), (0.50, 0.49), (0.75, 0.57),
        (1.00, 0.64), (1.25, 0.70), (1.50, 0.74), (1.75, 0.78),
        (2.00, 0.82), (2.25, 0.85), (2.50, 0.88), (2.75, 0.90), (3.00, 0.92),
    ),
    30.0: (
        (0.15, 0.29), (0.25, 0.37), (0.50, 0.50), (0.75, 0.59),
        (1.00, 0.66), (1.25, 0.72), (1.50, 0.76), (1.75, 0.80),
        (2.00, 0.84), (2.25, 0.87), (2.50, 0.90), (2.75, 0.92), (3.00, 0.94),
    ),
    40.0: (
        (0.15, 0.30), (0.25, 0.38), (0.50, 0.51), (0.75, 0.60),
        (1.00, 0.68), (1.25, 0.74), (1.50, 0.79), (1.75, 0.84),
        (2.00, 0.88), (2.25, 0.92), (2.50, 0.95), (2.75, 0.98), (3.00, 1.00),
    ),
}

# ── Table 20 — maximum shear stress τc,max (N/mm²) ───────────────────────────
_TAU_C_MAX: dict[float, float] = {
    15.0: 2.5, 20.0: 2.8, 25.0: 3.1, 30.0: 3.5, 35.0: 3.7, 40.0: 4.0,
}

# ── Mu,lim factor k = 0.138 for Fe415, 0.133 for Fe500 ──────────────────────
_MU_LIM_K: dict[int, float] = {250: 0.149, 415: 0.138, 500: 0.133}


def _grade(table: dict, fck: float) -> float:
    """Return the largest table key that is ≤ fck (floor grade)."""
    keys = sorted(table.keys())
    out = keys[0]
    for k in keys:
        if fck >= k:
            out = k
    return out


def tau_c(pt_percent: float, fck: float = 25.0) -> float:
    """IS 456 Table 19 — design shear strength τc (N/mm²).

    Args:
        pt_percent: 100·As/(b·d), clamped internally to [0.15, 3.00].
        fck:        characteristic compressive strength (N/mm²).
    """
    grade = _grade(_TAU_C_TABLE, fck)
    tbl = _TAU_C_TABLE[grade]
    pt = max(tbl[0][0], min(tbl[-1][0], pt_percent))
    if pt <= tbl[0][0]:
        return tbl[0][1]
    for (p1, t1), (p2, t2) in zip(tbl, tbl[1:]):
        if p1 <= pt <= p2:
            return t1 + (t2 - t1) * (pt - p1) / (p2 - p1)
    return tbl[-1][1]


def tau_c_max(fck: float = 25.0) -> float:
    """IS 456 Table 20 — maximum design shear stress (N/mm²)."""
    grade = _grade(_TAU_C_MAX, fck)
    return _TAU_C_MAX[grade]


def mu_lim_factor(fy: int = 415) -> float:
    """Return the Mu,lim / (fck b d²) factor for the given steel grade."""
    if fy not in _MU_LIM_K:
        raise ValueError(f"unsupported fy={fy}; known: {sorted(_MU_LIM_K)}")
    return _MU_LIM_K[fy]
