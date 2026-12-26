"""Closed-form eccentricity classification for a rectangular pad base.

Written from the kern inequalities only:

    e_x <= L/6 and e_y <= B/6        -> full contact expected (inside kern)
    |e_x| <= L/2 and |e_y| <= B/2    -> resultant still inside the base
    otherwise                        -> resultant outside the base

The oracle deliberately uses its own names and metres, so it cannot inherit a
typo from the engine. It imports nothing from this repository.
"""
from __future__ import annotations


def classify_base(base_length_m: float, base_width_m: float,
                   axial_kn: float, moment_about_x_knm: float,
                   moment_about_y_knm: float) -> str:
    """Return one of ``inside_kern``, ``partial_contact``, ``outside_base``."""
    if axial_kn <= 0:
        return "outside_base"
    ex = moment_about_y_knm / axial_kn
    ey = moment_about_x_knm / axial_kn
    if abs(ex) <= base_length_m / 6.0 and abs(ey) <= base_width_m / 6.0:
        return "inside_kern"
    if abs(ex) <= base_length_m / 2.0 and abs(ey) <= base_width_m / 2.0:
        return "partial_contact"
    return "outside_base"


def middle_third_limits(base_length_m: float,
                        base_width_m: float) -> tuple[float, float]:
    """Return (kern half-length along the base length, along the width)."""
    return base_length_m / 6.0, base_width_m / 6.0
