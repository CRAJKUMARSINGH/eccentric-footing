from struds.checks import Finding, Sev
from struds.rules import engine, is456


class Node:
    def __init__(self, mark="C1", line=1, **kw):
        self.mark, self.line = mark, line
        self.__dict__.update(kw)


def col(b=300, d=450, grade="M25", **kw):
    return Node(b=b, d=d, grade=grade, flags={}, level_from=0, level_to=3000, **kw)


def foot(**kw):
    base = dict(under="C1", l=2000, w=2000, depth=600, grade="M25", sbc=250, flags={},
                col_b=300, col_d=450, pu=600.0, position="center", outer_overhang_mm=50)
    base.update(kw)
    return Node(**base)


def test_input_hash_changes_with_a_dimension():
    a = engine.input_hash([col(b=300)], "P", "R1")
    b = engine.input_hash([col(b=350)], "P", "R1")
    assert a != b


def test_input_hash_is_stable_for_identical_nodes():
    assert engine.input_hash([col()], "P", "R1") == engine.input_hash([col()], "P", "R1")


def test_input_hash_changes_with_grade():
    assert engine.input_hash([col(grade="M25")], "P", "R") != \
           engine.input_hash([col(grade="M30")], "P", "R")


def test_verdict_fails_on_errors_whatever_the_threshold():
    rep = engine.Report("P", "R", "h")
    rep.findings.append(Finding("C1", Sev.ERROR, "x", "C1", 1, "boom"))
    assert rep.verdict(Sev.WARN) == "FAIL"


def test_verdict_promotes_warns_when_asked():
    rep = engine.Report("P", "R", "h")
    rep.findings.append(Finding("C1", Sev.WARN, "x", "C1", 1, "hmm"))
    assert rep.verdict(Sev.WARN) == "FAIL"
    assert rep.verdict(Sev.ERROR) == "WARN"


def test_verdict_passes_clean():
    assert engine.Report("P", "R", "h").verdict() == "PASS"


def test_effective_depth_respects_cover_and_bar():
    assert is456.eff_depth(foot(depth=600, flags={"cover": ["75"]})) == 600 - 75 - 8


def test_concentric_pad_warns_about_the_missing_moment():
    out = is456.foot_checks(foot())
    assert any(x.code == "F107" for x in out)


def test_moment_clears_the_concentric_warning():
    out = is456.foot_checks(foot(flags={"m_y": ["120"]}))
    assert not any(x.code == "F107" for x in out)


def test_ks_uses_the_minor_dimension():
    # a 900x300 column has a worse ks than a square one at the same load
    wide = is456.foot_checks(foot(col_b=900, col_d=300, pu=1500.0))
    square = is456.foot_checks(foot(col_b=300, col_d=300, pu=1500.0))
    wide_lim = next(x for x in wide if x.code == "F101").limit
    square_lim = next(x for x in square if x.code == "F101").limit
    assert wide_lim < square_lim


def test_every_check_carries_demand_and_limit():
    out = [x for x in is456.foot_checks(foot(pu=600.0)) if x.code in
           {c for c, *_ in is456._FOOT.values()}]
    assert out
    assert all(x.demand is not None and x.limit is not None for x in out)


def test_foot_design_is_the_warning_filter():
    checks = is456.foot_checks(foot())
    assert all(x.sev > Sev.INFO for x in is456.foot_design(foot()))
    assert len(is456.foot_design(foot())) < len(checks)


def test_cover_rule_reads_the_flag():
    assert is456.foot_cover(foot(flags={"cover": ["40"]}))
    assert not is456.foot_cover(foot())


def test_from_check_sets_severity_from_ok():
    assert Finding.from_check("C1", "39.6", "ratio", 0.9, 1.0, True).sev is Sev.INFO
    assert Finding.from_check("C1", "39.6", "ratio", 1.2, 1.0, False).sev is Sev.ERROR


def test_utilisation_is_none_without_a_limit():
    assert Finding.from_check("C1", "x", "t", 5.0, None, True).utilisation is None
