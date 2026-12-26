"""Golden fixtures for RAJAT VILLA eccentric pad footings.

These tests freeze the *observable* outputs of the typed public API
(DesignRequest -> design_typed / check_typed) for the pads that the engine
can converge, and assert CodeViolation for the boundary edge pads that
require a strap beam.

Design basis (AGENTS.md):
  Material:  M25/Fe415
  SBC:       250 kN/m2 net
  Df:        750 mm
  Cover:     50 mm
  Loads:     Pu from STRUDS schedule; ULS moments = 1.5 x service WMx/WMy

FG position map (AGENTS.md, project_basis.py):
  FG1/FG3    corner
  FG4/FG5/FG6/FG7/FG8/FG10  edge_x (boundary -- strap required)
  FG2/FG9    interior (center, concentric pad)

Golden values captured 2026-12-24 from the typed facade (design_typed).
When updating: re-run python _probe_facade.py from the repo root, paste in the
new numbers, and annotate why they moved.
The +/-50 mm geometry and +/-5 kPa pressure tolerances absorb rounding from the
50 mm / 25 mm growth step; tighter numbers require tightening both.
"""
from __future__ import annotations

import pytest

from struds.components.eccentric_footing import (
    ColumnStub,
    Constraints,
    ContactStatus,
    DesignRequest,
    Loads,
    Material,
    Soil,
    bearing_pressure_typed,
    check_typed,
    design_typed,
    eccentricity,
    kern_ok,
)
from struds.errors import CodeViolation

# ---------------------------------------------------------------------------
# Shared design basis
# ---------------------------------------------------------------------------

RAJAT_SOIL = Soil(sbc_kpa=250.0, gamma_soil=18.0)
RAJAT_MAT  = Material(fck=25.0, fy=415.0)


def _req(col_bx, col_by, N, Mx=0.0, My=0.0, position="interior",
         overhang=50.0, start_L=None, start_B=None, start_D=None):
    """Build a DesignRequest from compact field values."""
    return DesignRequest(
        column=ColumnStub(bx=col_bx, by=col_by, cover_mm=50.0),
        loads=Loads(N=N, Mx=Mx, My=My),
        soil=RAJAT_SOIL,
        material=RAJAT_MAT,
        constraints=Constraints(
            position=position,
            outer_overhang_mm=overhang,
            max_depth_mm=750.0,     # founding depth is the ceiling for this project
            max_plan_mm=6000.0,
            max_iterations=200,
        ),
        start_L=start_L,
        start_B=start_B,
        start_D=start_D,
    )


# Factored loads: axial = Pu1 from STRUDS schedule; moments = 1.5 x WMx/WMy.
_FG1_FG3_REQ = _req(230, 300, 1019.858, Mx=1.5*7.330,  My=1.5*5.814,  position="corner")
_FG9_REQ     = _req(230, 450, 1628.669, Mx=1.5*35.684, My=0.0,         position="interior", overhang=50.0)
_FG2_REQ     = _req(230, 300,  694.227, Mx=1.5*7.330,  My=1.5*5.814,  position="interior", overhang=50.0)

# Edge pads -- strap required; these must raise CodeViolation.
_FG4_FG5_REQ = _req(380, 450, 1917.451, Mx=1.5*6.611,  My=1.5*35.502, position="edge_x", overhang=50.0)
_FG6_REQ     = _req(380, 450, 1984.881, Mx=1.5*3.200,  My=1.5*36.533, position="edge_x", overhang=50.0)
_FG7_REQ     = _req(305, 525, 1984.881, Mx=1.5*3.200,  My=1.5*36.533, position="edge_x", overhang=50.0)
_FG8_FG10_REQ= _req(230, 300,  603.863, Mx=1.5*3.433,  My=1.5*5.492,  position="edge_x", overhang=50.0)


# ---------------------------------------------------------------------------
# FG1 / FG3 -- corner pad
# Golden 2026-12-24: 2900 x 2900 x 600 mm, FULL_CONTACT, qmax=171.5 kPa
# The facade seeds the starting pad large enough to hold the derived overhang
# (~1259 mm), so the resultant sits well inside the kern and the solver
# returns FULL_CONTACT.
# ---------------------------------------------------------------------------

