"""Qty — a lightweight dimensional value.

Txt.txt PATCH-W01.  Keeps arithmetic in one consistent unit within a
calculation; the float API stays at the module boundary so existing callers
are not broken.

Supported unit groups (conversion to SI base):
  length  : mm, m          → stored as mm
  force   : kN             → stored as kN
  moment  : kNm            → stored as kNm
  stress  : MPa / kPa / N/mm²  → stored as MPa (= N/mm²)
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Union


_TO_BASE: dict[str, float] = {
    # length → mm
    "mm": 1.0, "m": 1000.0,
    # force → kN
    "kN": 1.0, "N": 0.001,
    # moment → kNm
    "kNm": 1.0,
    # stress → MPa  (1 MPa = 1 N/mm²)
    "MPa": 1.0, "N/mm2": 1.0, "kPa": 0.001,
}

_GROUP: dict[str, str] = {
    "mm": "length", "m": "length",
    "kN": "force",  "N": "force",
    "kNm": "moment",
    "MPa": "stress", "N/mm2": "stress", "kPa": "stress",
}


@dataclass(frozen=True, slots=True)
class Qty:
    """An immutable physical quantity with a unit label.

    Arithmetic between two Qty values requires the same dimensional group;
    operations with plain floats (scale factors, ratios) are allowed.
    """
    value: float
    unit: str

    # ------------------------------------------------------------------ str
    def __repr__(self) -> str:
        return f"Qty({self.value!r}, {self.unit!r})"

    def __str__(self) -> str:
        return f"{self.value:.4g} {self.unit}"

    # ------------------------------------------------------------------ conversion
    def to(self, target_unit: str) -> "Qty":
        """Return an equivalent Qty in target_unit."""
        if target_unit == self.unit:
            return self
        if _GROUP.get(self.unit) != _GROUP.get(target_unit):
            raise TypeError(
                f"cannot convert {self.unit!r} to {target_unit!r}: "
                f"different dimensional groups"
            )
        base_val = self.value * _TO_BASE[self.unit]
        new_val  = base_val / _TO_BASE[target_unit]
        return Qty(new_val, target_unit)

    @property
    def _base(self) -> float:
        return self.value * _TO_BASE[self.unit]

    def _same_group(self, other: "Qty") -> None:
        if _GROUP.get(self.unit) != _GROUP.get(other.unit):
            raise TypeError(
                f"unit mismatch: {self.unit!r} vs {other.unit!r}"
            )

    # ------------------------------------------------------------------ arithmetic
    def __add__(self, other: "Qty") -> "Qty":
        self._same_group(other)
        return Qty(self._base + other._base, self.unit).to(self.unit)

    def __sub__(self, other: "Qty") -> "Qty":
        self._same_group(other)
        return Qty(self._base - other._base, self.unit).to(self.unit)

    def __mul__(self, scalar: Union[float, int]) -> "Qty":
        return Qty(self.value * scalar, self.unit)

    def __rmul__(self, scalar: Union[float, int]) -> "Qty":
        return self.__mul__(scalar)

    def __truediv__(self, scalar: Union[float, int]) -> "Qty":
        return Qty(self.value / scalar, self.unit)

    def __neg__(self) -> "Qty":
        return Qty(-self.value, self.unit)

    def __abs__(self) -> "Qty":
        return Qty(abs(self.value), self.unit)

    # ------------------------------------------------------------------ comparison
    def __lt__(self, other: "Qty") -> bool:
        self._same_group(other); return self._base < other._base

    def __le__(self, other: "Qty") -> bool:
        self._same_group(other); return self._base <= other._base

    def __gt__(self, other: "Qty") -> bool:
        self._same_group(other); return self._base > other._base

    def __ge__(self, other: "Qty") -> bool:
        self._same_group(other); return self._base >= other._base

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Qty):
            return NotImplemented
        self._same_group(other)
        return math.isclose(self._base, other._base)

    def __hash__(self) -> int:
        return hash((round(self._base, 9), _GROUP.get(self.unit, self.unit)))


# ---- convenience constructors ------------------------------------------------
def mm(v: float) -> Qty:    return Qty(v, "mm")
def m(v: float) -> Qty:     return Qty(v, "m")
def kN(v: float) -> Qty:    return Qty(v, "kN")
def kNm(v: float) -> Qty:   return Qty(v, "kNm")
def kPa(v: float) -> Qty:   return Qty(v, "kPa")
def MPa(v: float) -> Qty:   return Qty(v, "MPa")
