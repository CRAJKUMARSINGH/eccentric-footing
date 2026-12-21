"""Property-based tests for strap_check (strap-beam-uls spec, tasks 6.x).

All properties run strap_check() as a pure function on synthetic strap dicts;
no filesystem access.  tv/tc are stored in the module's N/mm^2 x 1000 convention
(strap_design stores tv*1000 / tc*1000) and are set neutral (tv = 0, tc = 1.0
N/mm^2) unless a property exercises shear directly.
"""
import math

import pytest
from hypothesis import HealthCheck, assume, given, settings, strategies as st

from scripts import generate_edge_footing_designs as g

A20_MM2 = math.pi * (g.STRAP_BAR * 1000.0) ** 2 / 4.0  # ~314.16 mm2 per T20


# ---------------------------------------------------------------------------
# Task 6.1 — st_strap() strategy (spec ranges)
# ---------------------------------------------------------------------------

@st.composite
def st_strap(draw):
    """Draw (sd, D_pad_near_m, D_pad_far_m) per spec task 6.1."""
    Mu = draw(st.floats(0.1, 300.0))
    bw = draw(st.floats(0.3, 0.6))
    d = draw(st.floats(0.3, 1.5))
    span = draw(st.floats(1.0, 15.0))
    aprov = draw(st.floats(2.0 * 314.0, 20.0 * 314.0))
    sv = draw(st.integers(75, 300))
    D_near = draw(st.floats(0.6, 2.0))
    D_far = draw(st.floats(0.6, 2.0))
    sd = {
        "name": "prop", "Mu": Mu, "Vu": Mu / max(span, 1e-9),
        "bw": bw, "d": d, "aprov": aprov,
        "nt": max(2, int(round(aprov / A20_MM2))),
        "tv": 0.0, "tc": 1000.0,          # tv = 0 <= tc = 1.0 N/mm^2
        "sv": sv, "span": span,
        "D": 0.6, "Ast": aprov,
        "over": False, "long_span": span > g.STRAP_SPAN_MAX,
    }
    return sd, D_near, D_far


def _base_sd(**over):
    sd = {
        "name": "prop", "Mu": 10.0, "Vu": 2.0,
        "bw": 0.4, "d": 0.5, "aprov": 2000.0, "nt": 7,
        "tv": 0.0, "tc": 1000.0, "sv": 100, "span": 3.0,
        "D": 0.6, "Ast": 2000.0, "over": False, "long_span": False,
    }
    sd.update(over)
    return sd


DEEP_PADS = (2.0, 2.0)   # avail 1950 mm >= Ld 1080.7 -> anchorage PASS


# ---------------------------------------------------------------------------
# Task 6.2 — Property 1: Ast_req equivalence with ast_flex (Req 1.1)
# ---------------------------------------------------------------------------

@given(st_strap())
@settings(max_examples=100,
          suppress_health_check=[HealthCheck.too_slow])
def test_ast_req_equals_ast_flex(case):
    sd, dn, df = case
    res = g.strap_check(sd, dn, df)
    expected = g.ast_flex(sd["Mu"], sd["bw"], sd["d"])
    assert res["Ast_req_mm2"] == pytest.approx(expected, abs=0.1)


# ---------------------------------------------------------------------------
# Task 6.3 — Property 2: minimum-steel monotonicity (Req 1.2, 1.4)
# ---------------------------------------------------------------------------

