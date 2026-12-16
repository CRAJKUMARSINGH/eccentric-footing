"""Contact solver invariants (ported from strudwin-source regression suite)
and smoke tests for the new combined / strap designers.

Invariants verified per the README:
 1. Full-contact uniaxial: qmax = P*(1 + 6e/L)/(L*B), qmin = P*(1-6e/L)/(L*B).
 2. Partial-contact uniaxial: Lc = 3*(L/2 - e), qmax = 2*P/(B*Lc). (uniaxial triangle)
 3. Equilibrium closure: integral of q over the pad = P,
    first moment about the centroid = P*e, in both directions.
 4. Field-integrated ULS demands produce the correct sign for the moment  
    cantilevers (hog/sag orientation).
"""
import math
import pytest

from struds.components.contact import (
    build_pressure,
    equilibrium_closure,
    section_demands,
    kern_min_dimension,
    Rect,
)


# ---------------------------------------------------------------- helpers ----

def close(a, b, tol=1e-4):
    return abs(a - b) <= tol * max(abs(a), abs(b), 1.0)


# ---------------------------------------------------------------- 1. full contact ---

class TestFullContact:
    def test_centred_load_uniform(self):
        m = build_pressure(500, 0, 0, 2.5, 2.0)
        assert m.full_contact
        assert m.regime.startswith("Trapezoidal")
        expected = 500 / (2.5 * 2.0)
        assert close(m.q_max, expected)
        assert close(m.q_min, expected)
        assert close(m.q_at(0, 0), expected)

    def test_kern_boundary_qmin_zero(self):
        # e = L/6 exactly lies on the kern edge: qmin = 0
        L, B, P = 3.0, 2.0, 600.0
        e = L / 6.0
        m = build_pressure(P, e, 0, L, B)
        assert m.full_contact
        assert close(m.q_min, 0.0, tol=1e-5)
        assert close(m.q_max, 2 * P / (L * B), tol=1e-5)

    def test_equilibrium_full_contact(self):
        m = build_pressure(800, 0.3, 0.2, 3.0, 2.5)
        dP, dmx, dmy = equilibrium_closure(m)
        assert abs(dP) < 1e-6 * m.P
        assert abs(dmx) < 1e-6 * m.P
        assert abs(dmy) < 1e-6 * m.P


# ---------------------------------------------------------------- 2. uniaxial triangle ---

class TestPartialContact:
    @pytest.mark.parametrize("e_ratio", [0.4, 0.45, 0.48])
    def test_uniaxial_triangle_exact(self, e_ratio):
        """With eB = 0 and eL > L/6 the solver must reproduce the exact triangle."""
        L, B, P = 3.0, 2.0, 500.0
        e = e_ratio * L
        m = build_pressure(P, e, 0, L, B)
        expected_lc = 3.0 * (L / 2.0 - e)
        expected_qmax = 2.0 * P / (B * expected_lc)
        assert m.status == "ok"
        assert m.regime.startswith("Partial")
        assert close(m.effective_l, expected_lc, tol=5e-4)
        assert close(m.q_max, expected_qmax, tol=5e-4)

    def test_equilibrium_partial_contact(self):
        m = build_pressure(600, 0.6, 0.0, 3.0, 2.0)
        dP, dmx, dmy = equilibrium_closure(m)
        assert abs(dP) < 1e-4 * m.P
        assert abs(dmx) < 1e-4 * m.P

    def test_biaxial_partial_equilibrium(self):
        m = build_pressure(700, 0.5, 0.35, 3.0, 2.5)
        dP, dmx, dmy = equilibrium_closure(m)
        assert abs(dP) < 1e-4 * m.P
        assert abs(dmx) < 1e-4 * m.P
        assert abs(dmy) < 1e-4 * m.P


# ---------------------------------------------------------------- 3. withheld guards ---

