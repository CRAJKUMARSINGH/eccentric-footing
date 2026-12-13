#!/usr/bin/env python3
"""Dimensional quantity. One float in SI, one unit tag, checked arithmetic.

Every arithmetic op returns a new ``Qty``; every op that combines dimensions
verifies them first. There is no implicit conversion at the boundary, which is
the whole point: ``mm(450) / 1000.0`` is a bug and ``mm(450) / m(1)`` is a ratio.

Note vs the source programme: the ``_UNITS`` exponents are the physical ones —
moment is force·length ``(1, 1)`` and pressure is force/length² ``(-2, 1)`` —
and the mapping is ordered so a resolved dimension lands on the working unit
(``m`` before ``mm``, ``kNm`` before ``Nm``), which the module's tests assert.
"""
from __future__ import annotations

from dataclasses import dataclass


class UnitError(TypeError):
    """Two quantities that cannot be combined were combined."""


# name -> (length exp, force exp, si factor); order sets the working unit.
_UNITS: dict[str, tuple[int, int, float]] = {
    "m": (1, 0, 1.0),
    "mm": (1, 0, 1e-3),
    "m2": (2, 0, 1.0),
    "mm2": (2, 0, 1e-6),
    "kN": (0, 1, 1e3),
    "kNm": (1, 1, 1e3),
    "Nm": (1, 1, 1.0),
    "kPa": (-2, 1, 1e3),
    "MPa": (-2, 1, 1e6),
    "Pa": (-2, 1, 1.0),
    "N/mm2": (-2, 1, 1e6),
    "ratio": (0, 0, 1.0),
}


@dataclass(frozen=True, slots=True)
class Qty:
    value: float
    unit: str

    def __post_init__(self) -> None:
        if self.unit not in _UNITS:
            raise UnitError(f"unknown unit {self.unit!r}")

    @property
    def dim(self) -> tuple[int, int]:
        return _UNITS[self.unit][:2]

    @property
    def si(self) -> float:
        return self.value * _UNITS[self.unit][2]

    def to(self, unit: str) -> Qty:
        if unit not in _UNITS or _UNITS[unit][:2] != self.dim:
            raise UnitError(f"cannot convert {self.unit} to {unit}")
        return Qty(self.si / _UNITS[unit][2], unit)

    def _combine(self, other: Qty, sign: int) -> Qty:
        if self.dim != other.dim:
            raise UnitError(f"{self.unit} {sign:+d} {other.unit}: dimension clash")
        return Qty(self.value + sign * other.to(self.unit).value, self.unit)

    def __add__(self, other: Qty) -> Qty:
        return self._combine(other, +1)

    def __sub__(self, other: Qty) -> Qty:
        return self._combine(other, -1)

    def __neg__(self) -> Qty:
        return Qty(-self.value, self.unit)

    def __mul__(self, other) -> Qty:
        if isinstance(other, Qty):
            d = (self.dim[0] + other.dim[0], self.dim[1] + other.dim[1])
            for name, (le, f, _) in _UNITS.items():
                if (le, f) == d:
                    return Qty(self.si * other.si / _UNITS[name][2], name)
            raise UnitError(f"{self.unit} * {other.unit}: no unit for that dimension")
        return Qty(self.value * float(other), self.unit)

    __rmul__ = __mul__

    def __truediv__(self, other) -> Qty:
        if isinstance(other, Qty):
            d = (self.dim[0] - other.dim[0], self.dim[1] - other.dim[1])
            for name, (le, f, _) in _UNITS.items():
                if (le, f) == d:
                    return Qty(self.si / other.si / _UNITS[name][2], name)
            raise UnitError(f"{self.unit} / {other.unit}: no unit for that dimension")
        return Qty(self.value / float(other), self.unit)

    def __pow__(self, n: int) -> Qty:
        d = (self.dim[0] * n, self.dim[1] * n)
        for name, (le, f, _) in _UNITS.items():
            if (le, f) == d:
                return Qty(self.si ** n / _UNITS[name][2], name)
        raise UnitError(f"{self.unit} ** {n}: no unit for that dimension")

    def _cmp(self, other: Qty) -> float:
        if self.dim != other.dim:
            raise UnitError(f"cannot compare {self.unit} with {other.unit}")
        return self.value - other.to(self.unit).value

    def __lt__(self, o: Qty) -> bool:
        return self._cmp(o) < 0

    def __le__(self, o: Qty) -> bool:
        return self._cmp(o) <= 0

    def __gt__(self, o: Qty) -> bool:
        return self._cmp(o) > 0

    def __ge__(self, o: Qty) -> bool:
        return self._cmp(o) >= 0

    def __eq__(self, o: object) -> bool:
        return isinstance(o, Qty) and self.dim == o.dim and abs(self.si - o.si) < 1e-9

    def __hash__(self) -> int:
        return hash((round(self.si, 9), self.dim))

    def __float__(self) -> float:
        return self.si

    def __round__(self, n: int = 0) -> Qty:
        return Qty(round(self.value, n), self.unit)

    def __format__(self, spec: str) -> str:
        return f"{format(self.value, spec or 'g')} {self.unit}"

    def __repr__(self) -> str:
        return f"Qty({self.value!r}, {self.unit!r})"


def mm(v: float) -> Qty:
    return Qty(v, "mm")


def m(v: float) -> Qty:
    return Qty(v, "m")


def mm2(v: float) -> Qty:
    return Qty(v, "mm2")


def m2(v: float) -> Qty:
    return Qty(v, "m2")


def kN(v: float) -> Qty:
    return Qty(v, "kN")


def kNm(v: float) -> Qty:
    return Qty(v, "kNm")


def kPa(v: float) -> Qty:
    return Qty(v, "kPa")


def MPa(v: float) -> Qty:
    return Qty(v, "MPa")


def ratio(v: float) -> Qty:
    return Qty(v, "ratio")


def zero(unit: str) -> Qty:
    return Qty(0.0, unit)
