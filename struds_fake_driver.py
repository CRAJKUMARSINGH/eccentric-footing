"""Scenario-driven fake STRUDS driver for offline tests.

Implements the Driver protocol plus the phase hooks the adapters call
(``build_model``, ``solve``, ``postprocess``, ``draw``,
``settle_reacquire``). Scenarios are selected by name:

- ``success`` (default): every phase produces plausible artifacts.
- ``mfc_assert_floor2``: watcher reports an MFC assertion on the 2nd poll.
- ``unknown_dialog``: watcher reports an unclassified dialog.
- ``benign_modal``: watcher reports a benign modal that is dismissed.
- ``window_lost``: ``find_window`` raises ``SolverGone`` once, then recovers.
- ``exe_missing``: ``launch`` raises ``OSError``.
- ``bld_zero_byte``: ``build_model`` writes a 0-byte .bld.
- ``access_denied``: ``build_model`` raises ``PermissionError``.
- ``hang``: ``build_model`` raises ``PhaseTimeout`` immediately.
- ``convergence_loop``: ``solve`` raises ``DesignFailed`` (no convergence).
"""
from __future__ import annotations

import json
from pathlib import Path

import pipeline


class FakeSession:
    def __init__(self, pid=4321):
        self.pid = pid
        self.hwnd = 0xBEEF
        self.alive = True


class FakeWindow:
    def __init__(self, kind="modal", text=""):
        self.kind = kind
        self.text = text


class FakeWatcher:
    """Scripted dialog source. ``events`` is a list of
    (kind, text, polls_before) tuples consumed one per poll."""

    def __init__(self, script):
        self._script = list(script)
        self._polls = 0
        self.dismissed = []
        self._drained = []

    def poll(self):
        self._polls += 1
        while self._script and self._script[0][2] <= self._polls - 1:
            kind, text, _ = self._script.pop(0)
            self._drained.append({"kind": kind, "text": text})
            if kind == "mfc_assert":
                return FakeWindow("mfc_assert", text)
            if kind == "unknown":
                return FakeWindow("unknown", text)
            return FakeWindow("modal", text)
        return None

    def dismiss(self, dialog):
        self.dismissed.append(dialog.text)

    def drain(self):
        return list(self._drained)


class FakeDriver:
    def __init__(self, scenario: str = "success", evidence_dir: Path | None = None):
        self.scenario = scenario
        self.evidence_dir = evidence_dir
        self.session = FakeSession()
        self.killed = False
        self.reacquires = 0
        self.watchers = []
        self._lost_once = scenario == "window_lost"
        self._find_calls = 0

    # ------------------------------------------------------------- protocol
    def launch(self, exe):
        if self.scenario == "exe_missing":
            raise OSError("solver executable not found")
        return self.session

    def find_window(self, session):
        self._find_calls += 1
        if self._lost_once:
            self._lost_once = False
            raise pipeline.SolverGone("window lost")
        return session.hwnd

    def press(self, session, label):
        if self.scenario == "access_denied":
            raise PermissionError("PostMessage error(5) Access is denied")

    def watcher(self):
        script = []
        if self.scenario == "mfc_assert_floor2":
            script = [("mfc_assert", "Debug Assertion Failed! floor2", 0)]
        elif self.scenario == "unknown_dialog":
            script = [("unknown", "unrecognized modal", 0)]
        elif self.scenario == "benign_modal":
            script = [("modal", "Excel ODBC warning", 0)]
        w = FakeWatcher(script)
        self.watchers.append(w)
        return w

    def kill(self, session):
        session.alive = False
        self.killed = True

    def settle_reacquire(self, session):
        self.reacquires += 1
        if self.reacquires > 2:
            raise pipeline.SolverGone("window never recovered")
        self.session = FakeSession(pid=self.session.pid + 1)
        self.session.hwnd = session.hwnd
        return self.session

    # ------------------------------------------------------------- hooks
    def build_model(self, session, target: Path, remaining):
        if self.scenario == "access_denied":
            raise PermissionError("PostMessage error(5) Access is denied")
        if self.scenario == "bld_zero_byte":
            target.write_bytes(b"")
            return
        if self.scenario == "hang":
            raise pipeline.PhaseTimeout("model build hung")
        target.write_bytes(b"\x85\xeb\xd1\x3f" + b"\x00" * 64)

    def solve(self, session, staging: Path, remaining):
        session.hwnd = self.find_window(session)
        if self.scenario == "convergence_loop":
            raise pipeline.DesignFailed("solver did not converge")
        (staging / "solver_output.json").write_text(json.dumps(
            {"status": "ok", "reactions": {"P": 1019.858}}), encoding="utf-8")

    def postprocess(self, session, staging: Path, remaining):
        (staging / "check_report.json").write_text(json.dumps(
            {"status": "pass", "failures": []}), encoding="utf-8")

    def draw(self, session, staging: Path, remaining):
        (staging / "footing.dxf").write_text("0\nSECTION\n", encoding="utf-8")
