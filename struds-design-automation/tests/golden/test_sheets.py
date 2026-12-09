"""Golden render tests. Update with STRUDS_GOLDEN=update."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from struds.binder.registry import Registry, SheetRecord
from struds.draw.dispatch import render_all
from tests.golden import harness
from tests.golden.model import fixture_model

GOLDEN = Path(__file__).parent / "expected"
MODE = os.environ.get("STRUDS_GOLDEN", "compare")

CASES = [
    ("COL_SCHEDULE", "ALL"),
    ("BEAM_SCHEDULE", "ALL"),
    ("SLAB_SCHEDULE", "ALL"),
    ("FOOTING_SCHEDULE", "ALL"),
    ("BBS_SUMMARY", "ALL"),
    ("COL_PLAN", "ALL"),
    ("BEAM_PLAN", "ALL"),
    ("SLAB_PLAN", "ALL"),
    ("FOOTING_PLAN", "ALL"),
    ("COL_SECTION", "ALL"),
    ("BEAM_SECTION", "ALL"),
    ("SLAB_SECTION", "ALL"),
    ("FOOTING_SECTION", "ALL"),
    ("COL_DETAIL", "ALL"),
    ("GEN_NOTES", "ALL"),
    ("DESIGN_BASIS", "ALL"),
]


@pytest.mark.golden
@pytest.mark.parametrize("kind,scope", CASES)
def test_sheet_matches_golden(kind, scope, tmp_path):
    reg = Registry()
    reg.add(SheetRecord(kind, scope, "P-1042", ("A",), "1:100", 0, "R3", ""))
    out = render_all(reg, fixture_model(), tmp_path)[0]
    expected = GOLDEN / f"{kind}.pdf"

    if MODE == "update" or not expected.exists():
        harness.accept(expected, out)
        pytest.skip("golden written")

    res = harness.compare(expected, out)
    assert res.ok, f"{kind}\n{res.text()}"