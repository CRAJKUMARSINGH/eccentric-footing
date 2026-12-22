"""G3 migration: canonical twin of struds-design-automation/tests/unit/test_diff.py."""
from __future__ import annotations

import json
import sqlite3

import pytest

from struds import diff, parser

BASE = """
COLUMN C1 size=300x450 grade=M30 steel=Fe500 from=+0.000 to=+3.000 grid=A1 group=CG-1
SLAB S1 type=2WAY span=4200x3600 thick=125 grade=M25 steel=Fe500 support=B1,B1,B1,B1 load=DL1.5,LL3.0
"""


@pytest.fixture
def con(tmp_path):
    c = sqlite3.connect(tmp_path / "d.db")
    c.execute("""CREATE TABLE element_history(
        seq INTEGER PRIMARY KEY AUTOINCREMENT, mark TEXT, kind TEXT, data TEXT,
        project TEXT, rev TEXT, txid TEXT, ts TEXT)""")
    for n in parser.parse(BASE):
        c.execute("INSERT INTO element_history(mark,kind,data,project,rev,txid,ts) "
                  "VALUES (?,?,?,?,?,?,?)",
                  (n.mark, type(n).__name__, json.dumps(vars(n), default=str),
                   "P-1", "R1", "TX-1", "now"))
    c.commit()
    return c


def test_added_element(con):
    nodes = parser.parse(BASE + "COLUMN C2 size=300x450 grade=M30 steel=Fe500 "
                                "from=+0.000 to=+3.000 grid=A2\n")
    rep = diff.against_file(con, "P-1", "R1", nodes)
    assert [d.mark for d in rep.added] == ["C2"]
    assert not rep.breaking


def test_removed_mark_is_breaking(con):
    rep = diff.against_file(con, "P-1", "R1", parser.parse(BASE.splitlines()[2] + "\n"))
    assert [d.mark for d in rep.removed] == ["C1"]
    assert rep.breaking


def test_size_change_is_breaking(con):
    nodes = parser.parse(BASE.replace("300x450", "350x450"))
    rep = diff.against_file(con, "P-1", "R1", nodes)
    assert rep.changed[0].fields[0].breaking


def test_support_change_is_not_breaking(con):
    nodes = parser.parse(BASE.replace("support=B1,B1,B1,B1", "support=B2,B2,B2,B2"))
    rep = diff.against_file(con, "P-1", "R1", nodes)
    assert rep.changed and not rep.breaking


def test_identical_input_is_empty(con):
    rep = diff.against_file(con, "P-1", "R1", parser.parse(BASE))
    assert rep.empty


def test_between_revs_detects_add(con):
    con.execute("INSERT INTO element_history(mark,kind,data,project,rev,txid,ts) "
                "VALUES ('C9','Column','{}','P-1','R2','TX-2','now')")
    con.commit()
    rep = diff.between_revs(con, "P-1", "R1", "R2")
    assert [d.mark for d in rep.added] == ["C9"]
