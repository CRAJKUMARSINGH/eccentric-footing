import pytest

from struds.units import kN, kNm, kPa, m, mm, mm2, MPa, ratio
from struds.units.qty import Qty, UnitError


def test_same_unit_adds():
    assert mm(300) + mm(150) == mm(450)


def test_cross_unit_adds_converts_to_left():
    assert (m(1) + mm(250)).unit == "m"
    assert (m(1) + mm(250)) == mm(1250)


def test_mixed_dimension_add_raises():
    with pytest.raises(UnitError):
        mm(100) + kN(100)


def test_length_over_length_is_ratio():
    r = mm(450) / m(1)
    assert r.dim == (0, 0) and float(r) == pytest.approx(0.45)


def test_force_over_area_is_stress():
    assert (kN(100) / mm2(2000)).unit in ("kPa", "MPa")


def test_length_times_force_is_moment():
    assert (kN(40) * m(1.5)).unit == "kNm"


def test_moment_over_force_is_length():
    assert (kNm(60) / kN(40)).unit == "m"


def test_conversion_round_trip():
    assert MPa(3.1).to("kPa") == kPa(3100)


def test_bad_conversion_raises():
    with pytest.raises(UnitError):
        mm(1).to("kN")


def test_unknown_unit_raises():
    with pytest.raises(UnitError):
        Qty(1.0, "furlong")


def test_compare_across_units():
    assert mm(1000) == m(1)
    assert m(1) > mm(999)


def test_scalar_multiply_both_sides():
    assert mm(100) * 2 == mm(200)
    assert 2 * mm(100) == mm(200)


# ---- W1: Qty boundary wired into eccentric_footing.design()/check() ---------

def test_footing_design_accepts_qty_loads():
    from struds.components import eccentric_footing as ef
    r = ef.design(kN(500), Mx_kNm=kNm(10), My_kNm=kNm(5),
                  net_sbc_kpa=250.0, df_mm=750.0)
    assert r["feasible"] is True


def test_footing_design_accepts_qty_geometry():
    from struds.components import eccentric_footing as ef
    r = ef.design(kN(500), col_x_mm=mm(300), col_y_mm=mm(230),
                  length_mm=mm(2000), width_mm=mm(2000), depth_mm=mm(600),
                  net_sbc_kpa=250.0, df_mm=750.0)
    assert r["feasible"] is True


def test_footing_design_converts_cross_unit_qty():
    from struds.components import eccentric_footing as ef
    # m(2.2) handed to a *_mm parameter must mean 2200 mm, not 2.2.
    r_m = ef.design(kN(500), length_mm=m(2.2), width_mm=m(2.2),
                    net_sbc_kpa=250.0, df_mm=750.0)
    r_mm = ef.design(500.0, length_mm=2200.0, width_mm=2200.0,
                     net_sbc_kpa=250.0, df_mm=750.0)
    assert r_m["geometry"]["length_mm"] == r_mm["geometry"]["length_mm"]


def test_footing_check_accepts_qty_and_mixed_args():
    from struds.components import eccentric_footing as ef
    c = ef.check(kN(500), Mx_kNm=10.0, col_x_mm=mm(300),
                 net_sbc_kpa=kPa(250.0), df_mm=750.0)
    assert isinstance(c["feasible"], bool)


def test_footing_design_rejects_dimension_clash_qty():
    from struds.components import eccentric_footing as ef
    with pytest.raises(UnitError):
        ef.design(kN(500), length_mm=kN(2),
                  net_sbc_kpa=250.0, df_mm=750.0)



def test_formatting_carries_the_unit():
    assert f"{mm(450):.0f}" == "450 mm"


def test_immutable():
    q = mm(100)
    with pytest.raises(Exception):
        q.value = 200
