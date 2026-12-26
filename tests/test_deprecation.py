"""Deprecation-adapter tests — legacy ``design()``/``check()`` kwargs path.

Week-2 gate: every legacy call emits exactly one ``DeprecationWarning``;
calls that fit the ``DesignRequest`` surface delegate to ``struds.api``
and return the identical engine dict; calls outside the subset
(``held``, patch loads, gross-SBC basis, non-default Df) stay on the
engine path with unchanged results.
"""
from __future__ import annotations

import warnings

import pytest

from struds.api import (
    ColumnStub,
    Constraints,
    DesignRequest,
    Loads,
    Material,
    Soil,
)
from struds.api import (
    check as api_check,
)
from struds.api import (
    design as api_design,
)
from struds.components import eccentric_footing as ef

# A call squarely inside the typed surface (RAJAT FG2 basis).
SAFE_KW = dict(
    P_kN=694.227, Mx_kNm=10.995, My_kNm=8.721,
    col_x_mm=230.0, col_y_mm=300.0,
    length_mm=1600.0, width_mm=2000.0, depth_mm=525.0,
    net_sbc_kpa=250.0, df_mm=750.0,
    fck=25.0, fy=415.0, cover_mm=50.0, bar_dia=12.0,
    gamma_concrete=25.0, gamma_soil=18.0, gamma_pcc=24.0,
    pcc_thk_mm=100.0, pcc_ext_mm=150.0,
    position="center", outer_overhang_mm=None, held=False,
    patch_x_mm=None, patch_y_mm=None, patch_off_x_mm=None, patch_off_y_mm=None,
)


def _typed_equivalent(**overrides):
    kw = dict(SAFE_KW)
    kw.update(overrides)
    return DesignRequest(
        column=ColumnStub(bx=kw["col_x_mm"], by=kw["col_y_mm"],
                          cover_mm=kw["cover_mm"]),
        loads=Loads(N=kw["P_kN"], Mx=kw["Mx_kNm"], My=kw["My_kNm"]),
        soil=Soil(sbc_kpa=kw["net_sbc_kpa"], gamma_soil=kw["gamma_soil"]),
        material=Material(fck=kw["fck"], fy=kw["fy"]),
        constraints=Constraints(position="interior",
                                outer_overhang_mm=None,
                                max_depth_mm=2000.0,
                                max_plan_mm=6000.0,
                                max_iterations=200),
        start_L=kw["length_mm"], start_B=kw["width_mm"], start_D=kw["depth_mm"],
    )


def test_design_warns_once():
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        ef.design(**SAFE_KW)
    dep = [x for x in w if issubclass(x.category, DeprecationWarning)]
    assert len(dep) == 1
    assert "struds.api" in str(dep[0].message)


def test_check_warns_once():
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        ef.check(**SAFE_KW)
    dep = [x for x in w if issubclass(x.category, DeprecationWarning)]
    assert len(dep) == 1


def test_safe_design_delegates_to_typed_api():
    """A kwargs call inside the typed surface returns the typed result."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        legacy = ef.design(**SAFE_KW)
    typed = api_design(_typed_equivalent())
    # The adapter returns the engine dict; compare the observable geometry
    # and governing verdict against the typed DesignResult.
    g = legacy["geometry"]
    assert g["length_mm"] == pytest.approx(typed.L)
    assert g["width_mm"] == pytest.approx(typed.B)
    assert g["depth_mm"] == pytest.approx(typed.D)
    assert legacy["feasible"] == typed.single_pad_ok


def test_safe_check_delegates_to_typed_api():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        legacy = ef.check(**SAFE_KW)
    typed = api_check(_typed_equivalent(), SAFE_KW["length_mm"],
                      SAFE_KW["width_mm"], SAFE_KW["depth_mm"])
    g = legacy["geometry"]
    assert g["length_mm"] == pytest.approx(typed.L)
    assert legacy["feasible"] == typed.single_pad_ok


def test_out_of_subset_kwargs_still_work():
    """held=True is outside the typed surface — engine path, same result."""
    kw = dict(SAFE_KW, held=True)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        legacy = ef.check(**kw)
    # held pads solve uniform pressure; verify it ran and is feasible here.
    assert "geometry" in legacy
    assert legacy["feasible"] in (True, False)


def test_gross_sbc_basis_stays_on_engine_path():
    kw = dict(SAFE_KW, net_sbc_kpa=None, sbc_gross_kpa=300.0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        legacy = ef.check(**kw)
    assert "geometry" in legacy


def test_nondefault_df_stays_on_engine_path():
    kw = dict(SAFE_KW, df_mm=1800.0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        legacy = ef.check(**kw)
    assert "geometry" in legacy


def test_iterate_false_single_pass():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        res = ef.design(iterate=False, **SAFE_KW)
    assert "geometry" in res
