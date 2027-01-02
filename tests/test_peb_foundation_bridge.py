"""PEB foundation bridge: estimate path, request mapping, design results."""
from __future__ import annotations

import pytest

pytest.importorskip("struds.api")

from peb.foundation import (  # noqa: E402
    collect_support_loads,
    design_footings_for_peb,
    estimate_support_loads,
    reactions_for_envelope,
    to_design_requests,
)
from peb.schema import validate  # noqa: E402


@pytest.fixture(scope="module")
def s01():
    from peb import samples
    key, _title, data = next(
        r for r in samples.build_inputs() if r[0] == "s01_warehouse")
    clean = {k: v for k, v in data.items() if k not in ("_note", "title")}
    return validate(clean)


def test_estimate_two_supports(s01):
    loads = estimate_support_loads(s01)
    assert len(loads) == 2
    assert all(sl.N_kN > 0 for sl in loads)
    assert loads[0].source == "estimated-portal"


def test_collect_prefers_estimate_without_outdir(s01):
    loads = collect_support_loads(s01, None)
    assert [sl.source for sl in loads] == ["estimated-portal"] * len(loads)


def test_to_requests_shape(s01):
    loads = estimate_support_loads(s01)
    reqs = to_design_requests(s01, loads)
    assert len(reqs) == len(loads)
    assert reqs[0].loads.N == loads[0].N_kN
    assert reqs[0].loads.Hx == loads[0].Hx_kN
    assert reqs[0].column.bx >= 300
    assert reqs[0].constraints.position == "interior"


def test_design_footings_dry_run(s01):
    out = design_footings_for_peb(s01, out_dir=None)
    assert out["source"] == "estimated-portal"
    assert out["n_requests"] == 2
    assert len(out["results"]) + len(out["errors"]) == out["n_requests"]
    for res in out["results"]:
        assert res.L > 0 and res.B > 0 and res.D >= 300
    for err in out["errors"]:
        assert err["node"] in (1, 5)
        assert err["error"]


def test_envelope_reaction_rows(s01):
    out = design_footings_for_peb(s01, out_dir=None)
    rows = reactions_for_envelope(out)
    assert len(rows) == len(out["support_loads"])
    assert all({"node", "N", "Mx", "My"} <= set(r) for r in rows)


def test_sliding_fos_numerics():
    """Base friction mu*V vs the horizontal resultant (repo convention mu=0.30)."""
    from peb.checks import FRICTION_MU, SLIDING_FOS_MIN, sliding_fos

    assert FRICTION_MU == 0.30 and SLIDING_FOS_MIN == 1.5
    fos, resist = sliding_fos(100.0, 20.0)
    assert resist == pytest.approx(FRICTION_MU * 100.0)
    assert fos == pytest.approx(FRICTION_MU * 100.0 / 20.0)
    # At the brink of the 1.5 FOS: H = mu*V / 1.5.
    h_brink = FRICTION_MU * 100.0 / SLIDING_FOS_MIN
    assert sliding_fos(100.0, h_brink)[0] == pytest.approx(SLIDING_FOS_MIN)
    # Negligible horizontal resultant -> sentinel, not a divide-by-zero.
    assert sliding_fos(100.0, 0.0)[0] == 99.0
    # Passive/other resistance adds to the resisting force.
    assert sliding_fos(100.0, 20.0, passive_kN=30.0)[0] == pytest.approx(60.0 / 20.0)
    # Net tension contributes no base friction (compression-only).
    assert sliding_fos(-50.0, 10.0)[0] == pytest.approx(0.0)


def test_foundation_sliding_check_wired(s01):
    """The foundation gate uses mu=0.30 friction, not the legacy 0.45."""
    import math

    from peb.checks import (
        _check_foundation,
        _geom_props,
        _portal_estimate_forces,
        sliding_fos,
    )

    forces = _portal_estimate_forces(s01)
    res = _check_foundation(s01, forces)
    assert "fos_sliding" in res and res["fos_sliding"] > 0

    # Independently rebuild the service vertical (pad + pedestal + soil) exactly
    # as _check_foundation does, then reconcile against the sliding helper.
    fn = s01.foundation
    col = _geom_props(s01.column)
    ped_m = max(col["d_mm"] + 200.0, 600.0) / 1000.0
    p_serv = forces["max_compression_kN"] / 1.5
    v_serv = forces["max_base_shear_kN"] / 1.5
    sbc_net = (fn.sbc_kpa if fn.sbc_basis == "net"
               else max(fn.sbc_kpa - fn.soil_unit_weight * fn.founding_depth_m, 1.0))
    d_pad = 0.45
    side = math.ceil(max(math.sqrt(p_serv * 1.15 / sbc_net), ped_m + 0.6) * 10.0) / 10.0
    w_sw = (side * side * d_pad * 25.0
            + ped_m * ped_m * fn.pedestal_height_m * 25.0
            + max(side * side - ped_m * ped_m, 0.0)
            * max(fn.founding_depth_m - d_pad, 0.0) * fn.soil_unit_weight)
    fos_expected, _resist = sliding_fos(p_serv + w_sw, v_serv)
    assert res["fos_sliding"] == pytest.approx(round(fos_expected, 2), abs=0.02)


def test_foundation_sliding_failure_flags(s01):
    """A horizontal resultant beyond capacity must fail the soil hold."""
    from peb.checks import _check_foundation

    forces = {
        "source": "test",
        "max_compression_kN": 300.0,
        "max_uplift_kN": 0.0,
        "max_base_shear_kN": 1.0e6,  # enormous horizontal -> sliding fail
    }
    res = _check_foundation(s01, forces)
    assert res["status"] == "OPEN_FAIL"
    assert "sliding FOS" in res["detail"]
