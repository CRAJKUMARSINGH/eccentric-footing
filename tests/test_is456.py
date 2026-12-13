import pytest

from struds.components import is456


def test_tau_c_matches_table_19_at_m25():
    assert is456.tau_c(0.50, 25) == pytest.approx(0.49)


def test_tau_c_tail_is_corrected():
    assert is456.tau_c(2.50, 25) == pytest.approx(0.88)
    assert is456.tau_c(3.00, 25) == pytest.approx(0.92)


def test_tau_c_interpolates_between_breakpoints():
    assert is456.tau_c(0.375, 25) == pytest.approx((0.36 + 0.49) / 2)


def test_tau_c_is_grade_aware():
    assert is456.tau_c(1.00, 20) < is456.tau_c(1.00, 40)


def test_tau_c_clamps_both_ends():
    assert is456.tau_c(0.01, 25) == pytest.approx(0.29)
    assert is456.tau_c(9.00, 25) == pytest.approx(0.92)


def test_tau_c_snaps_odd_grade_low():
    assert is456.tau_c(1.00, 27) == is456.tau_c(1.00, 25)


def test_tau_c_max_snaps_low():
    assert is456.tau_c_max(27) == pytest.approx(3.1)
    assert is456.tau_c_max(38) == pytest.approx(3.7)


def test_choose_bars_meets_area():
    out = is456.choose_bars(1200, 1000, 16, 50)
    assert out["provided_mm2"] >= 1200


def test_choose_bars_respects_max_spacing():
    out = is456.choose_bars(400, 1000, 12, 50, max_spc=200)
    assert out["spacing_mm"] <= 200


def test_choose_bars_never_drops_below_min_spacing():
    out = is456.choose_bars(3000, 1000, 20, 50)
    assert out["spacing_mm"] >= 75


def test_choose_bars_raises_when_width_cannot_hold_the_steel():
    with pytest.raises(ValueError, match="widen"):
        is456.choose_bars(1200, 230, 25, 50)


def test_choose_bars_raises_when_cover_eats_the_width():
    with pytest.raises(ValueError, match="no bar room"):
        is456.choose_bars(500, 80, 12, 50)


def test_old_inversion_is_gone():
    # the pre-W3 code forced spacing up to 75 and recomputed n downward,
    # returning fewer bars than the area needed
    out = is456.choose_bars(900, 400, 20, 50)
    assert out["provided_mm2"] >= 900
