"""STRUDS automation state — read-only view for the execution dashboard.

This module turns the artefacts the automation already writes into one
JSON snapshot that ``GET /api/automation/state`` serves and the
``automation.html`` dashboard renders:

  * ``output/pipeline_run.jsonl`` — structured phase events (``struds_ui.log_event``)
  * ``struds_pipeline_log.txt``   — the timestamped per-phase desktop log
  * ``output/debug/``             — failure diagnostics written by ``struds_ui.dump_debug``
  * ``design-projects/rajat-villa/jinalaya/versions.json``    — the revision manifest

It is a **view**, not the controller. Contract runs use durable
``output/runs/<id>/pipeline_state.json`` as their authoritative state.
Without a contract state the newest desktop run event is the fallback,
clearly labelled ``runlog`` in the snapshot.

Never raises: a missing or malformed artefact yields an empty field, so the
dashboard can always render.
"""
from __future__ import annotations

import io
import json
import os
import zipfile
from datetime import datetime
from pathlib import Path

#: Which driver lane a run is using (Patch 007 A1.3). Read straight from the
#: environment so a green run can never hide a silently-fake lane. Kept here
#: rather than imported from struds_driver, which pulls in the Windows GUI stack.
LANE = os.environ.get("ECC_LANE", "fake")

_LANE_NOTE = {
    "fake": "lane=fake: the delegated lane is not on a production path "
            "(set ECC_LANE=shadow|delegated)",
    "shadow": "lane=shadow: delegated driver validated but not executed",
    "delegated": "lane=delegated: the real StrudsDriver lane is active",
}

#: The six states the dashboard must distinguish (Ec chat.txt §J) plus IDLE.
STATUSES = ("RUNNING", "WAITING", "COMPLETED", "FAILED", "BLOCKED",
            "RECOVERY REQUIRED", "IDLE")

#: Ordered execution states (Ec chat.txt §B3).
STAGES = (
    "PREFLIGHT", "RECOVERY", "APPLICATION_LAUNCH", "MODEL_OPEN", "DRAFTING",
    "MODEL_VALIDATION", "ANALYSIS_START", "ANALYSIS_RUNNING",
    "ANALYSIS_VERIFICATION", "RCC_DESIGN_START", "RCC_DESIGN_RUNNING",
    "RCC_DESIGN_VERIFICATION", "SAVE", "EXPORT", "FINAL_VALIDATION", "COMPLETED",
)

_REPO = Path(__file__).resolve().parent

#: The pipeline currently writes its own phase labels (``PHASE_4_RCC_DESIGN``,
#: ``PHASE_1__LAUNCH_+_OPEN``, …); map them onto the §B3 state machine until
#: ``run_struds_pipeline.py`` publishes §B3 transitions directly. Ordered: the
#: first token found wins, so ``..._start`` precedes ``..._run``.
_PHASE_ALIAS = (
    ("launch", "APPLICATION_LAUNCH"),
    ("open", "MODEL_OPEN"),
    ("draft", "DRAFTING"),
    ("final_validation", "FINAL_VALIDATION"),
    ("validation", "MODEL_VALIDATION"),
    ("analysis_start", "ANALYSIS_START"),
    ("analysis_run", "ANALYSIS_RUNNING"),
    ("analysis_verif", "ANALYSIS_VERIFICATION"),
    ("rcc_design_start", "RCC_DESIGN_START"),
    ("rcc_design_verif", "RCC_DESIGN_VERIFICATION"),
    ("rcc_design", "RCC_DESIGN_RUNNING"),
    ("save", "SAVE"),
    ("export", "EXPORT"),
    ("complete", "COMPLETED"),
    ("recover", "RECOVERY"),
    ("preflight", "PREFLIGHT"),
    ("hold", "PREFLIGHT"),
)


def phase_stage(phase: str) -> str | None:
    """Canonical §B3 stage for a run-log phase label, or ``None`` if unknown."""
    if phase in STAGES:
        return phase
    low = (phase or "").lower()
    for token, stage in _PHASE_ALIAS:
        if token in low:
            return stage
    return None


# Ordered (token, status): the FIRST token found wins, so failure/recovery
# tokens must precede the completion and running tokens.
_RULES = (
    ("access denied", "RECOVERY REQUIRED"),
    ("denied", "RECOVERY REQUIRED"),
    ("assert", "RECOVERY REQUIRED"),
    ("stall", "RECOVERY REQUIRED"),
    ("recover", "RECOVERY REQUIRED"),
    ("abort", "FAILED"),
    ("timeout", "BLOCKED"),
    ("did not", "BLOCKED"),
    ("blocked", "BLOCKED"),
    ("not found", "BLOCKED"),
    ("missing", "BLOCKED"),
    ("fail", "FAILED"),
    ("error", "FAILED"),
    ("complete", "COMPLETED"),
    ("saved", "COMPLETED"),
    ("export", "COMPLETED"),
    ("done", "COMPLETED"),
    ("start", "RUNNING"),
    ("running", "RUNNING"),
    ("posted", "RUNNING"),
)


