"""Grid frame: axis refs -> sheet mm. The only place grid maths lives."""
from __future__ import annotations

import string
from dataclasses import dataclass, field


class GridError(Exception):
    pass


@dataclass(slots=True)
class GridFrame:
    letters: list[str]
    letter_spacing: list[float]      # mm on sheet, len == len(letters) - 1
    numbers: list[int]
    number_spacing: list[float]
    origin: tuple[float, float] = (60.0, 60.0)

    _lx: dict[str, float] = field(default_factory=dict, init=False)
    _ny: dict[int, float] = field(default_factory=dict, init=False)

    def __post_init__(self) -> None:
        if len(self.letter_spacing) != len(self.letters) - 1:
            raise GridError("letter spacing count must be len(letters)-1")
        if len(self.number_spacing) != len(self.numbers) - 1:
            raise GridError("number spacing count must be len(numbers)-1")
        ox, oy = self.origin
        x = ox
        for i, a in enumerate(self.letters):
            self._lx[a] = x
            if i < len(self.letter_spacing):
                x += self.letter_spacing[i]
        y = oy
        for i, n in enumerate(self.numbers):
            self._ny[n] = y
            if i < len(self.number_spacing):
                y += self.number_spacing[i]

    @classmethod
    def from_axes(cls, letters: str, numbers: str, pitch: float = 50.0, **kw) -> GridFrame:
        ls = list(letters.upper())
        ns = [int(n) for n in numbers.split(",")]
        return cls(ls, [pitch] * (len(ls) - 1), ns, [pitch] * (len(ns) - 1), **kw)

    def xy(self, ref: str) -> tuple[float, float]:
        """'A3' -> (x, y). Raises on unknown axis."""
        if not ref or not ref[0].isalpha():
            raise GridError(f"bad grid ref {ref!r}")
        letter = ref[0]
        num = ref[1:]
        if letter not in self._lx:
            raise GridError(f"unknown letter axis {letter!r}")
        if not num.isdigit() or int(num) not in self._ny:
            raise GridError(f"unknown number axis {num!r}")
        return self._lx[letter], self._ny[int(num)]

    @property
    def extents(self) -> tuple[float, float, float, float]:
        xs = list(self._lx.values())
        ys = list(self._ny.values())
        return min(xs), min(ys), max(xs), max(ys)

    def bubble_positions(self) -> list[tuple[str, float, float, float]]:
        """(label, x, y, angle_deg) for every axis bubble, at both ends."""
        out: list[tuple[str, float, float, float]] = []
        _, ymin, _, ymax = self.extents
        for a, x in self._lx.items():
            out.append((a, x, ymax + 14, 90))
            out.append((a, x, ymin - 14, 90))
        xmin, _, xmax, _ = self.extents
        for n, y in self._ny.items():
            out.append((str(n), xmin - 14, y, 0))
            out.append((str(n), xmax + 14, y, 0))
        return out