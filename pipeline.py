"""Phase orchestration. All abort paths converge on abort()."""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pipeline_state as ps
from struds_preflight import Code, write_receipt

MAX_SETTLE_RETRIES = 2

#: Seconds between mid-phase hang probes.  A module constant (Patch 007 A2.1)
#: so tests can shrink it via monkeypatch and prove the monitor actually
#: polled a live run, instead of waiting 2 s per heartbeat.
HANG_POLL_S = 2.0


class PhaseError(Exception):
    code: Code = Code.INTERNAL

    def __init__(self, message: str, detail: dict | None = None):
        super().__init__(message)
        self.detail = detail or {}


class PhaseTimeout(PhaseError):
    code = Code.DIALOG_HANG


class MfcAssertion(PhaseError):
    code = Code.MFC_ASSERT


class ModelBuildFailed(PhaseError):
    code = Code.MODEL_BUILD_FAIL


class SolverGone(PhaseError):
    code = Code.LAUNCH_FAIL


class SolverUnavailable(PhaseError):
    """This machine cannot drive the solver at all (Patch 011 E5).

    Distinct from SolverGone: nothing was launched and nothing died.  The
    receipt carries NOT_INSTALLED so the operator sees "install / wrong
    machine", not "launch failed".
    """
    code = Code.NOT_INSTALLED


class DesignFailed(PhaseError):
    code = Code.DESIGN_FAIL


class AccessDenied(PhaseError):
    code = Code.ACCESS_DENIED


class IntakeInvalid(PhaseError):
    code = Code.INTAKE_INVALID


class SolverUnpinned(PhaseError):
    code = Code.SOLVER_UNPINNED


@dataclass
class Driver:
    launch: callable          # (exe) -> session
    find_window: callable     # (session) -> hwnd
    press: callable           # (session, label) -> None
    watcher: callable         # () -> watcher with .poll()/.dismiss()/.drain()
    kill: callable            # (session) -> None
    is_alive: callable = lambda session: True   # hung-window probe; default always-alive


@contextlib.contextmanager
def phase_timeout(seconds: float, phase: str):
    """Single wall-clock deadline per phase. No nested retries."""
    start = time.monotonic()
    deadline = start + seconds

    def remaining() -> float:
        left = deadline - time.monotonic()
        if left <= 0:
            raise PhaseTimeout(f"{phase} exceeded {seconds}s")
        return left

    yield remaining


def stage(run_dir: Path, phase: str) -> Path:
    """Per-phase staging dir; renamed into place only on success."""
    out = run_dir / "staging" / phase
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    return out


def commit(staging: Path, final: Path) -> dict[str, Path]:
    final.mkdir(parents=True, exist_ok=True)
    produced = {}
    for item in staging.iterdir():
        target = final / item.name
        os.replace(item, target)
        produced[item.name] = target
    shutil.rmtree(staging, ignore_errors=True)
    return produced


def capture_evidence(run_dir: Path, driver: Driver, session, reason: str,
                     phase: str = "unknown") -> dict:
    """Written before the receipt, never after (invariant I7)."""
    ev = run_dir / "evidence"
    ev.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%S")
    payload = {"reason": reason, "ts": stamp, "hwnds": [], "dialogs": [], "screenshots": []}
    try:
        watcher = driver.watcher() if driver else None
        if watcher is not None:
            # A fresh watcher has drained nothing yet (Patch 011 E3): poll it
            # so the evidence records the dialogs on screen at abort time.
            for _ in range(32):
                if watcher.poll() is None:
                    break
            payload["dialogs"] = watcher.drain()
        if session is not None and getattr(session, "hwnd", None):
            payload["hwnds"].append(session.hwnd)
    except Exception as exc:
        payload["capture_error"] = repr(exc)
    (ev / f"{stamp}-evidence.json").write_text(json.dumps(payload, indent=2))
    try:  # bridge to struds_dialogs.dump_diagnostics: real screenshot + window tree
        import struds_dialogs as _sd
        bundle = _sd.dump_diagnostics(phase, out_dir=ev, note=reason,
                                      log=lambda *_: None)
        payload["diagnostics_bundle"] = str(bundle)
        shot = bundle / "screenshot.png"
        if shot.is_file():
            payload["screenshots"].append(str(shot))
        (ev / f"{stamp}-evidence.json").write_text(json.dumps(payload, indent=2))
    except Exception as exc:
        payload["capture_error"] = repr(exc)
    return payload


def abort(run_dir: Path, state: ps.State, phase: str, code: Code, message: str,
          driver: Driver | None = None, session=None, evidence: dict | None = None) -> int:
    ev = capture_evidence(run_dir, driver, session, message, phase=phase) if driver else {}
    write_receipt(run_dir / "receipt.json", {
        "run_id": state.run_id, "phase": phase, "code": int(code),
        "code_name": code.name, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "message": message, "evidence": evidence or ev,
    })
    if driver and session is not None:
        try:
            driver.kill(session)
        except Exception:
            pass
    ps.terminate(run_dir, state, "FAILED")
    return int(code)


