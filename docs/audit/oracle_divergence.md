# tests/test_coverage_gaps.py
def test_grow_stops_at_the_dimension_cap():
    with pytest.raises(CodeViolation):
        design(DesignRequest(P_kN=5000.0, column_b_mm=300.0, column_l_mm=450.0,
                             net_sbc_kPa=100.0, df_mm=1800.0,
                             max_dimension_mm=1500.0, max_depth_mm=600.0))


def test_grow_stops_at_the_depth_cap():
    with pytest.raises(CodeViolation):
        design(DesignRequest(P_kN=2000.0, column_b_mm=300.0, column_l_mm=450.0,
                             net_sbc_kPa=100.0, df_mm=1800.0,
                             max_dimension_mm=6000.0, max_depth_mm=450.0))


def test_hooked_bars_pass_development_where_straight_bars_do_not():
    """ADR 0001: the factor is the difference between the two readings."""
    req = dict(P_kN=800.0, column_b_mm=300.0, column_l_mm=450.0,
               net_sbc_kPa=250.0, df_mm=1800.0)
    straight = check(DesignRequest(**req))
    hooked = check(DesignRequest(**req, dev_bars_hooked=True))
    dev = lambda r: next(c for c in r.checks if c.key == "dev_ok")  # noqa: E731
    assert dev(hooked).demand_si == pytest.approx(
        dev(straight).demand_si * ef.DEV_HOOK_FACTOR, rel=1e-9)      # §5
