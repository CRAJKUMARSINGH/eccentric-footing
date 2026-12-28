#!/usr/bin/env python3
"""Quick test runner that prints results cleanly regardless of PowerShell encoding."""
import subprocess
import sys

TESTS = [
    "tests/test_footing_sheet.py",
    "tests/test_footing_drafting.py::test_fixture_record_set_shape",
    "tests/test_footing_drafting.py::test_held_record_gets_no_sheet_but_hold_row",
    "tests/test_footing_drafting.py::test_geometryless_stub_becomes_hold_row_only",
    "tests/test_footing_drafting.py::test_missing_field_names_field_and_group",
    "tests/test_footing_drafting.py::test_boundary_projection_error_names_group_and_side",
    "tests/test_footing_drafting.py::test_ezdxf_absent_skips_drafting_but_completes_reports",
    # Patch 004 F7 — a green gate must mean the StrudsDriver delegation was
    # actually exercised, not just that FakeDriver short-circuited it.
    "tests/test_delegation.py",
    # Patch 008 B1.3 — the delegated lane is reachable from production
    # (lane_entry -> select_driver -> pipeline.run), default preflight-only.
    "tests/test_lane_entry.py",
    # Patch 008 B2 — DXF saves are atomic (temp + replace + bounded retry),
    # so a held destination no longer loses a deliverable.
    "tests/test_atomic_saveas.py",
    # Patch 011 — the honest solver state: dialog classification, hang
    # attribution, exclusive + heart-beaten session lock, typed refusals,
    # the single solver verdict, no unmarked fake runs.
    "tests/test_patch011_solver_state.py",
]


def main() -> int:
    r = subprocess.run(
        [sys.executable, "-m", "pytest"] + TESTS +
        ["-v", "--timeout=90", "-W", "ignore::DeprecationWarning"],
        capture_output=True, text=True, cwd=".", encoding="utf-8", errors="replace"
    )
    print(r.stdout[-5000:])
    if r.stderr.strip():
        print("STDERR:", r.stderr[-500:])
    print(f"exit {r.returncode}")
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())
