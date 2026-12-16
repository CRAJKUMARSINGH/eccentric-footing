"""Typed error hierarchy for the struds design engine.

Txt.txt PATCH-W04: replaces bare ValueError / KeyError in eccentric_footing
and strap_footing with named, catchable subtypes.

Usage::

    from struds.errors import InputError, CodeViolation, GeometryError

    raise InputError("sbc_kPa must be > 0")
    raise CodeViolation("IS456:34.1", "no pad under 2000 mm passes punching")
    raise GeometryError("resultant outside the pad boundary")
"""
from __future__ import annotations


class StrudsError(Exception):
    """Base class for all struds design errors."""


class InputError(StrudsError):
    """Invalid user input (missing, out of range, type mismatch)."""


class CodeViolation(StrudsError):
    """A code check cannot be satisfied with the current geometry.

    Args:
        clause: IS 456 clause reference, e.g. ``'IS456:34.1'``.
        detail: human-readable explanation.
    """
    def __init__(self, clause: str, detail: str) -> None:
        self.clause = clause
        self.detail = detail
        super().__init__(f"[{clause}] {detail}")


class GeometryError(StrudsError):
    """Pad/strap geometry is physically impossible or inconsistent."""


class InteropError(StrudsError):
    """External tool (STAAD, STRUDS) returned unexpected output."""
