"""G3 migration: canonical twin of struds-design-automation/tests/test_txt_patches.py.

Covers all Txt.txt patch-set defect fixes:
  PATCH-W01  Qty unit safety
  PATCH-W02  tau_c grade-aware + corrected M25 tail
  PATCH-W03  _bars never under-provides
  PATCH-W04  KeyError on qmax fixed (resultant at/beyond edge)
  PATCH-W04  typed error hierarchy
  PATCH-W16  partial-contact regression set

Kept as a verbatim copy of the packaged-suite source so that
test_layer_parity.py G3 (xfail strict) can go green once every
test name from the packaged suite has a twin here.
"""
from __future__ import annotations

import math
import pytest


# ── PATCH-W01  Qty ────────────────────────────────────────────────────────────
class TestQty:
    def test_round_trip_mm_to_m(self):
        from struds.units import mm, m
        q = mm(1500)
        assert math.isclose(q.to("m").value, 1.5)

    def test_round_trip_kpa_to_mpa(self):
        from struds.units import kPa, MPa
        q = kPa(250)
        assert math.isclose(q.to("MPa").value, 0.25)

    def test_addition_same_group(self):
        from struds.units import kN
        assert math.isclose((kN(100) + kN(50)).value, 150)

    def test_cross_group_raises(self):
        from struds.units import kN, kNm
        with pytest.raises(TypeError):
            _ = kN(100) + kNm(50)

    def test_comparison(self):
        from struds.units import mm
        assert mm(100) < mm(200)
        assert mm(200) >= mm(200)

    def test_scalar_mul(self):
        from struds.units import kN
        q = kN(10) * 3
        assert math.isclose(q.value, 30)


# ── PATCH-W02  tau_c grade-aware ─────────────────────────────────────────────
class TestTauC:
    def test_m25_at_pt050(self):
        from struds.codes.tables import tau_c
        assert math.isclose(tau_c(0.50, 25.0), 0.49, rel_tol=1e-3)

    def test_m25_tail_fixed_at_pt300(self):
        """Old M25 table capped at 0.86; correct value is 0.92."""
        from struds.codes.tables import tau_c
        assert math.isclose(tau_c(3.00, 25.0), 0.92, rel_tol=1e-3)

    def test_m20_less_than_m25(self):
        from struds.codes.tables import tau_c
        assert tau_c(1.00, 20.0) < tau_c(1.00, 25.0)

    def test_m40_greater_than_m25(self):
        from struds.codes.tables import tau_c
        assert tau_c(1.00, 40.0) > tau_c(1.00, 25.0)

    def test_m35_uses_m30_floor(self):
        """M35 is not a table key; floor grade M30 is used."""
        from struds.codes.tables import tau_c
        assert math.isclose(tau_c(1.00, 35.0), tau_c(1.00, 30.0))

    def test_interpolation_between_rows(self):
        from struds.codes.tables import tau_c
        lo = tau_c(1.00, 25.0)
        hi = tau_c(1.25, 25.0)
        mid = tau_c(1.125, 25.0)
        assert lo < mid < hi

    def test_tau_c_max_m25(self):
        from struds.codes.tables import tau_c_max
        assert math.isclose(tau_c_max(25.0), 3.1)

    def test_mu_lim_fe415(self):
        from struds.codes.tables import mu_lim_factor
        assert math.isclose(mu_lim_factor(415), 0.138)

    def test_mu_lim_fe500(self):
        from struds.codes.tables import mu_lim_factor
        assert math.isclose(mu_lim_factor(500), 0.133)

    def test_strap_footing_uses_grade(self):
        """_tau_c in strap_footing must accept fck kwarg without error."""
        from struds.design.strap_footing import _tau_c
        v20 = _tau_c(1.00, 20.0)
        v40 = _tau_c(1.00, 40.0)
        assert v20 < v40


