"""API contract tests — freeze the public ``struds.api`` surface.

Week-1 gate from the hardening roadmap: the typed boundary must be
frozen, fully populated and versioned.  Any field rename or type change
here must be deliberate (bump ``API_VERSION``).
"""
from __future__ import annotations

import dataclasses
import numbers

import pytest

import struds.api as api
from struds.api import (
    API_VERSION,
    ColumnStub,
    Constraints,
    ContactStatus,
    DesignRequest,
    DesignResult,
    Loads,
    Material,
    PressureResult,
    Reinforcement,
    ShearResult,
    Soil,
    bearing_pressure,
    check,
    design,
)


def _request(**overrides) -> DesignRequest:
    # Feasible interior pad (RAJAT FG2 basis): converges well inside caps.
    base = dict(
        column=ColumnStub(bx=230.0, by=300.0, cover_mm=50.0),
        loads=Loads(N=694.227, Mx=10.995, My=8.721),
        soil=Soil(sbc_kpa=250.0, gamma_soil=18.0),
        material=Material(fck=25.0, fy=415.0),
        constraints=Constraints(
            position="interior",
            outer_overhang_mm=50.0,
            max_depth_mm=750.0,
            max_plan_mm=6000.0,
            max_iterations=200,
        ),
    )
    base.update(overrides)
    return DesignRequest(**base)


# ---------------------------------------------------------------------------
# Surface
# ---------------------------------------------------------------------------

def test_api_version_is_pair():
    assert API_VERSION == (1, 0)


def test_all_exports_present():
    for name in api.__all__:
        assert hasattr(api, name), f"struds.api.{name} missing"
    # solver aliases must be callable
    assert callable(api.design) and callable(api.check)
    assert callable(api.bearing_pressure)


def test_public_types_are_frozen_dataclasses():
    for cls in (DesignRequest, DesignResult, ColumnStub, Loads, Soil,
                Material, Constraints, PressureResult, ShearResult,
                Reinforcement):
        assert dataclasses.is_dataclass(cls), cls
        params = cls.__dataclass_params__
        assert params.frozen, f"{cls.__name__} must be frozen"


def test_frozen_request_rejects_mutation():
    req = _request()
    with pytest.raises(dataclasses.FrozenInstanceError):
        req.loads = Loads(N=1.0)  # type: ignore[misc]


def test_frozen_result_rejects_mutation():
    res = design(_request())
    with pytest.raises(dataclasses.FrozenInstanceError):
        res.L = 1.0  # type: ignore[misc]


# ---------------------------------------------------------------------------
# design() result completeness
# ---------------------------------------------------------------------------

def test_design_result_has_every_field():
    res = design(_request())
    assert isinstance(res, DesignResult)
    # geometry
    for f in ("L", "B", "D", "d_eff"):
        assert isinstance(getattr(res, f), numbers.Real), f
    # nested typed results
    assert isinstance(res.pressure, PressureResult)
    assert isinstance(res.shear, ShearResult)
    assert isinstance(res.rebar, Reinforcement)
    # meta
    assert isinstance(res.iterations, int) and res.iterations >= 1
    assert isinstance(res.single_pad_ok, bool)
    assert isinstance(res.strap_recommended, bool)
    assert isinstance(res.warnings, tuple)
    assert isinstance(res.raw, dict) and res.raw


def test_design_result_pressure_fields_typed():
    res = design(_request())
    p = res.pressure
    for f in ("q_max_kpa", "q_min_kpa", "contact_fraction",
              "e_x_mm", "e_y_mm"):
        assert isinstance(getattr(p, f), numbers.Real), f
    assert isinstance(p.status, ContactStatus)


def test_design_result_shear_and_rebar_fields_typed():
    res = design(_request())
    s = res.shear
    for f in ("one_way_ok", "punching_ok"):
        assert isinstance(getattr(s, f), bool), f
    for f in ("v_ed_one_way", "v_rd_one_way", "v_ed_punch", "v_rd_punch"):
        assert isinstance(getattr(s, f), numbers.Real), f
    r = res.rebar
    for f in ("As_x_mm2", "As_y_mm2", "As_top_x_mm2", "As_top_y_mm2"):
        assert isinstance(getattr(r, f), numbers.Real), f
    assert isinstance(r.bar_suggestion, str)


def test_design_is_deterministic():
    req = _request()
    a = design(req)
    b = design(req)
    assert (a.L, a.B, a.D) == (b.L, b.B, b.D)
    assert a.pressure.q_max_kpa == pytest.approx(b.pressure.q_max_kpa)


def test_check_matches_design_at_same_geometry():
    req = _request()
    sized = design(req)
    single = check(req, sized.L, sized.B, sized.D)
    # check() returns DesignResult for the stated geometry; feasible flag
    # agrees with the sized design's verdict.
    assert single.single_pad_ok == sized.single_pad_ok


def test_bearing_pressure_returns_pressure_result():
    p = bearing_pressure(2.5, 2.5, 1500.0, 10.0, 8.0)
    assert isinstance(p, PressureResult)
    assert isinstance(p.q_max_kpa, float)
    assert isinstance(p.status, ContactStatus)
