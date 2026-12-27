"""The biaxial kern corner. Pinned. Tolerances: docs/TOLERANCE.md §5, §6."""
from __future__ import annotations

import pytest

from struds.api import ContactStatus, bearing_pressure

pytestmark = pytest.mark.pinned

P, L, B = 500.0, 2.4, 2.4  # kN, m, m


def _req(ex_frac: float, ey_frac: float):
    """Eccentricities at ``frac x (L/6, B/6)``.

    ``bearing_pressure(L, B, N, Mx, My)`` works in m / kN / kNm; ``My``
    produces the eccentricity along ``L`` and ``Mx`` along ``B``.
    """
    ex = ex_frac * L / 6.0
    ey = ey_frac * B / 6.0
    return bearing_pressure(L, B, P, Mx=P * ey, My=P * ex)


@pytest.mark.parametrize("ex_frac,ey_frac,expected", [
    (0.50, 0.50, ContactStatus.FULL_CONTACT),     # kern sum 1.00
    (0.60, 0.60, ContactStatus.PARTIAL_CONTACT),  # kern sum 1.20
    (0.90, 0.40, ContactStatus.PARTIAL_CONTACT),  # kern sum 1.30
    (0.30, 0.30, ContactStatus.FULL_CONTACT),     # kern sum 0.60
])
def test_the_combined_kern_is_a_line_not_a_box(ex_frac, ey_frac, expected):
    assert _req(ex_frac, ey_frac).status is expected


def test_the_corner_itself_is_full_contact():
    pr = _req(1.0, 0.0)
    assert pr.status is ContactStatus.FULL_CONTACT
    assert pr.q_min_kpa == pytest.approx(0.0, abs=1e-6)   # §5


def test_crossing_the_corner_is_continuous():
    # Sample just either side of the kern edge: q_max is continuous there
    # but has different slopes in the two regimes, so a wider bracket fails
    # on slope alone, not on a jump.
    inside = _req(0.999, 0.0)
    outside = _req(1.001, 0.0)
    assert outside.status is ContactStatus.PARTIAL_CONTACT
    assert outside.q_max_kpa == pytest.approx(inside.q_max_kpa, rel=0.02)  # §6
