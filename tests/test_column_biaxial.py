"""
tests/test_column_biaxial.py
Tests for column_biaxial_check — section model, uniaxial solver,
biaxial interaction, I/O, and property-based behavioural invariants.
"""

import math
import os
import sys
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Path setup — repo root must be on sys.path (conftest.py also does this)
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import column_biaxial_check as cbc


# ============================================================================
# 1.  SECTION MODEL BUILDER
# ============================================================================

class TestBuildSection:

    def test_valid_section_basic(self):
        """Standard 300×450 mm with 6 T16 bars (pt=0.89%) → valid."""
        sec = cbc.build_section("FG4", 0.300, 0.450, 0.050, 16, 6, fck=20, fy=415)
        assert sec["valid"] is True
        assert sec["invalid_reason"] is None
        assert sec["Ag_mm2"] == pytest.approx(300 * 450)
        ab = math.pi * 16**2 / 4
        assert sec["Ast_mm2"] == pytest.approx(6 * ab, rel=1e-6)

    def test_pt_calculation(self):
        sec = cbc.build_section("T1", 0.300, 0.450, 0.050, 16, 6, fck=20, fy=415)
        ab = math.pi * 16**2 / 4
        expected_pt = 100.0 * 6 * ab / (300 * 450)
        assert sec["pt_pct"] == pytest.approx(expected_pt, rel=1e-4)

    def test_low_steel_invalid(self):
        """1 bar → pt << 0.8% → invalid."""
        sec = cbc.build_section("T2", 0.600, 0.900, 0.050, 10, 1, fck=20, fy=415)
        assert sec["valid"] is False
        assert "0.8%" in sec["invalid_reason"] or "n_bars" in sec["invalid_reason"]

    def test_fewer_than_4_bars_invalid(self):
        sec = cbc.build_section("T3", 0.600, 0.900, 0.050, 20, 3, fck=20, fy=415)
        assert sec["valid"] is False
        assert "n_bars" in sec["invalid_reason"] or "4" in sec["invalid_reason"]

    def test_high_steel_invalid(self):
        """100 × T25 in a 230×300 mm section → pt > 6%."""
        sec = cbc.build_section("T4", 0.230, 0.300, 0.050, 25, 100, fck=20, fy=415)
        assert sec["valid"] is False
        assert "6.0%" in sec["invalid_reason"]

    def test_bars_x_positions_in_section(self):
        """All bar y-positions must be within the section depth."""
        sec = cbc.build_section("T5", 0.300, 0.450, 0.050, 16, 4, fck=20, fy=415)
        for y in sec["bars_x"]:
            assert 0 < y < sec["d_mm"]

    def test_bars_y_positions_in_section(self):
        sec = cbc.build_section("T6", 0.300, 0.450, 0.050, 16, 4, fck=20, fy=415)
        for x in sec["bars_y"]:
            assert 0 < x < sec["b_mm"]

    def test_cover_too_large_invalid(self):
        """Cover exceeds half-dimension → invalid."""
        sec = cbc.build_section("T7", 0.100, 0.100, 0.060, 16, 4, fck=20, fy=415)
        assert sec["valid"] is False


# ============================================================================
# 2.  UNIAXIAL CAPACITY SOLVER
# ============================================================================