# ── PATCH-W03  _bars never under-provides ────────────────────────────────────
class TestBars:
    def _bars(self, ast, width, dia, cov=50):
        from struds.design.strap_footing import _bars
        return _bars(ast, width, dia, cov)

    def test_provided_ge_required(self):
        for ast in (200, 500, 1200, 2500):
            n, prov, spc = self._bars(ast, 2000, 16)
            assert prov >= ast - 1e-3, f"under-provides at ast={ast}: {prov:.1f} < {ast}"

    def test_spacing_le_200(self):
        _, _, spc = self._bars(300, 1500, 16)
        assert spc <= 200

    def test_min_two_bars(self):
        n, _, _ = self._bars(1.0, 500, 10)
        assert n >= 2

    def test_narrow_width_still_ok(self):
        """400 mm wide pad — must not give spacing under 75 mm."""
        n, prov, spc = self._bars(600, 400, 12)
        assert spc >= 75


# ── PATCH-W04  KeyError fix on resultant-at-edge ─────────────────────────────
class TestQmaxAlwaysPresent:
    """design_single_pad must never raise KeyError regardless of eccentricity."""

    def _run(self, pos, e_factor=0.0):
        from struds.design.strap_footing import design_single_pad
        result = design_single_pad(
            col_b=300, col_l=300,
            P1_kN=400, WMx_kNm=60 * (1 + e_factor), WMy_kNm=60 * (1 + e_factor),
            pos=pos, sbc_kPa=250,
        )
        assert isinstance(result.q_max, float)
        assert math.isfinite(result.q_max) or result.q_max == 1e9

    def test_corner_in_kern(self):        self._run("corner")
    def test_corner_large_moment(self):   self._run("corner", e_factor=5)
    def test_edge_x_large_moment(self):   self._run("edge_x", e_factor=5)
    def test_edge_y_large_moment(self):   self._run("edge_y", e_factor=5)


# ── PATCH-W04  typed errors ───────────────────────────────────────────────────
class TestErrors:
    def test_hierarchy(self):
        from struds.errors import (
            StrudsError, InputError, CodeViolation, GeometryError, InteropError
        )
        assert issubclass(InputError, StrudsError)
        assert issubclass(CodeViolation, StrudsError)
        assert issubclass(GeometryError, StrudsError)
        assert issubclass(InteropError, StrudsError)

    def test_code_violation_carries_clause(self):
        from struds.errors import CodeViolation
        exc = CodeViolation("IS456:34.1", "no feasible pad")
        assert exc.clause == "IS456:34.1"
        assert "no feasible pad" in str(exc)

    def test_input_error_is_catchable_as_base(self):
        from struds.errors import StrudsError, InputError
        with pytest.raises(StrudsError):
            raise InputError("bad sbc")


# ── PATCH-W16  partial-contact regression set ────────────────────────────────
class TestPartialContact:
    """Every bearing status from design_single_pad must return without KeyError."""

    def _pad(self, WM_x, WM_y, pos="interior"):
        from struds.design.strap_footing import design_single_pad
        return design_single_pad(
            col_b=230, col_l=300, P1_kN=694, WMx_kNm=WM_x, WMy_kNm=WM_y,
            pos=pos, sbc_kPa=250,
        )

    def test_full_contact_case(self):
        r = self._pad(7.33, 5.81)
        assert r.contact_frac == 1.0

    def test_partial_contact_high_moment(self):
        r = self._pad(80, 70)
        assert r.contact_frac >= 0 or not r.all_ok

    def test_very_large_moment_no_keyerror(self):
        """Resultant beyond edge — must not raise, must flag not ok."""
        r = self._pad(500, 500, pos="corner")
        assert r is not None
        assert not r.all_ok

    def test_contact_fraction_in_range(self):
        for wm in (5, 20, 50, 150):
            r = self._pad(wm, wm)
            assert 0.0 <= r.contact_frac <= 1.0, f"frac out of range at wm={wm}"
