"""Tests for design-projects/rajat-villa/jinalaya/review_design.py (Section 3 decision object + flag).

Cross-check is exercised against the real parsed report only when it is present;
the review spine's outputs are redirected to a temp dir so the repo stays clean.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for p in (str(JIN), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import review_design as rd  # noqa: E402
import design_review as dr  # noqa: E402

ASSESSMENT = JIN / "DESIGN_REPORT_01.assessment.json"
SCHEMA = JIN / "REVIEW_DECISION_SCHEMA.json"


@pytest.fixture
def clean_base(tmp_path, monkeypatch):
    monkeypatch.setattr(dr, "BASE", tmp_path)
    monkeypatch.setattr(rd, "BASE", tmp_path)
    return tmp_path


def test_decision_object_has_required_keys(clean_base):
    if not ASSESSMENT.exists():
        pytest.skip("submitted assessment not present")
    r = rd.review(assessment=str(ASSESSMENT))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert set(schema["required"]) <= set(r)
    # the submitted design has FAIL columns -> not OK
    assert r["design_ok"] is False
    assert r["status"] in {"NOT OK", "CONDITIONAL"}
    assert r["reasons"]
    assert (clean_base / "review_decision.json").exists()


def test_recommended_revisions_shape(clean_base):
    if not ASSESSMENT.exists():
        pytest.skip("submitted assessment not present")
    r = rd.review(assessment=str(ASSESSMENT))
    for rev in r["recommended_revisions"]:
        assert rev["kind"] == "member"
        assert isinstance(rev["member"], int)
        assert len(rev["was"]) == 2 and len(rev["now"]) == 2


def test_flag_disables_review_engine(clean_base, monkeypatch):
    if not ASSESSMENT.exists():
        pytest.skip("submitted assessment not present")
    monkeypatch.setenv(rd.ENABLE_FLAG, "0")
    with pytest.raises(RuntimeError):
        rd.review(assessment=str(ASSESSMENT))