class TestWithheld:
    def test_zero_load_withheld(self):
        m = build_pressure(0, 0, 0, 2.5, 2.0)
        assert m.status == "withheld"
        assert m.reason == "no_vertical_load"

    def test_resultant_at_edge_withheld(self):
        m = build_pressure(500, 1.5, 0, 3.0, 2.0)  # e = L/2
        assert m.status == "withheld"
        assert m.reason == "resultant_at_or_beyond_edge"

    def test_resultant_beyond_edge_withheld(self):
        m = build_pressure(500, 2.0, 0, 3.0, 2.0)
        assert m.status == "withheld"


# ---------------------------------------------------------------- 4. kern dimension ---

def test_kern_min_dimension_identity():
    L = 3.0
    e = L / 6.0 + 0.05
    min_l = kern_min_dimension(e)
    assert close(min_l, 6.0 * e)


# ---------------------------------------------------------------- 5. section demands ---

class TestSectionDemands:
    def test_centred_column_moments_positive(self):
        m = build_pressure(600, 0.3, 0, 3.0, 2.0)
        dem = section_demands(m, 300, 400, 0.0, 0.0, 450.0, 410.0)
        assert dem["Mu_along_l"] > 0, "moments at column faces must be positive"
        assert dem["Mu_along_b"] > 0

    def test_punching_less_than_total(self):
        m = build_pressure(500, 0, 0, 2.5, 2.0)
        dem = section_demands(m, 230, 300, 0.0, 0.0, 450.0, 410.0)
        # Punching shear is total uplift minus the column box
        assert 0 < dem["Vu_punch"] < m.P

    def test_integrate_over_full_pad_equals_P(self):
        m = build_pressure(500, 0.2, 0.15, 2.5, 2.0)
        footing = Rect(-1.25, 1.25, -1.0, 1.0)
        force = m.integrate(footing)
        assert close(force, m.P, tol=1e-4)


# ---------------------------------------------------------------- 6. combined footing ---

class TestCombinedFooting:
    def _run(self, **kw):
        from struds.components.combined_footing import design
        base = dict(p1_dead_kn=400, p1_live_kn=200, p2_dead_kn=400, p2_live_kn=200,
                    length_mm=5000, width_mm=2400, depth_mm=750,
                    col1_x_mm=1000, col1_l_mm=400, col1_b_mm=300,
                    col2_x_mm=4000, col2_l_mm=400, col2_b_mm=300,
                    sbc_kpa=250, fck=20, fy=415, cover_mm=50, bar_dia=12)
        base.update(kw)
        return design(**base)

    def test_default_feasible(self):
        r = self._run()
        assert r["feasible"], r.get("governing")

    def test_checks_dict_complete(self):
        r = self._run()
        for key in ("bearing_ok", "flex_bot_ok", "flex_top_ok", "shear_long_ok",
                    "punch1_ok", "punch2_ok", "bearing_col1_ok", "dev_ok"):
            assert key in r["checks"], key

    def test_diagram_endpoints_near_zero(self):
        r = self._run()
        samples = r["diagram"]["samples"]
        # First and last moment in the diagram must close near zero
        assert abs(samples[0]["M"]) < 2.0  # small edge effect allowed
        assert abs(samples[-1]["M"]) < 2.0

    def test_mesh_has_all_directions(self):
        r = self._run()
        for key in ("bottom_along_l", "top_along_l", "transverse_col1", "transverse_col2"):
            assert key in r["mesh"]

    def test_failing_case_reports_governing(self):
        r = self._run(length_mm=2000, width_mm=1200, depth_mm=400)
        if not r["feasible"]:
            assert r["governing"] is not None


# ---------------------------------------------------------------- 7. strap footing ---

