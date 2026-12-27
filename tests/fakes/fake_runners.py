"""Success-path runners for the AFR harness.

Used by test_afr_regressions.py for register rows whose expected exit code
is 0: they replace pipeline.RUNNERS so no GUI driver is needed while still
exercising the state machine, commit path and receipt writing.
"""
from __future__ import annotations

import json
from pathlib import Path

SUCCESS = {}


def _write(staging: Path, name: str, payload: str) -> dict:
    p = staging / name
    p.write_text(payload, encoding="utf-8")
    return {name: p}


def intake(run_dir, state, driver, session, staging, remaining):
    return _write(staging, "design_brief.json", json.dumps({"ok": True}))


def model_build(run_dir, state, driver, session, staging, remaining):
    driver.find_window(session)
    return _write(staging, "model.bld", "bld")


def solve(run_dir, state, driver, session, staging, remaining):
    driver.find_window(session)
    return _write(staging, "solver_output.json", json.dumps({"ok": True}))


def postprocess(run_dir, state, driver, session, staging, remaining):
    return _write(staging, "check_report.json", json.dumps({"status": "pass"}))


def drawings(run_dir, state, driver, session, staging, remaining):
    return _write(staging, "footing.dxf", "dxf")


def peb_design(run_dir, state, driver, session, staging, remaining):
    return _write(staging, "peb_skipped.json", "{}")


def export(run_dir, state, driver, session, staging, remaining):
    return _write(staging, "export_manifest.json", "{}")


SUCCESS.update({
    "INTAKE": intake, "MODEL_BUILD": model_build, "SOLVE": solve,
    "POSTPROCESS": postprocess, "DRAWINGS": drawings,
    "PEB_DESIGN": peb_design, "EXPORT": export,
})
