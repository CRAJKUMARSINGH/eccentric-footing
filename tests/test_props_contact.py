"""Property tests over the pure bearing-pressure surface.

Every ``pytest.approx`` cites the section of ``docs/TOLERANCE.md`` that owns
its tolerance.
"""
from __future__ import annotations

import pytest

from struds.api import ContactStatus, bearing_pressure


def _pressure(L, B, N, Mx, My):
    return bearing_pressure(L, B, N, Mx, My)


def test_zero_moment_is_uniform_full_contact():
    p = _pressure(2.0, 2.0, 1000.0, 0.0, 0.0)
    assert p.q_max_kpa == pytest.approx(p.q_min_kpa, abs=0.5)  # §2 pressure
    assert p.contact_fraction == pytest.approx(1.0, abs=0.002)  # §3 contact
    assert p.status is ContactStatus.FULL_CONTACT


def test_pressure_is_monotone_in_eccentricity():
    small = _pressure(2.0, 2.0, 1000.0, 0.0, 10.0)
    large = _pressure(2.0, 2.0, 1000.0, 0.0, 40.0)
    assert large.q_max_kpa > small.q_max_kpa
    assert large.q_min_kpa < small.q_min_kpa
    assert large.contact_fraction <= small.contact_fraction + 0.002  # §3


def test_q_max_never_below_q_min_and_contact_is_bounded():
    for my in (0.0, 5.0, 20.0, 60.0, 140.0):
        p = _pressure(2.0, 2.0, 1000.0, 0.0, my)
        assert p.q_max_kpa >= p.q_min_kpa - 1e-9  # §5 ratios
        assert 0.0 <= p.contact_fraction <= 1.0 + 1e-9  # §3 contact


def test_status_leaves_full_contact_outside_the_kern():
    inside = _pressure(2.0, 2.0, 1000.0, 0.0, 2.0)
    outside = _pressure(2.0, 2.0, 1000.0, 0.0, 400.0)
    assert inside.status is ContactStatus.FULL_CONTACT
    assert outside.status is not ContactStatus.FULL_CONTACT
    assert outside.contact_fraction < 1.0 + 1e-9  # §3 contact


def test_symmetry_between_axes():
    # Swapping Mx and My on a square pad must swap only e_x and e_y,
    # not the pressure magnitudes.
    a = _pressure(2.0, 2.0, 1000.0, 30.0, 0.0)
    b = _pressure(2.0, 2.0, 1000.0, 0.0, 30.0)
    assert a.q_max_kpa == pytest.approx(b.q_max_kpa, abs=0.5)  # §2 pressure
    assert a.q_min_kpa == pytest.approx(b.q_min_kpa, abs=0.5)  # §2 pressure
