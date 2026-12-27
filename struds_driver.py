"""Real STRUDS driver for pipeline.py.

Bridges the pipeline Driver protocol onto the repo's existing automation
primitives: ``struds_ui`` (window acquisition, ModalWatcher, settle_reacquire,
handle_mfc_assertion), ``struds_dialogs`` (label-based dismissal) and
``struds_session.SessionLock``.

Phase hooks (``build_model``/``solve``/``postprocess``/``draw``) are NOT yet
scripted here — the GUI sequences live in ``run_struds_pipeline.py``. They
raise typed PhaseErrors so the pipeline aborts cleanly with a receipt rather
than hanging. Wire them phase-by-phase as each is proven live.
"""
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import struds_dialogs as _dialogs
import struds_ui as ui
from pipeline import ModelBuildFailed, SolverGone


class _Dialog:
    def __init__(self, hwnd: int, kind: str, text: str):
        self.hwnd = hwnd
        self.kind = kind
        self.text = text


class StrudsWatcher:
    """poll()/dismiss() view over the live dialog list.

    Unlike ``struds_ui.ModalWatcher`` (which answers dialogs on a thread),
    this lets pipeline.py own the abort decision per dialog kind.
    """

    def __init__(self, pid: int | None = None):
        self.pid = pid
        self._seen: set[int] = set()
        self._drained: list[dict] = []

    def poll(self):
        try:
            wins = ui.dialogs()
        except Exception:
            return None
        for hwnd, title, _ in wins:
            if hwnd in self._seen:
                continue
            if _dialogs.is_assertion(title):
                kind = "mfc_assert"
            else:
                kind = _dialogs.classify(title) or "unknown"
                if kind not in {"modal", "warning", "info"}:
                    kind = "unknown"
            self._seen.add(hwnd)
            self._drained.append({"hwnd": hwnd, "title": title, "kind": kind})
            return _Dialog(hwnd, kind, title)
        return None

    def dismiss(self, dialog: _Dialog) -> None:
        if dialog.kind == "mfc_assert":
            ui.handle_mfc_assertion(dialog.hwnd)
        else:
            _dialogs.handle_dialogs(self.pid)

    def drain(self):
        return list(self._drained)


class StrudsDriver:
    def __init__(self, exe: Path, log=None):
        self.exe = Path(exe)
        self.log = log or (lambda *_: None)
        self.proc: subprocess.Popen | None = None
        self.session = None

    # ---------------------------------------------------------- protocol --
    def launch(self, exe):
        self.proc = subprocess.Popen([str(exe)], cwd=str(exe.parent))
        deadline = time.monotonic() + 60
        hwnd = None
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise SolverGone(f"solver exited during launch ({self.proc.returncode})")
            hwnd = ui.get_strudwin_main_hwnd(retries=1, log=self.log)
            if hwnd:
                break
            time.sleep(0.5)
        if not hwnd:
            raise SolverGone("solver never reached an idle window")
        self.session = SimpleNamespace(pid=self.proc.pid, hwnd=hwnd,
                                      proc=self.proc)
        return self.session

    def find_window(self, session) -> int:
        hwnd = ui.get_strudwin_main_hwnd(retries=4, log=self.log)
        if not hwnd:
            raise SolverGone("main STRUDS window lost")
        session.hwnd = hwnd
        return hwnd

    def press(self, session, label: str) -> None:
        """Click a dialog button by label (never by coordinates/id)."""
        hwnd = session.hwnd or ui.get_strudwin_main_hwnd(log=self.log)
        if not _dialogs.click_button_by_label(hwnd, label):
            raise SolverGone(f"button {label!r} not found")

    def watcher(self) -> StrudsWatcher:
        return StrudsWatcher(pid=self.proc.pid if self.proc else None)

    def kill(self, session) -> None:
        if self.proc and self.proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"],
                           capture_output=True, timeout=15)
        self.session = None

    def settle_reacquire(self, session):
        hwnd = ui.settle_reacquire(log=self.log)
        if not hwnd:
            raise SolverGone("window never recovered after settle")
        session.hwnd = hwnd
        return session

    # ------------------------------------------------------------- hooks --
    # ADAPT: each hook must drive the real GUI sequence currently living in
    # run_struds_pipeline.py phases. Until scripted, fail typed + receipted.
    def _not_wired(self, phase: str):
        raise ModelBuildFailed(
            f"struds_driver.{phase} is not wired to the GUI sequence yet; "
            "see ADAPT note in struds_driver.py")

    def build_model(self, session, target: Path, remaining):
        self._not_wired("build_model")

    def solve(self, session, staging: Path, remaining):
        self._not_wired("solve")

    def postprocess(self, session, staging: Path, remaining):
        self._not_wired("postprocess")

    def draw(self, session, staging: Path, remaining):
        self._not_wired("draw")