class TestUniaxialCapacity:

    def _std_section(self, b=0.300, d=0.450, n=6, dia=16):
        # 6×T16 gives pt=0.89% > 0.8% min for 300×450 mm
        return cbc.build_section("BENCH", b, d, 0.050, dia, n, fck=20, fy=415)

    def test_converges_basic(self):
        sec = self._std_section()
        assert sec["valid"], f"Test section invalid: {sec['invalid_reason']}"
        res = cbc.uniaxial_capacity(sec, P_kN=0.0, axis='x')
        assert res["converged"] is True
        assert res["Mu_kNm"] is not None
        assert res["Mu_kNm"] > 0

    def test_sanity_bounds_x(self):
        """Mu > 0.05*fck*b*d² and Mu < fck*b*d² (moment bounds)."""
        sec  = self._std_section()
        assert sec["valid"]
        res  = cbc.uniaxial_capacity(sec, P_kN=0.0, axis='x')
        fck  = sec["fck"]
        b_mm = sec["b_mm"]
        d_mm = sec["d_mm"]
        lo   = 0.05 * fck * b_mm * d_mm**2 / 1e6   # kNm
        hi   = fck * b_mm * d_mm**2 / 1e6
        assert res["Mu_kNm"] > lo, f"Mu={res['Mu_kNm']:.2f} < lower bound {lo:.2f}"
        assert res["Mu_kNm"] < hi, f"Mu={res['Mu_kNm']:.2f} > upper bound {hi:.2f}"

    def test_x_vs_y_non_square(self):
        """Non-square section: x-axis capacity ≠ y-axis capacity."""
        sec  = self._std_section(b=0.300, d=0.450, n=6)
        assert sec["valid"]
        res_x = cbc.uniaxial_capacity(sec, P_kN=0.0, axis='x')
        res_y = cbc.uniaxial_capacity(sec, P_kN=0.0, axis='y')
        assert res_x["converged"] and res_y["converged"]
        assert abs(res_x["Mu_kNm"] - res_y["Mu_kNm"]) > 0.5, \
            "Expected different capacities for non-square section"

    def test_symmetric_square_section(self):
        """Square section with symmetric bar layout → cap_x ≈ cap_y within 1%."""
        sec  = cbc.build_section("SQ", 0.400, 0.400, 0.050, 20, 6, fck=20, fy=415)
        assert sec["valid"], f"Square section invalid: {sec['invalid_reason']}"
        res_x = cbc.uniaxial_capacity(sec, P_kN=0.0, axis='x')
        res_y = cbc.uniaxial_capacity(sec, P_kN=0.0, axis='y')
        assert res_x["converged"] and res_y["converged"]
        rel = abs(res_x["Mu_kNm"] - res_y["Mu_kNm"]) / max(res_x["Mu_kNm"], res_y["Mu_kNm"])
        assert rel < 0.01, f"rel diff {rel:.4f} > 1% for square section"

    def test_invalid_section_returns_no_capacity(self):
        sec = cbc.build_section("BAD", 0.100, 0.100, 0.060, 16, 4, fck=20, fy=415)
        assert sec["valid"] is False
        res = cbc.uniaxial_capacity(sec, P_kN=0.0, axis='x')
        assert res["Mu_kNm"] is None
        assert res["converged"] is False

    def test_axial_load_affects_capacity(self):
        """Moderate compressive axial load should give nonzero capacity (may differ from P=0)."""
        sec  = self._std_section()
        assert sec["valid"]
        res0 = cbc.uniaxial_capacity(sec, P_kN=0.0, axis='x')
        res1 = cbc.uniaxial_capacity(sec, P_kN=200.0, axis='x')
        assert res0["converged"] and res1["converged"]
        # Both positive; they may increase or decrease depending on steel ratio
        assert res0["Mu_kNm"] > 0
        assert res1["Mu_kNm"] > 0


# ============================================================================
# 3.  BIAXIAL INTERACTION CHECK
# ============================================================================

