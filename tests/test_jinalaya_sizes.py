"""Report -> sizes/findings join."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                     / "design-projects" / "rajat-villa" / "jinalaya"))
import jinalaya_sizes as sizes_mod  # noqa: E402

REPORT = {"columns": [
    {"member": "44", "b_mm": 230.0, "d_mm": 450.0, "steel_pct": 0.37, "cover_mm": 25.0},
    {"member": "38", "b_mm": 230.0, "d_mm": 380.0, "steel_pct": 1.9, "cover_mm": 25.0},
], "beams": [], "model": {}, "reactions": [], "source": "x.pdf"}

ASSESS = {"findings": [
    {"severity": "FAIL", "member": "44", "kind": "column",
     "issue": "interaction ratio 1.12 > 1.0", "correction": "upsize"},
    {"severity": "WARN", "member": "38", "kind": "column",
     "issue": "steel below min", "correction": "provide min"},
]}


def test_only_fail_columns_are_extracted():
    sizes, beams, fail = sizes_mod.extract(REPORT, ASSESS)
    assert list(sizes) == ["44"]
    assert sizes["44"]["b_mm"] == 230.0
    assert fail == {"44": "interaction ratio 1.12 > 1.0"}


BEAM_REPORT = {"columns": [], "model": {}, "reactions": [], "source": "x.pdf",
               "beams": [
                   {"member": "7", "b_mm": 230.0, "d_mm": 450.0, "cover_mm": 25.0},
                   {"member": "8", "b_mm": 230.0, "d_mm": 450.0, "cover_mm": 40.0}]}


def test_under_cover_beams_are_recorded_and_compliant_ones_are_not():
    sizes, beams, _ = sizes_mod.extract(BEAM_REPORT, {"findings": []})
    assert sizes == {}
    assert list(beams) == ["7"]
    assert beams["7"]["cover_mm"] == 25.0
