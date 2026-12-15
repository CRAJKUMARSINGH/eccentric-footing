from struds.components import eccentric_footing as ef


def _args(**kw):
    a = dict(P_kN=200.0, net_sbc_kpa=250.0, df_mm=1800.0,
             position="edge_y", outer_overhang_mm=50.0)
    a.update(kw)
    return a


def test_held_pad_is_in_full_contact():
    r = ef.check(**_args(held=True))
    assert r["checks"]["contact_fraction"] == 1.0
    assert r["checks"]["contact_ok"] is True


def test_unheld_pad_at_the_same_setback_is_not():
    r = ef.check(**_args())
    assert r["checks"]["contact_fraction"] < 1.0


def test_held_pressure_is_the_mean():
    r = ef.check(**_args(held=True))
    assert r["checks"]["qmax_kpa"] == r["checks"]["qmin_kpa"]


def test_held_reports_the_placement_eccentricity_separately():
    r = ef.check(**_args(held=True))
    assert r["loads"]["eg_mm"][1] != 0
    assert r["loads"]["ex_mm"] == 0


def test_held_keeps_the_applied_moment():
    r = ef.check(**_args(held=True, My_kNm=80.0))
    assert r["loads"]["ex_mm"] != 0


def test_held_still_reads_the_real_overhang():
    r = ef.check(**_args(held=True))
    assert r["geometry"]["overhang_mm"]["y_bot"] == 50


def test_held_development_uses_the_front_side():
    r = ef.check(**_args(held=True))
    assert r["checks"]["dev_avail_mm"] == 0


def test_held_growth_keeps_the_setback():
    r = ef.design(**_args(held=True, P_kN=600.0))
    assert r["geometry"]["outer_overhang_mm"] == 50


def test_held_is_off_by_default():
    r = ef.check(**_args())
    assert r["loads"]["held"] is False
