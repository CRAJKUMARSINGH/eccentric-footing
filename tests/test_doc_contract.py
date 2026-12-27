"""Doc contract: docs must not drift from code enums and tables.

Guards:
- docs/PRODUCT.md failure-code table == struds_preflight.Code names/values.
- Every non-OK code has a REMEDIATION entry.
- docs/PIPELINE_STATE.md names every phase and resume rule R1..R6.
- docs/EXIT_CODES.json must not exist (retired; PRODUCT.md is canonical).
- AUTOMATION_FAILURE_REGISTER.md machine table has all required columns.
"""
from __future__ import annotations

import re  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import afr_migrate  # noqa: E402

import pipeline_state as ps  # noqa: E402
import struds_preflight as pf  # noqa: E402

pytestmark = pytest.mark.offline


def _code_table(text: str) -> dict[int, str]:
    out = {}
    for m in re.finditer(r"^\|\s*(\d+)\s*\|\s*`?([A-Z_]+)`?\s*\|", text, re.M):
        out[int(m.group(1))] = m.group(2)
    return out


def test_product_codes_match_enum():
    text = (ROOT / "docs" / "PRODUCT.md").read_text(encoding="utf-8")
    table = _code_table(text)
    for code in pf.Code:
        assert table.get(int(code)) == code.name, (
            f"PRODUCT.md missing/mismatched code {code.name}")


def test_every_non_ok_code_has_remediation():
    for code in pf.Code:
        if code is pf.Code.OK:
            continue
        assert code in pf.REMEDIATION, f"no remediation for {code.name}"
        assert pf.REMEDIATION[code].strip()


def test_pipeline_state_doc_covers_phases_and_rules():
    text = (ROOT / "docs" / "PIPELINE_STATE.md").read_text(encoding="utf-8")
    for phase in ps.PHASES:
        assert phase in text, f"{phase} missing from PIPELINE_STATE.md"
    for rule in ("R1", "R2", "R3", "R4", "R5", "R6"):
        assert rule in text, f"{rule} missing from PIPELINE_STATE.md"
    assert str(ps.MAX_ATTEMPTS) in text


def test_exit_codes_json_retired():
    assert not (ROOT / "docs" / "EXIT_CODES.json").exists()


def test_afr_register_columns():
    assert afr_migrate.ensure_columns() is True
    header_lines = [
        line for line in (ROOT / "AUTOMATION_FAILURE_REGISTER.md")
        .read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("|") and "ID" in line and "Scenario" in line
    ]
    assert header_lines, "machine table header not found"
    for col in afr_migrate.REQUIRED_COLUMNS:
        assert col in header_lines[0]


def test_phases_enum_matches_doc_order():
    text = (ROOT / "docs" / "PIPELINE_STATE.md").read_text(encoding="utf-8")
    idx = [text.find(p) for p in ps.PHASES]
    assert all(i >= 0 for i in idx)
    assert idx == sorted(idx)
