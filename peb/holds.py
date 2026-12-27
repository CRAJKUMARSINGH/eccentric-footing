"""Hold store. One hold per id; severity comes from HOLDS.md, never the call site."""
from __future__ import annotations

from dataclasses import dataclass, field

BANDS = ("CRITICAL", "MAJOR", "MINOR")


@dataclass(frozen=True, slots=True)
class Hold:
    id: str
    severity: str
    message: str
    clause: str

    def __post_init__(self) -> None:
        if self.severity not in BANDS:
            raise ValueError(f"{self.id}: severity {self.severity!r}")
        if self.severity == "CRITICAL" and not self.clause:
            raise ValueError(f"{self.id}: CRITICAL with no clause")


@dataclass
class HoldStore:
    _by_id: dict[str, Hold] = field(default_factory=dict)

    def add(self, hold: Hold) -> None:
        self._by_id.setdefault(hold.id, hold)

    def open(self) -> list[Hold]:
        order = {b: i for i, b in enumerate(BANDS)}
        return sorted(self._by_id.values(), key=lambda h: (order[h.severity], h.id))

    def counts(self) -> dict[str, int]:
        return {b: sum(1 for h in self._by_id.values() if h.severity == b) for b in BANDS}

    def __len__(self) -> int:
        return len(self._by_id)
