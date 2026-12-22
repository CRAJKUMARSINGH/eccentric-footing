"""G3 migration: canonical twin of struds-design-automation/tests/unit/test_grouping.py."""
from __future__ import annotations

import json
from pathlib import Path

from struds.column_symmetry import group_columns
from struds.grouping import review_groups
from struds.ir import Beam, Column
from struds.parser import parse

EXAMPLE = Path(__file__).resolve().parents[1] / "struds-design-automation" / "examples" / "Rajat Villa Column Grouping"


def test_rajat_mirror_groups_require_matching_sections_and_loads():
    if not EXAMPLE.is_dir():
        import pytest
        pytest.skip("packaged example directory not present")
    evidence = json.loads((EXAMPLE / "Column loads.json").read_text(encoding="utf-8"))
    reported = parse((EXAMPLE / "Reported sections.txt").read_text(encoding="utf-8"))
    rationalized = parse((EXAMPLE / "Kiro rationalized sections.txt").read_text(encoding="utf-8"))
    original = group_columns(reported, evidence)
    revised = group_columns(rationalized, evidence)
    assert original["moment_basis"] == "magnitudes"
    assert [row["members"] for row in original["groups"]] == [
        ["C1", "C3"], ["C2"], ["C4", "C5"], ["C6"], ["C7"], ["C8", "C10"], ["C9"],
    ]
    assert ["C6", "C7"] in [row["members"] for row in revised["groups"]]
    assert ["C2", "C9"] in [row["members"] for row in revised["rejected_mirror_pairs"]]


def test_signed_mirror_flips_moment_around_z_for_x_reflection():
    points = [(-2, 0), (2, 0), (-1, 3), (1, 3)]
    columns = [Column(mark=f"C{i}", line=i, b=400, d=450) for i in range(1, 5)]
    rows = {
        c.mark: dict(x_mm=x, z_mm=z, condition="same support class",
                     cases={"A": dict(p_kn=200, mx_knm=25, mz_knm=10 if x > 0 else -10)})
        for c, (x, z) in zip(columns, points)
    }
    data = {"source": "synthetic signed case", "moment_basis": "signed", "columns": rows}
    report = group_columns(columns, data)
    assert [row["members"] for row in report["groups"]] == [["C1", "C2"], ["C3", "C4"]]
    assert report["levels"][0]["valid_transforms"] == ["unchanged", "mirror X"]
    rows["C2"]["cases"]["A"]["mz_knm"] = -10
    assert ["C1", "C2"] in [row["members"] for row in group_columns(columns, data)["rejected_mirror_pairs"]]


def test_generic_groups_suggest_ids_split_declared_mismatches_and_show_governing_check():
    beams = [Beam(mark="B1", line=1, b=300, d=500, group="BG-1"),
             Beam(mark="B2", line=2, b=300, d=500, group="BG-1"),
             Beam(mark="B3", line=3, b=300, d=600, group="BG-1"),
             Beam(mark="B4", line=4, b=300, d=500)]
    evidence = {"source": "reviewed trial", "members": {
        mark: {"condition": "internal span", "detail": "D1", "checks": {
            "flexure": {"utilization": utilization, "case": "ULS1"},
        }} for mark, utilization in {"B1": 0.7, "B2": 1.05, "B3": 0.5}.items()
    }}
    report = review_groups(beams, evidence)
    assert report["conflicting_declarations"] == ["BG-1"]
    first, second, unassigned = report["groups"]
    assert first["split_on"] == ["section_mm"]
    assert first["failed_checks"] == ["flexure"]
    assert first["governing"]["flexure"]["member"] == "B2"
    assert second["result"] == "passes_submitted_checks_only"
    assert unassigned["group"] == "BG-2"
