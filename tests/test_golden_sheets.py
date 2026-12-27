"""G3 migration: canonical twin of struds-design-automation/tests/golden/test_sheets.py.

Golden render tests. Update with STRUDS_GOLDEN=update.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

from struds.binder.registry import Registry, SheetRecord
from struds.draw.dispatch import render_all

# Attempt to import the golden harness from the packaged tree.
_GOLDEN_DIR = Path(__file__).resolve().parent.parent / "struds-design-automation" / "tests" / "golden"
_HARNESS_OK = _GOLDEN_DIR.is_dir()

if _HARNESS_OK:
    import sys
    sys.path.insert(0, str(_GOLDEN_DIR.parent))
    try:
        from tests.golden import harness
        from tests.golden.model import fixture_model
    except ImportError:
        _HARNESS_OK = False

GOLDEN = _GOLDEN_DIR / "expected"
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
def test_sheet_matches_golden(kind, scope, tmp_path, monkeypatch):
    if not _HARNESS_OK:
        pytest.skip("golden harness not available in canonical tree")
    # The packaged goldens under struds-design-automation/tests/golden/expected
    # are rendered at STRUDS_DPI=72 (set by that package's conftest). Render at
    # the same DPI so this canonical twin compares like-for-like.
    monkeypatch.setenv("STRUDS_DPI", "72")
    reg = Registry()
    reg.add(SheetRecord(kind, scope, "P-1042", ("A",), "1:100", 0, "R3", ""))
    out = render_all(reg, fixture_model(), tmp_path)[0]
    expected = GOLDEN / f"{kind}.pdf"

    if MODE == "update" or not expected.exists():
        harness.accept(expected, out)
        pytest.skip("golden written")

    res = harness.compare(expected, out)
    assert res.ok, f"{kind}\n{res.text()}"
