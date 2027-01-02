"""Regression tests for the three known pipeline hang locations.

No STRUDS desktop required — all tests use mocks or pure logic.
Add ``pytest-timeout`` markers where appropriate.

Coverage:
  Group 1 — MFC Assertion: button chosen by label not ID
  Group 2 — Phase 4 rcc_window timeout
  Group 3 — Import exits on missing STAAD SPACE header
  Group 4 — PipelineStage stall detection
  Group 5 — Convergence loop max-iter cap
  Group 6 — Edge cases for eccentricity checker
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Path setup — repo root and design-projects/rajat-villa/jinalaya/src must be importable
# ---------------------------------------------------------------------------
_ROOT = Path(__file__).resolve().parents[1]
_JINLY_SRC = _ROOT / "design-projects/rajat-villa/jinalaya" / "src"
_SCRIPTS = _ROOT / "scripts"

for _p in (_ROOT, _JINLY_SRC, _SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


# ===========================================================================
# GROUP 1 — MFC Assertion: button chosen by label not ID
# ===========================================================================

class TestMFCAssertionButtonByLabel:
    """struds_dialogs.choose_button must select by label text, never by button
    index / control ID.  The MFC Debug Assertion box had id=5 mapped to both
    '&Ignore' and '&Abort' across builds; the only safe criterion is text."""

    def test_choose_button_prefers_ignore_over_abort(self):
        """With preferred=['ignore'], the button labelled '&Ignore' at index 2
        is chosen, not '&Abort' at index 0."""
        sd = pytest.importorskip("struds_dialogs")
        buttons = ["&Abort", "&Retry", "&Ignore"]
        result = sd.choose_button(buttons, ["ignore", "retry"])
        assert result == 2, (
            f"Expected index 2 ('&Ignore') but got {result}; "
            "choose_button must prefer label text, not control ID"
        )

    def test_choose_button_forbidden_abort_returns_none_when_only_abort(self):
        """When only '&Abort' is present and 'abort' is in the forbidden list,
        choose_button must return None — never click Abort."""
        sd = pytest.importorskip("struds_dialogs")
        result = sd.choose_button(["&Abort"], ["ignore", "retry"])
        assert result is None, (
            "choose_button must return None when no safe button exists; "
            f"got {result}"
        )

    def test_choose_button_mnemonic_stripped_for_comparison(self):
        """The '&' mnemonic prefix must be stripped before comparison."""
        sd = pytest.importorskip("struds_dialogs")
        buttons = ["&Yes to All", "No"]
        result = sd.choose_button(buttons, ["yes"])
        assert result == 0

    def test_choose_button_preferred_order_wins(self):
        """'ignore' listed first in preferred wins even when Retry is leftmost."""
        sd = pytest.importorskip("struds_dialogs")
        buttons = ["Retry", "Ignore"]
        result = sd.choose_button(buttons, ["ignore", "retry"])
        assert result == 1, (
            "Preferred order must be respected: 'ignore' before 'retry'"
        )


# ===========================================================================
# GROUP 2 — Phase 4 rcc_window timeout
# ===========================================================================

class TestPhase4RccWindowTimeout:
    """phase4_design() must return False when find_rcc_window() never returns
    a window handle, not hang indefinitely."""

    @pytest.mark.timeout(5)
    def test_phase4_no_rcc_window_returns_false_not_hang(self, monkeypatch):
        """With rcc_window patched to always return None, phase4_design()
        must return False within the pytest-timeout limit (5 s), not hang.

        Note: patching rcc_window directly (not find_rcc_window) is necessary
        because rcc_window() references the module-global ``s`` (a live STRUDS
        session object) before it reaches the find_rcc_window call; on a
        machine without STRUDS that reference raises NameError.  The pipeline's
        own guard is: if rcc_window() returns None → return False immediately.
        """
        rsp = pytest.importorskip(
            "run_struds_pipeline",
            reason="run_struds_pipeline not importable (win32 may be absent)",
        )

        # Patch rcc_window (the high-level function phase4 calls) to return None.
        # This avoids touching hwnd() / s which require a live STRUDS session.
        monkeypatch.setattr(rsp, "rcc_window", lambda *a, **kw: None,
                            raising=False)

        # Also stub out any win32-dependent helpers that phase4 may reference
        # before it reaches the rcc_window() check.
        monkeypatch.setattr(time, "sleep", lambda _s: None)

        result = rsp.phase4_design()
        assert result is False or result == 0, (
            "phase4_design() must return False/0 when rcc_window() returns None; "
            f"got {result!r}"
        )


# ===========================================================================
# GROUP 3 — Import exits on missing STAAD SPACE header / unit fixes
# ===========================================================================

class TestStaadImportPreprocess:
    """jinalaya.struds_ready() fixes the three common .std import errors."""

    def _get_jinalaya(self):
        """Import the Jinalaya.jinalaya module (not the jinly package)."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "jinalaya_mod",
            str(_ROOT / "design-projects/rajat-villa/jinalaya" / "jinalaya.py"),
        )
        mod = importlib.util.load_from_spec = getattr(importlib.util, "module_from_spec")(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_import_exit_on_missing_header(self, tmp_path):
        """A .std without 'STAAD SPACE' header must have it added by struds_ready()."""
        from jinly.review import ingest as _ingest_mod

        # Create a minimal .std without STAAD SPACE header
        std_text = (
            "JOINT COORDINATES\n"
            "1 0.0 0.0 0.0;\n"
            "MEMBER INCIDENCES\n"
            "1 1 2;\n"
            "FINISH\n"
        )
        std_file = tmp_path / "test.std"
        std_file.write_text(std_text, encoding="utf-8")

        # Load jinalaya module
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_jinalaya_header",
            str(_ROOT / "design-projects/rajat-villa/jinalaya" / "jinalaya.py"),
        )
        jinmod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(jinmod)

        fixed = jinmod.struds_ready(std_text, y_shift=0.0)
        assert "STAAD SPACE" in fixed.upper(), (
            "struds_ready() must prepend 'STAAD SPACE' when header is missing"
        )

        # Also verify via jinly_lint approach: ingest_std should not warn about
        # missing header after patching
        result = _ingest_mod.ingest_std(std_file)
        # The raw ingest_std just counts joints/members; no header required
        assert result["joint_count"] >= 1
        assert result["member_count"] >= 1

    def test_import_bad_units_fixed(self, tmp_path):
        """'UNIT METER MTON' must be replaced with 'UNIT METER KN'."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_jinalaya_units",
            str(_ROOT / "design-projects/rajat-villa/jinalaya" / "jinalaya.py"),
        )
        jinmod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(jinmod)

        std_text = (
            "STAAD SPACE TEST\n"
            "UNIT METER MTON\n"
            "JOINT COORDINATES\n"
            "1 0.0 3.0 0.0;\n"
            "FINISH\n"
        )
        fixed = jinmod.struds_ready(std_text, y_shift=0.0)
        assert "UNIT METER KN" in fixed, (
            "struds_ready() must replace UNIT METER MTON with UNIT METER KN"
        )
        assert "MTON" not in fixed

    def test_import_negative_y_shifted(self, tmp_path):
        """Joint Y = -3.0 with y_shift=3.0 must become Y = 0.0."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_jinalaya_yshift",
            str(_ROOT / "design-projects/rajat-villa/jinalaya" / "jinalaya.py"),
        )
        jinmod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(jinmod)

        std_text = (
            "STAAD SPACE TEST\n"
            "JOINT COORDINATES\n"
            "1 0.0 -3.0 0.0;\n"
            "MEMBER INCIDENCES\n"
            "FINISH\n"
        )
        fixed = jinmod.struds_ready(std_text, y_shift=3.0)
        # Check the Y coordinate was shifted to 0
        import re
        # Find joint data lines: id x y z
        jc_match = re.search(r"1\s+([\d.-]+)\s+([\d.-]+)\s+([\d.-]+)", fixed)
        assert jc_match is not None, "Could not find joint 1 coordinates in patched .std"
        y_val = float(jc_match.group(2))
        assert abs(y_val) < 1e-6, (
            f"Y coordinate should be 0.0 after shift, got {y_val}"
        )


