import pytest

from struds.components import eccentric_footing as ef
from struds.components import eccentric_footing as _ef
from struds.errors import GeometryError, InputError


def test_gross_basis_alone_is_accepted():
    out = ef.check(500.0, length_mm=2000, width_mm=2000, depth_mm=600,
                   sbc_gross_kpa=263.5)
    assert out["checks"]["sbc_gross_kpa"] == 263.5


def test_both_bases_still_raise():
    with pytest.raises(InputError, match="not both"):
        ef.check(500.0, net_sbc_kpa=250.0, sbc_gross_kpa=263.5)


def test_neither_basis_raises():
    with pytest.raises(InputError, match="no gross SBC"):
        ef.check(500.0)


def test_zero_net_sbc_alone_raises():
    with pytest.raises(InputError, match="not positive"):
        ef.check(500.0, net_sbc_kpa=0.0)


@pytest.mark.parametrize("bad", [0, -1, 0.0])
def test_zero_or_negative_bar_dia_raises(bad):
    with pytest.raises(InputError, match="bar_dia"):
        ef.check(500.0, net_sbc_kpa=250.0, bar_dia=bad)


@pytest.mark.parametrize("bad", [-25, 0, 12, 70])
def test_out_of_range_fck_raises(bad):
    with pytest.raises(InputError, match="fck"):
        ef.check(500.0, net_sbc_kpa=250.0, fck=bad)


@pytest.mark.parametrize("bad", [200, 240, 700])
def test_out_of_range_fy_raises(bad):
    with pytest.raises(InputError, match="fy"):
        ef.check(500.0, net_sbc_kpa=250.0, fy=bad)


def test_off_size_bar_raises():
    with pytest.raises(InputError, match="stock size"):
        ef.check(500.0, net_sbc_kpa=250.0, bar_dia=14)


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_non_finite_dimension_raises(bad):
    with pytest.raises(InputError, match="finite"):
        ef.check(500.0, net_sbc_kpa=250.0, length_mm=bad)


def test_bool_is_not_a_number():
    with pytest.raises(InputError, match="must be a number"):
        ef.check(500.0, net_sbc_kpa=250.0, depth_mm=True)


def test_pad_deeper_than_the_founding_depth_raises():
    with pytest.raises(GeometryError, match="projects below"):
        ef.check(500.0, depth_mm=900, df_mm=750, net_sbc_kpa=250.0)


def test_pad_at_exactly_the_founding_depth_passes():
    out = ef.check(400.0, depth_mm=750, df_mm=750, length_mm=2200,
                   width_mm=2200, net_sbc_kpa=250.0)
    assert out["checks"]["dev_ok"] is not None


def test_zero_founding_depth_raises():
    with pytest.raises(InputError, match="df_mm must be positive"):
        ef.check(500.0, df_mm=0.0, net_sbc_kpa=250.0)


def test_soil_self_weight_is_zero_at_the_founding_depth():
    out = ef.check(400.0, depth_mm=750, df_mm=750, length_mm=2200,
                   width_mm=2200, net_sbc_kpa=250.0)
    pad = 25.0 * 2.2 * 2.2 * 0.75
    pcc = 24.0 * 2.5 * 2.5 * 0.1
    assert out["loads"]["self_weight_kN"] == pytest.approx(pad + pcc, rel=1e-6)


@pytest.mark.parametrize("cover", [0, 25, 40, 49.9])
def test_cover_under_fifty_raises(cover):
    with pytest.raises(GeometryError, match="earth-face minimum"):
        ef.check(500.0, net_sbc_kpa=250.0, cover_mm=cover)


def test_cover_of_fifty_passes():
    assert ef.check(400.0, net_sbc_kpa=250.0, cover_mm=50.0)["feasible"] is True


def test_cover_of_seventy_five_passes():
    assert ef.check(400.0, net_sbc_kpa=250.0, cover_mm=75.0)["feasible"] is True


@pytest.mark.parametrize("bad", [0, -100])
def test_bad_pcc_thickness_raises(bad):
    with pytest.raises(GeometryError, match="pcc_thk_mm"):
        ef.check(500.0, net_sbc_kpa=250.0, pcc_thk_mm=bad)


def test_negative_pcc_extension_raises():
    with pytest.raises(GeometryError, match="pcc_ext_mm"):
        ef.check(500.0, net_sbc_kpa=250.0, pcc_ext_mm=-150)


@pytest.mark.parametrize("field,bad", [("gamma_concrete", 18.0),
                                       ("gamma_soil", -18.0),
                                       ("gamma_pcc", 40.0)])
def test_out_of_band_unit_weight_raises(field, bad):
    with pytest.raises(InputError, match=field):
        ef.check(500.0, net_sbc_kpa=250.0, **{field: bad})


def test_the_local_solver_is_gone():
    for name in ("_dot", "_basis", "_clip", "_integrate", "_solve3"):
        assert not hasattr(_ef, name), name


def test_corner_geometry_is_still_local():
    assert len(_ef._CORNERS) == 4
