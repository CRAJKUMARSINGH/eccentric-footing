import sqlite3

import pytest

from struds.explain import engine
from struds.ir import Beam, Column


def con(marks):
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE element (mark TEXT, kind TEXT, data TEXT)")
    c.executemany("INSERT INTO element VALUES (?,?,?)",
                  [(m, k, "{}") for m, k in marks])
    return c


def test_unresolved_support_is_an_error():
    b = Beam(mark="B1", line=1, b=230, d=450, grade="M25", support=["C9"],
             load_udl=10.0, flags={})
    ex = engine.explain(con([]), b)
    assert ex.error == "unresolved support reference"


def test_resolved_support_derives_a_moment():
    b = Beam(mark="B1", line=1, b=230, d=450, grade="M25", support=["C1"],
             load_udl=10.0, flags={})
    ex = engine.explain(con([("C1", "Column")]), b)
    labels = [s.label for s in ex.steps]
    assert "moment Mu" in labels
    assert not ex.error


def test_side_face_steel_fails_without_the_flag():
    b = Beam(mark="B1", line=1, b=230, d=900, grade="M25", support=["C1"],
             load_udl=5.0, flags={})
    ex = engine.explain(con([("C1", "Column")]), b)
    step = next(s for s in ex.steps if s.label == "side face steel")
    assert step.ok is False


def test_side_face_steel_passes_with_the_flag():
    b = Beam(mark="B1", line=1, b=230, d=900, grade="M25", support=["C1"],
             load_udl=5.0, flags={"side_bars": ["2"]})
    ex = engine.explain(con([("C1", "Column")]), b)
    assert next(s for s in ex.steps if s.label == "side face steel").ok is True


def test_column_tie_spacing_is_compared_not_assumed():
    c = Column(mark="C1", line=1, b=230, d=450, grade="M25", grid="G1",
               level_from=0, level_to=3000, flags={"tie_spacing": ["400"]})
    ex = engine.explain(con([]), c)
    step = next(s for s in ex.steps if s.label == "tie spacing")
    assert step.ok is False


def test_render_quotes_the_clause():
    c = Column(mark="C1", line=1, b=230, d=450, grade="M25", grid="G1",
               level_from=0, level_to=3000, flags={})
    text = engine.explain(con([]), c).render()
    assert "clause text not loaded" not in text


def test_footing_without_a_column_errors():
    from struds.ir import Footing
    f = Footing(mark="F1", line=1, under="C9", l=2000, w=2000, depth=600,
                grade="M25", sbc=250, flags={})
    ex = engine.explain(con([]), f)
    assert ex.error == "footing not attached to a column"


def test_footing_step_carries_the_numbers():
    from struds.ir import Footing
    f = Footing(mark="F1", line=1, under="C1", l=2200, w=2200, depth=750,
                grade="M25", sbc=250, flags={}, pu=600.0,
                col_b=300, col_d=450)
    ex = engine.explain(con([("C1", "Column")]), f)
    step = next(s for s in ex.steps if s.label.startswith("bearing"))
    assert step.demand is not None and step.limit is not None
    assert step.demand < step.limit


def test_footing_passing_checks_render_as_ok():
    from struds.ir import Footing
    f = Footing(mark="F1", line=1, under="C1", l=2400, w=2400, depth=700,
                grade="M25", sbc=250, flags={"m_x": ["40"]}, pu=600.0,
                col_b=300, col_d=450)
    ex = engine.explain(con([("C1", "Column")]), f)
    assert next(s for s in ex.steps if s.label.startswith("punching")).ok is True


def test_footing_render_shows_the_ratio():
    from struds.ir import Footing
    f = Footing(mark="F1", line=1, under="C1", l=2000, w=2000, depth=600,
                grade="M25", sbc=250, flags={}, pu=900.0,
                col_b=300, col_d=450)
    text = engine.explain(con([("C1", "Column")]), f).render()
    assert " / " in text
