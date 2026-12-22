"""G3 migration: canonical twin of struds-design-automation/tests/unit/test_review.py."""
from __future__ import annotations

import pytest

from struds.review.model import Engineer, Request, ReviewError, State
from struds.review.store import Store


def eng(token="s3cret"):
    return Engineer("PE_1", "A. Singh", "MH/1234", "S", Engineer.hash_token(token))


def test_hold_cannot_clear_directly():
    r = Request("P-1", "R1", "S", "h")
    with pytest.raises(ReviewError):
        r.transition(State.CLEARED, eng(), "s3cret")


def test_bad_token_blocks_clearance():
    r = Request("P-1", "R1", "S", "h")
    r.transition(State.IN_REVIEW, eng())
    with pytest.raises(ReviewError):
        r.transition(State.CLEARED, eng(), "wrong")


def test_stale_hash_blocks(tmp_path):
    s = Store(tmp_path / "g.db")
    s.add_engineer(eng())
    s.open(Request("P-1", "R1", "S", "oldhash"))
    s.act("P-1", "R1", "S", State.IN_REVIEW, eng())
    s.act("P-1", "R1", "S", State.CLEARED, eng(), "s3cret")
    assert s.blocking("P-1", "R1", "newhash") == ["S: cleared on stale hash"]
    assert s.blocking("P-1", "R1", "oldhash") == []


def test_audit_records_every_transition(tmp_path):
    s = Store(tmp_path / "g.db")
    s.add_engineer(eng())
    s.open(Request("P-1", "R1", "S", "h"))
    s.act("P-1", "R1", "S", State.IN_REVIEW, eng())
    s.act("P-1", "R1", "S", State.REJECTED, eng(), note="bar spacing")
    log = s.audit("P-1", "R1")
    assert [a[3] for a in log] == ["IN_REVIEW", "REJECTED"]
    assert log[1][5] == "bar spacing"