class TestFG1FG3Corner:
    """Corner pad under moderate eccentric load."""

    def test_converges_to_feasible_pad(self):
        result = design_typed(_FG1_FG3_REQ)
        assert result.single_pad_ok, "FG1/FG3 must converge to a feasible pad"

    def test_geometry_within_tolerance(self):
        result = design_typed(_FG1_FG3_REQ)
        # Golden: 2900 x 2900 x 600 mm; allow +/-50 mm growth-step tolerance.
        assert abs(result.L - 2900) <= 50, f"L={result.L}"
        assert abs(result.B - 2900) <= 50, f"B={result.B}"
        assert abs(result.D -  600) <= 50, f"D={result.D}"

    def test_full_contact_pressure(self):
        result = design_typed(_FG1_FG3_REQ)
        assert result.pressure.status == ContactStatus.FULL_CONTACT
        # qmax ~171.5 kPa; well inside net SBC + overburden ~263.5 kPa
        assert result.pressure.q_max_kpa == pytest.approx(171.5, abs=5.0)
        assert result.pressure.q_min_kpa > 80.0
        assert result.pressure.contact_fraction == pytest.approx(1.0, abs=0.001)

    def test_shear_checks_pass(self):
        result = design_typed(_FG1_FG3_REQ)
        assert result.shear.one_way_ok, "one-way shear must pass"
        assert result.shear.punching_ok, "punching shear must pass"

    def test_rebar_non_trivial(self):
        result = design_typed(_FG1_FG3_REQ)
        assert result.rebar.As_x_mm2 > 500, f"As_x={result.rebar.As_x_mm2}"
        assert result.rebar.As_y_mm2 > 500, f"As_y={result.rebar.As_y_mm2}"
        assert result.rebar.bar_suggestion != ""

    def test_no_strap_recommendation(self):
        result = design_typed(_FG1_FG3_REQ)
        assert not result.strap_recommended

    def test_deterministic(self):
        a = design_typed(_FG1_FG3_REQ)
        b = design_typed(_FG1_FG3_REQ)
        assert a.L == b.L and a.B == b.B and a.D == b.D


# ---------------------------------------------------------------------------
# FG9 -- interior center pad (high Mx from large service moment)
# Golden 2026-12-24: 4300 x 5850 x 750 mm, FULL_CONTACT, qmax=88.4 kPa
# Large pad driven by flexure and punching; depth capped at Df=750 mm so
# the plan grows to satisfy the section checks.
# ---------------------------------------------------------------------------

class TestFG9Interior:
    """Center pad with significant uniaxial moment."""

    def test_converges_to_feasible_pad(self):
        result = design_typed(_FG9_REQ)
        assert result.single_pad_ok

    def test_geometry_within_tolerance(self):
        result = design_typed(_FG9_REQ)
        # Golden: 4300 x 5850 x 750 mm
        assert abs(result.L - 4300) <= 50
        assert abs(result.B - 5850) <= 50
        assert abs(result.D -  750) <= 50

    def test_full_contact(self):
        result = design_typed(_FG9_REQ)
        assert result.pressure.status == ContactStatus.FULL_CONTACT
        # qmax ~88.4 kPa (very low -- large area)
        assert result.pressure.q_max_kpa == pytest.approx(88.4, abs=5.0)
        assert result.pressure.q_min_kpa == pytest.approx(84.0, abs=5.0)
        assert result.pressure.contact_fraction == pytest.approx(1.0, abs=0.001)

    def test_shear_checks_pass(self):
        result = design_typed(_FG9_REQ)
        assert result.shear.one_way_ok
        assert result.shear.punching_ok

    def test_rebar_covers_demand(self):
        result = design_typed(_FG9_REQ)
        # 4300 x 5850 mm pad with ~1900 kN total -- substantial steel
        assert result.rebar.As_x_mm2 > 3000
        assert result.rebar.As_y_mm2 > 3000


