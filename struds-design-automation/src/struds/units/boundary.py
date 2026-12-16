"""Boundary helpers — convert plain floats to Qty at the module edge.

Txt.txt PATCH-W01: float API on design functions is kept intact; these
helpers let callers opt into dimensional safety without breaking the
existing components.html / Flask routes.
"""
from .qty import Qty


def from_mm(v: float) -> Qty:
    return Qty(v, "mm")

def from_kN(v: float) -> Qty:
    return Qty(v, "kN")

def from_kPa(v: float) -> Qty:
    return Qty(v, "kPa")

def from_kNm(v: float) -> Qty:
    return Qty(v, "kNm")

def from_MPa(v: float) -> Qty:
    return Qty(v, "MPa")
