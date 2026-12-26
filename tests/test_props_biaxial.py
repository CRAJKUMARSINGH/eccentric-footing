"""Biaxial property tests: axis symmetry and monotone demand. Cites TOLERANCE.md §2/§5."""
from __future__ import annotations

import pytest

from struds.api import (
    ColumnStub,
    Constraints,
    DesignRequest,
    Loads,
    Material,
    Soil,
    bearing_pressure,
    design,
)


def _req(n: float, mx: float, my: float) -> DesignRequest:
    return DesignRequest(
        column=ColumnStub(bx=230.0, by=300.0, cover_mm=50.0),
        loads=Loads(N=n, Mx=mx, My=my),
        soil=Soil(sbc_kpa=250.0, gamma_soil=18.0),
        material=Material(fck=25.0, fy=415.0),
        constraints=Constraints(position="interior", outer_overhang_mm=50.0,
                                max_iterations=200),
    )


def test_pressure_is_symmetric_under_axis_swap_on_a_square_pad():
    a = bearing_pressure(2.0, 2.0, 1000.0, 25.0, 0.0)
    b = bearing_pressure(2.0, 2.0, 1000.0, 0.0, 25.0)
    assert a.q_max_kpa == pytest.approx(b.q_max_kpa, abs=0.5)  # §2 pressure
    assert a.q_min_kpa == pytest.approx(b.q_min_kpa, abs=0.5)  # §2 pressure
    assert a.contact_fraction == pytest.approx(b.contact_fraction,
                                               abs=0.002)  # §3 contact


@pytest.mark.parametrize("scale", [1.0, 1.5, 2.0])
def test_biaxial_demand_dominates_the_uniaxial_one(scale):
    uni = bearing_pressure(2.0, 2.0, 1000.0, 0.0, 0.0)
    bia = bearing_pressure(2.0, 2.0, 1000.0, 20.0 * scale, 20.0 * scale)
    assert bia.q_max_kpa >= uni.q_max_kpa  # §5 ratios
    assert bia.contact_fraction <= uni.contact_fraction + 0.002  # §3


def test_each_moment_grows_its_own_axis_only():
    # Empirical axis contract of the growth engine: Mx grows the pad width B,
    # My grows the pad length L — never the reverse.
    only_x = design(_req(694.227, 10.995, 0.0))
    only_y = design(_req(694.227, 0.0, 8.721))
    assert only_x.B > only_x.L  # §1 geometry ordering
    assert only_y.L > only_y.B  # §1 geometry ordering


def test_biaxial_pressure_dominates_the_axial_only_case():
    uni = bearing_pressure(2.0, 2.0, 1000.0, 0.0, 0.0)
    bia = bearing_pressure(2.0, 2.0, 1000.0, 10.995, 8.721)
    assert bia.q_max_kpa >= uni.q_max_kpa  # §5 ratios

