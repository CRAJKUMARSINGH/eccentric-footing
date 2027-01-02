"""One verdict on "can this machine run a live solver phase right now?".

Patch 011 E5.  Before this module the answer was scattered: ``tools.preflight``
knew the platform and modules, ``struds_preflight`` knew the pin, the session
lock knew whether a run was in flight, and the typed receipts of the contract
lane were written to ``output/runs/<id>/receipt.json`` where no page read them.

``availability()`` composes those into a single state the API, the dashboard
and ``tools/lane_entry.py`` all read:

    READY        Windows + automation modules + solver present + pinned + idle
    BUSY         a live process holds the desktop session lock
    UNPINNED     solver present but its hash is not (or no longer) pinned
    UNAVAILABLE  wrong platform, missing modules, or no solver executable

Read-only: never spawns the solver, never touches a window, never raises.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

import struds_preflight as pf
import struds_session

_REPO = Path(__file__).resolve().parent

STATES = ("READY", "BUSY", "UNPINNED", "UNAVAILABLE")

_STATE_CODE = {
    "READY": pf.Code.OK,
    "BUSY": pf.Code.INSTANCE_BUSY,
    "UNPINNED": pf.Code.SOLVER_UNPINNED,
    "UNAVAILABLE": pf.Code.NOT_INSTALLED,
}

#: The dashboard polls every few seconds; hashing the solver binary each time
#: would be wasteful.  Keyed on (path, size, mtime_ns, pin-file mtime_ns).
_PIN_CACHE: dict[tuple, pf.Result] = {}


def _pin_file(root: Path) -> Path:
    return Path(os.environ.get("STRUDS_PIN_FILE") or root / "solver_pins.json")


def _pin_result(exe: Path, root: Path) -> pf.Result:
    pin_file = _pin_file(root)
    try:
        st = exe.stat()
        pin_m = pin_file.stat().st_mtime_ns if pin_file.exists() else 0
        key = (str(exe), st.st_size, st.st_mtime_ns, pin_m)
    except OSError:
        key = None
    if key is not None and key in _PIN_CACHE:
        return _PIN_CACHE[key]
    result = pf.check_binary(exe, pin_file=pin_file, require_pin=True)
    if key is not None:
        _PIN_CACHE.clear()
        _PIN_CACHE[key] = result
    return result


def lock_holder(lock_path: Path | None = None) -> dict | None:
    """The live holder of the desktop session lock, or None when it is free."""
    # DEFAULT_LOCK is read at call time so tests (and a relocated lock) apply.
    lock = struds_session.SessionLock(lock_path or struds_session.DEFAULT_LOCK)
    info = lock.read()
    if not info or lock.is_stale(info):
        return None
    return {
        "pid": info.get("pid"),
        "owner": info.get("owner"),
        "host": info.get("host"),
        "age_s": round(max(0.0, time.time() - float(info.get("ts", 0))), 1),
    }


def last_receipt(root: Path | None = None, scan: int = 40) -> dict | None:
    """Newest ``output/runs/<id>/receipt.json`` — the contract lane's verdict."""
    runs = (root or _REPO) / "output" / "runs"
    try:
        dirs = sorted((d for d in runs.iterdir() if d.is_dir()),
                      key=lambda d: d.name, reverse=True)[:scan]
    except OSError:
        return None
    newest, newest_m = None, -1.0
    for d in dirs:
        path = d / "receipt.json"
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if mtime > newest_m:
            newest, newest_m = path, mtime
    if newest is None:
        return None
    try:
        data = json.loads(newest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    code = data.get("code")
    return {
        "run_id": data.get("run_id") or newest.parent.name,
        "phase": data.get("phase"),
        "code": code,
        "code_name": data.get("code_name"),
        "message": data.get("message"),
        "ts": data.get("ts"),
        "remediation": data.get("remediation") or _remediation(code),
    }


def _remediation(code) -> str:
    try:
        return pf.REMEDIATION.get(pf.Code(int(code)), "")
    except (TypeError, ValueError):
        return ""


def staad_availability(root: Path | None = None) -> dict:
    """One read-only verdict for OpenSTAAD and the STAAD batch executable."""
    root = root or _REPO
    reasons: list[str] = []
    warnings: list[str] = []
    detected: dict = {}
    try:
        from struds.staad_openstaad import detect
        detected = detect()
    except Exception as exc:
        reasons.append(f"STAAD install probe failed: {exc!r}")

    command = os.environ.get("STAAD_CMD", "")
    exe = command if command and os.path.isfile(command) else (shutil.which(command) if command else None)
    installed = bool(detected.get("installed"))
    transport = detected.get("transport")
    model = root / "design-projects/rajat-villa/input/RAJAT_FIXED.std"
    if not installed:
        reasons.append("STAAD.Pro installation was not detected")
    if not transport:
        reasons.append("OpenSTAAD COM transport is unavailable")
    if not exe:
        reasons.append("STAAD batch executable not resolved; set STAAD_CMD")
    if not model.is_file():
        warnings.append(f"default STAAD model not found: {model}")

    ready = installed and bool(transport) and bool(exe)
    return {
        "state": "READY" if ready else "UNAVAILABLE",
        "ready": bool(ready),
        "installed": installed,
        "transport": transport,
        "exe": exe,
        "model": str(model),
        "model_exists": model.is_file(),
        "reasons": reasons,
        "warnings": warnings,
    }


def availability(root: Path | None = None, lock_path: Path | None = None) -> dict:
    """The single solver verdict.  Never raises."""
    root = root or _REPO
    reasons: list[str] = []
    warnings: list[str] = []
    exe = None
    state = "UNAVAILABLE"
    holder = None
    try:
        from tools.preflight import report
        data = report()
        exe = data.get("struds_exe")
        reasons.extend(data.get("blocking_reasons") or [])
        warnings.extend(data.get("warnings") or [])
        holder = lock_holder(lock_path)
        if holder is not None:
            state = "BUSY"
            reasons.insert(0, f"a run is in progress (pid {holder['pid']}, "
                              f"owner {holder['owner']!r})")
        elif data.get("live_ready"):
            pinned = _pin_result(Path(exe), root)
            if pinned.ok:
                state = "READY"
            elif pinned.code is pf.Code.SOLVER_UNPINNED:
                state = "UNPINNED"
                reasons.append(pinned.message)
            else:
                reasons.append(pinned.message)
    except Exception as exc:        # a status probe must never take a page down
        reasons.append(f"status probe failed: {exc!r}")
        state = "UNAVAILABLE"
    code = _STATE_CODE[state]
    staad = staad_availability(root)
    return {
        "state": state,
        "staad": staad,
        "ready": state == "READY",
        "code": int(code),
        "code_name": code.name,
        "reasons": reasons,
        "warnings": warnings,
        "remediation": "" if state == "READY" else pf.REMEDIATION.get(code, ""),
        "struds_exe": exe,
        "lock": holder,
        "last_receipt": last_receipt(root),
    }