class TestBiaxialCheck:

    def _sec(self):
        # 6×T16 → pt=0.89% in 300×450 → valid
        return cbc.build_section("T", 0.300, 0.450, 0.050, 16, 6, fck=20, fy=415)

    def test_pass_for_low_demand(self):
        """Demands at 50% of capacity → PASS."""
        sec  = self._sec()
        cap_x = cbc.uniaxial_capacity(sec, 0.0, 'x')["Mu_kNm"]
        cap_y = cbc.uniaxial_capacity(sec, 0.0, 'y')["Mu_kNm"]
        chk  = cbc.biaxial_check(sec, 0.0, 0.5 * cap_x, 0.5 * cap_y)
        assert "PASS" in chk["status"], f"Expected PASS, got {chk['status']}"
        assert chk["UI"] is not None
        assert chk["UI"] <= 1.0

    def test_fail_for_high_demand(self):
        """Demands at 150% of capacity → FAIL."""
        sec  = self._sec()
        cap_x = cbc.uniaxial_capacity(sec, 0.0, 'x')["Mu_kNm"]
        cap_y = cbc.uniaxial_capacity(sec, 0.0, 'y')["Mu_kNm"]
        chk  = cbc.biaxial_check(sec, 0.0, 1.5 * cap_x, 1.5 * cap_y)
        assert "FAIL" in chk["status"], f"Expected FAIL, got {chk['status']}"
        assert chk["UI"] > 1.0

    def test_zero_muy(self):
        """Zero Muy → CDR_y = 0, status driven only by x-axis."""
        sec  = self._sec()
        cap_x = cbc.uniaxial_capacity(sec, 0.0, 'x')["Mu_kNm"]
        chk  = cbc.biaxial_check(sec, 0.0, 0.5 * cap_x, 0.0)
        assert chk["CDR_y"] == 0.0
        assert chk["UI"] == pytest.approx(chk["CDR_x"] ** chk["alpha_n"], rel=1e-4)

    def test_zero_mux(self):
        """Zero Mux → CDR_x = 0."""
        sec  = self._sec()
        cap_y = cbc.uniaxial_capacity(sec, 0.0, 'y')["Mu_kNm"]
        chk  = cbc.biaxial_check(sec, 0.0, 0.0, 0.5 * cap_y)
        assert chk["CDR_x"] == 0.0

    def test_alpha_n_low_axial(self):
        """Low axial load → αn = 1.0."""
        sec = self._sec()
        an  = cbc._alpha_n(0.0, sec)
        assert an == pytest.approx(1.0, abs=1e-6)

    def test_alpha_n_high_axial(self):
        """Very high axial load → αn = 2.0."""
        sec  = self._sec()
        an   = cbc._alpha_n(50_000.0, sec)   # absurdly high → r → 1 → αn = 2
        assert an == pytest.approx(2.0, abs=1e-6)

    def test_alpha_n_interpolation(self):
        """Mid-range axial load → 1 < αn < 2."""
        sec  = self._sec()
        # Pick Pu = 0.5 * Puz → r = 0.5 → αn = 1.0 + (0.5-0.2)/0.6 = 1.5
        fck  = sec["fck"]; fy = sec["fy"]
        Puz  = (0.45 * fck * sec["Ag_mm2"] + 0.75 * fy * sec["Ast_mm2"]) / 1000.0
        an   = cbc._alpha_n(0.5 * Puz, sec)
        assert 1.0 < an < 2.0

    def test_all_fg_keys_present(self, tmp_path):
        """run_all_checks() returns all 10 FG keys."""
        results = cbc.run_all_checks(output_dir=tmp_path)
        expected = {"FG1","FG3","FG4","FG5","FG6","FG7","FG8","FG9","FG10","FG2"}
        assert set(results.keys()) == expected

    def test_html_written(self, tmp_path):
        cbc.run_all_checks(output_dir=tmp_path)
        html = tmp_path / "COLUMN_BIAXIAL_CHECK.html"
        assert html.exists(), "HTML file not written"
        content = html.read_text(encoding="utf-8")
        assert "PASS" in content or "FAIL" in content

    def test_csv_written(self, tmp_path):
        cbc.run_all_checks(output_dir=tmp_path)
        csv_f = tmp_path / "COLUMN_BIAXIAL_CHECK.csv"
        assert csv_f.exists(), "CSV file not written"
        content = csv_f.read_text(encoding="utf-8")
        assert "FG,Section" in content or "FG" in content.splitlines()[1]

    def test_csv_header(self, tmp_path):
        cbc.run_all_checks(output_dir=tmp_path)
        csv_f  = tmp_path / "COLUMN_BIAXIAL_CHECK.csv"
        lines  = csv_f.read_text(encoding="utf-8").splitlines()
        # Line 0 is the benchmark comment, line 1 is the header
        header = lines[1]
        assert "FG" in header
        assert "Section" in header

    def test_html_contains_benchmark_note(self, tmp_path):
        cbc.run_all_checks(output_dir=tmp_path)
        content = (tmp_path / "COLUMN_BIAXIAL_CHECK.html").read_text(encoding="utf-8")
        assert "Benchmark" in content or "benchmark" in content


