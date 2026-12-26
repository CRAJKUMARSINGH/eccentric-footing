"""Property tests over punching / one-way shear verdicts of sized pads.

Tolerances cite ``docs/TOLERANCE.md`` §4 (stress) and §5 (ratios).
"""
from __future__ import annotations

import dataclasses

import pytest

from struds.api import (
    ColumnStub,
    Constraints,
    DesignRequest,
    Loads,
    Material,
    Soil,
    design,
)


def _request(n: float, mx: float, my: float) -> DesignRequest:
    return DesignRequest(
        column=ColumnStub(bx=230.0, by=300.0, cover_mm=50.0),
        loads=Loads(N=n, Mx=mx, My=my),
        soil=Soil(sbc_kpa=250.0, gamma_soil=18.0),
        material=Material(fck=25.0, fy=415.0),
        constraints=Constraints(position="interior", outer_overhang_mm=50.0,
                                max_iterations=200),
    )


def _design(n: float, mx: float, my: float) -> object:
    req = DesignRequest(
        column=ColumnStub(bx=230.0, by=300.0, cover_mm=50.0),
        loads=Loads(N=n, Mx=mx, My=my),
        soil=Soil(sbc_kpa=250.0, gamma_soil=18.0),
        material=Material(fck=25.0, fy=415.0),
        constraints=Constraints(position="interior", outer_overhang_mm=50.0,
                                max_iterations=200),
    )
    return design(req)


def test_verdicts_agree_with_their_own_ratios():
    res = _design(694.227, 10.995, 8.721)
    s = res.shear
    if s.one_way_ok:
        assert s.v_rd_one_way >= s.v_ed_one_way - 1e-9  # §5 ratios
    else:
        assert s.v_rd_one_way < s.v_ed_one_way  # §5 ratios
    if s.punching_ok:
        assert s.v_rd_punch >= s.v_ed_punch - 1e-6  # §4 stress scale
    else:
        assert s.v_rd_punch < s.v_ed_punch


def test_capacity_fields_are_positive():
    res = _design(694.227, 10.995, 8.721)
    s = res.shear
    assert s.v_rd_one_way > 0.0
    assert s.v_rd_punch > 0.0


def test_deeper_pad_raises_punching_capacity_or_keeps_it():
    res = _design(694.227, 10.995, 8.721)
    base = _request(694.227, 10.995, 8.721)
    deeper = dataclasses.replace(base, start_D=res.D + 150.0)
    other = design(deeper)
    assert other.shear.v_rd_punch >= res.shear.v_rd_punch - 1e-6  # §4 stress
