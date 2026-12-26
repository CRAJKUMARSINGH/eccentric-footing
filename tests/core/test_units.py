"""Tests for ``struds.units.qty`` dimensional safety."""
from __future__ import annotations

import pytest

from struds.units.qty import Qty, UnitError


def test_length_conversion():
    assert Qty(450, "mm").to("m").value == pytest.approx(0.45)
    assert Qty(2.5, "m").to("mm").value == pytest.approx(2500.0)


def test_force_moment_pressure_dimensions():
    assert Qty(10, "kN").dim == (0, 1)
    assert Qty(10, "kNm").dim == (1, 1)
    assert Qty(250, "kPa").dim == (-2, 1)


def test_add_same_dimension():
    result = Qty(1.5, "m") + Qty(500, "mm")
    assert result.unit == "m"
    assert result.value == pytest.approx(2.0)


def test_dimension_clash_raises():
    with pytest.raises(UnitError):
        _ = Qty(1, "m") + Qty(1, "kN")


def test_multiplication_resolves_unit():
    # force * length -> moment
    moment = Qty(10, "kN") * Qty(2, "m")
    assert moment.unit == "kNm"
    assert moment.value == pytest.approx(20.0)


def test_division_ratio():
    ratio = Qty(10, "kN") / Qty(5, "kN")
    assert ratio.unit == "ratio"
    assert ratio.value == pytest.approx(2.0)


def test_unknown_unit_rejected():
    with pytest.raises(UnitError):
        Qty(1, "furlong")