@given(st.floats(0.3, 0.6), st.floats(0.3, 1.5))
@settings(max_examples=100)
def test_min_steel_monotonicity(bw, d):
    Mu = 1.0  # small moment so Ast_req <= Ast_min in the regime tested
    Ast_min = (0.85 / g.FY) * (bw * 1000.0) * (d * 1000.0)
    Ast_req = g.ast_flex(Mu, bw, d)
    need = max(Ast_req, Ast_min)

    # aprov swept below Ast_min -> flex_ok always False with shortfall > 0.
    for frac in (0.0, 0.25, 0.5, 0.75, 0.95):
        res = g.strap_check(_base_sd(Mu=Mu, bw=bw, d=d, aprov=Ast_min * frac),
                            *DEEP_PADS)
        assert res["flex_ok"] is False
        assert res["flex_shortfall_mm2"] > 0

    # aprov at the governing requirement (and above) -> flex_ok True.
    for aprov in (need, need + 10.0):
        res = g.strap_check(_base_sd(Mu=Mu, bw=bw, d=d, aprov=aprov),
                            *DEEP_PADS)
        assert res["flex_ok"] is True
        assert res["flex_shortfall_mm2"] <= 0


# ---------------------------------------------------------------------------
# Task 6.4 — Property 3: shear demand monotonicity (Req 2.1, 2.2)
# ---------------------------------------------------------------------------

@given(st.floats(0.3, 0.6), st.floats(0.3, 1.5),
       st.floats(0.15, 2.5), st.integers(75, 300))
@settings(max_examples=100)
def test_shear_demand_monotonicity(bw, d, pt, sv_raw):
    sv_max = min(0.75 * d * 1000.0, 300.0)
    assume(sv_raw <= sv_max)          # spacing capable of passing
    sv = int(sv_raw)
    tc_nmm = g.tau_c(pt)              # N/mm^2
    deltas = (0.0, 1e-4, 1e-3, 1e-2, 0.05, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0)
    oks = []
    for delta in sorted(deltas):
        tv_nmm = tc_nmm + delta
        res = g.strap_check(_base_sd(bw=bw, d=d, sv=sv,
                                     tv=tv_nmm * 1000.0, tc=tc_nmm * 1000.0),
                            *DEEP_PADS)
        oks.append(res["shear_ok"])
    # Demand is non-decreasing in tv: once False it never recovers.
    seen_false = False
    for ok in oks:
        if seen_false:
            assert ok is False
        if ok is False:
            seen_false = True
    assert oks[0] is True              # tv <= tc -> demand satisfied
    # Unbounded demand eventually fails and stays failed.
    res = g.strap_check(_base_sd(bw=bw, d=d, sv=sv,
                                 tv=(tc_nmm + 1e6) * 1000.0,
                                 tc=tc_nmm * 1000.0),
                        *DEEP_PADS)
    assert res["shear_ok"] is False


# ---------------------------------------------------------------------------
# Task 6.5 — Property 4: development-length arithmetic (Req 3.1)
# ---------------------------------------------------------------------------

@given(st.sampled_from([12, 16, 20, 25]))
@settings(max_examples=100)
def test_development_length_arithmetic(dia_mm):
    # hypothesis @given cannot share the signature with the monkeypatch
    # fixture, so patch and restore the module constant manually.
    old = g.STRAP_BAR
    g.STRAP_BAR = dia_mm / 1000.0
    try:
        res = g.strap_check(_base_sd(), *DEEP_PADS)
    finally:
        g.STRAP_BAR = old
    expected = (g.FY / (4.0 * g.TAU_BD_TENSION)) * dia_mm
    assert res["Ld_mm"] == pytest.approx(expected, abs=0.5)


# ---------------------------------------------------------------------------
# Task 6.6 — Property 5: l/d monotonicity (Req 4.1, 4.3)
# ---------------------------------------------------------------------------

@given(st.floats(0.3, 1.5), st.floats(0.5, 3.0))
@settings(max_examples=100)
def test_span_depth_monotonicity(d, mt):
    old_mt = g.mod_factor_mt
    g.mod_factor_mt = lambda *a, **k: mt
    try:
        ld_perm = 20.0 * mt
        spans = sorted({s for s in (
            0.5, 1.0, 2.0, 5.0, 10.0, 25.0, 50.0, 100.0, 200.0,
            0.5 * ld_perm * d, 0.9 * ld_perm * d, ld_perm * d,
            1.1 * ld_perm * d, 2.0 * ld_perm * d,
        ) if s > 0})
        oks = []
        for span in spans:
            res = g.strap_check(_base_sd(d=d, span=span), *DEEP_PADS)
            oks.append(res["sd_ok"])
    finally:
        g.mod_factor_mt = old_mt
    # ld_ratio = span/d is increasing; sd_ok can only go True -> False.
    seen_false = False
    for ok in oks:
        if seen_false:
            assert ok is False
        if ok is False:
            seen_false = True
    assert oks[0] is True    # smallest span well inside the limit
    assert oks[-1] is False  # span = 200 m far beyond any permissible ratio


