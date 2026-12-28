"""Tests for the struds_ui pipeline-hardening helpers (Sections A/B/E).

No STRUDS desktop required — the win32 surface is monkeypatched, so these run
on any machine with pywin32/pywinauto installed.  The module is skipped
cleanly where those imports are unavailable.
"""
from __future__ import annotations

import time

import pytest

ui = pytest.importorskip("struds_ui")
needs_win32 = pytest.mark.skipif(
    getattr(ui, "win32gui", None) is None,
    reason="needs pywin32 (Windows)")


@pytest.fixture(autouse=True)
def _no_runlog(monkeypatch):
    """Keep the run-log side effect out of the repo during tests."""
    monkeypatch.setattr(ui, "log_event", lambda *a, **k: {})


# --- Section B — get_strudwin_main_hwnd backoff ---------------------------

def test_get_main_hwnd_retries_then_raises(monkeypatch):
    calls = {"n": 0}

    def fake_hwnd():
        calls["n"] += 1
        raise RuntimeError("no window")

    monkeypatch.setattr(ui, "hwnd", fake_hwnd)
    monkeypatch.setattr(ui.time, "sleep", lambda *_: None)
    with pytest.raises(RuntimeError):
        ui.get_strudwin_main_hwnd(retries=3, base_delay=0)
    assert calls["n"] == 3


def test_get_main_hwnd_backoff_recovers(monkeypatch):
    seq = [RuntimeError("settling"), RuntimeError("settling"), 0x4242]

    def fake_hwnd():
        v = seq.pop(0)
        if isinstance(v, Exception):
            raise v
        return v

    monkeypatch.setattr(ui, "hwnd", fake_hwnd)
    monkeypatch.setattr(ui.time, "sleep", lambda *_: None)
    assert ui.get_strudwin_main_hwnd(retries=5, base_delay=0) == 0x4242


# --- Section A — MFC assertion handled by label, never Abort ---------------

@needs_win32
def test_handle_mfc_assertion_clicks_ignore_not_abort(monkeypatch):
    clicked = {}
    monkeypatch.setattr(
        ui, "dialogs",
        lambda: [(0x111, "Microsoft Visual C++ Debug Library", (0, 0, 1, 1))])
    monkeypatch.setattr(
        ui.win32gui, "GetWindowText", lambda h: "Microsoft Visual C++ Debug Library")
    monkeypatch.setattr(
        ui._dialogs, "child_buttons",
        lambda h: [(10, "&Abort"), (11, "&Retry"), (12, "&Ignore")])
    monkeypatch.setattr(
        ui.win32gui, "PostMessage",
        lambda hwnd, msg, w, l: clicked.update(hwnd=hwnd, msg=msg))

    assert ui.handle_mfc_assertion() is True
    assert clicked["hwnd"] == 12          # &Ignore, NOT the Abort at hwnd 10
    assert clicked["msg"] == ui._dialogs.BM_CLICK


@needs_win32
def test_handle_mfc_assertion_never_clicks_abort_only(monkeypatch):
    clicked = {}
    monkeypatch.setattr(
        ui, "dialogs",
        lambda: [(0x111, "Debug Assertion Failed!", (0, 0, 1, 1))])
    monkeypatch.setattr(ui.win32gui, "GetWindowText", lambda h: "Debug Assertion Failed!")
    monkeypatch.setattr(ui._dialogs, "child_buttons", lambda h: [(10, "&Abort")])
    monkeypatch.setattr(
        ui.win32gui, "PostMessage",
        lambda hwnd, msg, w, l: clicked.update(hwnd=hwnd))

    assert ui.handle_mfc_assertion() is False
    assert clicked == {}                  # nothing pressed


# --- Section B — settle / foreground / close-stuck ------------------------

def test_settle_reacquire_calls_foreground(monkeypatch):
    seen = {}
    monkeypatch.setattr(ui, "get_strudwin_main_hwnd", lambda **k: 7)
    monkeypatch.setattr(
        ui, "ensure_foreground_and_enabled",
        lambda h=None, log=None: seen.update(h=h) or True)
    monkeypatch.setattr(ui.time, "sleep", lambda *_: None)
    assert ui.settle_reacquire() == 7
    assert seen["h"] == 7


@needs_win32
def test_close_stuck_dialog_never_closes_main(monkeypatch):
    posted = []
    monkeypatch.setattr(ui, "hwnd", lambda: 0x100)          # the main frame
    monkeypatch.setattr(
        ui, "dialogs",
        lambda: [(0x100, "STRUDS", ()), (0xD1, "Debug Assertion Failed!", ())])
    monkeypatch.setattr(
        ui.win32gui, "PostMessage",
        lambda h, m, w, l: posted.append((h, m)))

    assert ui.close_stuck_dialog() is True
    assert posted == [(0xD1, ui._dialogs.WM_CLOSE)]        # only the dialog


# --- Section B — Access Denied helper -------------------------------------

def test_is_access_denied():
    assert ui.is_access_denied(5) is True
    assert ui.is_access_denied(0) is False

    class _Err:
        winerror = 5

    assert ui.is_access_denied(_Err()) is True


def test_phase_deadline_values():
    assert ui.phase_deadline("attach") == 90
    assert ui.phase_deadline("analysis") == 180
    assert ui.phase_deadline("design") == 180


# --- ModalWatcher lifecycle ------------------------------------------------

def test_modal_watcher_starts_and_stops(monkeypatch):
    w = ui.ModalWatcher(interval=0.01)
    monkeypatch.setattr(w, "tick", lambda: 0)
    w.start()
    time.sleep(0.05)
    w.stop()
    assert not w.is_alive()
