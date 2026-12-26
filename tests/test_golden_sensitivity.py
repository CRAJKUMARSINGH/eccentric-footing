"""The goldens must bite: perturbing a case must move the captured numbers."""
from __future__ import annotations

import json
import dataclasses
from pathlib import Path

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

FIXTURE_DIR = Path(__file__).parent / "golden" / "footing"


def _request(data: dict, *, load_factor: float = 1.0) -> DesignRequest:
    r = data["request"]
    loads = Loads(**r["loads"])
    loads = dataclasses.replace(
        loads, N=loads.N * load_factor, Mx=loads.Mx * load_factor,
        My=loads.My * load_factor)
    return DesignRequest(
        column=ColumnStub(**r["column"]),
        loads=loads,
        soil=Soil(**r["soil"]),
        material=Material(**r.get("material", {})),
        constraints=Constraints(**r["constraints"]),
    )


def _first_passing_fixture() -> tuple[str, dict]:
    for path in sorted(FIXTURE_DIR.glob("rajat_fg*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if "raises" not in data["expected"]:
            return path.stem, data
    pytest.fail("no passing fixture to perturb")


def test_heavier_load_moves_the_captured_geometry():
    stem, data = _first_passing_fixture()
    base = design(_request(data))
    heavy = design(_request(data, load_factor=1.25))
    assert (heavy.L, heavy.B) >= (base.L, base.B), (
        f"{stem}: 25% more load must not shrink the pad "
        f"({base.L}x{base.B} -> {heavy.L}x{heavy.B})")
    assert (heavy.L, heavy.B) != (base.L, base.B) or heavy.D != base.D, (
        f"{stem}: perturbation changed nothing")


def test_softer_soil_shrinks_or_keeps_the_pad():
    stem, data = _first_passing_fixture()
    base = design(_request(data))
    req = _request(data)
    req = dataclasses.replace(
        req, soil=dataclasses.replace(req.soil, sbc_kpa=req.soil.sbc_kpa * 2.0))
    soft = design(req)
    assert (soft.L, soft.B) <= (base.L, base.B), (
        f"{stem}: doubling SBC must not grow the pad")


def test_a_boundary_row_raises_instead_of_passing_silently():
    for path in sorted(FIXTURE_DIR.glob("rajat_fg*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if "raises" in data["expected"]:
            from struds.errors import CodeViolation
            with pytest.raises(CodeViolation):
                design(_request(data))
            return
    pytest.fail("no raising fixture present — boundary rows must stay pinned")
