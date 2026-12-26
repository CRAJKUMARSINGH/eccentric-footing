"""Golden fixtures for RAJAT VILLA eccentric pad footings.

Loads JSON fixtures from ``tests/golden/footing/`` and verifies the public
``struds.api`` surface against the captured geometry, pressure and contact
status.  Boundary edge pads are expected to raise ``CodeViolation`` because a
single isolated pad cannot satisfy bearing at the project SBC.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from struds.api import (
    ColumnStub,
    Constraints,
    ContactStatus,
    DesignRequest,
    Loads,
    Material,
    Soil,
    design,
)
from struds.errors import CodeViolation

FIXTURE_DIR = Path(__file__).parent / "golden" / "footing"


def _load_fixture(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _build_request(data: dict) -> DesignRequest:
    r = data["request"]
    return DesignRequest(
        column=ColumnStub(**r["column"]),
        loads=Loads(**r["loads"]),
        soil=Soil(**r["soil"]),
        material=Material(**r.get("material", {})),
        constraints=Constraints(**r["constraints"]),
    )


@pytest.mark.parametrize(
    "fixture_path",
    [p for p in sorted(FIXTURE_DIR.glob("*.json")) if not p.name.startswith("_")],
    ids=lambda p: p.stem,
)
def test_footing_golden(fixture_path: Path):
    data = _load_fixture(fixture_path)
    req = _build_request(data)
    expected = data["expected"]

    if expected.get("raises") == "CodeViolation":
        with pytest.raises(CodeViolation) as exc_info:
            design(req)
        assert exc_info.value.field == expected["governing_field"], (
            f"{data['id']}: expected governing field "
            f"{expected['governing_field']!r}, got {exc_info.value.field!r}"
        )
        assert hasattr(exc_info.value, "result")
        return

    result = design(req)
    tol = expected.get("tolerance", {})

    assert result.single_pad_ok is expected["single_pad_ok"]
    assert result.strap_recommended is expected["strap_recommended"]
    assert result.L == pytest.approx(expected["L"], abs=tol.get("L_mm", 50))
    assert result.B == pytest.approx(expected["B"], abs=tol.get("B_mm", 50))
    assert result.D == pytest.approx(expected["D"], abs=tol.get("D_mm", 50))
    assert result.pressure.q_max_kpa == pytest.approx(
        expected["q_max_kpa"], abs=tol.get("q_kpa", 5)
    )
    assert result.pressure.q_min_kpa == pytest.approx(
        expected["q_min_kpa"], abs=tol.get("q_kpa", 5)
    )
    assert result.pressure.contact_fraction == pytest.approx(
        expected["contact_fraction"], abs=0.001
    )
    assert result.pressure.status == ContactStatus[expected["status"]]