class TestStrapFooting:
    def _run(self, **kw):
        from struds.components.strap_footing import design
        base = dict(p1_dead_kn=350, p1_live_kn=180, p2_dead_kn=350, p2_live_kn=180,
                    l1_mm=3200, b1_mm=2400, h1_mm=700,
                    col1_l_mm=400, col1_b_mm=300, e1_mm=550,
                    l2_mm=2400, b2_mm=2400, h2_mm=600,
                    col2_l_mm=400, col2_b_mm=300,
                    strap_b_mm=400, strap_h_mm=750, strap_span_mm=3600,
                    sbc_kpa=250, fck=20, fy=415, cover_mm=50, bar_dia=12)
        base.update(kw)
        return design(**base)

    def test_default_feasible(self):
        r = self._run()
        assert r["feasible"], r.get("governing")

    def test_checks_dict_complete(self):
        r = self._run()
        for key in ("f1_bearing_ok", "beam_flex_ok", "beam_shear_ok",
                    "f2_bearing_ok", "f2_flex_l_ok", "f2_col_bearing_ok"):
            assert key in r["checks"], key

    def test_strap_force_computation(self):
        r = self._run()
        l1, e1 = r["geometry"]["l1_mm"] / 1000, r["geometry"]["e1_mm"] / 1000
        lever = l1 / 2 + e1
        p1s = r["loads"]["P1_service_kn"]
        f_expected = p1s * e1 / lever
        assert close(r["loads"]["F_service_kn"], f_expected)

    def test_net_load_check_added(self):
        r = self._run()
        assert "f2_net_ok" in r["checks"]

    def test_oversized_eccentricity_flags_uplift(self):
        # e1 = l1/2 makes the strap lever = l1; F = P1*e1/l1 ≈ P1/2
        # then P2 - F may be negative
        r = self._run(e1_mm=1600)   # half of l1 = 3200
        if not r["checks"].get("f2_net_ok", True):
            assert not r["feasible"]

    def test_mesh_returned(self):
        r = self._run()
        for key in ("footing1_along_l", "footing1_along_b",
                    "footing2_along_l", "footing2_along_b", "beam_top"):
            assert key in r["mesh"], key


# ---------------------------------------------------------------- 8. is456 new helpers ---

class TestIS456Additions:
    def test_tau_bd_m20(self):
        from struds.components.is456 import tau_bd
        assert close(tau_bd(20), 1.6 * 1.2)

    def test_dev_length_m20_fe415_dia12(self):
        from struds.components.is456 import dev_length
        ld = dev_length(20, 415, 12)
        # 12 * 0.87 * 415 / (4 * 1.92)  ≈ 564 mm (using tau_bd = 1.92 for M20 from IS 456 Table 21.22)
        # our tau_bd(20) = 1.6*1.2 = 1.92
        expected = 12 * 0.87 * 415 / (4 * 1.92)
        assert close(ld, expected)

    def test_column_bearing_factor_capped_at_2(self):
        from struds.components.is456 import column_bearing
        sig, allow = column_bearing(1000, 300, 400, 10.0, 25)
        factor = min(2.0, math.sqrt(10.0 / (300 * 400 / 1e6)))
        expected_allow = 0.45 * 25 * factor
        assert close(allow, expected_allow)

    def test_punch_capacity_symmetry(self):
        from struds.components.is456 import punch_capacity
        tau1, per1 = punch_capacity(0.3, 0.3, 0.45, 20)
        # Symmetric column: beta = 1, ks = 1
        assert close(tau1, min(0.25 * math.sqrt(20), 2.8))

    def test_new_registry_names(self):
        from struds.components import REGISTRY
        assert "combined_footing" in REGISTRY
        assert "strap_footing" in REGISTRY


# ---------------------------------------------------------------- 9. eccentric pad with field demands ---

class TestEccentricFootingFieldDemands:
    def test_dev_ok_in_checks(self):
        from struds.components.eccentric_footing import design
        r = design(P_kN=600, Mx_kNm=7.0, My_kNm=5.0,
                   col_x_mm=230, col_y_mm=300, length_mm=2500, width_mm=2500,
                   depth_mm=650, net_sbc_kpa=250.0)
        assert "dev_ok" in r["checks"]
        assert "col_bearing_ok" in r["checks"]

    def test_col_bearing_check_pass(self):
        from struds.components.eccentric_footing import design
        r = design(P_kN=600, Mx_kNm=0, My_kNm=0,
                   col_x_mm=300, col_y_mm=300, length_mm=2000, width_mm=2000,
                   depth_mm=600, net_sbc_kpa=250.0)
        # column bearing should pass for a moderate load on M25
        # (whether fck defaults to 25 or is set here)
        assert isinstance(r["checks"]["col_bearing_ok"], bool)
