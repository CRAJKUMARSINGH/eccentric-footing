"""Review gate. A PE claims a sheet set, then clears or rejects it."""
from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum


class State(str, Enum):
    HOLD = "HOLD"
    IN_REVIEW = "IN_REVIEW"
    CLEARED = "CLEARED"
    REJECTED = "REJECTED"


ALLOWED = {
    State.HOLD: {State.IN_REVIEW},
    State.IN_REVIEW: {State.CLEARED, State.REJECTED},
    State.REJECTED: {State.IN_REVIEW},
    State.CLEARED: {State.HOLD},
}


class ReviewError(Exception):
    pass


@dataclass(slots=True)
class Engineer:
    id: str
    name: str
    licence: str
    discipline: str = "S"
    token_hash: str = ""

    @staticmethod
    def hash_token(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def verify(self, token: str) -> bool:
        return secrets.compare_digest(self.token_hash, self.hash_token(token))


@dataclass(slots=True)
class Request:
    project: str
    rev: str
    discipline: str
    input_hash: str
    state: State = State.HOLD
    engineer: str = ""
    note: str = ""
    opened: str = ""
    closed: str = ""

    def transition(self, to: State, eng: Engineer | None = None, token: str = "") -> None:
        if to not in ALLOWED[self.state]:
            raise ReviewError(f"{self.state.value} -> {to.value} not permitted")
        if to in (State.IN_REVIEW, State.CLEARED) and eng is None:
            raise ReviewError(f"{to.value} requires an engineer")
        if to in (State.CLEARED,) and not eng.verify(token):
            raise ReviewError("bad token for clearance")
        self.state = to
        if to is State.IN_REVIEW:
            self.engineer = eng.id
            self.opened = datetime.now(timezone.utc).isoformat()
        if to in (State.CLEARED, State.REJECTED):
            self.closed = datetime.now(timezone.utc).isoformat()