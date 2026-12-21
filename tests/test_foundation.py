"""Phase D (TASK-01) — general isolated-footing sizing + IS 456 ULS checks.

Locks down ``design-projects/rajat-villa/jinalaya/foundation.py``: the partial-contact bearing pressure, the
boundary-pinned projections, and the deterministic SBC-driven pad sizing.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for p in (str(JIN), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import foundation


def test_default_params_gross_sbc():
    p = foundation.default_foundation_params()
    assert p["sbc_net_kpa"] == 150.0
    assert p["founding_depth_m"] == 1.5
    # gross = net + gamma_s * Df
    assert foundation.sbc_gross() == 150.0 + 18.0 * 1.5


def test_bearing_pressure_axial_is_uniform():
    bp = foundation.bearing_pressure(1000.0, 2.0, 2.0, 0.0, 0.0)
    assert bp["mode"] == "trapezoidal"
    assert abs(bp["qmax"] - 250.0) < 1e-6
    assert abs(bp["qmin"] - 250.0) < 1e-6
    assert bp["fraction"] == 1.0


def test_bearing_pressure_inside_kern_trapezoid():
    bp = foundation.bearing_pressure(1000.0, 2.0, 2.0, 0.2, 0.0)
    assert bp["mode"] == "trapezoidal"
    assert abs(bp["qmax"] - 400.0) < 1e-6
    assert abs(bp["qmin"] - 100.0) < 1e-6


def test_bearing_pressure_partial_contact_triangular():
    bp = foundation.bearing_pressure(1000.0, 2.0, 2.0, 0.5, 0.0)
    assert bp["mode"] == "triangular"
    assert bp["qmin"] == 0.0
    assert abs(bp["contact_L"] - 1.5) < 1e-6
    assert abs(bp["fraction"] - 0.75) < 1e-6
    assert abs(bp["qmax"] - 2.0 * 1000.0 / (2.0 * 1.5)) < 1e-6


def test_projections_boundary_pinned_to_cover():
    proj = foundation.projections(2.0, 2.0, 0.30, 0.45, "corner", cover=0.05)
    assert proj["xr"] == 0.05 and proj["zt"] == 0.05   # boundary sides = cover
    assert proj["xl"] > proj["xr"] and proj["zb"] > proj["zt"]  # grow inward
    # interior pad is concentric
    ip = foundation.projections(2.0, 2.0, 0.30, 0.45, "interior", cover=0.05)
    assert ip["xp"] == 0.0 and ip["zp"] == 0.0
    assert abs(ip["xl"] - ip["xr"]) < 1e-9


def test_size_isolated_interior_is_ok_and_constructible():
    rec = foundation.size_isolated(
        {"l": 0.30, "b": 0.60}, {"p": 900.0, "mx": 30.0, "mz": 15.0},
        "interior")
    assert rec["ok"] is True
    assert rec["D"] >= foundation.default_foundation_params()["min_depth_m"]
    assert rec["aspect"] <= foundation.default_foundation_params()["aspect_max"]
    s = rec["service"]
    assert s["qmax_kpa"] <= s["sbc_gross_kpa"] + 1e-6
    assert s["contact_fraction"] >= 2.0 / 3.0 - 1e-6


def test_size_isolated_corner_keeps_boundary_at_cover():
    rec = foundation.size_isolated(
        {"l": 0.30, "b": 0.45}, {"p": 450.0, "mx": 20.0, "mz": 12.0}, "corner")
    assert rec["projections"]["xr"] == 0.05
    assert rec["projections"]["zt"] == 0.05


def test_size_isolated_is_deterministic():
    args = ({"l": 0.30, "b": 0.60}, {"p": 900.0, "mx": 30.0, "mz": 15.0},
            "edge_x")
    assert (foundation.size_isolated(*args)
            == foundation.size_isolated(*args))


def test_bigger_load_does_not_shrink_pad():
    small = foundation.size_isolated(
        {"l": 0.30, "b": 0.60}, {"p": 400.0, "mx": 10.0, "mz": 5.0}, "interior")
    big = foundation.size_isolated(
        {"l": 0.30, "b": 0.60}, {"p": 1200.0, "mx": 40.0, "mz": 20.0}, "interior")
    assert big["plan_area_m2"] >= small["plan_area_m2"]


def test_development_length_fe415_t12():
    # Ld = 0.87 * fy * dia / (4 * tau_bd)  = 0.87*415*12/(4*2.24) ~ 483.5 mm
    assert abs(foundation.dev_length_mm() - 483.5) < 1.0