# ===========================================================================
# GROUP 4 — PipelineStage stall detection
# ===========================================================================

class TestPipelineStageStall:
    """PipelineStage must detect and raise StallError when no heartbeat is
    received within the timeout, and must complete normally when heartbeats
    arrive on schedule."""

    def _import_repro(self):
        """Import scripts/repro_hang.py as a module."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "repro_hang",
            str(_SCRIPTS / "repro_hang.py"),
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    @pytest.mark.timeout(10)
    def test_pipeline_stage_raises_stall_error_after_timeout(self, tmp_path):
        """PipelineStage(timeout_s=1) must raise StallError when no heartbeat
        is called for 1.5 s, well within the 10 s pytest-timeout."""
        repro = self._import_repro()

        stall_raised = False
        stall_stage = None
        stall_elapsed = None

        # Override log dir so test doesn't write to the real logs/
        import unittest.mock as _mock
        with _mock.patch.object(
            repro, "_LOG_DIR", str(tmp_path)
        ):
            try:
                with repro.PipelineStage("test_stall", timeout_s=1.0):
                    # Do NOT call heartbeat — wait for the stall to be detected
                    time.sleep(1.5)
            except repro.StallError as exc:
                stall_raised = True
                stall_stage = exc.stage
                stall_elapsed = exc.elapsed_s

        assert stall_raised, (
            "StallError was not raised; PipelineStage did not detect stall"
        )
        assert stall_stage == "test_stall"
        assert stall_elapsed >= 1.0, (
            f"Elapsed time {stall_elapsed:.2f} s is less than the 1.0 s timeout"
        )

    def test_pipeline_stage_completes_normally_with_heartbeat(self, tmp_path):
        """PipelineStage(timeout_s=2) must exit cleanly when heartbeat() is
        called every 0.3 s for 1 s — well within the 2 s timeout."""
        repro = self._import_repro()

        import unittest.mock as _mock
        with _mock.patch.object(
            repro, "_LOG_DIR", str(tmp_path)
        ):
            completed = False
            with repro.PipelineStage("test_ok", timeout_s=2.0) as stage:
                for _ in range(4):
                    time.sleep(0.3)
                    stage.heartbeat("still alive")
                completed = True

        assert completed, "PipelineStage context body did not complete"


# ===========================================================================
# GROUP 5 — Convergence loop max-iter cap
# ===========================================================================

class TestConvergenceLoop:
    """converge.run() must halt at max_cycles=6 (or volume guard) rather than
    looping forever."""

    def _make_ir(self, n_members: int = 3) -> dict:
        return {
            "members": [
                {"id": i, "yd": 0.3, "zd": 0.3, "length": 3.0, "y_bot": float(i)}
                for i in range(1, n_members + 1)
            ]
        }

    def _make_run_out_failing(self, ir: dict) -> dict:
        """Always returns util=1.5 (all members exceed limit)."""
        return {
            "worst_util": 1.5,
            "worst_drift": 0.0,
            "util": {m["id"]: 1.5 for m in ir["members"]},
            "steel_pct": {m["id"]: 1.0 for m in ir["members"]},
            "drift": [],
            "changes": [
                {"member": m["id"], "rule": "resize_depth",
                 "before": (m["yd"], m["zd"]),
                 "after": (round(m["yd"] * 1.3, 3), m["zd"]),
                 "cause": "util=1.50"}
                for m in ir["members"]
            ],
        }

    def test_converge_halts_at_max_cycles(self):
        """converge.run() with an always-failing analyse_fn must stop at
        max_cycles=6, not loop forever."""
        from jinly.review import converge

        ir = self._make_ir()
        cycle_count = [0]
        rev_state = [0]

        def analyse_fn(rev):
            cycle_count[0] += 1
            # Build a fresh run_out each cycle based on current IR state
            return {
                "worst_util": 1.5,
                "worst_drift": 0.0,
                "util": {m["id"]: 1.5 for m in ir["members"]},
                "steel_pct": {m["id"]: 1.0 for m in ir["members"]},
                "drift": [],
                "changes": [
                    {
                        "member": m["id"],
                        "rule": "resize_depth",
                        "before": (m["yd"], m["zd"]),
                        "after": (round(m["yd"] * 1.3, 3), m["zd"]),
                        "cause": "util=1.50",
                    }
                    for m in ir["members"]
                ],
            }

        def review_fn(rev, run_out):
            return {"verdict": "NOT OK", "util": 1.5}

        def emit_next_fn(rev, changes):
            rev_state[0] += 1
            return rev_state[0]

        log = converge.run(
            rev=0,
            analyse_fn=analyse_fn,
            review_fn=review_fn,
            emit_next_fn=emit_next_fn,
            max_cycles=6,
        )

        assert len(log) <= 7, (
            f"converge.run() produced {len(log)} cycles; expected ≤ 7 (6 + halt)"
        )
        # The last cycle should be a halt record
        last_verdict = log[-1].verdict
        assert "HALT" in last_verdict or last_verdict in ("OK", "OK-WITH-NOTES"), (
            f"Last cycle verdict was {last_verdict!r}; expected a HALT_* verdict"
        )
        # Total analyse calls must equal max_cycles
        assert cycle_count[0] <= 6, (
            f"analyse_fn called {cycle_count[0]} times; max_cycles=6"
        )

    def test_converge_halts_on_volume_guard(self):
        """converge.step() must return a HALT_VOLUME change when total concrete
        volume grows more than 40% from the baseline."""
        from jinly.review import converge

        # Create members whose volume will explode when scaled
        ir = {
            "members": [
                {"id": 1, "yd": 1.0, "zd": 1.0, "length": 3.0, "y_bot": 0.0},
                {"id": 2, "yd": 1.0, "zd": 1.0, "length": 3.0, "y_bot": 3.0},
            ]
        }

        # Baseline volume = 2 × (1.0 × 1.0 × 3.0) = 6.0 m³
        state = converge.ConvergeState()
        state.baseline_volume = 6.0  # Set manually so guard is active

        # Inflate members to 180% of original — well above 140% guard
        for m in ir["members"]:
            m["yd"] = 1.8
            m["zd"] = 1.8

        run_out_inflated = {
            "worst_util": 1.5,
            "worst_drift": 0.0,
            "util": {1: 1.5, 2: 1.5},
            "steel_pct": {1: 4.5, 2: 4.5},
            "drift": [],
        }

        new_ir, changes = converge.step(ir, run_out_inflated, {}, state=state)

        halt_changes = [c for c in changes if c.get("rule") == "HALT_VOLUME"]
        assert halt_changes, (
            "converge.step() did not produce a HALT_VOLUME change when volume "
            f"exceeded the 40% guard.  changes={changes}"
        )


# ===========================================================================
# GROUP 6 — Edge cases for eccentricity checker
# ===========================================================================

class TestCheckerEccentricityEdgeCases:
    """checker.check() must handle eccentricity edge cases cleanly."""

    def _make_ingest(self, **overrides) -> object:
        """Create a minimal IngestResult for the checker tests."""
        from jinly.review.ingest import IngestResult

        defaults = dict(
            source_dir="/tmp/test",
            project_name="test_project",
            geometry={"L": 2.0, "B": 2.0, "D": 0.5, "b_col": 0.23, "d_col": 0.45},
            loads={"P": 500.0, "Mx": 0.0, "My": 0.0},
            material={"fck": 20.0, "fy": 415.0, "cover": 50.0},
            soil={"sbc": 250.0, "Df": 0.75},
            code="IS 456:2000",
            assumptions=[],
            raw_tables=[],
            raw_text="",
            std_path=None,
            warnings=[],
        )
        defaults.update(overrides)
        return IngestResult(**defaults)

    def test_checker_e_zero(self):
        """e_x = e_y = 0 (Mx = My = 0): bearing check must PASS with uniform q."""
        from jinly.review import checker

        ir = self._make_ingest(loads={"P": 500.0, "Mx": 0.0, "My": 0.0})
        result = checker.check(ir)

        bearing = next(
            (it for it in result.items if it.name == "bearing_pressure"), None
        )
        assert bearing is not None, "bearing_pressure check missing"
        assert bearing.status == "PASS", (
            f"Expected PASS for zero eccentricity; got {bearing.status}: {bearing.note}"
        )
        # Uniform pressure: P/(L×B) = 500/(2×2) = 125 kN/m² < 250 kN/m²
        assert abs(bearing.computed - 125.0) < 1e-6, (
            f"Expected q=125 kN/m²; got {bearing.computed}"
        )

    def test_checker_e_equals_B6(self):
        """e_x = B/6 → q_min = 0 (just zero contact). Should produce WARN on
        eccentricity, not FAIL."""
        from jinly.review import checker

        # e_x = Mx/P = B/6 = 2/6 ≈ 0.3333
        P = 500.0
        L, B = 2.0, 2.0
        Mx = P * (B / 6.0)   # = 500 × 0.3333 = 166.67 kN·m
        My = 0.0

        ir = self._make_ingest(loads={"P": P, "Mx": Mx, "My": My})
        result = checker.check(ir)

        # q_min = P/(L×B) - 6Mx/(B×L²) = 125 - 125 = 0 → not negative, border case
        bearing = next(
            (it for it in result.items if it.name == "bearing_pressure"), None
        )
        assert bearing is not None

        # At the limit the bearing must PASS (q_max ≤ SBC) and not FAIL
        # q_max = 125 + 125 = 250 exactly → utilisation = 1.0 → PASS (or borderline)
        assert bearing.status in ("PASS", "WARN"), (
            f"At e=B/6, bearing should be PASS or WARN; got {bearing.status}"
        )

        # Eccentricity_x should be WARN (at the boundary L/6, q_min exactly 0)
        ecc_x = next(
            (it for it in result.items if it.name == "eccentricity_x"), None
        )
        assert ecc_x is not None
        # e_x = B/6: on the border; allow PASS or WARN but not FAIL
        assert ecc_x.status in ("PASS", "WARN"), (
            f"e_x = B/6 should be PASS or WARN; got {ecc_x.status}: {ecc_x.note}"
        )
        assert ecc_x.status != "FAIL", (
            "At exactly B/6, eccentricity should not FAIL (FAIL is for e > B/3)"
        )

    def test_checker_e_exceeds_B3(self):
        """e_x > B/3: eccentricity_extreme check must be generated and FAIL."""
        from jinly.review import checker

        P = 500.0
        L, B = 2.0, 2.0
        # e_x = Mx/P = B/3 + epsilon → Mx = P × (B/3 + 0.1)
        Mx = P * (B / 3.0 + 0.1)   # = 500 × 0.767 = 383.3 kN·m
        My = 0.0

        ir = self._make_ingest(loads={"P": P, "Mx": Mx, "My": My})
        result = checker.check(ir)

        # Look for eccentricity_extreme (added only when FAIL)
        ecc_extreme = next(
            (it for it in result.items if it.name == "eccentricity_extreme"), None
        )
        assert ecc_extreme is not None, (
            "eccentricity_extreme item must be present when e_x > B/3"
        )
        assert ecc_extreme.status == "FAIL", (
            f"eccentricity_extreme must be FAIL when e > B/3; got {ecc_extreme.status}"
        )

    def test_checker_zero_load_does_not_divide_by_zero(self):
        """P = 0: checker must catch ZeroDivisionError and add a warning,
        not propagate the exception."""
        from jinly.review import checker

        ir = self._make_ingest(loads={"P": 0.0, "Mx": 0.0, "My": 0.0})

        # Must not raise
        try:
            result = checker.check(ir)
        except ZeroDivisionError as exc:
            pytest.fail(
                f"checker.check() raised ZeroDivisionError for P=0: {exc}"
            )

        # A warning about zero load must be present
        warnings_text = " ".join(result.warnings).lower()
        assert "p = 0" in warnings_text or "zero" in warnings_text, (
            f"Expected a warning about zero load; warnings: {result.warnings}"
        )

    def test_checker_negative_sbc_raises_or_warns(self):
        """SBC < 0: checker must FAIL bearing check with a clear note, not
        return NaN or raise silently."""
        from jinly.review import checker

        ir = self._make_ingest(soil={"sbc": -50.0, "Df": 0.75})

        # Must not raise
        try:
            result = checker.check(ir)
        except Exception as exc:  # noqa: BLE001
            pytest.fail(
                f"checker.check() raised {type(exc).__name__} for negative SBC: {exc}"
            )

        bearing = next(
            (it for it in result.items if it.name == "bearing_pressure"), None
        )
        assert bearing is not None, "bearing_pressure check missing for negative SBC"
        assert bearing.status == "FAIL", (
            f"bearing_pressure must be FAIL for negative SBC; got {bearing.status}"
        )
        # utilisation must not be NaN
        assert bearing.utilisation == bearing.utilisation, (
            "utilisation is NaN; checker must handle negative SBC gracefully"
        )


# ===========================================================================
# GROUP 6b — Reduced (limited) punching perimeter, IS 456 Cl 31.6.2
# ===========================================================================

class TestCheckerReducedPunchPerimeter:
    """C4 punching shear must use the reduced/limited perimeter where a pad
    edge falls within d/2 of the column face (IS 456 Cl 31.6.2).

    Hand-worked example — pad L=B=2.0 m, column 0.23 x 0.45 m, D=0.5 m,
    cover=50 mm, 10 mm bar:
        d_eff = 0.5 - 0.050 - 0.005 = 0.445 m ;  d/2 = 0.2225 m
    """

    def _make_ingest(self, **overrides) -> object:
        from jinly.review.ingest import IngestResult

        defaults = dict(
            source_dir="/tmp/test",
            project_name="test_project",
            geometry={"L": 2.0, "B": 2.0, "D": 0.5, "b_col": 0.23, "d_col": 0.45},
            loads={"P": 500.0, "Mx": 0.0, "My": 0.0},
            material={"fck": 20.0, "fy": 415.0, "cover": 50.0},
            soil={"sbc": 250.0, "Df": 0.75},
            code="IS 456:2000",
            assumptions=[],
            raw_tables=[],
            raw_text="",
            std_path=None,
            warnings=[],
        )
        defaults.update(overrides)
        return IngestResult(**defaults)

    def test_interior_uses_full_perimeter(self):
        """Interior pad: every projection ≥ d/2 → full perimeter bo = 3.14 m."""
        from jinly.review import checker

        proj = checker._punch_projections(2.0, 2.0, 0.23, 0.45, "interior", 0.05)
        per, box_l, box_b = checker._punch_perimeter(0.23, 0.45, 0.445, proj)
        # bo = 2*((0.23+0.445) + (0.45+0.445)) = 3.140 m
        assert per == pytest.approx(3.140, abs=1e-9)
        assert box_l == pytest.approx(0.675, abs=1e-9)
        assert box_b == pytest.approx(0.895, abs=1e-9)

    def test_edge_x_limits_perimeter(self):
        """edge_x: +X side pinned to cover → that arm limited to cover,
        perimeter reduced to 1.90 m."""
        from jinly.review import checker

        proj = checker._punch_projections(2.0, 2.0, 0.23, 0.45, "edge_x", 0.05)
        assert proj["xr"] == pytest.approx(0.05)
        assert proj["xl"] == pytest.approx(1.72)
        per, box_l, box_b = checker._punch_perimeter(0.23, 0.45, 0.445, proj)
        # 1 arm of d/2 (0.445) + 2 half-short sides (0.2225) + 2 cover arms (0.05)
        # = 1*(0.45+0.445) + 2*(0.23+0.2225+0.05) = 0.895 + 1.005 = 1.900 m
        assert per == pytest.approx(1.900, abs=1e-9)
        assert box_l == pytest.approx(0.5025, abs=1e-9)
        assert box_b == pytest.approx(0.895, abs=1e-9)

    def test_corner_limits_perimeter(self):
        """corner: two adjacent sides pinned → perimeter 1.225 m."""
        from jinly.review import checker

        proj = checker._punch_projections(2.0, 2.0, 0.23, 0.45, "corner", 0.05)
        per, _, _ = checker._punch_perimeter(0.23, 0.45, 0.445, proj)
        # (0.45+0.2725) + (0.23+0.2725) = 0.7225 + 0.5025 = 1.225 m
        assert per == pytest.approx(1.225, abs=1e-9)

    def test_check_applies_reduced_perimeter(self):
        """check() drives the reduced perimeter for a boundary pad: smaller
        perimeter → higher τp than the interior case, note flags it."""
        from jinly.review import checker

        r_int = checker.check(self._make_ingest())
        r_edge = checker.check(self._make_ingest(geometry={
            "L": 2.0, "B": 2.0, "D": 0.5, "b_col": 0.23, "d_col": 0.45,
            "position": "edge_x",
        }))
        c_int = next(it for it in r_int.items if it.name == "punching_shear")
        c_edge = next(it for it in r_edge.items if it.name == "punching_shear")

        assert c_edge.computed > c_int.computed, (
            f"reduced perimeter should raise τp: interior={c_int.computed:.3f}, "
            f"edge={c_edge.computed:.3f}"
        )
        assert "reduced perimeter" in c_edge.note
        assert "full perimeter" in c_int.note
        assert "not yet" not in c_int.note and "not yet" not in c_edge.note


# ===========================================================================
# GROUP 7 — H1/H2 phase watchdog + modal pump (run_struds_pipeline.run_phase)
# ===========================================================================

class TestPhaseWatchdogAndModalPump:
    """Every phase must run under a hard deadline (H1) with a background modal
    pump (H2); a phase that never returns is reported as STALL, never left
    hanging.  No real strudwin.exe is needed."""

    @pytest.mark.timeout(15)
    def test_run_phase_returns_ok_for_fast_phase(self, monkeypatch):
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "PHASE_TIMEOUTS", {6: 5.0})
        assert rsp.run_phase(6, lambda: True, modal_pump=False) == ("OK", None)
        status, _ = rsp.run_phase(6, lambda: False, modal_pump=False)
        assert status == "INCOMPLETE"

    @pytest.mark.timeout(15)
    def test_run_phase_captures_exception_as_error(self, monkeypatch):
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "PHASE_TIMEOUTS", {6: 5.0})

        def boom():
            raise RuntimeError("kaboom")

        status, detail = rsp.run_phase(6, boom, modal_pump=False)
        assert status == "ERROR"
        assert isinstance(detail, RuntimeError)

    @pytest.mark.timeout(15)
    def test_watchdog_fires_on_never_returning_phase(self, monkeypatch):
        """A phase whose body never returns must be aborted as STALL within the
        deadline, not block the runner forever."""
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "PHASE_TIMEOUTS", {4: 1.0})
        monkeypatch.setattr(rsp, "log", lambda *a, **k: None)
        monkeypatch.setattr(rsp, "_phase_stall", lambda *a, **k: None)
        release = threading.Event()

        def never():
            release.wait(10)   # simulate the stuck modal loop
            return True

        try:
            status, detail = rsp.run_phase(4, never, modal_pump=False)
        finally:
            release.set()
        assert status == "STALL", f"expected STALL, got {status!r}"
        assert "no progress" in (detail or "")

    @pytest.mark.timeout(15)
    def test_rcc_watchdog_writes_bundle_without_closing_foreign_dialogs(self, monkeypatch):
        """An unscoped close can affect another building on the same desktop."""
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "PHASE_TIMEOUTS", {5: 1.0})
        monkeypatch.setattr(rsp, "log", lambda *a, **k: None)
        monkeypatch.setattr(rsp, "log_event", lambda *a, **k: None)
        monkeypatch.setattr(rsp, "_dump_phase", lambda *a, **k: None)
        calls = {"dump": 0, "close": 0}

        def _dump(*a, **k):
            calls["dump"] += 1

        def _close(*a, **k):
            calls["close"] += 1
            return True

        fake_ui = types.SimpleNamespace(dump_debug=_dump, close_stuck_dialog=_close)
        monkeypatch.setitem(sys.modules, "struds_ui", fake_ui)

        status, _ = rsp.run_phase(5, lambda: time.sleep(5), modal_pump=False)
        assert status == "STALL"
        assert calls["dump"] == 1, "diagnostics bundle was not written on stall"
        assert calls["close"] == 0, "RCC timeout must not close another model's dialog"

    @pytest.mark.timeout(15)
    def test_modal_pump_started_and_stopped(self, monkeypatch):
        """H2: with modal_pump enabled the ModalWatcher is started before the
        phase body and stopped afterwards."""
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "PHASE_TIMEOUTS", {3: 5.0})
        events: list[str] = []

        class FakePump:
            def __init__(self, interval=0.25, log=None):
                events.append("init")

            def start(self):
                events.append("start")

            def stop(self):
                events.append("stop")

        monkeypatch.setitem(sys.modules, "struds_ui",
                            types.SimpleNamespace(ModalWatcher=FakePump))
        status, _ = rsp.run_phase(3, lambda: True, modal_pump=True)
        assert status == "OK"
        assert events == ["init", "start", "stop"]
        events.clear()
        assert rsp.run_phase(6, lambda: True, modal_pump=True) == ("OK", None)
        assert events == []


# ===========================================================================
# GROUP 8 — H3 resume-safe state machine
# ===========================================================================

class TestResumeStateMachine:
    """pipeline_state.json persists each phase so a killed run resumes from the
    last completed phase with --resume (H3)."""

    def test_resume_start_advances_past_completed(self):
        rsp = pytest.importorskip("run_struds_pipeline")
        assert rsp.resume_start(0) == 1
        assert rsp.resume_start(3) == 4
        assert rsp.resume_start(5) == 6
        assert rsp.resume_start(6) is None       # nothing left after the last phase
        assert rsp.resume_start(None) is None
        assert rsp.resume_start("3") == 4        # tolerates a string from JSON
        assert rsp.resume_start("bogus") is None

    def test_write_then_read_pipeline_state_roundtrip(self, monkeypatch, tmp_path):
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "BASE", str(tmp_path))
        rsp.write_pipeline_state(last_completed_phase=3, status="COMPLETED")
        rsp.write_pipeline_state(phase=4, status="RUNNING")

        state = rsp.read_pipeline_state()
        assert state["last_completed_phase"] == 3
        assert state["phase"] == 4
        assert state["status"] == "RUNNING"
        assert "updated" in state
        assert (tmp_path / "output" / "pipeline_state.json").exists()

    def test_read_pipeline_state_tolerates_corrupt_file(self, monkeypatch, tmp_path):
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "BASE", str(tmp_path))
        path = tmp_path / "output" / "pipeline_state.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{not json", encoding="utf-8")
        assert rsp.read_pipeline_state() == {}


# ===========================================================================
# GROUP 9 — H4 command-delivery check
# ===========================================================================

class TestCommandDeliveryCheck:
    """A posted command id must be confirmed to have taken effect within 10 s or
    retried once via the menu fallback, then fail as a named error (H4)."""

    def test_verify_command_true_when_expect_passes(self):
        rsp = pytest.importorskip("run_struds_pipeline")
        assert rsp.verify_command(expect=lambda: True, timeout=0.5) is True

    def test_verify_command_false_when_never_satisfied(self):
        rsp = pytest.importorskip("run_struds_pipeline")
        t0 = time.monotonic()
        assert rsp.verify_command(expect=lambda: False, timeout=0.3, delay=0.05) is False
        assert time.monotonic() - t0 >= 0.3

    def test_post_checked_raises_when_no_effect(self, monkeypatch):
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "post", lambda cid, *a, **k: None)
        monkeypatch.setattr(rsp, "verify_command", lambda *a, **k: False)
        monkeypatch.setattr(rsp, "log", lambda *a, **k: None)
        with pytest.raises(rsp.CommandNotDelivered):
            rsp.post_checked(40612, label="attach")

    def test_post_checked_retries_fallback_then_succeeds(self, monkeypatch):
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "post", lambda cid, *a, **k: None)
        monkeypatch.setattr(rsp, "log", lambda *a, **k: None)
        state = {"calls": 0, "fallback": 0}

        def verify(*a, **k):
            state["calls"] += 1
            return state["calls"] >= 2      # first check fails, fallback succeeds

        monkeypatch.setattr(rsp, "verify_command", verify)

        def fallback():
            state["fallback"] += 1

        assert rsp.post_checked(40612, fallback=fallback, label="attach") is True
        assert state["fallback"] == 1, "the menu fallback was not tried exactly once"


# ===========================================================================
# GROUP 10 — H5 clean teardown
# ===========================================================================

class TestCleanTeardown:
    """Teardown polls process exit / window destruction and short-circuits on a
    destroyed main window instead of posting to a dead HWND (H5)."""

    def test_wait_process_exit_short_circuits_on_dead_window(self):
        rsp = pytest.importorskip("run_struds_pipeline")
        t0 = time.monotonic()
        ok = rsp.wait_process_exit([1234, 5678], timeout=5.0,
                                   window_alive=lambda: False)
        assert ok is True
        assert time.monotonic() - t0 < 5.0, "teardown did not short-circuit"

    def test_wait_process_exit_times_out_for_live_pid(self, monkeypatch):
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "_pid_alive", lambda pid: True)
        t0 = time.monotonic()
        ok = rsp.wait_process_exit([4321], timeout=0.5, delay=0.05,
                                   window_alive=lambda: True)
        assert ok is False
        assert time.monotonic() - t0 >= 0.5

    def test_wait_process_exit_returns_true_when_pid_gone(self, monkeypatch):
        rsp = pytest.importorskip("run_struds_pipeline")
        monkeypatch.setattr(rsp, "_pid_alive", lambda pid: False)
        assert rsp.wait_process_exit([1, 2], timeout=1.0) is True


# ===========================================================================
# GROUP 11 — conversion-regression guards (MEMBER INCIDENCE + .bld magic)
# ===========================================================================

class TestConversionRegressionGuards:
    """Keep the two conversion fixes intact: the .std parser accepts the singular
    and plural MEMBER INCIDENCE header, and a .bld must carry the STRUDS magic
    before any import."""

    @staticmethod
    def _jinalaya():
        if str(_ROOT / "design-projects/rajat-villa/jinalaya") not in sys.path:
            sys.path.insert(0, str(_ROOT / "design-projects/rajat-villa/jinalaya"))
        import importlib
        return importlib.import_module("jinly_lint")

    def test_member_ids_accepts_singular_header(self):
        """A singular-form deck (jinly2.std) must yield all 308 members."""
        jl = self._jinalaya()
        text = (_ROOT / "design-projects/rajat-villa/jinalaya" / "jinly2.std").read_text(
            encoding="utf-8", errors="replace")
        assert "MEMBER INCIDENCE" in text.upper(), (
            "fixture jinly2.std no longer uses the singular header"
        )
        assert len(jl.member_ids(text)) == 308, (
            "the singular 'MEMBER INCIDENCE' header must not drop the member block"
        )

    def test_member_ids_accepts_plural_header(self):
        """The plural-form deck (jinly2s.std) must also yield 308 members."""
        jl = self._jinalaya()
        text = (_ROOT / "design-projects/rajat-villa/jinalaya" / "jinly2s.std").read_text(
            encoding="utf-8", errors="replace")
        assert len(jl.member_ids(text)) == 308

    def test_member_ids_singular_synthetic_deck(self):
        """A minimal singular-header deck parses to the same member id set."""
        jl = self._jinalaya()
        deck = (
            "STAAD SPACE SYNTH\n"
            "MEMBER INCIDENCE\n"
            "1 1 2;\n"
            "2 2 3;\n"
            "3 3 4;\n"
            "FINISH\n"
        )
        assert jl.member_ids(deck) == {1, 2, 3}

    def test_bld_magic_check_accepts_valid_and_rejects_invalid(self, tmp_path):
        """_check_magic passes only for the 85 EB D1 3F header."""
        if str(_ROOT / "design-projects/rajat-villa/jinalaya") not in sys.path:
            sys.path.insert(0, str(_ROOT / "design-projects/rajat-villa/jinalaya"))
        import importlib
        jp = importlib.import_module("jinly_pipeline")

        good = tmp_path / "good.bld"
        good.write_bytes(bytes([0x85, 0xEB, 0xD1, 0x3F]) + b"\x00" * 16)
        assert jp._check_magic(good) is True

        bad = tmp_path / "bad.bld"
        bad.write_bytes(b"NOTBLD!!" + b"\x00" * 16)
        assert jp._check_magic(bad) is False


# ===========================================================================
# GROUP 12 — repro_hang session-lock pre-check (AFR OPEN-02)
# ===========================================================================

class TestReproHangSessionLock:
    """repro_hang must fail fast with an actionable message when another driver
    already holds the STRUDWIN session lock, instead of spawning children that
    block forever on ``SessionLock.acquire(block=True)`` and appear as a stall.
    The pre-check is non-destructive so the child can still take the lock."""

    def _import_repro(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "repro_hang", str(_SCRIPTS / "repro_hang.py")
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_no_lock_file_returns_none(self, tmp_path):
        repro = self._import_repro()
        assert repro.active_session_holder(str(tmp_path / "absent.lock")) is None

    def test_live_lock_reported_and_left_in_place(self, tmp_path):
        ss = pytest.importorskip("struds_session")
        repro = self._import_repro()
        lock_path = tmp_path / "session.lock"

        held = ss.SessionLock(path=lock_path, owner="other-driver")
        try:
            assert held.acquire(block=True)["acquired"] is True
            holder = repro.active_session_holder(str(lock_path))
            assert holder is not None, "live lock must be reported as held"
            assert holder["owner"] == "other-driver"
            assert int(holder["pid"]) == os.getpid()
            # Non-destructive: the pre-check must not clear the holder's lock.
            assert lock_path.exists()
        finally:
            held.release(force=True)

    def test_stale_lock_ignored(self, tmp_path):
        repro = self._import_repro()
        lock_path = tmp_path / "session.lock"
        lock_path.write_text(
            json.dumps({"pid": 999999, "owner": "dead", "ts": 0}),
            encoding="utf-8",
        )
        assert repro.active_session_holder(str(lock_path)) is None

    def test_main_fails_fast_when_locked(self, monkeypatch, capsys):
        """With a live holder, main(--execute) must exit EXIT_SESSION_LOCKED and
        never spawn a phase child."""
        repro = self._import_repro()
        monkeypatch.setattr(
            repro, "active_session_holder",
            lambda *a, **k: {"pid": 4321, "owner": "other-driver"},
        )
        monkeypatch.setattr(sys, "argv",
                            ["repro_hang.py", "--phase", "1", "--execute"])
        with pytest.raises(SystemExit) as excinfo:
            repro.main()
        assert excinfo.value.code == repro.EXIT_SESSION_LOCKED
        err = capsys.readouterr().err
        assert "4321" in err and "release --force" in err


# ===========================================================================
# GROUP 8 — pipeline.run_phase mid-phase hang monitor (Patch 004 F2)
# ===========================================================================
class TestPipelineRunPhaseHangMonitor:
    """A solver that wedges *while a phase body is parked* must be converted
    into a typed PhaseTimeout carrying ``detail={"hung": True}`` — the contract
    ``struds_driver._delegate`` and the receipt writer depend on.  A prompt
    phase under the same monitor must not be false-flagged."""

    class _Watcher:
        def poll(self):
            return None

        def dismiss(self, dialog):
            pass

        def drain(self):
            return []

    def _driver(self, watcher, *, is_hung, killed_event):
        class _Driver:
            def watcher(self):
                return watcher

            def is_alive(self, session):
                if is_hung:
                    return False          # wedged UI thread
                return True

            def kill(self, session):
                killed_event.set()

            def settle_reacquire(self, session):
                return session

        return _Driver()

    def _state(self, tmp_path, run_id):
        import pipeline_state as ps
        run_dir = tmp_path / "run"
        run_dir.mkdir()
        state = ps.State(run_id=run_id, input_hash="sha256:test",
                         solver={"sha256": "x" * 64}, phase_index=2)
        ps.save(run_dir, state)
        return run_dir, state

    def test_wedged_solver_raises_typed_hung_timeout(self, tmp_path):
        import pipeline

        killed = threading.Event()
        run_dir, state = self._state(tmp_path, "hang-mon")
        driver = self._driver(self._Watcher(), is_hung=True,
                              killed_event=killed)

        def runner(run_dir, state, driver, session, staging, remaining):
            # Park like a blocked win32 call; the monitor's kill() unblocks us.
            killed.wait(30)
            raise RuntimeError("window killed -> parked automation unwound")

        with pytest.raises(pipeline.PhaseTimeout) as ei:
            pipeline.run_phase(run_dir, state, "MODEL_BUILD", runner, driver,
                               types.SimpleNamespace(hwnd=0xBEEF),
                               timeout_s=30.0)
        assert ei.value.detail.get("hung") is True
        assert killed.is_set(), "monitor must kill the wedged solver"

    def test_monitor_probes_and_does_not_kill_healthy_run(self, tmp_path, monkeypatch):
        """Patch 007 A2.1: the negative case must prove the monitor *probed*.

        The runner outlives several heartbeats (HANG_POLL_S shrunk to 0.1 s)
        while is_alive stays True, so "not killed" is discriminating: the
        monitor demonstrably polled mid-run and left a live solver alone.
        """
        import pipeline

        monkeypatch.setattr(pipeline, "HANG_POLL_S", 0.1)
        run_dir, state = self._state(tmp_path, "probe-mon")

        class CountingDriver:
            def __init__(self):
                self.alive_calls = 0
                self.kill_calls = 0

            def watcher(self):
                return TestPipelineRunPhaseHangMonitor._Watcher()

            def is_alive(self, session):
                self.alive_calls += 1
                return True                 # healthy solver, forever

            def kill(self, session):
                self.kill_calls += 1

            def settle_reacquire(self, session):
                return session

        driver = CountingDriver()

        def runner(run_dir, state, driver, session, staging, remaining):
            time.sleep(0.5)                 # ~5 heartbeats at HANG_POLL_S = 0.1
            (staging / "model.bld").write_bytes(b"\x85\xeb\xd1\x3f" + b"\x00" * 8)

        pipeline.run_phase(run_dir, state, "MODEL_BUILD", runner, driver,
                           types.SimpleNamespace(hwnd=0xBEEF), timeout_s=10.0)
        assert driver.alive_calls >= 3, "the monitor must PROBE during a live run"
        assert driver.kill_calls == 0, "a healthy solver must never be killed"
        assert (run_dir / "artifacts" / "MODEL_BUILD" / "model.bld").is_file()
