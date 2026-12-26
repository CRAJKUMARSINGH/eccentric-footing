"""Qty at the boundary only: converts, rejects clashes, changes no numbers."""
from __future__ import annotations

import pytest

from struds.api import (
    ColumnStub,
    Constraints,
    DesignRequest,
    Loads,
    Material,
    Soil,
    design,
    from_qty,
)
from struds.units.qty import Qty, UnitError, kN, kNm, kPa, mm


def _constraints() -> Constraints:
    # Mirrors tests/test_api_contract.py: a feasible interior pad basis.
    return Constraints(
        position="interior",
        outer_overhang_mm=50.0,
        max_depth_mm=750.0,
        max_plan_mm=6000.0,
        max_iterations=200,
    )


def _request() -> DesignRequest:
    return DesignRequest(
        column=ColumnStub(bx=230.0, by=300.0, cover_mm=50.0),
        loads=Loads(N=694.227, Mx=10.995, My=8.721),
        soil=Soil(sbc_kpa=250.0, gamma_soil=18.0),
        material=Material(fck=25.0, fy=415.0),
        constraints=_constraints(),
    )


def _qty_request() -> DesignRequest:
    return from_qty(
        column=ColumnStub(bx=mm(230.0), by=mm(300.0), cover_mm=mm(50.0)),
        loads=Loads(N=kN(694.227), Mx=kNm(10.995), My=kNm(8.721)),
        soil=Soil(sbc_kpa=kPa(250.0), gamma_soil=18.0),
        material=Material(fck=25.0, fy=415.0),
        constraints=_constraints(),
    )


def test_from_qty_converts_to_the_declared_unit():
    req = _qty_request()
    assert req.column.bx == pytest.approx(230.0)
    assert req.column.cover_mm == pytest.approx(50.0)
    assert req.loads.N == pytest.approx(694.227)
    assert req.loads.Mx == pytest.approx(10.995)
    assert req.loads.My == pytest.approx(8.721)
    assert req.soil.sbc_kpa == pytest.approx(250.0)


def test_from_qty_mixes_floats_and_qty():
    req = from_qty(
        column=ColumnStub(bx=230.0, by=Qty(0.45, "m")),
        loads=Loads(N=kN(694.227), My=kNm(8.721)),
        soil=Soil(sbc_kpa=250.0),
        constraints=Constraints(outer_overhang_mm=mm(50.0)),
    )
    assert req.column.by == pytest.approx(450.0)
    assert req.loads.My == pytest.approx(8.721)
    assert req.constraints.outer_overhang_mm == pytest.approx(50.0)


def test_dimension_clash_raises_unit_error():
    with pytest.raises(UnitError):
        from_qty(
            column=ColumnStub(bx=230.0, by=300.0),
            loads=Loads(N=kNm(5.0)),
            soil=Soil(sbc_kpa=250.0),
        )


def test_qty_on_a_field_without_a_unit_declaration_is_rejected():
    # gamma_soil is kN/m^3 — a dimension Qty cannot express, so a Qty here is
    # refused rather than silently coerced.
    with pytest.raises(UnitError):
        from_qty(
            column=ColumnStub(bx=230.0, by=300.0),
            loads=Loads(N=694.227),
            soil=Soil(sbc_kpa=250.0, gamma_soil=kN(1)),
        )


def test_unknown_field_is_rejected():
    with pytest.raises(TypeError):
        from_qty(span_m=3.0)


def test_missing_required_section_is_rejected():
    with pytest.raises(TypeError):
        from_qty(loads=Loads(N=694.227))


def test_wrong_section_type_is_rejected():
    with pytest.raises(TypeError):
        from_qty(column=Loads(N=1.0), loads=Loads(N=694.227),
                 soil=Soil(sbc_kpa=250.0))


def test_from_qty_designs_identically_to_floats():
    a = design(_request())
    b = design(_qty_request())
    assert (a.L, a.B, a.D) == (b.L, b.B, b.D)
    assert a.pressure.q_max_kpa == pytest.approx(b.pressure.q_max_kpa)
    assert a.pressure.status == b.pressure.status


def test_qty_is_absent_from_every_api_signature():
    """U2 in miniature: the API's own annotations never mention Qty."""
    import inspect

    import struds.api as api

    for name, fn in vars(api).items():
        if not callable(fn) or name.startswith("__"):
            continue
        try:
            sig = inspect.signature(fn)
        except (TypeError, ValueError):
            continue
        for param in sig.parameters.values():
            assert "Qty" not in str(param.annotation), f"{name}.{param.name}"


def test_qty_is_reachable_through_the_types_module_only():
    import struds.api.types as t

    assert t.Qty is not None