def classify_action(action: str, fields: dict | None = None) -> str:
    """Map a run-log ``action`` (+ any extra fields) to one of ``STATUSES``."""
    hay = ((action or "") + " " + " ".join(str(v) for v in (fields or {}).values())).lower()
    for token, status in _RULES:
        if token in hay:
            return status
    return "WAITING"


def _num(event: dict):
    """Epoch seconds for an event (``ts`` float or ``iso`` string), or None."""
    ts = event.get("ts")
    if isinstance(ts, (int, float)):
        return float(ts)
    iso = event.get("iso")
    if isinstance(iso, str):
        try:
            return datetime.fromisoformat(iso).timestamp()
        except ValueError:
            return None
    return None


def read_jsonl(path: Path, limit: int = 200) -> list[dict]:
    """Last ``limit`` parsed objects from a JSONL file; ``[]`` on any problem."""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out: list[dict] = []
    for line in lines[-limit:]:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def tail(path: Path, lines: int = 120) -> list[str]:
    """Last ``lines`` lines of a text file; ``[]`` when absent."""
    try:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:]
    except OSError:
        return []


def _debug_dirs(root: Path) -> list[dict]:
    base = root / "output" / "debug"
    if not base.is_dir():
        return []
    out = []
    for d in sorted(base.iterdir()):
        if not d.is_dir():
            continue
        files = [f for f in d.rglob("*") if f.is_file()]
        out.append({
            "name": d.name,
            "files": len(files),
            "mtime": datetime.fromtimestamp(d.stat().st_mtime).isoformat(timespec="seconds"),
        })
    return out[-20:]