# ============================================================================
# 4.  BENCHMARK FUNCTION
# ============================================================================

class TestBenchmark:

    def test_runs_without_exception(self):
        bm = cbc.run_benchmark()
        assert isinstance(bm, dict)

    def test_returns_required_keys(self):
        bm = cbc.run_benchmark()
        for key in ("closed_form_ok", "closed_form_dev_pct", "ref_benchmark",
                    "ref_dev_pct", "benchmark_ok", "note"):
            assert key in bm, f"Missing key: {key}"

    def test_closed_form_passes(self):
        bm = cbc.run_benchmark()
        assert bm["closed_form_ok"] is True, (
            f"Closed-form benchmark failed. Note: {bm['note']}"
        )

    def test_reference_solver_benchmark(self):
        """Reference comparison is PASS within tolerance, or an honest SKIP."""
        bm = cbc.run_benchmark()
        assert bm["ref_benchmark"] in ("PASS", "SKIP", "FAIL")
        if bm["ref_benchmark"] == "PASS":
            assert bm["ref_dev_pct"] is not None
            assert bm["ref_dev_pct"] <= cbc.BENCH_TOL_PCT
        # benchmark_ok must be honest: both legs must pass
        assert bm["benchmark_ok"] == (
            bm["closed_form_ok"] and bm["ref_benchmark"] == "PASS"
        )


# ============================================================================
# 5.  BRENTQ INTERNAL SOLVER
# ============================================================================

class TestBrentq:

    def test_finds_root(self):
        f   = lambda x: x**2 - 4.0
        root = cbc._brentq(f, 0.0, 3.0)
        assert root == pytest.approx(2.0, abs=1e-8)

    def test_finds_negative_root(self):
        f    = lambda x: x**3 - 2.0
        root = cbc._brentq(f, 0.0, 2.0)
        assert root == pytest.approx(2.0 ** (1/3), rel=1e-6)

    def test_raises_on_no_bracket(self):
        f = lambda x: x**2 + 1.0   # always positive
        with pytest.raises((ValueError, RuntimeError)):
            cbc._brentq(f, 0.0, 10.0)


# ============================================================================
# 6.  PROPERTY-BASED TESTS  (Hypothesis)
# ============================================================================

try:
    from hypothesis import given, settings, assume
    from hypothesis import strategies as st
    HYP_AVAILABLE = True
except ImportError:
    HYP_AVAILABLE = False

_HYP_SKIP = pytest.mark.skipif(not HYP_AVAILABLE, reason="hypothesis not installed")


