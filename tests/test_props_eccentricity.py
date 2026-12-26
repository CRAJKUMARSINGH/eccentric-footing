"""Property tests for the load-to-eccentricity mapping. Cites TOLERANCE.md §5."""
from __future__ import annotations

import pytest

from struds.api import eccentricity


def test_zero_axial_load_maps_to_zero():
    assert eccentricity(0.0, 10.0, 10.0) == (0.0, 0.0)


@pytest.mark.parametrize("n", [100.0, 694.227, 1984.881])
def test_moments_divide_by_the_same_axial_load(n):
    ex_mm, ey_mm = eccentricity(n, 30.0, 45.0)
    assert ex_mm == pytest.approx(45.0 / n * 1000.0, rel=1e-9)  # §5 ratios
    assert ey_mm == pytest.approx(30.0 / n * 1000.0, rel=1e-9)  # §5 ratios


def test_sign_of_the_moment_is_preserved():
    ex_mm, ey_mm = eccentricity(500.0, -25.0, -40.0)
    assert ex_mm < 0 and ey_mm < 0


def test_axes_do_not_cross():
    # My drives e_x (along L); Mx drives e_y (along B) — never the reverse.
    ex_mm, ey_mm = eccentricity(1000.0, 0.0, 12.0)
    assert ey_mm == pytest.approx(0.0, abs=1e-9)  # §5 ratios
    assert ex_mm == pytest.approx(12.0, rel=1e-9)  # §5 ratios
