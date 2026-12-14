import pytest

from struds.components import eccentric_footing as ef
from struds.errors import CodeViolation

BASE = dict(net_sbc_kpa=250.0)


def test_small_pad_grows_to_feasible():
    out = ef.design(500.0, length_mm=1200, width_mm=1200, depth_mm=400, **BASE)
    assert out["feasible"] is True
    assert out["geometry"]["length_mm"] > 1200


def test_result_is_never_smaller_than_the_start():
    out = ef.design(700.0, My_kNm=200.0, length_mm=1500, width_mm=1500,
                    depth_mm=450, **BASE)
    assert out["geometry"]["length_mm"] >= 1500
    assert out["geometry"]["depth_mm"] >= 450


def test_depth_grows_on_punching():
    out = ef.design(1200.0, length_mm=2400, width_mm=2400, depth_mm=300, **BASE)
    assert out["feasible"] is True
    assert out["geometry"]["depth_mm"] > 300


def test_iterate_false_is_one_pass():
    out = ef.design(500.0, length_mm=1200, width_mm=1200, depth_mm=400,
                    iterate=False, **BASE)
    assert out["geometry"]["length_mm"] == 1200
    assert out["feasible"] is False
    assert out["governing"] is not None


def test_deterministic():
    a = ef.design(600.0, My_kNm=150.0, length_mm=1400, width_mm=1400,
                  depth_mm=400, **BASE)
    b = ef.design(600.0, My_kNm=150.0, length_mm=1400, width_mm=1400,
                  depth_mm=400, **BASE)
    assert a["geometry"] == b["geometry"]


def test_plan_cap_raises():
    with pytest.raises(CodeViolation, match="cap"):
        ef.design(20000.0, length_mm=1000, width_mm=1000, depth_mm=400,
                  max_iterations=300, **BASE)


def test_cap_failure_carries_the_last_attempt():
    with pytest.raises(CodeViolation) as exc:
        ef.design(20000.0, length_mm=1000, width_mm=1000, depth_mm=400,
                  max_iterations=300, **BASE)
    assert exc.value.result is not None
    assert exc.value.result["governing"] == "bearing_ok"


def test_iteration_cap_raises():
    with pytest.raises(CodeViolation, match="without convergence"):
        ef.design(3000.0, length_mm=1000, width_mm=1000, depth_mm=400,
                  max_iterations=2, **BASE)


def test_growth_order_prefers_the_free_side_on_an_edge_pad():
    assert ef._growth_order("bearing_ok", -200.0, 0.0, "edge_x", 2000.0, 2000.0)[0] == "L"


def test_growth_order_prefers_depth_for_sections():
    assert ef._growth_order("punch_ok", 0.0, 0.0, "center", 2000.0, 2000.0)[0] == "D"


def test_growth_order_follows_the_loaded_axis_when_centred():
    assert ef._growth_order("bearing_ok", 300.0, 10.0, "center", 2000.0, 2000.0)[0] == "L"


def test_grow_stalls_when_every_axis_is_capped():
    geom = (ef.MAX_DIMENSION_MM, ef.MAX_DIMENSION_MM, ef.MAX_DEPTH_MM)
    assert ef._grow(geom, "bearing_ok", 0.0, 0.0, "center") == geom


def test_corner_pad_grows_both_free_sides():
    order = ef._growth_order("bearing_ok", 0.0, 0.0, "corner", 2000.0, 2000.0)
    assert order[:2] == ("L", "B")
    L, B, _ = ef._grow((2000.0, 2000.0, 600.0), "bearing_ok", 0.0, 0.0, "corner")
    assert L > 2000.0

@pytest.mark.parametrize("limit", [0, -1, 2.5, True])
def test_invalid_iteration_limit_returns_typed_input_error(limit):
    from struds.errors import InputError

    with pytest.raises(InputError, match="positive integer"):
        ef.design(500.0, max_iterations=limit)