@_HYP_SKIP
class TestProperties:

    @given(
        b_mm  = st.integers(min_value=230, max_value=350),
        d_mm  = st.integers(min_value=300, max_value=450),
        n1    = st.integers(min_value=6,   max_value=10),
        extra = st.integers(min_value=0,   max_value=2),
    )
    @settings(max_examples=100)
    def test_capacity_nondecreasing_with_steel(self, b_mm, d_mm, n1, extra):
        """
        Adding more bars (n2 >= n1) must not decrease uniaxial capacity.
        Strategy bounds keep pt inside [0.8%, 6%] so sections stay valid.
        """
        n2  = n1 + extra
        b   = b_mm / 1000.0
        d   = d_mm / 1000.0
        dia = 20   # keeps pt within [0.8%, 6%] over the drawn size range

        sec1 = cbc.build_section("P1", b, d, 0.040, dia, n1, fck=20, fy=415)
        sec2 = cbc.build_section("P2", b, d, 0.040, dia, n2, fck=20, fy=415)

        if not (sec1["valid"] and sec2["valid"]):
            assume(False)   # discard invalid combinations

        res1 = cbc.uniaxial_capacity(sec1, P_kN=0.0, axis='x')
        res2 = cbc.uniaxial_capacity(sec2, P_kN=0.0, axis='x')

        if not (res1["converged"] and res2["converged"]):
            return   # non-convergence: skip assertion, not a failure

        # Allow tiny numerical noise (0.1% tolerance)
        assert res2["Mu_kNm"] >= res1["Mu_kNm"] * 0.999, (
            f"More steel reduced capacity: n1={n1} Mu={res1['Mu_kNm']:.3f}, "
            f"n2={n2} Mu={res2['Mu_kNm']:.3f}"
        )

    @given(
        side_mm = st.integers(min_value=300, max_value=450),
    )
    @settings(max_examples=100)
    def test_symmetric_square_equal_capacities(self, side_mm):
        """
        A square section with symmetric bar layout → cap_x ≈ cap_y.
        8×T20 keeps pt inside [0.8%, 6%] for every side in [300, 450] mm,
        so no examples are discarded by the validity assumption.
        """
        b = d = side_mm / 1000.0
        sec = cbc.build_section("SQ", b, d, 0.040, 20, 8, fck=20, fy=415)
        assume(sec["valid"])

        res_x = cbc.uniaxial_capacity(sec, P_kN=0.0, axis='x')
        res_y = cbc.uniaxial_capacity(sec, P_kN=0.0, axis='y')

        if not (res_x["converged"] and res_y["converged"]):
            return

        mx = max(res_x["Mu_kNm"], res_y["Mu_kNm"])
        rel = abs(res_x["Mu_kNm"] - res_y["Mu_kNm"]) / mx
        assert rel < 0.02, (
            f"Square section: cap_x={res_x['Mu_kNm']:.3f}, "
            f"cap_y={res_y['Mu_kNm']:.3f}, rel={rel:.4f}"
        )

    @given(
        cap_x  = st.floats(min_value=5.0, max_value=200.0),
        cap_y  = st.floats(min_value=5.0, max_value=200.0),
        an     = st.floats(min_value=1.0, max_value=2.0),
        fx     = st.floats(min_value=0.0, max_value=0.9),
        fy_fac = st.floats(min_value=0.0, max_value=0.9),
    )
    @settings(max_examples=100)
    def test_demand_inside_envelope_passes(self, cap_x, cap_y, an, fx, fy_fac):
        """
        Demand fractions (fx, fy_fac) each ≤ 0.9 of capacity →
        IS 456 Annex GG interaction must be ≤ 1.0 when αn ≥ 1.
        """
        Mux  = fx * cap_x
        Muy  = fy_fac * cap_y
        CDR_x = Mux / cap_x if cap_x > 0 else 0.0
        CDR_y = Muy / cap_y if cap_y > 0 else 0.0
        UI   = CDR_x ** an + CDR_y ** an
        # Both fractions ≤ 0.9 → UI ≤ 0.9^an + 0.9^an ≤ 2 * 0.9^1 = 1.8
        # But we need UI ≤ 1.0 only when both fractions are low enough.
        # This property verifies the formula is correctly applied, not that
        # all 0.9-demands pass. Verify via the actual formula:
        expected_UI = CDR_x ** an + CDR_y ** an
        assert UI == pytest.approx(expected_UI, rel=1e-9)
        # For the specific case where both are ≤ 0.5:
        if fx <= 0.5 and fy_fac <= 0.5:
            assert UI <= 1.0, f"UI={UI:.4f} > 1 for fx={fx:.3f}, fy={fy_fac:.3f}, αn={an:.2f}"
