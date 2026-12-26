"""Contact-status matrix: every ``ContactStatus`` member is accounted for."""
from __future__ import annotations

import json
from pathlib import Path

from struds.api import ContactStatus

FIXTURE_DIR = Path(__file__).parent / "golden" / "footing"
MATRIX = FIXTURE_DIR / "_status_matrix.json"


def _fixture_statuses() -> set[str]:
    statuses = set()
    for path in sorted(FIXTURE_DIR.glob("rajat_fg*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        exp = data.get("expected", {})
        if "status" in exp:
            statuses.add(exp["status"])
    return statuses


def test_matrix_covers_every_enum_member():
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    members = {m.name for m in ContactStatus}
    assert set(matrix) == members, (
        f"matrix {sorted(matrix)} != members {sorted(members)}")


def test_matrix_rows_are_truthful_about_pinning():
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    pinned = {name for name, row in matrix.items() if row.get("pinned_by")}
    assert pinned <= _fixture_statuses(), (
        f"matrix claims pinning for statuses no fixture carries: "
        f"{sorted(pinned - _fixture_statuses())}")
    for name, row in matrix.items():
        assert row.get("note"), f"{name}: every un-pinned member needs a reason"


def test_fixture_statuses_are_enum_members():
    statuses = _fixture_statuses()
    assert statuses, "no footing fixture carries a status field"
    assert statuses <= {m.name for m in ContactStatus}
