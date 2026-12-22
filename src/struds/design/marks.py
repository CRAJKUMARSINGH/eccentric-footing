"""Bar mark allocation. Marks are immutable once issued and stable across reruns."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

PREFIX = {"FOOTING": "F", "COLUMN": "C", "BEAM": "B", "SLAB": "S"}
SHAPE = {"straight": "00", "crank": "41", "stirrup": "51", "tie": "51", "hook": "21", "mesh": "00"}


class MarkError(Exception):
    pass


@dataclass(slots=True)
class BarMark:
    id: str
    key: str
    element: str
    position: str
    dia: int
    shape: str
    length: float
    count: int
    rev: str
    retired: bool = False


class Ledger:
    """Fingerprint -> mark. A fingerprint that exists keeps its mark forever."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._marks: dict[str, BarMark] = {}
        self._seq: dict[str, int] = {}
        if path.exists():
            for raw in json.loads(path.read_text()):
                m = BarMark(**raw)
                self._marks[m.key] = m
                p, n = m.id.split("-")
                self._seq[p] = max(self._seq.get(p, 0), int(n))

    def _flush(self) -> None:
        self.path.write_text(json.dumps([asdict(m) for m in self._marks.values()], indent=2))

    def allocate(self, element: str, kind: str, position: str, dia: int,
                 shape: str, length: float, count: int, rev: str) -> BarMark:
        if shape not in SHAPE:
            raise MarkError(f"unknown shape {shape}")
        key = f"{element}|{position}|{dia}|{shape}|{round(length)}|{count}"
        if key in self._marks:
            m = self._marks[key]
            if m.retired:
                raise MarkError(f"{m.id} retired but reused by {element}")
            return m

        p = PREFIX[kind]
        n = self._seq.get(p, 0) + 1
        self._seq[p] = n
        m = BarMark(f"{p}-{n:02d}", key, element, position, dia, SHAPE[shape],
                    round(length, 1), count, rev)
        self._marks[key] = m
        self._flush()
        return m

    def retire_unused(self, element: str, live: set[str], rev: str) -> list[BarMark]:
        out = []
        for m in self._marks.values():
            if m.element == element and m.id not in live and not m.retired:
                m.retired = True
                out.append(m)
        self._flush()
        return out

    def all_live(self) -> list[BarMark]:
        return [m for m in self._marks.values() if not m.retired]