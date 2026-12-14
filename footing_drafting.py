#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DXF drafting and bar bending schedule output for RAJAT VILLA footings.

Converts footing design records produced by
``scripts/generate_edge_footing_designs.py`` into:

* a footing layout plan DXF (all pads, columns, straps, grid, dims);
* one detail sheet DXF per issued footing group;
* a bar bending schedule (BBS) as CSV and as a DXF table.

This module is a pure consumer of design records and performs no design
calculation.  It mirrors the ``lift_drafting.py`` shape: ezdxf is an optional
dependency guarded by an ``ImportError`` try/except in the generator; when
absent, non-DXF outputs complete normally.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass  # ezdxf type stubs only; runtime import is guarded in each writer

# ---------------------------------------------------------------------------
# Constants  (task 1.1)
# ---------------------------------------------------------------------------

DXF_VERSION: str = "R2010"
"""DXF format version written by all writers."""

FRONT_SURPLUS_MM: float = 2820.0
"""Plot surplus on the front (−Y) side relative to the support grid.
Confirmed: overall plot 15 000 mm, support grid 12 180 mm longitudinal."""

COVER_MM: float = 50.0
"""Footing concrete cover in mm; also the allowed boundary-side projection."""

PLACE_TOL_MM: float = 1.0
"""Tolerance in mm for boundary-projection and placement checks."""

LAYERS: dict[str, int] = {
    "FOOT-PAD":  3,
    "FOOT-COL":  5,
    "FOOT-STRAP": 7,
    "GRID":      8,
    "DIMS":      2,
    "NOTES":     2,
    "BBS-TABLE": 7,
    "TITLE":     7,
}
"""Layer names and ACI colour indices, following the ``lift_drafting.py`` convention."""

REQUIRED_FIELDS: tuple[str, ...] = (
    "name", "pos", "L", "B", "D", "xp", "yp",
    "l", "b", "bars_x", "bars_y", "straps", "ok_all", "infeasible",
)
"""Fields that every footing design record must supply."""

# ---------------------------------------------------------------------------
# Data models  (task 1.2)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PadOutline:
    """Footing pad rectangle in millimetres, grid coordinate frame.
    x0,y0 = bottom-left corner; x1,y1 = top-right corner."""

    x0: float
    y0: float
    x1: float
    y1: float

    @property
    def width_mm(self) -> float:
        return self.x1 - self.x0

    @property
    def height_mm(self) -> float:
        return self.y1 - self.y0

    @property
    def cx(self) -> float:
        """Centre X."""
        return (self.x0 + self.x1) / 2.0

    @property
    def cy(self) -> float:
        """Centre Y."""
        return (self.y0 + self.y1) / 2.0


@dataclass(frozen=True)
class BarItem:
    """One row in the bar bending schedule."""

    group: str       # footing group name, e.g. "FG1"
    member: str      # "X-MESH", "Y-MESH", "STRAP-MAIN", "STRAP-STR", or "HOLD"
    mark: str        # bar mark, e.g. "FG1-X1"
    dia_mm: int      # bar diameter in mm
    shape: str       # shape code, e.g. "STRAIGHT"
    count: int       # number of bars (0 for HOLD rows)
    spacing_mm: int  # centre-to-centre spacing in mm (0 if count-based)
    length_mm: float # scheduled cut length in mm
    weight_kg: float # total weight for this bar mark

# ---------------------------------------------------------------------------
# Custom exceptions  (task 1.3)
# ---------------------------------------------------------------------------

class MissingDesignFieldError(ValueError):
    """Raised when a required field is absent from a footing design record."""
    def __init__(self, group: str, field: str) -> None:
        self.group = group
        self.field = field
        super().__init__(
            f"Footing design record for {group!r} is missing required field {field!r}"
        )


class BoundaryProjectionError(ValueError):
    """Raised when a boundary-side pad projection exceeds the cover limit."""
    def __init__(self, group: str, side: str, measured_mm: float) -> None:
        self.group = group
        self.side = side
        self.measured_mm = measured_mm
        super().__init__(
            f"{group!r} boundary-side projection on {side!r} is {measured_mm:.1f} mm "
            f"(exceeds cover {COVER_MM:.0f} mm + tolerance {PLACE_TOL_MM:.0f} mm)"
        )


class DraftingVerificationError(RuntimeError):
    """Raised when a DXF round-trip verification check fails."""
    def __init__(self, file: "str | Path", check: str) -> None:
        from pathlib import Path as _Path
        self.file = _Path(file)
        self.check = check
        super().__init__(
            f"DXF verification failed for {self.file.name!r}: {check}"
        )