# ---------------------------------------------------------------------------
# Task 6.7 — Property 6: torsion-flag isolation (Req 5.1, 5.2)
# ---------------------------------------------------------------------------

@given(st_strap())
@settings(max_examples=150)
def test_torsion_flag_isolated_from_ok_all(case):
    sd, dn, df = case
    res = g.strap_check(sd, dn, df)
    expected_torsion = sd["span"] > g.STRAP_SPAN_MAX
    # Flag correctness holds for EVERY draw, pass or fail.
    assert res["torsion_review"] == expected_torsion
    if sd["span"] <= g.STRAP_SPAN_MAX:
        assert res["torsion_review"] is False
    # When all five computable checks pass, ok_all stays True even though
    # torsion_review may be set (flag is a review notice, not a check).
    passed = all(res[k] for k in (
        "flex_ok", "shear_ok", "anch_near_ok", "anch_far_ok", "sd_ok"))
    assume(passed and not res["checks_skipped"])
    assert res["ok_all"] is True
    assert res["torsion_review"] == expected_torsion


def test_torsion_review_long_span_still_passes_ok_all():
    """Deterministic companion to 6.7: span > 6 m, all checks pass."""
    res = g.strap_check(_base_sd(span=7.0), *DEEP_PADS)
    assert res["torsion_review"] is True
    assert res["ok_all"] is True
    res2 = g.strap_check(_base_sd(span=5.9), *DEEP_PADS)
    assert res2["torsion_review"] is False
    assert res2["ok_all"] is True


# ---------------------------------------------------------------------------
# Task 6.8 — Property 7: ok_all conjunction (Req 7.4)
# ---------------------------------------------------------------------------

def _sd_for_flags(flex, shear, anch_near, anch_far, sd_ok):
    """Build an sd dict engineered so each check lands on the wanted flag."""
    return _base_sd(
        Mu=1.0,                                   # Ast_min ~ 409.6 mm2 governs
        aprov=2000.0 if flex else 100.0,
        sv=100 if shear else 400,                 # sv_max = 300 mm; tv <= tc
        span=10.0 if sd_ok else 30.0,             # needs Mt pinned -> see test
    )


@given(st.tuples(st.booleans(), st.booleans(), st.booleans(),
                 st.booleans(), st.booleans()))
@settings(max_examples=100)
def test_ok_all_is_conjunction_of_five_flags(flags):
    flex, shear, anch_near, anch_far, sd_ok = flags
    old_mt = g.mod_factor_mt
    g.mod_factor_mt = lambda *a, **k: 2.0   # ld_perm = 40 -> span controls sd_ok
    try:
        D_PASS, D_FAIL = 2.0, 0.5  # avail 1950 mm vs 450 mm (< 0.67*Ld)
        sd = _sd_for_flags(flex, shear, anch_near, anch_far, sd_ok)
        res = g.strap_check(sd, D_PASS if anch_near else D_FAIL,
                            D_PASS if anch_far else D_FAIL)
    finally:
        g.mod_factor_mt = old_mt
    assert res["checks_skipped"] == []
    # Controls really do produce the intended individual flags.
    assert res["flex_ok"] == flex
    assert res["shear_ok"] == shear
    assert res["anch_near_ok"] == anch_near
    assert res["anch_far_ok"] == anch_far
    assert res["sd_ok"] == sd_ok
    assert res["ok_all"] == (flex and shear and anch_near and anch_far and sd_ok)
