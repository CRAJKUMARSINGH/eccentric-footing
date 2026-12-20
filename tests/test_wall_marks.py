"""Candidate clustering from deck blocks."""
import json

import wall_marks as wm

DECK = """ELEMENT INCIDENCES
1 1 2 3 4;
2 2 5 6 3;
3 3 6 7 4;
9 20 21 22 23;

ELEMENT PROPERTY CONCRETE
1 TO 3 TH 0.200

MEMBER INCIDENCES
11 1 2;
12 2 3;
13 3 4;
14 4 5;

MEMBER PROPERTY CONCRETE
11 TO 14 PRI 0.200 0.700
"""


def test_contiguous_elements_score_high():
    marks = wm.propose(DECK, "elements", 2, 40)
    assert marks["W-01"]["confidence"] == "high"
    assert marks["W-01"]["members"] == [1, 2, 3]


def test_slender_and_contiguous_members_score_high():
    marks = wm.propose(DECK, "members", 2, 40)
    assert any(d["confidence"] == "high" for d in marks.values())


def test_singleton_runs_are_dropped_by_min_size():
    assert all(len(d["members"]) >= 2 for d in wm.propose(DECK, "both", 2, 40).values())


def test_review_lists_the_reason():
    text = wm.to_review(wm.propose(DECK, "members", 2, 40))
    assert "| Confidence |" in text and "slender" in text


def test_review_accepts_rejects_and_renames(tmp_path):
    source = tmp_path / "wall_marks.proposed.json"
    source.write_text(json.dumps({
        "W-01": {"members": [1, 2, 3], "confidence": "high", "status": "proposed"},
        "W-02": {"members": [9, 10], "confidence": "low", "status": "proposed"},
    }), encoding="utf-8")
    marks, meta = wm.review(source, ["W-02"], ["W-01"], ["W-02=SW-1"], "high")
    assert list(marks) == ["SW-1"]
    assert marks["SW-1"]["status"] == "confirmed"
    assert meta["confirmed"] is True


def test_review_leaves_low_confidence_unconfirmed(tmp_path):
    source = tmp_path / "wall_marks.proposed.json"
    source.write_text(json.dumps({
        "W-01": {"members": [1, 2], "confidence": "low", "status": "proposed"},
    }), encoding="utf-8")
    marks, meta = wm.review(source, [], [], [], "high")
    assert marks["W-01"]["status"] == "proposed"
    assert meta["confirmed"] is False


def test_digest_changes_when_members_change():
    base = {"W-01": {"members": [1, 2], "confidence": "high"}}
    moved = {"W-01": {"members": [1, 3], "confidence": "high"}}
    assert wm.digest(base) != wm.digest(moved)


def test_review_records_a_digest(tmp_path):
    source = tmp_path / "p.json"
    source.write_text(json.dumps({
        "W-01": {"members": [1, 2], "confidence": "high", "status": "proposed"}}),
        encoding="utf-8")
    marks, meta = wm.review(source, [], [], [], "high")
    assert meta["sha256"] == wm.digest(marks)
