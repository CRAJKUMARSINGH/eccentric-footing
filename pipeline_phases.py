"""Phase adapters for pipeline.py.

Each runner receives (run_dir, state, driver, session, staging, remaining)
and must write its outputs into ``staging``; pipeline.py commits them.

ADAPT: the GUI-driving phases delegate to hooks on the driver object
(``build_model``, ``solve``, ``postprocess``, ``draw``). The real adapter is
``struds_driver.py``; tests use ``tests/fakes/fake_solver.py``.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import intake_hash
from pipeline import DesignFailed, IntakeInvalid, ModelBuildFailed


def _read_intake(run_dir: Path) -> dict:
    path = run_dir / "intake.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise IntakeInvalid(f"missing intake.json in {run_dir}") from None
    except json.JSONDecodeError as exc:
        raise IntakeInvalid(f"intake.json is not valid JSON: {exc}") from None
    if not isinstance(payload, dict) or not payload:
        raise IntakeInvalid("intake.json must be a non-empty JSON object")
    return payload


def intake(run_dir: Path, state, driver, session, staging: Path, remaining) -> dict:
    payload = _read_intake(run_dir)
    manifest_path, digest = intake_hash.write_manifest(run_dir, payload)
    brief = {
        "input_hash": digest,
        "normalizer": intake_hash.NORMALIZER_VERSION,
        "top_level_keys": sorted(payload),
        "manifest": manifest_path.name,
    }
    (staging / "design_brief.json").write_text(
        json.dumps(brief, indent=2, sort_keys=True), encoding="utf-8")
    return {"design_brief.json": staging / "design_brief.json"}


def _require_hook(driver, name):
    hook = getattr(driver, name, None)
    if hook is None:
        raise ModelBuildFailed(f"driver lacks required hook {name!r}")
    return hook


def model_build(run_dir: Path, state, driver, session, staging: Path, remaining) -> dict:
    target = staging / "model.bld"
    _require_hook(driver, "build_model")(session, target, remaining)
    if not target.is_file() or target.stat().st_size == 0:
        raise ModelBuildFailed(f"model build produced no usable .bld at {target}")
    return {"model.bld": target}


def solve(run_dir: Path, state, driver, session, staging: Path, remaining) -> dict:
    _require_hook(driver, "solve")(session, staging, remaining)
    out = staging / "solver_output.json"
    if not out.is_file() or out.stat().st_size == 0:
        raise DesignFailed("solver produced no solver_output.json")
    try:
        data = json.loads(out.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DesignFailed(f"solver_output.json unparseable: {exc}") from None
    if not isinstance(data, dict) or not data:
        raise DesignFailed("solver_output.json is empty")
    return {"solver_output.json": out}


def postprocess(run_dir: Path, state, driver, session, staging: Path, remaining) -> dict:
    _require_hook(driver, "postprocess")(session, staging, remaining)
    report = staging / "check_report.json"
    if not report.is_file():
        raise DesignFailed("postprocess produced no check_report.json")
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DesignFailed(f"check_report.json unparseable: {exc}") from None
    if data.get("status") == "fail":
        raise DesignFailed("design checks failed: "
                           + "; ".join(data.get("failures", [])[:5]))
    return {"check_report.json": report}


def drawings(run_dir: Path, state, driver, session, staging: Path, remaining) -> dict:
    _require_hook(driver, "draw")(session, staging, remaining)
    made = [p for p in staging.iterdir() if p.suffix.lower() in {".dxf", ".svg", ".pdf"}]
    if not made:
        raise DesignFailed("drawing phase produced no DXF/SVG/PDF")
    return {p.name: p for p in made}


def peb_design(run_dir: Path, state, driver, session, staging: Path, remaining) -> dict:
    payload = _read_intake(run_dir)
    peb = payload.get("peb")
    if not peb:
        skipped = staging / "peb_skipped.json"
        skipped.write_text(json.dumps({"skipped": True, "reason": "no peb block"}),
                           encoding="utf-8")
        return {"peb_skipped.json": skipped}
    spec = staging / "peb_input.json"
    spec.write_text(json.dumps(peb), encoding="utf-8")
    out_dir = staging / "peb"
    proc = subprocess.run(
        [sys.executable, "-m", "peb.run", "--input", str(spec),
         "--out", str(out_dir), "--dry-run"],
        capture_output=True, text=True, timeout=max(1, int(remaining())))
    if proc.returncode != 0:
        raise DesignFailed(f"peb.run failed ({proc.returncode}): {proc.stderr[-400:]}")
    return {p.name: p for p in staging.iterdir() if p.is_file()}


def export(run_dir: Path, state, driver, session, staging: Path, remaining) -> dict:
    bundle = staging / "export_manifest.json"
    entries = []
    for phase in ps_phases():
        art_dir = run_dir / "artifacts" / phase
        if art_dir.is_dir():
            for p in sorted(art_dir.iterdir()):
                entries.append({
                    "path": f"artifacts/{phase}/{p.name}",
                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                    "bytes": p.stat().st_size,
                })
    bundle.write_text(json.dumps({"run_id": state.run_id, "artifacts": entries},
                                 indent=2), encoding="utf-8")
    return {"export_manifest.json": bundle}


def ps_phases():
    import pipeline_state as ps
    return ps.PHASES
