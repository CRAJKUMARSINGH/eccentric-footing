import pytest

from struds.ir import Column, Footing
from struds.resolve import resolve, resolve_footings


def col(mark="C1", b=300, d=450, pu=None):
    return Column(mark=mark, line=1, b=b, d=d, grade="M25", grid="G1",
                  level_from=0, level_to=3000, flags={}, pu=pu)


def foot(under="C1", mark="F1"):
    return Footing(mark=mark, line=2, under=under, l=2000, w=2000, depth=600,
                   grade="M25", sbc=250, flags={})


def test_section_is_copied_from_the_column():
    f = foot()
    resolve_footings([col(), f])
    assert (f.col_b, f.col_d) == (300, 450)


def test_load_is_copied_when_present():
    f = foot()
    resolve_footings([col(pu=850.0), f])
    assert f.pu == 850.0


def test_missing_column_is_an_error():
    f = foot(under="C9")
    out = resolve_footings([f])
    assert [x.code for x in out] == ["R101"]
    assert f.col_b is None


def test_column_without_load_warns():
    out = resolve_footings([col(), foot()])
    assert [x.code for x in out] == ["R102"]


def test_two_footings_on_one_column_both_resolve():
    a, b = foot(mark="F1"), foot(mark="F2")
    resolve_footings([col(), a, b])
    assert a.col_b == b.col_b == 300


def test_resolve_is_idempotent():
    nodes = [col(), foot()]
    resolve(nodes)
    first = nodes[1].col_b
    resolve(nodes)
    assert nodes[1].col_b == first


def test_unresolved_footing_warns_instead_of_raising():
    from struds.rules import is456
    out = is456.foot_checks(foot())
    assert [x.code for x in out] == ["F108"]


def test_f107_clears_once_resolved():
    from struds.rules import is456
    f = foot()
    resolve_footings([col(pu=800.0), f])
    assert not any(x.code == "F108" for x in is456.foot_checks(f))


def test_engine_runs_resolve_by_default():
    from struds.rules import engine
    rep = engine.run([col(pu=800.0), foot()], "P", "R")
    assert not any(x.code == "R101" for x in rep.findings)
    assert not any(x.code == "F108" for x in rep.findings)


def test_engine_hash_includes_the_resolved_section():
    from struds.rules import engine
    a = engine.run([col(b=300), foot()], "P", "R")
    b = engine.run([col(b=350), foot()], "P", "R")
    assert a.input_hash != b.input_hash
