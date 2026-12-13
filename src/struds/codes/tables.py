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
    30: (0.29, 0.37, 0.50, 0.59, 0.66, 0.72, 0.76, 0.80, 0.84, 0.87, 0.90, 0.92, 0.94),
    35: (0.29, 0.37, 0.50, 0.59, 0.67, 0.73, 0.78, 0.82, 0.86, 0.90, 0.93, 0.95, 0.97),
    40: (0.30, 0.38, 0.51, 0.60, 0.68, 0.74, 0.79, 0.84, 0.88, 0.92, 0.95, 0.98, 1.00),
}

# τc,max (N/mm²), IS 456 Table 20. Discrete — snapped low, never interpolated.
TAU_C_MAX: dict[int, float] = {15: 2.5, 20: 2.8, 25: 3.1, 30: 3.5, 35: 3.7, 40: 4.0}

for _grade, _row in TAU_C.items():
    assert len(_row) == len(PT_BREAKS), f"M{_grade} row is {len(_row)} long, want {len(PT_BREAKS)}"
