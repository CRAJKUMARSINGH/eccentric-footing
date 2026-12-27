"""State machine only. Runs on Linux, no Windows, no licence."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from struds.struds.session import (
    LEGAL, MAX_RECOVERIES, RECOVERY, Session, State, TransitionError)

TERMINAL = {State.IDLE, State.DONE, State.FAILED}


def _walk_to(*states: State) -> Session:
    s = Session()
    for state in states:
        s.transition(state)
    return s


def test_happy_path_reaches_done():
    s = _walk_to(State.LAUNCHING, State.OPEN, State.ANALYSE, State.DESIGN,
                 State.FOOTING, State.SAVE, State.EXPORT, State.DONE)
    assert s.state is State.DONE
    assert s.history[0] is State.IDLE


@pytest.mark.parametrize("a,b", [
    (State.IDLE, State.ANALYSE),
    (State.OPEN, State.FOOTING),
    (State.DONE, State.OPEN),
    (State.FAILED, State.OPEN),
])
def test_illegal_transitions_raise(a, b):
    with pytest.raises(TransitionError, match="illegal"):
        Session(state=a).transition(b)


def test_from_str_normalises_and_wraps():
    assert State.from_str("open") is State.OPEN
    with pytest.raises(TransitionError, match="unknown state"):
        State.from_str("opne")


def test_every_non_terminal_state_has_a_recovery_row():
    for state in State:
        if state in TERMINAL:
            continue
        assert state in RECOVERY, f"{state.value} has no recovery row"


def test_every_recovery_row_has_three_non_empty_columns():
    for state, (detect, recover, abort) in RECOVERY.items():
        assert detect.strip() and recover.strip() and abort.strip(), state


def test_legal_map_covers_every_state():
    assert set(LEGAL) == set(State)


def test_one_recovery_is_allowed_then_it_aborts():
    s = Session(state=State.OPEN)
    assert s.can_recover()
    assert s.recover() == RECOVERY[State.OPEN][1]
    assert not s.can_recover()
    with pytest.raises(TransitionError):
        s.recover()
    assert s.state is State.FAILED
    assert s.aborted_at is State.OPEN
    assert s.abort_reason() == RECOVERY[State.OPEN][2]


def test_the_counter_is_per_state_not_global():
    s = Session()
    s.transition(State.LAUNCHING)
    assert s.recover() == RECOVERY[State.LAUNCHING][1]
    s.transition(State.OPEN)
    # OPEN still has its own attempt even though LAUNCHING spent its one.
    assert s.recover() == RECOVERY[State.OPEN][1]
    assert MAX_RECOVERIES == 1


def test_fail_records_where_it_happened():
    s = _walk_to(State.LAUNCHING, State.OPEN)
    s.fail()
    assert s.aborted_at is State.OPEN
    assert s.state is State.FAILED


def test_fail_is_idempotent():
    s = _walk_to(State.LAUNCHING)
    s.fail()
    s.fail()
    assert s.aborted_at is State.LAUNCHING
    assert s.history.count(State.LAUNCHING) == 1


def test_session_is_win32_free():
    """The Linux guarantee, enforced rather than assumed."""
    src = Path(__file__).parents[1] / "src/struds/struds/session.py"
    imported = set()
    for node in ast.walk(ast.parse(src.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imported.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not {i for i in imported if i.startswith("win32")}, imported