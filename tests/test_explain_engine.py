"""G3 migration: canonical twin of struds-design-automation/tests/unit/test_explain.py."""
from __future__ import annotations

import json
import sqlite3

import pytest

from struds import parser
from struds.explain import engine


@pytest.fixture
def con(tmp_path):
    c = sqlite3.connect(tmp_path / "e.db")
    c.execute("CREATE TABLE element(mark TEXT PRIMARY KEY, kind TEXT, data TEXT)")
    c.execute("INSERT INTO element VALUES ('B1','Beam',?)", (json.dumps({"b": 230}),))
    c.commit()
    return c


def slab(**kw):
    d = dict(type="2WAY", span="4200x3600", thick="125", grade="M25",
             steel="Fe500", support="B1,B1,B1,B1", load="DL1.5,LL3.0")
    d.update(kw)
    return parser.parse("SLAB S1 " + " ".join(f"{k}={v}" for k, v in d.items()) + "\n")[0]


def test_thin_slab_fails_with_clause(con):
    ex = engine.explain(con, slab(thick="100"))
    assert ex.failures
    assert any(s.clause == "23.2.1" for s in ex.failures)
    assert '"' in ex.render()


def test_unresolved_support_reported(con):
    ex = engine.explain(con, slab(support="B9,B9,B9,B9"))
    assert ex.error == "unresolved support reference"
    assert ex.refs[0][2] is False


def test_derivation_shows_moment_and_steel(con):
    ex = engine.explain(con, slab())
    labels = [s.label for s in ex.steps]
    assert "moment Mu" in labels and "bar selection" in labels


def test_downstream_lists_slab_sheets(con):
    ex = engine.explain(con, slab())
    assert "SLAB_SCHEDULE" in ex.downstream and "BBS_SUMMARY" in ex.downstream


def test_passing_slab_has_no_failures(con):
    ex = engine.explain(con, slab(thick="160"))
    assert not ex.failures
