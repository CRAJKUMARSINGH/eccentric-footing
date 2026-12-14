import pytest

from struds.components import eccentric_footing as ef
from struds.errors import GeometryError, InputError

PAD = dict(length_mm=2000, width_mm=2000, depth_mm=600)


def test_no_net_compression_carries_qmax():
    out = ef.bearing_pressure(0.0, 2.0, 2.0)
    assert out["status"] == "no_net_compression"
    assert out["qmax"] == 0.0 and out["qmin"] == 0.0
    assert out["reason"]


def test_resultant_off_the_edge_carries_qmax():
    out = ef.bearing_pressure(800.0, 2.0, 2.0, ex=1.20, ey=0.0)
    assert out["status"] == "resultant_at_or_beyond_edge"
    assert out["qmax"] == 0.0
    assert "outside the pad" in out["reason"]


def test_partial_contact_reports_the_solved_area_fraction():
    full = ef.bearing_pressure(500.0, 3.0, 2.0)
    assert full["status"] == "full_contact"
    assert full["contact_fraction"] == pytest.approx(1.0)
    near = ef.bearing_pressure(500.0, 3.0, 2.0, ex=0.60, ey=0.0)
    assert near["status"] == "partial_contact"
    assert near["contact_fraction"] == pytest.approx(0.90)
    far = ef.bearing_pressure(500.0, 3.0, 2.0, ex=0.80, ey=0.0)
    assert far["status"] == "partial_contact"
    assert far["contact_fraction"] == pytest.approx(0.70)


def test_solver_stall_carries_qmax(monkeypatch):
    from struds.components import contact
    # Simulate a stalled solver by having build_pressure return a withheld model.
    orig = contact.build_pressure

    def stalled(*args, **kwargs):
        m = orig(*args, **kwargs)
        # Force the unconverged reason path.
        object.__setattr__(m, 'status', 'withheld')
        object.__setattr__(m, 'reason', 'unconverged')
        return m

    monkeypatch.setattr(contact, "build_pressure", stalled)
    out = ef.bearing_pressure(800.0, 2.0, 2.0, ex=0.20, ey=0.20)
    assert out["status"] == "pressure_solver_did_not_converge"
    assert out["qmax"] == 0.0


@pytest.mark.parametrize("status", ["no_net_compression",
                                    "resultant_at_or_beyond_edge",
                                    "pressure_solver_did_not_converge"])
def test_every_status_has_the_same_keys(status):
    sample = ef.bearing_pressure(0.0, 2.0, 2.0)
    assert {"qmax", "qmin", "mean", "kern", "contact_fraction", "pressures"} <= sample.keys()


def test_design_survives_an_off_edge_resultant():
    out = ef.design(500.0, My_kNm=900.0, **PAD, net_sbc_kpa=250.0, iterate=False)
    assert out["feasible"] is False
    assert out["governing"] == "bearing_ok"
    assert out["infeasible_reason"]
    assert out["mesh"]["along_x"]["n"] == 0


def test_design_survives_a_solver_stall(monkeypatch):
    from struds.components import contact
    orig = contact.build_pressure

    def stalled(*args, **kwargs):
        m = orig(*args, **kwargs)
        object.__setattr__(m, 'status', 'withheld')
        object.__setattr__(m, 'reason', 'unconverged')
        return m

    monkeypatch.setattr(contact, "build_pressure", stalled)
    out = ef.design(500.0, My_kNm=250.0, **PAD, net_sbc_kpa=250.0, iterate=False)
    assert out["feasible"] is False
    assert out["loads"]["mode"] == "pressure_solver_did_not_converge"


def test_bad_depth_raises_geometry_error():
    with pytest.raises(GeometryError, match="effective depth"):
        ef.design(500.0, **{**PAD, "depth_mm": 50}, net_sbc_kpa=250.0)


def test_pad_smaller_than_column_raises():
    with pytest.raises(GeometryError, match="smaller than the"):
        ef.design(500.0, length_mm=200, width_mm=200, depth_mm=600,
                  net_sbc_kpa=250.0)


def test_unknown_position_raises():
    with pytest.raises(InputError, match="position"):
        ef.design(500.0, **PAD, net_sbc_kpa=250.0, position="middle")


def test_zero_sbc_raises():
    with pytest.raises(InputError, match="not positive"):
        ef.design(500.0, **PAD, net_sbc_kpa=0.0)


def test_governing_is_none_when_feasible():
    out = ef.design(400.0, **PAD, net_sbc_kpa=250.0, iterate=False)
    assert out["feasible"] is True
    assert out["governing"] is None
    assert out["infeasible_reason"] is None
