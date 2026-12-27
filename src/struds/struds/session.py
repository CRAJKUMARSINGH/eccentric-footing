"""Explicit STRUDS session state machine.

No Win32 import in this module — enforced by test_session_is_win32_free. The
pipeline used to carry its phase in an int and hope; every legal transition,
every recovery, and every expected dialog now has a name, so the core is
unit-testable on Linux and the Win32 layer shrinks to an effect shim.

Recovery policy: one recovery attempt per state (MAX_RECOVERIES). The second
failure of the same state aborts — a dialog that fails twice will fail a third
time, and the earlier six-hour hang came from retrying indefinitely.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

MAX_RECOVERIES = 1


class State(str, Enum):  # noqa: UP042 - StrEnum would change str(member) output
    IDLE = "idle"
    LAUNCHING = "launching"
    OPEN = "open"
    REPAIR = "repair"
    ANALYSE = "analyse"
    DESIGN = "design"
    FOOTING = "footing"
    SAVE = "save"
    EXPORT = "export"
    DONE = "done"
    FAILED = "failed"

    @classmethod
    def from_str(cls, value: str) -> State:
        """Normalise a CLI or trace value, raising TransitionError not ValueError."""
        try:
            return cls(value)
        except ValueError as exc:
            raise TransitionError(f"unknown state {value!r}") from exc


LEGAL: dict[State, frozenset[State]] = {
    State.IDLE: frozenset({State.LAUNCHING}),
    State.LAUNCHING: frozenset({State.OPEN, State.FAILED}),
    State.OPEN: frozenset({State.REPAIR, State.ANALYSE, State.FAILED}),
    State.REPAIR: frozenset({State.OPEN, State.FAILED}),
    State.ANALYSE: frozenset({State.DESIGN, State.FAILED}),
    State.DESIGN: frozenset({State.FOOTING, State.FAILED}),
    State.FOOTING: frozenset({State.SAVE, State.FAILED}),
    State.SAVE: frozenset({State.EXPORT, State.FAILED}),
    State.EXPORT: frozenset({State.DONE, State.FAILED}),
    State.DONE: frozenset(),
    State.FAILED: frozenset(),
}

#: state -> (detect, recover, abort). Every non-terminal state needs a row (R25).
RECOVERY: dict[State, tuple[str, str, str]] = {
    State.LAUNCHING: ("process missing after 30 s", "relaunch once",
                      "two launch failures"),
    State.OPEN: ("assertion dialog present", "dismiss and retry open",
                 "dialog repeats"),
    State.REPAIR: ("repair dialog absent", "continue to open",
                   "repair fails twice"),
    State.ANALYSE: ("no settle in 120 s", "wait, then re-trigger",
                    "settle missed twice"),
    State.DESIGN: ("dialog pid differs from launched pid", "re-correlate by title",
                   "no title match after two tries"),
    State.FOOTING: ("dialog is not a completed design", "re-run footing",
                    "second incomplete design"),
    State.SAVE: ("file absent after save", "re-save", "file absent twice"),
    State.EXPORT: ("geometry digest mismatch", "re-export", "digest mismatch twice"),
}


class TransitionError(RuntimeError):
    """An illegal transition, or a recovery exhausted."""


@dataclass(slots=True)
class Session:
    """State, history, and recovery counts. Effects are injected by the caller."""

    state: State = State.IDLE
    history: list[State] = field(default_factory=list)
    recoveries: dict[State, int] = field(default_factory=dict)
    aborted_at: State | None = None

    def transition(self, to: State) -> None:
        if to not in LEGAL[self.state]:
            raise TransitionError(f"{self.state.value} -> {to.value} is illegal")
        self.history.append(self.state)
        self.state = to

    def fail(self) -> None:
        if self.state is State.FAILED:
            return
        self.aborted_at = self.state
        self.history.append(self.state)
        self.state = State.FAILED

    def can_recover(self) -> bool:
        return (self.state in RECOVERY
                and self.recoveries.get(self.state, 0) < MAX_RECOVERIES)

    def recover(self) -> str:
        """Consume the one attempt for this state, or abort."""
        if not self.can_recover():
            detect = RECOVERY.get(self.state, ("unknown", "", "no recovery row"))[0]
            self.fail()
            raise TransitionError(f"{self.state.value}: {detect}")
        self.recoveries[self.state] = self.recoveries.get(self.state, 0) + 1
        return RECOVERY[self.state][1]

    def abort_reason(self) -> str:
        if self.aborted_at is None:
            return ""
        return RECOVERY[self.aborted_at][2]