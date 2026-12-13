import pytest

from struds.units import kN, kNm, kPa, m, mm, mm2, MPa, ratio
from struds.units.qty import Qty, UnitError


def test_same_unit_adds():
    assert mm(300) + mm(150) == mm(450)


def test_cross_unit_adds_converts_to_left():
    assert (m(1) + mm(250)).unit == "m"
    assert (m(1) + mm(250)) == mm(1250)


def test_mixed_dimension_add_raises():
    with pytest.raises(UnitError):
        mm(100) + kN(100)


def test_length_over_length_is_ratio():
    r = mm(450) / m(1)
    assert r.dim == (0, 0) and float(r) == pytest.approx(0.45)


def test_force_over_area_is_stress():
    assert (kN(100) / mm2(2000)).unit in ("kPa", "MPa")


def test_length_times_force_is_moment():
    assert (kN(40) * m(1.5)).unit == "kNm"


def test_moment_over_force_is_length():
    assert (kNm(60) / kN(40)).unit == "m"


def test_conversion_round_trip():
    assert MPa(3.1).to("kPa") == kPa(3100)


def test_bad_conversion_raises():
    with pytest.raises(UnitError):
        mm(1).to("kN")


def test_unknown_unit_raises():
    with pytest.raises(UnitError):
        Qty(1.0, "furlong")


def test_compare_across_units():
    assert mm(1000) == m(1)
    assert m(1) > mm(999)


def test_scalar_multiply_both_sides():
    assert mm(100) * 2 == mm(200)
    assert 2 * mm(100) == mm(200)


def test_formatting_carries_the_unit():
    assert f"{mm(450):.0f}" == "450 mm"


def test_immutable():
    q = mm(100)
    with pytest.raises(Exception):
        q.value = 200
