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
    out = two_column_oracle.combined(4.0, 2.0, 0.8, 3.2, 800.0, 400.0, 300.0)
    samples = out["section_samples"]
    assert abs(samples[-1]["shear_kN"]) < 1e-8
    assert abs(samples[-1]["moment_kNm"]) < 1e-8
    # Trapezoid mean equals total load over gross area.
    q_left, q_right = (p[1] for p in out["pressure_profile"])
    assert (q_left + q_right) / 2.0 == pytest.approx(
        1200.0 / (4.0 * 2.0), rel=1e-9)  # §5 ratios
    assert out["loads"]["Resultant X m"] == pytest.approx(1.6, rel=1e-9)


def test_two_column_oracle_symmetric_loads_give_uniform_pressure():
    out = two_column_oracle.combined(4.0, 2.0, 1.0, 3.0, 500.0, 500.0, 300.0)
    assert out["pressure_profile"] == [[0.0, 125.0], [4.0, 125.0]]
    assert out["loads"]["Resultant X m"] == pytest.approx(2.0, rel=1e-9)  # §5 ratios


def test_two_column_oracle_rejects_degenerate_input():
    with pytest.raises(ValueError):
        two_column_oracle.combined(0.0, 2.0, 1.0, 3.0, 500.0, 500.0, 300.0)
