"""Live-driving shim for trace recording (spec week 14/16).

``run_recording`` imports ``drive_live`` lazily so the replay/CI path never
touches Win32 — this module imports no GUI stack at load time. When a live
recording is actually requested, ``drive_live`` drives the desktop phases
through the owner stack (``run_struds_pipeline``) via its ``run_phase``
watchdog — the same seam ``struds_driver.StrudsDriver`` delegates through — so
a recorded run and a pipeline run share one code path, recording every state
transition. A machine without the desktop stack gets a typed
``DriveUnavailable`` before anything is spawned.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from struds.struds.session import State

if TYPE_CHECKING:
    from types import ModuleType

    from struds.struds.record import Recorder


class DriveError(RuntimeError):
    """Base for a live desktop drive that could not run."""


class DriveUnavailable(DriveError):
    """No desktop automation stack on this machine (Win32-free host)."""


class DriveFailed(DriveError):
    """The owner stack reported a failed/blocked phase; the trace records FAILED."""


#: The drive plan — one row per recorded transition:
#: ``(state, owner phase index, dialog title)``. A phase index is executed
#: through ``run_struds_pipeline.run_phase`` *before* the transition is
#: recorded; ``None`` is a pure state edge (launch tail, repair return, export,
#: done). Dialog states carry the title the ``struds_replay`` validator needs.
DRIVE_STEPS: tuple[tuple[State, int | None, str], ...] = (
    (State.LAUNCHING, None, ""),
    (State.OPEN, 1, "Open model"),
    (State.REPAIR, 2, "Attach sections"),
    (State.OPEN, None, "Open model"),
    (State.ANALYSE, 3, "Perform Analysis"),
    (State.DESIGN, 4, "RCC Design"),
    (State.FOOTING, 5, "Footing Design"),
    (State.SAVE, 6, "Save model"),
    (State.EXPORT, None, "Export STAAD .std"),
    (State.DONE, None, ""),
)


def _require_desktop() -> None:
    """Raise ``DriveUnavailable`` unless the desktop stack is present.

    Checked before any process is spawned (mirrors ``StrudsDriver.launch``), so
    a Win32-free replay/CI host fails fast and typed instead of hanging.
    """
    try:
        import struds_ui as ui
    except Exception as exc:  # pragma: no cover — only on a broken host
        raise DriveUnavailable(f"desktop automation unavailable ({exc!r})") from exc
    if not ui.WINDOWS_AUTOMATION:
        raise DriveUnavailable(
            "desktop automation unavailable on this machine "
            f"({ui._IMPORT_ERROR or 'Windows + pywin32/pywinauto/pyautogui required'})")


def _owner_stack() -> ModuleType:
    """Import + configure the owner stack lazily (never at module load)."""
    import run_struds_pipeline as rsp

    configure = getattr(rsp, "configure", None)
    if callable(configure):
        configure()
    return rsp


def _run_owner_phase(rsp: ModuleType, index: int) -> None:
    """Drive one owner phase through its ``run_phase`` watchdog."""
    fn = rsp.PHASES.get(index)
    if fn is None:
        raise DriveFailed(f"owner stack has no phase {index}")
    status, detail = rsp.run_phase(index, fn, modal_pump=True)
    if status != "OK":
        raise DriveFailed(f"phase {index} reported {status}: {detail!r}")


def drive_live(rec: Recorder) -> None:
    """Drive one live STRUDS session, recording every state transition.

    Delegates each desktop phase to ``run_struds_pipeline`` through its
    ``run_phase`` watchdog — the delegated lane's seam — so a recorded run and
    a pipeline run share one code path. Raises ``DriveUnavailable`` when the
    host has no desktop stack, and ``DriveFailed`` when a phase is blocked
    (the trace then records ``FAILED`` before re-raising).
    """
    _require_desktop()
    rsp = _owner_stack()
    for state, phase, title in DRIVE_STEPS:
        try:
            if phase is not None:
                _run_owner_phase(rsp, phase)
        except DriveFailed:
            rec.transition(State.FAILED)
            raise
        rec.transition(state, title=title)
