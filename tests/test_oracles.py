"""Differential: independent oracles vs the public API, on a synthetic grid."""
from __future__ import annotations

import itertools

import pytest

from struds.api import ContactStatus, bearing_pressure
from tests.oracles import strap_detect_closed_form as strap_oracle
from tests.oracles import two_column as two_column_oracle

ORACLE_TO_STATUS = {
    "inside_kern": ContactStatus.FULL_CONTACT,
    "partial_contact": ContactStatus.PARTIAL_CONTACT,
    "outside_base": None,  # engine either flags RESULTANT_OUTSIDE or refuses
}


@pytest.mark.parametrize("mx,my", list(itertools.product((0.0, 5.0, 25.0, 120.0),
                                                         repeat=2)))
def test_strap_oracle_classifies_like_the_engine(mx, my):
    length_m = width_m = 2.0
    verdict = strap_oracle.classify_base(length_m, width_m, 1000.0, mx, my)
    expected_status = ORACLE_TO_STATUS[verdict]
    p = bearing_pressure(length_m, width_m, 1000.0, mx, my)
    if expected_status is ContactStatus.FULL_CONTACT:
        assert p.status is ContactStatus.FULL_CONTACT, (mx, my, p.status)
    elif expected_status is None:
        assert p.status is not ContactStatus.FULL_CONTACT, (mx, my, p.status)
    else:
        assert p.status is not ContactStatus.FULL_CONTACT, (mx, my, p.status)


def test_two_column_oracle_equilibrium_closes():
    r = two_column_oracle.solve(4.0, 2.0, 800.0, 400.0, 0.8, 3.2)
    assert 0.0 < r.resultant_from_left_m < 4.0
    mean = (800.0 + 400.0) / (4.0 * 2.0)
    # Trapezoid mean equals the average of the end ordinates.
    assert (r.left_ordinate_kpa + r.right_ordinate_kpa) / 2.0 == pytest.approx(
        mean, rel=1e-9)  # §5 ratios


def test_two_column_oracle_symmetric_loads_give_uniform_pressure():
    r = two_column_oracle.solve(4.0, 2.0, 500.0, 500.0, 1.0, 3.0)
    assert r.left_ordinate_kpa == pytest.approx(r.right_ordinate_kpa,
                                                rel=1e-9)  # §5 ratios
    assert r.resultant_from_left_m == pytest.approx(2.0, rel=1e-9)  # §5 ratios


def test_two_column_oracle_rejects_degenerate_input():
    with pytest.raises(ValueError):
        two_column_oracle.solve(0.0, 2.0, 1.0, 1.0, 0.0, 1.0)