def _deliverables(root: Path, limit: int = 40) -> list[dict]:
    """Curated engineering deliverables with sizes — a browser, not a file server."""
    patterns = (
        ("report", root / "design-projects/rajat-villa/output" / "FOOTING DESIGN", "*.html"),
        ("binder", root / "output", "*.pdf"),
        ("model", root / "design-projects/rajat-villa/jinalaya", "*.std"),
        ("model", root / "design-projects/rajat-villa/jinalaya", "*.bld"),
    )
    found: list[dict] = []
    for kind, folder, glob in patterns:
        if not folder.is_dir():
            continue
        for f in folder.glob(glob):
            if f.is_file():
                st = f.stat()
                found.append({
                    "kind": kind,
                    "name": f.name,
                    "path": str(f.relative_to(root)).replace("\\", "/"),
                    "size": st.st_size,
                    "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                })
    found.sort(key=lambda d: d["mtime"], reverse=True)
    return found[:limit]


def _revisions(root: Path) -> list[dict]:
    try:
        data = json.loads((root / "design-projects/rajat-villa/jinalaya" / "versions.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data.get("versions", []) if isinstance(data, dict) else []


def _solver(root: Path) -> dict:
    """The single solver verdict (Patch 011 E5); a probe failure is a state."""
    try:
        import solver_status
        return solver_status.availability(root)
    except Exception as exc:
        return {"state": "UNAVAILABLE", "ready": False, "code": 10,
                "code_name": "NOT_INSTALLED",
                "reasons": [f"status probe failed: {exc!r}"], "warnings": [],
                "remediation": "", "struds_exe": None, "lock": None,
                "last_receipt": None}


_CONTRACT_PHASE_STAGE = {
    "PREFLIGHT": "PREFLIGHT",
    "INTAKE": "MODEL_OPEN",
    "MODEL_BUILD": "DRAFTING",
    "SOLVE": "ANALYSIS_RUNNING",
    "POSTPROCESS": "ANALYSIS_VERIFICATION",
    "DRAWINGS": "EXPORT",
    "PEB_DESIGN": "ANALYSIS_RUNNING",
    "EXPORT": "EXPORT",
}


def _contract_run_state(root: Path) -> tuple[Path, dict] | None:
    """Return the newest readable contract-lane state file, if one exists."""
    runs = root / "output" / "runs"
    try:
        dirs = [d for d in runs.iterdir() if d.is_dir()]
    except OSError:
        return None
    candidates = []
    for directory in dirs:
        path = directory / "pipeline_state.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                continue
            stamp = data.get("updated_at")
            try:
                updated = datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
            except (TypeError, ValueError, OverflowError):
                updated = path.stat().st_mtime
            candidates.append((updated, directory, data))
        except (OSError, ValueError):
            continue
    if not candidates:
        return None
    _, directory, data = max(candidates, key=lambda item: (item[0], item[1].name))
    return directory, data


def _contract_status(state: dict, phase: str, now: float) -> str:
    terminal = str(state.get("terminal") or "").upper()
    if terminal == "DONE":
        return "COMPLETED"
    if terminal in ("FAILED", "ABORTED"):
        return "FAILED"
    if state.get("phase_state") == "entered":
        try:
            updated = datetime.fromisoformat(
                str(state.get("updated_at") or "").replace("Z", "+00:00")
            ).timestamp()
            import pipeline_state as ps
            budget = ps.PHASE_BUDGETS.get(phase)
            if budget is not None and now - updated > budget:
                return "RECOVERY REQUIRED"
        except (TypeError, ValueError, OverflowError, OSError):
            pass
    return "RUNNING"


def snapshot(repo_root: str | Path | None = None) -> dict:
    """One dashboard snapshot. Contract state is authoritative when present."""
    root = Path(repo_root) if repo_root else _REPO
    events = read_jsonl(root / "output" / "pipeline_run.jsonl")
    last = events[-1] if events else None
    contract_row = _contract_run_state(root)

    if last is None:
        log_status, log_phase, log_operation = "WAITING", "PREFLIGHT", "no pipeline run recorded"
        started = updated = None
        elapsed = None
    else:
        log_phase = str(last.get("phase") or "PREFLIGHT")
        action = str(last.get("action") or "")
        fields = {k: v for k, v in last.items()
                  if k not in ("ts", "iso", "phase", "action")}
        log_status = classify_action(action, fields)
        log_operation = action or "(unnamed operation)"
        started = events[0].get("iso")
        updated = last.get("iso")
        first_t, last_t = _num(events[0]), _num(last)
        elapsed = round(last_t - first_t, 1) if first_t and last_t else None

    contract = None
    state_source = "runlog"
    status, phase, operation = log_status, log_phase, log_operation
    updated_value = updated
    if contract_row:
        run_dir, state = contract_row
        state_source = "run_state"
        phase = str(state.get("phase") or "PREFLIGHT")
        phase_index = state.get("phase_index")
        if not isinstance(phase_index, int):
            phase_index = None
        stage = _CONTRACT_PHASE_STAGE.get(phase)
        status = _contract_status(state, phase, datetime.now().timestamp())
        operation = f"contract phase {phase}"
        updated_value = state.get("updated_at") or updated
        contract = {
            "run_id": state.get("run_id") or run_dir.name,
            "phase": phase,
            "index": phase_index,
            "phase_state": state.get("phase_state"),
            "terminal": state.get("terminal"),
            "updated_at": state.get("updated_at"),
        }
    else:
        stage = phase_stage(phase)

    index = STAGES.index(stage) if stage in STAGES else None
    failures = [e for e in events
                if classify_action(str(e.get("action") or ""), e)
                in ("FAILED", "BLOCKED", "RECOVERY REQUIRED")][-20:]
    return {
        "available": True,
        "status": status,
        "phase": phase,
        "lane": LANE,
        "lane_note": _LANE_NOTE.get(LANE, f"lane={LANE}"),
        "solver": _solver(root),
        "stage": stage,
        "stage_index": index,
        "stages": list(STAGES),
        "operation": operation,
        "started": started,
        "updated": updated_value,
        "elapsed_s": elapsed,
        "state_source": state_source,
        "contract": contract,
        "events": events[-50:],
        "log_tail": tail(root / "struds_pipeline_log.txt", 120),
        "failures": failures,
        "debug_dirs": _debug_dirs(root),
        "deliverables": _deliverables(root),
        "revisions": _revisions(root),
        "statuses": list(STATUSES),
    }


def diagnostics_zip(repo_root: str | Path | None = None) -> bytes:
    """A zip of the run log, pipeline log, debug dumps and revision manifest."""
    root = Path(repo_root) if repo_root else _REPO
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in ("output/pipeline_run.jsonl", "output/pipeline_trigger.log",
                    "struds_pipeline_log.txt",
                    "design-projects/rajat-villa/jinalaya/versions.json"):
            p = root / rel
            if p.is_file():
                zf.write(p, rel)
        debug = root / "output" / "debug"
        if debug.is_dir():
            for f in debug.rglob("*"):
                if f.is_file():
                    zf.write(f, str(f.relative_to(root)).replace("\\", "/"))
    return buf.getvalue()