# ---------------------------------------------------------------------------
# FG2 -- interior center pad (small load)
# Golden 2026-12-24: 1600 x 2000 x 525 mm, FULL_CONTACT, qmax=257.9 kPa
# Compact footprint; q_max close to SBC (fine -- bearing_ok is True).
# ---------------------------------------------------------------------------

class TestFG2Interior:
    """Small center pad near the SBC limit."""

    def test_converges_to_feasible_pad(self):
        result = design_typed(_FG2_REQ)
        assert result.single_pad_ok

    def test_geometry_within_tolerance(self):
        result = design_typed(_FG2_REQ)
        # Golden: 1600 x 2000 x 525 mm
        assert abs(result.L - 1600) <= 50
        assert abs(result.B - 2000) <= 50
        assert abs(result.D -  525) <= 50

    def test_full_contact(self):
        result = design_typed(_FG2_REQ)
        assert result.pressure.status == ContactStatus.FULL_CONTACT
        # qmax ~257.9 kPa; inside gross SBC ~263.5 kPa
        assert result.pressure.q_max_kpa == pytest.approx(257.9, abs=5.0)
        assert result.pressure.q_min_kpa == pytest.approx(216.9, abs=5.0)
        assert result.raw["checks"]["bearing_ok"] is True

    def test_shear_and_rebar(self):
        result = design_typed(_FG2_REQ)
        assert result.shear.one_way_ok
        assert result.shear.punching_ok
        assert result.rebar.As_x_mm2 > 300

    def test_start_size_explicit(self):
        """Explicit starting geometry that already passes all checks."""
        req = _req(230, 300, 694.227, Mx=1.5*7.330, My=1.5*5.814,
                   position="interior", overhang=50.0,
                   start_L=1600.0, start_B=2000.0, start_D=525.0)
        result = design_typed(req)
        assert result.single_pad_ok
        assert result.L == pytest.approx(1600.0, abs=50)
        assert result.B == pytest.approx(2000.0, abs=50)


# ---------------------------------------------------------------------------
# FG4/FG5, FG6, FG7, FG8/FG10 -- boundary edge pads (strap required)
# These must raise CodeViolation because a single isolated pad at 50 mm
# overhang on the boundary side cannot satisfy bearing at 250 kPa SBC.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("label,req", [
    ("FG4_FG5",   _FG4_FG5_REQ),
    ("FG6",       _FG6_REQ),
    ("FG7",       _FG7_REQ),
    ("FG8_FG10",  _FG8_FG10_REQ),
])
def test_boundary_edge_pads_require_strap(label, req):
    """Edge pads with large moment-to-load ratios cannot converge as isolated
    pads at 50 mm boundary overhang.  The engine signals this via CodeViolation
    so the calling code switches to a strap-beam design.
    """
    with pytest.raises(CodeViolation) as exc_info:
        design_typed(req)
    cv = exc_info.value
    assert cv.field in ("bearing_ok", "contact_ok", "punch_ok",
                        "oneway_x_ok", "oneway_y_ok"), (
        f"{label}: unexpected governing field {cv.field!r}"
    )
    # The last-attempt result is attached so the caller can inspect it.
    assert hasattr(cv, "result"), f"{label}: CodeViolation must carry .result"


# ---------------------------------------------------------------------------
# Hard-limit test
# ---------------------------------------------------------------------------

def test_absurd_load_raises_code_violation():
    """A load no isolated pad can carry must raise CodeViolation."""
    req = _req(300, 450, 50_000.0, position="interior")
    with pytest.raises(CodeViolation):
        design_typed(req)


# ---------------------------------------------------------------------------
# Pure-function helpers: eccentricity()
# ---------------------------------------------------------------------------