def run_phase(run_dir: Path, state: ps.State, phase: str, runner,
              driver: Driver, session, timeout_s: float) -> object:
    """Two-phase commit around a single runner. Raises on failure."""
    index = ps.PHASES.index(phase)
    ps.enter_phase(run_dir, state, index)
    staging = stage(run_dir, phase)
    watcher = driver.watcher()

    hung = threading.Event()
    stop = threading.Event()

    def _monitor():
        while not stop.wait(HANG_POLL_S):
            try:
                probe = getattr(driver, "is_alive", None)
                if session is not None and callable(probe) and not probe(session):
                    hung.set()
                    try:
                        driver.kill(session)      # unblock parked GUI calls
                    except Exception:
                        pass
                    return
            except Exception:
                pass

    monitor = threading.Thread(target=_monitor, daemon=True, name="hang-monitor")
    monitor.start()
    try:
        with phase_timeout(timeout_s, phase) as remaining:
            settle = 0
            while True:
                dialog = watcher.poll()
                if dialog is not None:
                    kind = getattr(dialog, "kind", "unknown")
                    if kind == "mfc_assert":
                        raise MfcAssertion(getattr(dialog, "text", ""))
                    if kind == "unknown":
                        raise PhaseTimeout(f"unclassified dialog: {getattr(dialog, 'text', '')}")
                    watcher.dismiss(dialog)
                    continue
                try:
                    runner(run_dir, state, driver, session, staging, remaining)
                    break
                except SolverGone:
                    if settle >= MAX_SETTLE_RETRIES:
                        raise
                    settle += 1
                    session = driver.settle_reacquire(session)
    except PhaseError as exc:
        # Patch 011 E2: when the monitor killed a wedged solver, whatever the
        # parked runner raised afterwards is a consequence, not the cause.
        if hung.is_set() and not exc.detail.get("hung"):
            raise PhaseTimeout(f"{phase}: solver window hung mid-phase; "
                               f"killed to unblock ({exc})",
                               detail={"hung": True}) from exc
        raise
    except Exception as exc:
        if hung.is_set():
            raise PhaseTimeout(f"{phase}: solver window hung mid-phase; "
                               "killed to unblock", detail={"hung": True}) from exc
        raise
    finally:
        stop.set()

    final = run_dir / "artifacts" / phase
    outputs = commit(staging, final)
    rel = {f"artifacts/{phase}/{name}": path for name, path in outputs.items()}
    ps.complete_phase(run_dir, state, rel)
    return session


def _runners() -> dict:
    import pipeline_phases as ph
    return {
        "INTAKE": ph.intake, "MODEL_BUILD": ph.model_build, "SOLVE": ph.solve,
        "POSTPROCESS": ph.postprocess, "DRAWINGS": ph.drawings,
        "PEB_DESIGN": ph.peb_design, "EXPORT": ph.export,
    }


RUNNERS = _runners()

# Phase budgets come from the single table in pipeline_state (P3): one source,
# so this contract stack and the desktop stack (run_struds_pipeline) cannot
# drift.  Kept as a mutable copy so tests can still monkeypatch it.
TIMEOUTS = dict(ps.PHASE_BUDGETS)


def new_run_id() -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + os.urandom(3).hex()


def run(run_dir: Path, state: ps.State, driver: Driver, exe: Path) -> int:
    """Resume-aware main loop."""
    session = None
    try:
        start_index = state.phase_index + (state.phase_state == "done")
        if start_index < len(ps.PHASES):
            try:
                session = driver.launch(exe)
            except OSError as exc:
                return abort(run_dir, state, state.phase, Code.NOT_INSTALLED,
                             f"solver launch failed: {exc}", driver, session)
        for index in range(start_index, len(ps.PHASES)):
            phase = ps.PHASES[index]
            if phase == "PREFLIGHT":
                ps.enter_phase(run_dir, state, index)
                ps.complete_phase(run_dir, state, {})
                continue
            session = run_phase(run_dir, state, phase, RUNNERS[phase], driver,
                                session, TIMEOUTS[phase])
        ps.terminate(run_dir, state, "DONE")
        return 0
    except PhaseError as exc:
        return abort(run_dir, state, state.phase, exc.code, str(exc),
                     driver, session, evidence=exc.detail or None)
    except KeyboardInterrupt:
        return abort(run_dir, state, state.phase, Code.INTERNAL, "interrupted",
                     driver, session)
    except Exception as exc:
        if "FailSafe" in type(exc).__name__:
            return abort(run_dir, state, state.phase, Code.INTERNAL,
                         "automation failsafe tripped (mouse in screen corner) — "
                         "keep the desktop undisturbed during runs",
                         driver, session)
        return abort(run_dir, state, state.phase, Code.INTERNAL, repr(exc),
                     driver, session)
