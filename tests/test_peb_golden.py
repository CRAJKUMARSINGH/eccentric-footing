"""Golden fixtures for the PEB sample portfolio.

Locks the schema, STAAD deck contract, hold register and optimizer screening
results for the 15 illustrative samples in ``peb/samples/``.  These tests run
in dry-run mode (no STAAD licence required) and assert that every sample still
produces a passing simplified candidate while the engineering holds remain
open until STAAD verification, soil data and engineer sign-off are supplied.
"""
from __future__ import annotations

import pytest

from peb.bridge import check_std
from peb.checks import evaluate_holds
from peb.generator import build_std, build_summary
from peb.optimize import optimize
from peb.samples import SPECS, build_inputs
from peb.schema import validate

# Golden values captured 2026-12-25 from the dry-run screening engine.
# Tolerances absorb rounding in the optimizer ranking; geometry and section
# choices must match exactly.
GOLDEN = {
    "s01_warehouse": {
        "span": 30, "length": 60.0, "column": "ISMB500", "rafter": "BU700",
        "haunch": 1.5, "bay": 7.5, "kg": 43190.9, "util": 0.986, "passed": True,
    },
    "s02_factory_eot": {
        "span": 24, "length": 60.0, "column": "ISMB500", "rafter": "BU700",
        "haunch": 1.25, "bay": 7.5, "kg": 38124.4, "util": 0.939, "passed": True,
    },
    "s03_cold_storage": {
        "span": 20, "length": 45.0, "column": "ISMB500", "rafter": "ISMB450",
        "haunch": 1.5, "bay": 7.5, "kg": 20837.2, "util": 0.987, "passed": True,
    },
    "s04_workshop": {
        "span": 18, "length": 32.0, "column": "ISMB500", "rafter": "ISMB450",
        "haunch": 1.25, "bay": 8.0, "kg": 13084.0, "util": 0.777, "passed": True,
    },
    "s05_showroom": {
        "span": 15, "length": 30.0, "column": "ISMB500", "rafter": "ISMB400",
        "haunch": 1.25, "bay": 7.5, "kg": 10170.3, "util": 0.845, "passed": True,
    },
    "s06_logistics_hub": {
        "span": 36, "length": 80.0, "column": "BU900", "rafter": "BU800",
        "haunch": 1.5, "bay": 8.0, "kg": 73617.5, "util": 0.955, "passed": True,
    },
    "s07_agro_shed": {
        "span": 16, "length": 40.0, "column": "ISMB500", "rafter": "ISMB400",
        "haunch": 1.25, "bay": 8.0, "kg": 12592.6, "util": 0.829, "passed": True,
    },
    "s08_sports_hall": {
        "span": 40, "length": 45.0, "column": "BU900", "rafter": "BU1000",
        "haunch": 1.5, "bay": 7.5, "kg": 57495.6, "util": 0.955, "passed": True,
    },
    "s09_hangar": {
        "span": 40, "length": 30.0, "column": "BU1000", "rafter": "BU900",
        "haunch": 1.5, "bay": 6.0, "kg": 48436.1, "util": 0.969, "passed": True,
    },
    "s10_godown": {
        "span": 12, "length": 60.0, "column": "ISMB500", "rafter": "ISMB350",
        "haunch": 1.0, "bay": 7.5, "kg": 13774.0, "util": 0.589, "passed": True,
    },
    "s11_steel_fabrication": {
        "span": 28, "length": 45.0, "column": "BU700", "rafter": "BU700",
        "haunch": 1.25, "bay": 7.5, "kg": 36517.8, "util": 0.951, "passed": True,
    },
    "s12_coastal_warehouse": {
        "span": 32, "length": 60.0, "column": "BU700", "rafter": "BU700",
        "haunch": 1.5, "bay": 7.5, "kg": 49758.6, "util": 0.905, "passed": True,
    },
    "s13_pharma_plant": {
        "span": 24, "length": 45.0, "column": "ISMB500", "rafter": "BU700",
        "haunch": 1.25, "bay": 7.5, "kg": 28411.3, "util": 0.923, "passed": True,
    },
    "s14_cement_packing": {
        "span": 26, "length": 52.5, "column": "BU700", "rafter": "BU700",
        "haunch": 1.0, "bay": 7.5, "kg": 37709.9, "util": 0.86, "passed": True,
    },
    "s15_textile_mill": {
        "span": 22, "length": 52.5, "column": "ISMB500", "rafter": "ISMB450",
        "haunch": 1.5, "bay": 7.5, "kg": 22224.1, "util": 0.986, "passed": True,
    },
}

EXPECTED_OPEN_HOLDS = {
    "staad_verification",
    "code_checks",
    "connection_checks",
    "anchor_layout",
    "soil_foundation",
}


def _clean_input(d: dict) -> dict:
    return {k: v for k, v in d.items() if k not in ("_note", "title", "location")}


@pytest.mark.parametrize("sample_id", [s[0] for s in SPECS])
def test_peb_golden(sample_id: str):
    sample = next(d for k, _, d in build_inputs() if k == sample_id)
    p = validate(_clean_input(sample))
    golden = GOLDEN[sample_id]

    # Geometry / schema contract
    assert p.span == golden["span"]
    assert p.eave_height == pytest.approx(sample["eave_height"])

    # STAAD deck contract
    std_text = build_std(p)
    assert check_std(std_text) == []
    assert "STAAD" in std_text

    # Summary sanity
    summary = build_summary(p)
    assert p.name == sample_id
    assert summary["input"]["name"] == sample_id

    # Optimizer screening result
    res = optimize(p)
    best = res["best"]
    assert best["building_length_m"] == pytest.approx(golden["length"])
    assert best["column"] == golden["column"]
    assert best["rafter"] == golden["rafter"]
    assert best["haunch_factor"] == pytest.approx(golden["haunch"])
    assert best["bay_spacing"] == pytest.approx(golden["bay"])
    assert best["steel_kg"] == pytest.approx(golden["kg"], abs=1.0)
    assert best["utilization"] == pytest.approx(golden["util"], abs=0.01)
    assert best["passed"] is golden["passed"]

    # Hold register: dry-run must remain SCREENING-ONLY with the expected holds open
    reg = evaluate_holds(p, None)
    assert reg["issue_status"] == "SCREENING-ONLY"
    assert set(reg["open_holds"]) == EXPECTED_OPEN_HOLDS
    assert not reg["signed_off"]
