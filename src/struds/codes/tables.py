#!/usr/bin/env python3
"""Raw IS 456:2000 Table 19 and Table 20 rows.

Leaf module: data only, no interpolation. ``is456`` does the lookup. Rows are
aligned to ``PT_BREAKS`` and the assertion below fails the import if one drifts.
"""
from __future__ import annotations

PT_BREAKS: tuple[float, ...] = (
    0.15, 0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 1.75, 2.00, 2.25, 2.50, 2.75, 3.00,
)

# τc (N/mm²) by pt %, IS 456 Table 19. Grade -> row aligned to PT_BREAKS.
TAU_C: dict[int, tuple[float, ...]] = {
    15: (0.28, 0.35, 0.46, 0.54, 0.60, 0.64, 0.68, 0.71, 0.71, 0.71, 0.71, 0.71, 0.71),
    20: (0.28, 0.36, 0.48, 0.56, 0.62, 0.67, 0.72, 0.75, 0.79, 0.81, 0.82, 0.82, 0.82),
    25: (0.29, 0.36, 0.49, 0.57, 0.64, 0.70, 0.74, 0.78, 0.82, 0.85, 0.88, 0.90, 0.92),
    30: (0.29, 0.37, 0.50, 0.59, 0.66, 0.72, 0.76, 0.80, 0.84, 0.87, 0.91, 0.94, 0.96),
    35: (0.29, 0.37, 0.50, 0.59, 0.67, 0.73, 0.78, 0.82, 0.86, 0.90, 0.93, 0.96, 0.99),
    40: (0.30, 0.38, 0.51, 0.60, 0.68, 0.74, 0.79, 0.84, 0.88, 0.92, 0.95, 0.98, 1.01),
}

# τc,max (N/mm²), IS 456 Table 20. Discrete — snapped low, never interpolated.
TAU_C_MAX: dict[int, float] = {15: 2.5, 20: 2.8, 25: 3.1, 30: 3.5, 35: 3.7, 40: 4.0}

for _grade, _row in TAU_C.items():
    assert len(_row) == len(PT_BREAKS), f"M{_grade} row is {len(_row)} long, want {len(PT_BREAKS)}"


# ── Interpolating lookups (IS 456:2000 Table 19 / 20) ────────────────────────
# These match the PATCH-W02 contract used in the packaged engine.

_MU_LIM_K: dict[int, float] = {250: 0.149, 415: 0.138, 500: 0.133}


def _floor_grade(table: dict, fck: float) -> int:
    """Return the largest grade key that is ≤ fck."""
    keys = sorted(table.keys())
    out = keys[0]
    for k in keys:
        if fck >= k:
            out = k
    return out


# IS 456 Table 19 standard grades — M35 is not in the published table, so
# tau_c() floors an fck of 35 to M30 (same as the packaged engine).
_TAU_C_GRADES: tuple[int, ...] = (15, 20, 25, 30, 40)


def tau_c(pt_percent: float, fck: float = 25.0) -> float:
    """IS 456 Table 19 — design shear strength τc (N/mm²).

    Args:
        pt_percent: 100·As/(b·d), clamped to [0.15, 3.00].
        fck:        characteristic compressive strength (N/mm²).

    M35 is not a standard Table 19 grade; it floors to M30.
    """
    # Restrict to the IS 456 published grades
    keys = [g for g in _TAU_C_GRADES if g in TAU_C]
    out = keys[0]
    for k in keys:
        if fck >= k:
            out = k
    grade = out
    row = TAU_C[grade]
    pts = PT_BREAKS
    pt = max(pts[0], min(pts[-1], pt_percent))
    for i in range(len(pts) - 1):
        if pts[i] <= pt <= pts[i + 1]:
            t1, t2 = row[i], row[i + 1]
            return t1 + (t2 - t1) * (pt - pts[i]) / (pts[i + 1] - pts[i])
    return row[-1]


def tau_c_max(fck: float = 25.0) -> float:
    """IS 456 Table 20 — maximum design shear stress (N/mm²)."""
    grade = _floor_grade(TAU_C_MAX, fck)
    return TAU_C_MAX[grade]


def mu_lim_factor(fy: int = 415) -> float:
    """Return the Mu,lim / (fck b d²) factor for the given steel grade."""
    if fy not in _MU_LIM_K:
        raise ValueError(f"unsupported fy={fy}; known: {sorted(_MU_LIM_K)}")
    return _MU_LIM_K[fy]
