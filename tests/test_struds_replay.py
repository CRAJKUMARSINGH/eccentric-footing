from __future__ import annotations

import json
from pathlib import Path

import pytest

from struds.struds.record import redact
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