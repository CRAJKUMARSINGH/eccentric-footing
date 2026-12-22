"""G3 migration: canonical twin of struds-design-automation/tests/unit/test_adapter.py."""
from __future__ import annotations

import pytest
from pathlib import Path

from struds import parser
from struds.design import adapter, marks, rebar

SRC = """
COLUMN C1 size=300x450 grade=M30 steel=Fe500 from=+0.000 to=+3.000 grid=A1 group=CG-1
COLUMN C2 size=300x450 grade=M30 steel=Fe500 from=+0.000 to=+3.000 grid=A2 group=CG-1
BEAM B1 size=230x450 grade=M25 steel=Fe500 from=A1 to=A2 load=UDL18 support=C1,C2 group=BG-1
SLAB S1 type=2WAY span=4200x3600 thick=125 grade=M25 steel=Fe500 support=B1,B1,B1,B1 load=DL1.5,LL3.0
FOOTING F1 size=1800x1800x500 grade=M25 steel=Fe500 under=C1 sbc=180 depth=-1.800
"""


@pytest.fixture
def nodes():
    return parser.parse(SRC)


def test_marks_are_stable(tmp_path, nodes):
    led = marks.Ledger(tmp_path / "m.json")
    a = adapter.build(nodes, "P-1", "R1", "--", led)
    first = a.columns[0]["bar_marks"][0][0]
    b = adapter.build(nodes, "P-1", "R1", "--", marks.Ledger(tmp_path / "m.json"))
    assert b.columns[0]["bar_marks"][0][0] == first


def test_bbs_rows_match_marks(tmp_path, nodes):
    led = marks.Ledger(tmp_path / "m.json")
    m = adapter.build(nodes, "P-1", "R1", "--", led)
    marked = {bm[0] for c in m.columns for bm in c["bar_marks"]}
    assert marked <= {r["mark"] for r in m.bbs}


def test_footing_under_unknown_column_raises(tmp_path, nodes):
    nodes.append(parser.parse(
        "FOOTING F9 size=1500x1500x400 grade=M25 steel=Fe500 under=C9 sbc=180 depth=-1.8")[0])
    with pytest.raises(adapter.AdapterError):
        adapter.build(nodes, "P-1", "R1", "--", marks.Ledger(tmp_path / "m.json"))


def test_mesh_respects_spacing_envelope():
    m = rebar.mesh(400, 125)
    assert 75 <= m.spacing <= min(3 * 125, 300)