class TestEccentricity:
    def test_zero_moments(self):
        ex, ey = eccentricity(500.0, 0.0, 0.0)
        assert ex == pytest.approx(0.0)
        assert ey == pytest.approx(0.0)

    def test_uniaxial_mx(self):
        # Mx=100 kNm, N=500 kN -> ey = Mx/N * 1000 = 200 mm
        _, ey = eccentricity(500.0, 100.0, 0.0)
        assert ey == pytest.approx(200.0, rel=1e-6)

    def test_uniaxial_my(self):
        # My=50 kNm, N=250 kN -> ex = 200 mm
        ex, _ = eccentricity(250.0, 0.0, 50.0)
        assert ex == pytest.approx(200.0, rel=1e-6)

    def test_zero_axial_returns_zero(self):
        assert eccentricity(0.0, 100.0, 50.0) == (0.0, 0.0)


# ---------------------------------------------------------------------------
# Pure-function helpers: kern_ok()
# ---------------------------------------------------------------------------

class TestKernOk:
    def test_centred_load_in_kern(self):
        assert kern_ok(3.0, 2.0, 0.0, 0.0) is True

    def test_at_kern_boundary_in_x(self):
        assert kern_ok(3.0, 2.0, 0.5, 0.0) is True

    def test_just_outside_kern_x(self):
        assert kern_ok(3.0, 2.0, 0.51, 0.0) is False

    def test_at_kern_boundary_in_y(self):
        assert kern_ok(3.0, 2.0, 0.0, 1.0 / 3.0) is True

    def test_just_outside_kern_y(self):
        assert kern_ok(3.0, 2.0, 0.0, 0.34) is False

    def test_biaxial_inside(self):
        assert kern_ok(3.0, 2.0, 0.4, 0.3) is True

    def test_biaxial_outside(self):
        assert kern_ok(3.0, 2.0, 0.6, 0.4) is False


# ---------------------------------------------------------------------------
# Pure-function helpers: bearing_pressure_typed()
# ---------------------------------------------------------------------------

class TestBearingPressureTyped:
    def test_centred_load_full_contact(self):
        pr = bearing_pressure_typed(3.0, 2.0, 600.0, 0.0, 0.0)
        assert pr.status == ContactStatus.FULL_CONTACT
        expected = 600.0 / (3.0 * 2.0)
        assert pr.q_max_kpa == pytest.approx(expected, rel=1e-4)
        assert pr.q_min_kpa == pytest.approx(expected, rel=1e-4)
        assert pr.contact_fraction == pytest.approx(1.0, abs=0.001)

    def test_kern_boundary_qmin_zero(self):
        L, B, N = 3.0, 2.0, 600.0
        My = N * (L / 6.0)
        pr = bearing_pressure_typed(L, B, N, 0.0, My)
        assert pr.status == ContactStatus.FULL_CONTACT
        assert pr.q_min_kpa == pytest.approx(0.0, abs=0.5)

    def test_partial_contact_high_eccentricity(self):
        L, B, N = 2.0, 1.5, 300.0
        My = N * 0.4   # e_x = 0.4 m > L/6 = 0.333 m
        pr = bearing_pressure_typed(L, B, N, 0.0, My)
        assert pr.status == ContactStatus.PARTIAL_CONTACT
        assert pr.q_min_kpa == pytest.approx(0.0, abs=0.5)
        assert pr.contact_fraction < 1.0

    def test_corner_pressures_populated(self):
        pr = bearing_pressure_typed(3.0, 2.0, 600.0, 0.0, 0.0)
        assert set(pr.corners.keys()) == {"NW", "NE", "SE", "SW"}
        for v in pr.corners.values():
            assert v > 0.0


# ---------------------------------------------------------------------------
# check_typed() -- single-pass verification
# ---------------------------------------------------------------------------

class TestCheckTyped:
    def test_adequate_size_is_feasible(self):
        result = check_typed(_FG2_REQ, L=1600.0, B=2000.0, D=525.0)
        assert result.single_pad_ok

    def test_undersized_pad_is_not_feasible(self):
        result = check_typed(_FG2_REQ, L=800.0, B=800.0, D=350.0)
        assert not result.single_pad_ok
        assert result.strap_recommended

    def test_geometry_matches_input(self):
        result = check_typed(_FG2_REQ, L=2200.0, B=2200.0, D=650.0)
        assert result.L == pytest.approx(2200.0)
        assert result.B == pytest.approx(2200.0)
        assert result.D == pytest.approx(650.0)
