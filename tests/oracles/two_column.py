"""Two-column combined-footing statics as a teaching oracle.

Quarantined from the production path: the repo designs combined footings in
``src/struds/components``; this module exists so the differential test has an
equilibrium-only computation to disagree with. It imports nothing from this
repository.

Sign convention: loads push down, the footing is a rigid beam on soil, the
bearing pressure varies linearly between the two end ordinates, and moment
equilibrium is taken about the resultant line of action.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TwoColumnResult:
    resultant_from_left_m: float
    inside_span: bool
    left_ordinate_kpa: float
    right_ordinate_kpa: float


def solve(length_m: float, width_m: float,
          left_load_kn: float, right_load_kn: float,
          left_position_m: float, right_position_m: float) -> TwoColumnResult:
    total = left_load_kn + right_load_kn
    if total <= 0 or length_m <= 0 or width_m <= 0:
        raise ValueError("loads and geometry must be positive")
    x_bar = (left_load_kn * left_position_m
             + right_load_kn * right_position_m) / total
    area = length_m * width_m
    # Linear ordinate distribution with centroid matching the resultant:
    # q(x) = q0 * (1 - 2x/L) shifted so that integral q dA = total.
    q_left = total / area * (1.0 + 6.0 * (0.5 - x_bar / length_m))
    q_right = total / area * (1.0 - 6.0 * (0.5 - x_bar / length_m))
    return TwoColumnResult(
        resultant_from_left_m=x_bar,
        inside_span=0.0 <= x_bar <= length_m,
        left_ordinate_kpa=q_left,
        right_ordinate_kpa=q_right,
    )
