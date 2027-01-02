from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

from struds.struds.record import redact, run_recording
from struds.struds.session import RECOVERY, State
from tools import struds_replay as r

TRACE = Path(__file__).parent / "fixtures" / "struds" / "trace"


def _row(seq, event, state, title="", action=""):
    return {"seq": seq, "t_ms": seq * 10, "event": event, "state": state,
            "title": title, "controls": [], "action": action}


def _write(tmp_path, rows, name="t.jsonl"):
    p = tmp_path / name
    p.write_text("\n".join(json.dumps(x) for x in rows) + "\n", encoding="utf-8")
    p.with_suffix(".sha256").write_text(f"{r.digest(p)}  {p.name}\n",
                                        encoding="utf-8")
    return p


@pytest.mark.parametrize("path", sorted(TRACE.glob("*.jsonl")), ids=lambda p: p.stem)
def test_trace_replays_clean(path):
    assert r.replay(path) == []


@pytest.mark.parametrize("path", sorted(TRACE.glob("*.jsonl")), ids=lambda p: p.stem)
def test_trace_digest_matches(path):
    assert r.verify_digest(path) == []


def test_illegal_transition_is_caught(tmp_path):
    p = _write(tmp_path, [_row(0, "transition", "launching"),
                          _row(1, "transition", "footing", "<abs>/f.exe")])
    assert any("illegal" in x for x in r.replay(p))


def test_recovery_re_enters_the_same_state(tmp_path):
    p = _write(tmp_path, [_row(0, "transition", "launching"),
                          _row(1, "transition", "open", "<abs>/open.exe"),
                          _row(2, "recover", "open", "<abs>/open.exe",
                               RECOVERY[State.OPEN][1])])
    assert r.replay(p) == []


def test_a_recovery_with_the_wrong_action_is_caught(tmp_path):
    p = _write(tmp_path, [_row(0, "transition", "launching"),
                          _row(1, "transition", "open", "<abs>/open.exe"),
                          _row(2, "recover", "open", "<abs>/open.exe", "guess")])
    assert any("RECOVERY text" in x for x in r.replay(p))


def test_a_dialog_state_without_a_title_is_caught(tmp_path):
    p = _write(tmp_path, [_row(0, "transition", "launching"),
                          _row(1, "transition", "open")])
    with pytest.raises(ValueError, match="no title"):
        r.replay(p)


def test_a_hand_edited_trace_fails_its_digest(tmp_path):
    p = _write(tmp_path, [_row(0, "transition", "launching")])
    p.write_text(p.read_text(encoding="utf-8").replace("launching", "idle"),
                 encoding="utf-8")
    assert r.verify_digest(p)


def test_redaction_strips_paths_and_names():
    assert redact(r"C:\Users\bob\Open.exe") == "<abs>/Open.exe"
    assert "\\" not in redact(r"D:\jobs\acme\design.exe")


def test_redaction_leaves_plain_titles_alone():
    assert redact("Footing Design") == "Footing Design"


# ── S2: drive_live delegates to the owner stack's phase hooks ────────────────
class _StubOwnerStack:
    """A ``run_struds_pipeline`` double — run_phase + PHASES, no desktop.

    Mirrors the owner contract: ``run_phase`` returns a status *string* from
    {'OK', 'INCOMPLETE', 'STALL', 'ERROR'}, never the bool the phase body returns.
    """

    def __init__(self) -> None:
        self.calls: list[int] = []
        self.PHASES = {i: (lambda: True) for i in range(1, 7)}
        self.PHASE_TIMEOUT_DEFAULT = 120.0

    def run_phase(self, index, fn, modal_pump=True):
        self.calls.append(index)
        return ("OK" if fn() else "INCOMPLETE"), None


def test_drive_live_delegates_to_owner_phases(tmp_path, monkeypatch):
    from struds.struds import pipeline as live

    stub = _StubOwnerStack()
    monkeypatch.setitem(sys.modules, "run_struds_pipeline", stub)
    monkeypatch.setattr(live, "_require_desktop", lambda: None)

    path = tmp_path / "drive.jsonl"
    run_recording(path, drive=live.drive_live)

    # every desktop phase was driven through the owner's run_phase seam ...
    assert stub.calls == [1, 2, 3, 4, 5, 6]
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    assert [row["state"] for row in rows] == [
        "launching", "open", "repair", "open", "analyse", "design", "footing",
        "save", "export", "done"]
    # ... and the trace it wrote replays clean against the state machine.
    assert r.replay(path) == []


def test_drive_live_without_desktop_is_typed(monkeypatch):
    from struds.struds import pipeline as live

    monkeypatch.setitem(sys.modules, "struds_ui",
                        types.SimpleNamespace(WINDOWS_AUTOMATION=False,
                                              _IMPORT_ERROR="no pywin32"))
    with pytest.raises(live.DriveUnavailable):
        live.drive_live(object())


def test_drive_live_records_failed_on_a_blocked_phase(tmp_path, monkeypatch):
    from struds.struds import pipeline as live

    stub = _StubOwnerStack()
    stub.run_phase = lambda index, fn, modal_pump=True: ("STALL", "solver hung")
    monkeypatch.setitem(sys.modules, "run_struds_pipeline", stub)
    monkeypatch.setattr(live, "_require_desktop", lambda: None)

    path = tmp_path / "blocked.jsonl"
    with pytest.raises(live.DriveFailed):
        run_recording(path, drive=live.drive_live)

    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    assert rows[-1]["state"] == "failed"
    assert r.replay(path) == []


def test_run_recording_accepts_an_injected_drive(tmp_path):
    def drive(rec):
        for state in (State.LAUNCHING, State.OPEN, State.ANALYSE, State.DESIGN,
                      State.FOOTING, State.SAVE, State.EXPORT, State.DONE):
            title = "" if state in (State.LAUNCHING, State.DONE) else "dialog"
            rec.transition(state, title=title)

    path = tmp_path / "injected.jsonl"
    run_recording(path, drive=drive)
    assert r.replay(path) == []