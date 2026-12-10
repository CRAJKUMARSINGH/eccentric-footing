"""Unit weight and cut length. Computed, never entered."""
from __future__ import annotations

UNIT = {8: 0.395, 10: 0.617, 12: 0.888, 16: 1.580, 20: 2.470, 25: 3.855, 32: 6.313}
BEND = {90: 2.0, 135: 3.0, 180: 4.0}   # × dia


def kg(dia: int, length_mm: float, count: int) -> float:
    return 0.006165 * dia * dia * length_mm / 1000 * count


def cut_length(legs: list[float], hooks: list[tuple[int, int]], dia: int) -> float:
    """legs in mm, hooks as (angle, count). Bend deduction applied."""
    total = sum(legs)
    for angle, n in hooks:
        total += BEND[angle] * dia * n
    return total