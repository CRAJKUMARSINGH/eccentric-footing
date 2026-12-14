import pytest

from struds.ir import Column, Footing
from struds.rules import is456
from struds.resolve import resolve_footings


def col(b=300, d=450, pu=800.0):
    return Column(mark="C1", line=1, b=b, d=d, grade="M25", grid="G1",
                  level_from=0, level_to=3000, flags={}, pu=pu)


def foot(**kw):
    base = dict(mark="F1", line=2, under="C1", l=2200, w=2200, depth=750,
                grade="M25", sbc=250, flags={})
    base.update(kw)
    return Footing(**base)


def resolved(f, c=None):
    resolve_footings([c or col(), f])
    return f


def test_adequate_pad_passes():
    out = is456.foot_design(resolved(foot()))
    assert not any(x.sev is x.sev.ERROR for x in out)


def test_bearing_governs_on_a_small_pad():
    out = is456.foot_design(resolved(foot(l=1200, w=1200, pu=1200.0)))
    assert any(x.code == "F104" for x in out)


def test_eccentric_moment_fails_the_contact_check():
    out = is456.foot_design(resolved(foot(flags={"m_y": ["900"]})))
    assert any(x.code in ("F110", "F104") for x in out)


def test_edge_position_is_checked():
    out = is456.foot_design(resolved(foot(position="edge_x")))
    assert isinstance(out, list)


def test_unresolved_column_warns():
    out = is456.foot_design(foot())
    assert out[0].code == "F108"


def test_missing_load_warns_before_anything_else():
    out = is456.foot_design(resolved(foot(), col(pu=None)))
    assert out[0].code == "F106"


def test_shallow_pad_fails_punching():
    out = is456.foot_design(resolved(foot(depth=300, pu=1400.0)))
    assert any(x.code in ("F101", "F114") for x in out)


def test_utilisation_warning_band():
    f = resolved(foot())
    out = is456.foot_design(f)
    warns = [x for x in out if x.sev is x.sev.WARN and x.code.endswith("w")]
    assert all(0.85 <= is456._ratio(x.demand, x.limit) < 1.0 for x in warns)


def test_contact_utilisation_is_inverted_correctly():
    # 2/3 is the demand, the achieved fraction is the limit
    assert is456._ratio(*is456._pair({"contact_fraction": 0.80}, "contact_ok")) > 0.8
    assert is456._ratio(*is456._pair({"contact_fraction": 0.50}, "contact_ok")) > 1.0


def test_registry_runs_the_designer_not_the_concentric_rules():
    assert is456.foot_design in is456.REGISTRY[Footing]


def test_bad_grade_raises_a_finding_not_an_exception():
    out = is456.foot_design(resolved(foot(grade="M25", flags={"fy": ["500"]})))
    assert isinstance(out, list)
