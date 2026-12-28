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

import csv
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from rajat_project import REFERENCE_GRID
from project_basis import COVER_MM, DF_MM
from struds_session import atomic_saveas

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
# Grid mapping  (task 5.2)
# ---------------------------------------------------------------------------

GRID_PITCH_X_MM: float = 3810.0
"""Support-grid pitch along X (column centrelines), verified against RAJAT_FIXED.std."""

GRID_PITCH_Y_MM: float = 4060.0
"""Support-grid pitch along Y (row centrelines), verified against RAJAT_FIXED.std."""

FG_NODE: dict[str, tuple[int, int]] = {
    f"FG{node}": ij for node, ij in REFERENCE_GRID.items()
}
"""Footing group -> (i, j) grid indices, derived from ``rajat_project.REFERENCE_GRID``.

The STRUDS footing number equals the STAAD support node number, so FG1..FG10 map
to the ten perimeter nodes of the 3 x 4 reference lattice.  ``i`` is the column
index (0 = left boundary, 2 = right boundary) and ``j`` the row index
(0 = front, 3 = rear).

When ``fg_boundary_map.json`` is present at the repo root, :func:`grid_node`
uses that artifact instead of this constant (Req 4.2).  This constant is
retained as a fallback and cross-check reference."""

_FG_NODE_ARTIFACT_CACHE: "dict[str, tuple[int, int]] | None | bool" = False
"""Cache for the artifact-derived FG_NODE map.

``False`` = not yet loaded; ``None`` = artifact absent/invalid (use fallback);
``dict`` = loaded map ready for use.  Using ``False`` as sentinel avoids a
second file-read on repeated calls while ``None`` clearly signals "absent"."""


def _load_fg_node_from_artifact() -> "dict[str, tuple[int, int]] | None":
    """Try to read (i, j) lattice positions from ``fg_boundary_map.json``.

    Returns a ``{fg: (i, j)}`` dict when the artifact is present and valid,
    or ``None`` when it is absent or cannot be parsed.  The result is cached
    in :data:`_FG_NODE_ARTIFACT_CACHE` to avoid repeated file I/O.
    """
    global _FG_NODE_ARTIFACT_CACHE  # noqa: PLW0603
    if _FG_NODE_ARTIFACT_CACHE is not False:
        # Already loaded (dict) or already found absent (None).
        return _FG_NODE_ARTIFACT_CACHE  # type: ignore[return-value]

    import json as _json
    from pathlib import Path as _Path

    artifact = _Path(__file__).resolve().parent / "fg_boundary_map.json"
    if not artifact.exists():
        _FG_NODE_ARTIFACT_CACHE = None
        return None
    try:
        data = _json.loads(artifact.read_text(encoding="utf-8"))
        mapping: dict[str, tuple[int, int]] = {
            entry["fg"]: (entry["lattice_i"], entry["lattice_j"])
            for entry in data["entries"]
        }
        _FG_NODE_ARTIFACT_CACHE = mapping
        return mapping
    except (KeyError, ValueError, OSError):
        _FG_NODE_ARTIFACT_CACHE = None
        return None

FG_POSITION: dict[str, str] = {
    "FG1": "corner", "FG2": "center", "FG3": "corner",
    "FG4": "edge_x", "FG5": "edge_x", "FG6": "edge_x", "FG7": "edge_x",
    "FG8": "edge_x", "FG9": "center", "FG10": "edge_x",
}
"""Verified position classification (revised 2026-12-22): FG1/FG3 corner,
FG4-FG7 AND FG8/FG10 edge-X (side left/right boundary — pad crosses the side
grid line so the column sits at the pad edge), FG2/FG9 interior concentric
pads (FG9 zero-eccentricity symmetric).
Cross-check: this matches the record ``pos`` field produced by
``scripts/generate_edge_footing_designs.py``."""

# ---------------------------------------------------------------------------
# Reinforcement / weight constants
# ---------------------------------------------------------------------------

BAR_FY_N_MM2: float = 415.0
"""Design steel yield strength, Fe415 (N/mm²)."""

TAU_BD_T_N_MM2: float = 1.92
"""Design bond stress in tension for M20 concrete, IS 456 Table 26.2.1.1 (N/mm²)."""

STEEL_DENSITY_KG_M3: float = 7850.0
"""Unit weight of reinforcing steel, kg/m³ (same basis as ``lift_design.STEEL_KG_M3``)."""

STRAP_MAIN_DIA_MM: int = 20
"""Strap / grade-beam main bar diameter (T20), mirrors the generator's ``STRAP_BAR``."""

STRAP_STIRRUP_DIA_MM: int = 8
"""Strap / grade-beam stirrup diameter (T8), mirrors the generator's ``STRAP_ST``."""

HOOK_ALLOWANCE_DIA: float = 10.0
"""Stirrup hook allowance as a multiple of bar diameter at each end."""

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


# ---------------------------------------------------------------------------
# Record validation and geometry helpers  (wave 1: tasks 2.1-2.3)
# ---------------------------------------------------------------------------


def collect_records(results: list[dict]) -> list[dict]:
    """Validate that every record carries all ``REQUIRED_FIELDS``.

    Returns a shallow copy of ``results`` so callers may pass the generator's
    live list without risk of mutation.  Raises :class:`MissingDesignFieldError`
    on the first missing field, naming the group and the field (Req 5.2).
    """
    checked: list[dict] = []
    for rec in results:
        group = str(rec.get("name", "<unnamed>"))
        for field in REQUIRED_FIELDS:
            if field not in rec:
                raise MissingDesignFieldError(group, field)
        checked.append(rec)
    return checked


def envelope_mm() -> tuple[float, float, float, float]:
    """Configured plot envelope ``(x0, y0, x1, y1)`` in millimetres.

    X spans the support grid exactly (0 to 2 x 3810 = 7 620 mm).  The plot is
    2 820 mm longer longitudinally than the grid; per the design decision the
    whole surplus is assumed on the front (-Y) side, giving
    ``y in [-FRONT_SURPLUS_MM, 3 x 4060]``.  If survey confirms a different
    split, only ``FRONT_SURPLUS_MM`` changes.
    """
    max_col = max(col for col, _row in REFERENCE_GRID.values())
    max_row = max(row for _col, row in REFERENCE_GRID.values())
    return (
        0.0,
        -FRONT_SURPLUS_MM,
        max_col * GRID_PITCH_X_MM,
        max_row * GRID_PITCH_Y_MM,
    )


def grid_node(group: str) -> tuple[int, int]:
    """Return the ``(i, j)`` grid indices for a footing group name.

    Reads from the ``fg_boundary_map.json`` artifact when it is present at the
    repo root (Req 4.2); falls back to the built-in :data:`FG_NODE` constant
    when the artifact is absent or the group is not found in it.

    Raises ``ValueError`` for names outside both the artifact and :data:`FG_NODE`.
    """
    # Try the artifact-derived map first (Req 4.2).
    artifact_map = _load_fg_node_from_artifact()
    if artifact_map is not None and group in artifact_map:
        return artifact_map[group]
    # Fall back to the built-in constant.
    try:
        return FG_NODE[group]
    except KeyError:
        raise ValueError(
            f"Footing group {group!r} has no entry in the FG-to-grid-node map"
        ) from None


def node_xy_mm(i: int, j: int) -> tuple[float, float]:
    """Grid-frame coordinates (mm) of node ``(i, j)``; origin = front-left node."""
    return i * GRID_PITCH_X_MM, j * GRID_PITCH_Y_MM


def _boundary_sides(i: int, j: int, pos: str) -> tuple[str, ...]:
    """Boundary sides of the plot implied by the node position and ``pos`` class.

    Side names: ``"x0"``/``"x1"`` are the low-/high-X plot lines (i = 0 / 2),
    ``"y0"``/``"y1"`` the front/rear lines (j = 0 / 3).  ``pos == "center"``
    yields no boundary sides; ``"edge_x"`` keeps only X-normal sides and
    ``"edge_y"`` only Y-normal sides; ``"corner"`` keeps both.
    """
    if pos == "center":
        return ()
    sides: list[str] = []
    if pos in ("corner", "edge_x"):
        if i == 0:
            sides.append("x0")
        elif i == max(col for col, _ in REFERENCE_GRID.values()):
            sides.append("x1")
    if pos in ("corner", "edge_y"):
        if j == 0:
            sides.append("y0")
        elif j == max(row for _, row in REFERENCE_GRID.values()):
            sides.append("y1")
    return tuple(sides)


def _pad_centre_mm(rec: dict, i: int, j: int) -> tuple[float, float]:
    """Pad centre (mm) in the grid frame.

    ``xp``/``yp`` (record, metres) are the column-centre offsets from the pad
    centre toward the boundary side(s).  The pad centre therefore sits the same
    distance *inward* of the column node: for a low-side boundary (``x0``/``y0``)
    the offset is added, for a high-side boundary (``x1``/``y1``) it is
    subtracted.  Axes without a boundary side default to ``+offset`` (records
    carry ``xp = yp = 0`` there in practice).
    """
    node_x, node_y = node_xy_mm(i, j)
    xp_mm = float(rec["xp"]) * 1000.0
    yp_mm = float(rec["yp"]) * 1000.0
    sides = _boundary_sides(i, j, str(rec["pos"]))
    cx = node_x + xp_mm if "x1" not in sides else node_x - xp_mm
    cy = node_y + yp_mm if "y1" not in sides else node_y - yp_mm
    return cx, cy


def pad_geometry(rec: dict) -> PadOutline:
    """Pad rectangle in millimetres on the support-grid frame.

    The pad is placed at the group's grid node with the record's ``xp``/``yp``
    column offsets applied (see :func:`_pad_centre_mm`).  For ``corner`` and
    ``edge`` position classes every boundary-side projection beyond the column
    face must equal :data:`COVER_MM` within :data:`PLACE_TOL_MM`; any other
    value raises :class:`BoundaryProjectionError` naming the group, side and
    measured projection (Req 2.1, 2.2).
    """
    name = str(rec["name"])
    i, j = grid_node(name)
    cx, cy = _pad_centre_mm(rec, i, j)

    L_mm = float(rec["L"]) * 1000.0
    B_mm = float(rec["B"]) * 1000.0
    l_mm = float(rec["l"]) * 1000.0
    b_mm = float(rec["b"]) * 1000.0

    pad = PadOutline(cx - L_mm / 2.0, cy - B_mm / 2.0,
                     cx + L_mm / 2.0, cy + B_mm / 2.0)

    # Column outline sits on the grid node regardless of pad placement.
    node_x, node_y = node_xy_mm(i, j)
    col_x0, col_x1 = node_x - l_mm / 2.0, node_x + l_mm / 2.0
    col_y0, col_y1 = node_y - b_mm / 2.0, node_y + b_mm / 2.0

    projections = {
        "x0": col_x0 - pad.x0,   # pad edge to the low-X side of column face
        "x1": pad.x1 - col_x1,   # pad edge to the high-X side of column face
        "y0": col_y0 - pad.y0,
        "y1": pad.y1 - col_y1,
    }
    for side in _boundary_sides(i, j, str(rec["pos"])):
        measured = projections[side]
        if abs(measured - COVER_MM) > PLACE_TOL_MM:
            raise BoundaryProjectionError(name, side, measured)
    return pad


def column_outline_mm(rec: dict) -> tuple[float, float, float, float]:
    """Column rectangle ``(x0, y0, x1, y1)`` in mm on the grid frame.

    The column centre sits on its support-grid node; ``l``/``b`` are the
    column plan dimensions along X and Y respectively.
    """
    i, j = grid_node(str(rec["name"]))
    node_x, node_y = node_xy_mm(i, j)
    l_mm = float(rec["l"]) * 1000.0
    b_mm = float(rec["b"]) * 1000.0
    return (node_x - l_mm / 2.0, node_y - b_mm / 2.0,
            node_x + l_mm / 2.0, node_y + b_mm / 2.0)


# ---------------------------------------------------------------------------
# Bar bending schedule helpers  (wave 1: tasks 2.4, 2.5)
# ---------------------------------------------------------------------------


def anchorage_mm(dia_mm: float) -> float:
    """Tension development length ``Ld`` for a deformed bar, IS 456 Cl 26.2.1.

    ``Ld = 0.87 * fy * phi / (4 * tau_bd)`` with Fe415 steel and M20 tension
    bond stress.  Result is in millimetres.
    """
    return 0.87 * BAR_FY_N_MM2 * dia_mm / (4.0 * TAU_BD_T_N_MM2)


def bar_length_mm(dim_mm: float, dia_mm: float) -> float:
    """Scheduled cut length: pad/beam dimension plus anchorage both ends.

    ``dim_mm + 2 * anchorage_mm(dia_mm)`` — computed from geometry and bar
    diameter only, never parsed from report text (Req 4.4).
    """
    return float(dim_mm) + 2.0 * anchorage_mm(dia_mm)


def bar_unit_weight_kg_m(dia_mm: float) -> float:
    """Mass per metre of a round bar: ``pi/4 * d^2 * rho`` (kg/m)."""
    area_m2 = math.pi / 4.0 * (dia_mm / 1000.0) ** 2
    return area_m2 * STEEL_DENSITY_KG_M3


def bar_weight_kg(count: int, length_mm: float, dia_mm: float) -> float:
    """Total mass (kg) for ``count`` bars of ``length_mm`` at ``dia_mm``."""
    return count * (length_mm / 1000.0) * bar_unit_weight_kg_m(dia_mm)


def _first_key(spec: Mapping, keys: tuple[str, ...], group: str, field: str):
    for key in keys:
        if key in spec and spec[key] is not None:
            return spec[key]
    raise MissingDesignFieldError(group, f"{field} ({'/'.join(keys)})")


def _bar_spec(spec, group: str, field: str) -> tuple[int, int, int]:
    """Normalise a bar-selection entry to ``(dia_mm, count, spacing_mm)``.

    Accepted shapes:

    * mapping with any of the key aliases ``dia_mm``/``dia``/``d``,
      ``count``/``n``/``nos`` and ``spacing_mm``/``spacing``/``spc``/``pitch``;
    * a 3-sequence ``(dia_mm, count, spacing_mm)`` — diameter first, matching
      the ``T12-14@150`` mark convention.
    """
    if isinstance(spec, Mapping):
        dia = _first_key(spec, ("dia_mm", "dia", "d", "bar_dia"), group, f"{field}.dia_mm")
        count = _first_key(spec, ("count", "n", "nos", "no"), group, f"{field}.count")
        spc = _first_key(spec, ("spacing_mm", "spacing", "spc", "pitch"),
                         group, f"{field}.spacing_mm")
    elif isinstance(spec, (tuple, list)) and len(spec) == 3:
        dia, count, spc = spec
    else:
        raise MissingDesignFieldError(group, field)
    return int(round(float(dia))), int(round(float(count))), int(round(float(spc)))


def _mesh_item(rec: dict, field: str, member: str, mark: str,
               dim_mm: float) -> BarItem:
    """Build one bottom-mesh BarItem from a ``bars_x``/``bars_y`` spec."""
    group = str(rec["name"])
    dia_mm, count, spacing_mm = _bar_spec(rec[field], group, field)
    length = bar_length_mm(dim_mm, dia_mm)
    return BarItem(group=group, member=member, mark=mark, dia_mm=dia_mm,
                   shape="STRAIGHT", count=count, spacing_mm=spacing_mm,
                   length_mm=length,
                   weight_kg=bar_weight_kg(count, length, dia_mm))


def _strap_items(rec: dict) -> list[BarItem]:
    """Main-bar and stirrup rows for every strap in the record's strap list."""
    group = str(rec["name"])
    items: list[BarItem] = []
    for idx, strap in enumerate(rec.get("straps") or [], start=1):
        if not isinstance(strap, Mapping):
            raise MissingDesignFieldError(group, f"straps[{idx - 1}]")
        span_mm = float(strap.get("span", 0.0) or 0.0) * 1000.0
        bw_mm = float(strap.get("bw", 0.0) or 0.0) * 1000.0
        depth_mm = float(strap.get("D", 0.0) or 0.0) * 1000.0

        # Main bars (top steel, hogging) — count-based, T20.
        nt = int(round(float(strap.get("nt", 0) or 0)))
        main_len = bar_length_mm(span_mm, STRAP_MAIN_DIA_MM)
        items.append(BarItem(
            group=group, member="STRAP-MAIN", mark=f"{group}-S{idx}-MAIN",
            dia_mm=STRAP_MAIN_DIA_MM, shape="STRAIGHT", count=nt,
            spacing_mm=0, length_mm=main_len,
            weight_kg=bar_weight_kg(nt, main_len, STRAP_MAIN_DIA_MM),
        ))

        # Stirrups — T8 at spacing sv over the strap length.
        sv = float(strap.get("sv", 0.0) or 0.0)
        spacing_mm = int(round(sv)) if sv > 0 else 0
        n_stir = int(span_mm // spacing_mm) + 1 if spacing_mm > 0 else 0
        # Perimeter inside the covers plus hook allowance at both ends.
        stir_len = (2.0 * max(bw_mm - 2.0 * COVER_MM, 0.0)
                    + 2.0 * max(depth_mm - 2.0 * COVER_MM, 0.0)
                    + 2.0 * HOOK_ALLOWANCE_DIA * STRAP_STIRRUP_DIA_MM)
        items.append(BarItem(
            group=group, member="STRAP-STR", mark=f"{group}-S{idx}-STR",
            dia_mm=STRAP_STIRRUP_DIA_MM, shape="U",
            count=n_stir, spacing_mm=spacing_mm,
            length_mm=stir_len,
            weight_kg=bar_weight_kg(n_stir, stir_len, STRAP_STIRRUP_DIA_MM),
        ))
    return items


def bar_items(records: list[dict]) -> list[BarItem]:
    """Bar bending schedule rows for a set of footing design records.

    Issued groups (``ok_all`` true and ``infeasible`` false) contribute two
    bottom-mesh rows — ``X-MESH`` bars along the pad's X dimension and
    ``Y-MESH`` bars along Y — plus main/stirrup rows for each strap in the
    strap map.  Held groups (``ok_all`` false or ``infeasible`` true) emit a
    single ``HOLD`` row and no mesh or strap rows (Req 3.3, 4.1).
    """
    items: list[BarItem] = []
    for rec in records:
        group = str(rec.get("name", "<unnamed>"))
        if rec.get("infeasible") or not rec.get("ok_all"):
            items.append(BarItem(
                group=group, member="HOLD", mark=f"{group}-HOLD",
                dia_mm=0, shape="HOLD", count=0, spacing_mm=0,
                length_mm=0.0, weight_kg=0.0,
            ))
            continue
        L_mm = float(rec["L"]) * 1000.0
        B_mm = float(rec["B"]) * 1000.0
        items.append(_mesh_item(rec, "bars_x", "X-MESH", f"{group}-X1", L_mm))
        items.append(_mesh_item(rec, "bars_y", "Y-MESH", f"{group}-Y1", B_mm))
        items.extend(_strap_items(rec))
    return items


# ---------------------------------------------------------------------------
# DXF / CSV writers and orchestrator  (wave 2-3: tasks 3.1-3.4, 4.1-4.2)
# ---------------------------------------------------------------------------
#
# Filename / staging scheme (design.md "Atomic output set"):
#   final   : FOOTING_LAYOUT.dxf, FG<n>_DETAIL.dxf, FOOTING_BBS.csv,
#             FOOTING_BBS.dxf, verification_report.json
#   staged  : every writer target gets a literal ".tmp" suffix appended
#             (e.g. "FOOTING_LAYOUT.dxf.tmp"); ``generate_all`` verifies the
#             staged set with ezdxf and then renames staged -> final in the
#             same directory.  Writers themselves write exactly the ``path``
#             they are given and return it, so tests can call them directly.
#
# ezdxf is imported lazily inside each DXF writer so this module still imports
# cleanly without it (Req 6.1); the ``ImportError`` propagates to the caller.

FOOTING_BAR_DIA_MM: int = 12
"""Footing mesh bar diameter (T12), mirrors ``BAR = 0.012`` in the generator."""

BBS_CSV_HEADER: tuple[str, ...] = (
    "group", "member", "mark", "dia_mm", "shape",
    "count", "spacing_mm", "length_mm", "weight_kg",
)
"""Fixed column order for the BBS CSV (Req 4.2)."""

BBS_DXF_COLUMNS: tuple[tuple[str, float], ...] = (
    ("GROUP",   0.0),
    ("MEMBER",  1100.0),
    ("MARK",    2300.0),
    ("DIA",     3500.0),
    ("SHAPE",   4100.0),
    ("COUNT",   4800.0),
    ("SPC",     5500.0),
    ("LENGTH",  6400.0),
    ("WT KG",   7400.0),
)
"""Fixed (label, x) column positions for the BBS DXF table (Req 4.3)."""

TEXT_H: float = 220.0
"""Default DXF text height in mm (sheet-scale)."""

_NODE_NUMBER: dict[tuple[int, int], int] = {
    ij: node for node, ij in REFERENCE_GRID.items()
}
"""Inverse of ``REFERENCE_GRID``: ``(col, row)`` -> STRUDS node / FG number."""


# -- internal drawing helpers -------------------------------------------------

def _new_doc():
    """Fresh R2010 millimetre document with every :data:`LAYERS` layer added."""
    import ezdxf
    from ezdxf import units

    doc = ezdxf.new(DXF_VERSION, setup=True)
    doc.units = units.MM
    for name, color in LAYERS.items():
        if name not in doc.layers:
            doc.layers.new(name, dxfattribs={"color": color})
    return doc


def _save_doc(doc, path) -> Path:
    """Audit and save ``doc`` to ``path``; returns ``path`` as a ``Path``."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if doc.audit().errors:
        raise ValueError(f"Generated DXF failed its integrity audit: {path}")
    atomic_saveas(doc, path)
    return path


def _rect_points(out: PadOutline) -> list[tuple[float, float]]:
    return [(out.x0, out.y0), (out.x1, out.y0),
            (out.x1, out.y1), (out.x0, out.y1)]


def _lwpoly(msp, pts, layer: str):
    msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})


def _line(msp, layer: str, a, b):
    msp.add_line(a, b, dxfattribs={"layer": layer})


def _text(msp, s: str, x: float, y: float, height: float = TEXT_H,
          layer: str = "NOTES", rotation: float = 0.0):
    msp.add_text(str(s), height=height,
                 dxfattribs={"insert": (x, y), "layer": layer,
                             "rotation": rotation})


def _dim_h(msp, x0: float, x1: float, y: float, label: str,
           layer: str = "DIMS", tick: float = 120.0):
    """Horizontal dimension line with 45-degree ticks and centred label."""
    _line(msp, layer, (x0, y), (x1, y))
    _line(msp, layer, (x0 - tick, y + tick), (x0 + tick, y - tick))
    _line(msp, layer, (x1 - tick, y + tick), (x1 + tick, y - tick))
    _text(msp, label, (x0 + x1) / 2.0, y - 1.6 * TEXT_H, TEXT_H, layer)


def _dim_v(msp, y0: float, y1: float, x: float, label: str,
           layer: str = "DIMS", tick: float = 120.0):
    """Vertical dimension line with 45-degree ticks and rotated label."""
    _line(msp, layer, (x, y0), (x, y1))
    _line(msp, layer, (x - tick, y0 + tick), (x + tick, y0 - tick))
    _line(msp, layer, (x - tick, y1 + tick), (x + tick, y1 - tick))
    _text(msp, label, x - 1.6 * TEXT_H, (y0 + y1) / 2.0, TEXT_H, layer,
          rotation=90.0)


def _strap_centreline(p1, p2, width_mm: float):
    """Closed rectangle of ``width_mm`` whose centreline runs p1 -> p2."""
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    length = math.hypot(dx, dy)
    if length <= 0.0:
        return None
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    hw = width_mm / 2.0
    return [
        (p1[0] + nx * hw, p1[1] + ny * hw),
        (p2[0] + nx * hw, p2[1] + ny * hw),
        (p2[0] - nx * hw, p2[1] - ny * hw),
        (p1[0] - nx * hw, p1[1] - ny * hw),
    ]


def _column_centres_mm(records: list[dict]) -> dict[str, tuple[float, float]]:
    """Map group name -> column centre (mm) for every record."""
    centres: dict[str, tuple[float, float]] = {}
    for rec in records:
        x0, y0, x1, y1 = column_outline_mm(rec)
        centres[str(rec["name"])] = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
    return centres


def _strap_endpoints(rec: dict, strap: Mapping,
                     centres: dict[str, tuple[float, float]]):
    """(p1, p2, width_mm) for one strap entry, or ``None`` if undrawable.

    The strap centreline joins the column centrelines of the source group and
    its ``target`` (Req 1.3 / Property 3).  ``bw`` in the record is metres.
    """
    target = strap.get("target")
    if target is None:
        return None
    p1 = centres.get(str(rec["name"]))
    p2 = centres.get(str(target))
    if p2 is None:
        try:
            i, j = grid_node(str(target))
            p2 = node_xy_mm(i, j)
        except (KeyError, ValueError):
            return None
    if p1 is None:
        return None
    try:
        bw_mm = float(strap.get("bw", 0.0) or 0.0) * 1000.0
    except (TypeError, ValueError):
        bw_mm = 0.0
    if bw_mm <= 0.0:
        bw_mm = 300.0  # generator minimum strap width, STRAP_COV based
    return p1, p2, bw_mm


# -- task 3.1: layout plan DXF -----------------------------------------------

def write_layout_dxf(records: list[dict], path) -> Path:
    """Write the footing layout plan DXF and return ``path``.

    One closed LWPOLYLINE per pad on ``FOOT-PAD`` and per column on
    ``FOOT-COL`` (Req 1.1), strap rectangles on ``FOOT-STRAP`` (Req 1.3),
    support-grid lines with bubble circles and node labels on ``GRID``
    (Req 1.4) and the 7 620 / 12 180 mm overall dimensions on ``DIMS``.
    Raises :class:`BoundaryProjectionError` via :func:`pad_geometry` before
    anything is written when a record violates the cover-only rule (Req 2.2).
    """
    doc = _new_doc()
    msp = doc.modelspace()

    # Pads, columns, straps — geometry comes only from the design records.
    centres: dict[str, tuple[float, float]] = {}
    for rec in records:
        pad = pad_geometry(rec)
        _lwpoly(msp, _rect_points(pad), "FOOT-PAD")
        cx0, cy0, cx1, cy1 = column_outline_mm(rec)
        _lwpoly(msp, [(cx0, cy0), (cx1, cy0), (cx1, cy1), (cx0, cy1)],
                "FOOT-COL")
        centres[str(rec["name"])] = ((cx0 + cx1) / 2.0, (cy0 + cy1) / 2.0)

    for rec in records:
        for strap in rec.get("straps") or []:
            if not isinstance(strap, Mapping):
                continue
            ends = _strap_endpoints(rec, strap, centres)
            if ends is None:
                continue
            p1, p2, bw_mm = ends
            pts = _strap_centreline(p1, p2, bw_mm)
            if pts is not None:
                _lwpoly(msp, pts, "FOOT-STRAP")

    # Support grid: node lattice lines, bubble circles and node labels.
    max_col = max(col for col, _row in REFERENCE_GRID.values())
    max_row = max(row for _col, row in REFERENCE_GRID.values())
    x_span = max_col * GRID_PITCH_X_MM
    y_span = max_row * GRID_PITCH_Y_MM
    for i in range(max_col + 1):
        x = i * GRID_PITCH_X_MM
        _line(msp, "GRID", (x, 0.0), (x, y_span))
    for j in range(max_row + 1):
        y = j * GRID_PITCH_Y_MM
        _line(msp, "GRID", (0.0, y), (x_span, y))
    for (col, row), node in sorted(_NODE_NUMBER.items()):
        x, y = node_xy_mm(col, row)
        msp.add_circle((x, y), 220.0, dxfattribs={"layer": "GRID"})
        _text(msp, str(node), x, y - 0.7 * TEXT_H, TEXT_H, "GRID")

    # Overall grid dimensions (Req 1.4).
    _dim_h(msp, 0.0, x_span, -600.0, f"{x_span:.0f}", "DIMS")
    _dim_v(msp, 0.0, y_span, -800.0, f"{y_span:.0f}", "DIMS")

    # Title block.
    _text(msp, "RAJAT VILLA — FOOTING LAYOUT PLAN — UNITS: mm — "
               "NOT FOR CONSTRUCTION ISSUE", 0.0, y_span + 1400.0,
          1.6 * TEXT_H, "TITLE")

    return _save_doc(doc, path)


# -- task 3.2: per-group detail sheet ----------------------------------------

def _mesh_callout(rec: dict, field: str, mark: str, dim_label: str) -> str | None:
    """Bar callout string for one mesh direction, or ``None`` if absent."""
    spec = rec.get(field)
    if spec is None:
        return None
    try:
        dia_mm, count, spacing_mm = _bar_spec(spec, str(rec.get("name", "?")), field)
    except MissingDesignFieldError:
        return None
    return (f"{mark}: T{dia_mm} — {count} nos @ {spacing_mm} mm c/c "
            f"(along {dim_label})")


def write_detail_sheet(rec: dict, path) -> Path | None:
    """Write one footing detail sheet DXF; return ``path`` or ``None``.

    Skipped (returns ``None``, writes nothing) when ``ok_all`` is false or
    ``infeasible`` is true (Req 3.3).  The sheet carries a plan view with
    projection dims, a section view with depth/cover/bar positions, X/Y mesh
    bar callouts and a status stamp on ``NOTES`` (Req 3.1, 3.2, 3.4).
    """
    if rec.get("infeasible") or not rec.get("ok_all"):
        return None

    name = str(rec["name"])
    pad = pad_geometry(rec)
    col = column_outline_mm(rec)
    L_mm = float(rec["L"]) * 1000.0
    B_mm = float(rec["B"]) * 1000.0
    D_mm = float(rec["D"]) * 1000.0
    l_mm = float(rec["l"]) * 1000.0
    b_mm = float(rec["b"]) * 1000.0

    doc = _new_doc()
    msp = doc.modelspace()

    # ---- plan view (grid coordinates, same frame as the layout) -------------
    _lwpoly(msp, _rect_points(pad), "FOOT-PAD")
    _lwpoly(msp, [(col[0], col[1]), (col[2], col[1]),
                  (col[2], col[3]), (col[0], col[3])], "FOOT-COL")

    _dim_h(msp, pad.x0, pad.x1, pad.y1 + 600.0, f"{L_mm:.0f}")
    _dim_v(msp, pad.y0, pad.y1, pad.x1 + 700.0, f"{B_mm:.0f}")
    _dim_h(msp, col[0], col[2], col[3] + 350.0, f"{l_mm:.0f}")
    _dim_v(msp, col[1], col[3], col[0] - 500.0, f"{b_mm:.0f}")
    _text(msp, "PLAN", pad.cx, pad.y1 + 1600.0, TEXT_H, "NOTES")

    # ---- section view through the column along X ----------------------------
    sec_x = pad.x1 + 3200.0
    sec_y = pad.y0
    sec_w = L_mm
    # pad section
    _lwpoly(msp, [(sec_x, sec_y), (sec_x + sec_w, sec_y),
                  (sec_x + sec_w, sec_y + D_mm),
                  (sec_x, sec_y + D_mm)], "FOOT-PAD")
    # column stub above the pad, centred on its grid position within the pad
    node_x, _node_y = node_xy_mm(*grid_node(name))
    col_cx = node_x - pad.x0
    col_h = 700.0
    _lwpoly(msp, [(sec_x + col_cx - l_mm / 2.0, sec_y + D_mm),
                  (sec_x + col_cx + l_mm / 2.0, sec_y + D_mm),
                  (sec_x + col_cx + l_mm / 2.0, sec_y + D_mm + col_h),
                  (sec_x + col_cx - l_mm / 2.0, sec_y + D_mm + col_h)],
            "FOOT-COL")
    # depth dimension
    _dim_v(msp, sec_y, sec_y + D_mm, sec_x + sec_w + 700.0, f"{D_mm:.0f}")
    _text(msp, "SECTION", sec_x + sec_w / 2.0, sec_y + D_mm + col_h + 800.0,
          TEXT_H, "NOTES")

    # cover marker at the base
    _line(msp, "DIMS", (sec_x + 200.0, sec_y + COVER_MM),
          (sec_x + sec_w - 200.0, sec_y + COVER_MM))
    _text(msp, f"COV {COVER_MM:.0f}", sec_x + sec_w - 1400.0,
          sec_y + COVER_MM + 150.0, 0.8 * TEXT_H, "DIMS")

    # bottom mesh: X-bars appear as a longitudinal band; Y-bars as bar marks.
    x_spec = rec.get("bars_x")
    y_spec = rec.get("bars_y")
    try:
        if x_spec is not None:
            dia_x, _nx, _spx = _bar_spec(x_spec, name, "bars_x")
            _lwpoly(msp, [(sec_x + COVER_MM, sec_y + COVER_MM),
                          (sec_x + sec_w - COVER_MM, sec_y + COVER_MM),
                          (sec_x + sec_w - COVER_MM,
                           sec_y + COVER_MM + dia_x),
                          (sec_x + COVER_MM, sec_y + COVER_MM + dia_x)],
                    "FOOT-PAD")
    except MissingDesignFieldError:
        pass
    if y_spec is not None:
        try:
            dia_y, ny, spy = _bar_spec(y_spec, name, "bars_y")
            usable = sec_w - 2.0 * COVER_MM
            n_draw = min(ny, 60)
            for k in range(n_draw):
                bx = sec_x + COVER_MM + (k + 0.5) * usable / n_draw
                msp.add_circle((bx, sec_y + COVER_MM + dia_y / 2.0),
                               dia_y / 2.0, dxfattribs={"layer": "FOOT-PAD"})
        except MissingDesignFieldError:
            pass
        except Exception:  # noqa: BLE001 - schematic marks never fail the sheet
            pass

    # ---- notes: title, callouts, straps, status stamp -----------------------
    pos = str(rec.get("pos", ""))
    arrangement = str(rec.get("arrangement", ""))
    _text(msp, f"{name} — FOOTING DETAIL — {pos}"
               + (f" — {arrangement}" if arrangement else ""),
          pad.cx, sec_y + D_mm + col_h + 1600.0, 1.4 * TEXT_H, "TITLE")

    notes_y = sec_y - 900.0
    _text(msp, f"Pad {L_mm:.0f} x {B_mm:.0f} x {D_mm:.0f} mm | "
               f"Column {l_mm:.0f} x {b_mm:.0f} mm | Df {DF_MM} mm founding",
          sec_x, notes_y, TEXT_H, "NOTES")
    notes_y -= 1.5 * TEXT_H

    for field, mark, dim_label in (
            ("bars_x", f"{name}-X1", f"L={L_mm:.0f} mm"),
            ("bars_y", f"{name}-Y1", f"B={B_mm:.0f} mm")):
        callout = _mesh_callout(rec, field, mark, dim_label)
        if callout:
            _text(msp, callout, sec_x, notes_y, TEXT_H, "NOTES")
            notes_y -= 1.5 * TEXT_H

    for idx, strap in enumerate(rec.get("straps") or [], start=1):
        if not isinstance(strap, Mapping):
            continue
        tgt = strap.get("target", "?")
        sdir = strap.get("dir", "?")
        span = float(strap.get("span", 0.0) or 0.0)
        nt = int(strap.get("nt", 0) or 0)
        sv = strap.get("sv", 0)
        sD = float(strap.get("D", 0.0) or 0.0)
        _text(msp,
              f"STRAP S{idx} -> {tgt} ({sdir}): span {span:.2f} m, "
              f"{nt} T20 main, T8 stirrups @ {sv} mm c/c, D={sD * 1000:.0f} mm",
              sec_x, notes_y, TEXT_H, "NOTES")
        notes_y -= 1.5 * TEXT_H

    # Status stamp — every sheet declares its design-basis status (Req 3.4).
    status = "PASS" if (rec.get("ok_all") and not rec.get("infeasible")) else "REVIEW"
    _text(msp,
          f"{name} STATUS: {status} — ULS biaxial section and strap "
          "verification items remain open per AGENTS.md; "
          "NOT FOR CONSTRUCTION ISSUE",
          sec_x, notes_y - 0.8 * TEXT_H, 1.3 * TEXT_H, "NOTES")

    return _save_doc(doc, path)


# -- task 3.3: BBS CSV --------------------------------------------------------

def write_bbs_csv(items: list[BarItem], path) -> Path:
    """Write the bar bending schedule as UTF-8 CSV; return ``path``.

    One row per :class:`BarItem` including ``HOLD`` rows, fixed column order
    per :data:`BBS_CSV_HEADER` (Req 4.2).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmpwrite")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(BBS_CSV_HEADER)
        for it in items:
            writer.writerow([
                it.group, it.member, it.mark, it.dia_mm, it.shape,
                it.count, it.spacing_mm,
                f"{it.length_mm:.1f}", f"{it.weight_kg:.3f}",
            ])
    tmp.replace(path)
    return path


# -- task 3.4: BBS DXF table --------------------------------------------------

def write_bbs_dxf(items: list[BarItem], path) -> Path:
    """Write the bar bending schedule as a DXF text table; return ``path``.

    Header row plus one TEXT entity per :class:`BarItem` on ``BBS-TABLE`` at
    the fixed column positions in :data:`BBS_DXF_COLUMNS` (Req 4.3).
    """
    doc = _new_doc()
    msp = doc.modelspace()

    _text(msp, "BAR BENDING SCHEDULE — RAJAT VILLA FOOTINGS — units: mm, kg",
          0.0, 800.0, 1.4 * TEXT_H, "TITLE")
    for label, x in BBS_DXF_COLUMNS:
        _text(msp, label, x, 0.0, TEXT_H, "BBS-TABLE")

    y = -600.0
    for it in items:
        values = (
            it.group, it.member, it.mark, str(it.dia_mm), it.shape,
            str(it.count), str(it.spacing_mm),
            f"{it.length_mm:.0f}", f"{it.weight_kg:.2f}",
        )
        for (label, x), value in zip(BBS_DXF_COLUMNS, values):
            _text(msp, value, x, y, TEXT_H, "BBS-TABLE")
        y -= 1.6 * TEXT_H

    return _save_doc(doc, path)


# -- task 4.1: output verification --------------------------------------------

def _count_closed_polylines(doc, layer: str) -> int:
    """Closed LWPOLYLINE entities on ``layer`` in the modelspace."""
    count = 0
    for e in doc.modelspace().query("LWPOLYLINE"):
        if e.dxf.layer == layer and e.closed:
            count += 1
    return count


def _is_dxf_path(path) -> bool:
    return ".dxf" in Path(path).name.lower()


def verify_outputs(paths, records: list[dict]) -> dict:
    """Re-open every staged DXF with ezdxf and run the layout count checks.

    ``paths`` is the list of staged output files (``*.tmp`` names).  Every
    DXF must parse without error; on the layout file (name contains
    ``LAYOUT``) the closed-LWPOLYLINE counts on ``FOOT-PAD`` and ``FOOT-COL``
    must each equal ``len(records)`` (Req 7.1).  Any failure raises
    :class:`DraftingVerificationError` naming the file and the check, and
    every staged file in ``paths`` is deleted so no partially verified set
    survives (Req 7.2).  Returns the verification report dict (Req 7.3).
    """
    import ezdxf

    paths = [Path(p) for p in paths]
    n_records = len(records)
    report = {
        "status": "PASS",
        "record_count": n_records,
        "files": [],
    }

    def _fail(file_path: Path, check: str):
        for p in paths:  # delete the whole staged set, verified or not
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass
        raise DraftingVerificationError(file_path, check)

    for path in paths:
        entry = {"file": path.name, "path": str(path), "checks": {}}
        if not _is_dxf_path(path):
            # Non-DXF staged outputs (CSV) get an existence/row check only.
            if not path.exists():
                _fail(path, "staged file missing")
            try:
                rows = max(0, len(path.read_text(encoding="utf-8").splitlines()) - 1)
            except (OSError, UnicodeDecodeError):
                _fail(path, "csv unreadable")
                rows = 0
            entry["rows"] = rows
            entry["checks"]["present"] = "ok"
            entry["status"] = "PASS"
            report["files"].append(entry)
            continue

        try:
            doc = ezdxf.readfile(path)
        except Exception as exc:  # noqa: BLE001 - any parse failure fails the check
            _fail(path, f"parse ({type(exc).__name__}: {exc})")

        msp = doc.modelspace()
        entry["entities"] = {"total": sum(1 for _ in msp)}
        entry["checks"]["parse"] = "ok"

        if "LAYOUT" in path.name.upper():
            pads = _count_closed_polylines(doc, "FOOT-PAD")
            cols = _count_closed_polylines(doc, "FOOT-COL")
            entry["entities"]["FOOT-PAD"] = {"closed_lwpolyline": pads}
            entry["entities"]["FOOT-COL"] = {"closed_lwpolyline": cols}
            if pads != n_records:
                _fail(path, f"FOOT-PAD closed LWPOLYLINE count {pads} "
                            f"!= record count {n_records}")
            entry["checks"]["foot_pad_count"] = "ok"
            if cols != n_records:
                _fail(path, f"FOOT-COL closed LWPOLYLINE count {cols} "
                            f"!= record count {n_records}")
            entry["checks"]["foot_col_count"] = "ok"
        entry["status"] = "PASS"
        report["files"].append(entry)

    report["bar_row_count"] = None  # filled by generate_all when known
    return report


# -- task 4.2: orchestrator ----------------------------------------------------

def _mesh_bar_spec(rec: dict, field: str, count_key: str, spc_key: str):
    """Adapt a raw ``nx``/``ny``/``spx``/``spy`` mesh selection to a
    ``bars_x``/``bars_y`` spec (``{"dia_mm","count","spacing_mm"}``).

    ``design_pad`` records carry ``nx``/``ny`` counts and ``spx``/``spy``
    spacings for fixed T12 bars; ``bar_items``/``REQUIRED_FIELDS`` expect the
    ``bars_x``/``bars_y`` spec shape.  This is the minimal internal adapter
    documented for the wave-2/3 integration (the task-5.1 caller may equally
    enrich records upstream — the adapter is a no-op when ``bars_*`` exist).
    """
    if field in rec:
        return rec[field]
    if count_key in rec and spc_key in rec:
        return {
            "dia_mm": FOOTING_BAR_DIA_MM,
            "count": int(round(float(rec[count_key]))),
            "spacing_mm": int(round(float(rec[spc_key]))),
        }
    return None


def _adapt_record(rec: dict) -> dict:
    """Return a drafting-ready copy of one design record.

    Only the documented mesh-spec gap is bridged (``nx``/``spx`` ->
    ``bars_x``, ``ny``/``spy`` -> ``bars_y``) plus a ``straps`` default.
    Every other missing field is left absent so :func:`collect_records`
    still raises :class:`MissingDesignFieldError` naming it (Req 5.2).
    """
    r = dict(rec)
    bx = _mesh_bar_spec(r, "bars_x", "nx", "spx")
    if bx is not None:
        r["bars_x"] = bx
    by = _mesh_bar_spec(r, "bars_y", "ny", "spy")
    if by is not None:
        r["bars_y"] = by
    r.setdefault("straps", [])
    return r


def _is_geometryless_stub(rec: dict) -> bool:
    """True for ``{'name','infeasible','pos'}`` stubs from ``design_pad``.

    These carry no geometry at all; they cannot be drawn and would fail
    ``collect_records``.  They are routed to the BBS as HOLD rows only.
    """
    return bool(rec.get("infeasible")) and "L" not in rec


def generate_all(results: list[dict], out_dir) -> dict:
    """Orchestrate the full DXF/BBS output set; return the report dict.

    Pipeline: adapt records (mesh-spec bridge only) ->
    :func:`collect_records` validation -> :func:`bar_items` -> all four
    writers to staged ``*.tmp`` paths -> :func:`verify_outputs` -> atomic
    staged-to-final rename -> ``verification_report.json``.

    ``out_dir`` is the footing-design output directory; the DXF set is
    written to ``out_dir / "DXF"``.  For convenience a directory already
    named ``DXF`` is used as-is so both ``generate_all(res, OUT_DIR)`` and
    ``generate_all(res, OUT_DIR / "DXF")`` land in the same place.

    Raises :class:`MissingDesignFieldError`,
    :class:`BoundaryProjectionError`, ``ImportError`` (ezdxf absent) or
    :class:`DraftingVerificationError`; on any failure every staged file is
    removed so no partial set survives.
    """
    import ezdxf  # noqa: F401 - fail fast before any file is staged (Req 6.1)

    out = Path(out_dir)
    dxf_dir = out if out.name.upper() == "DXF" else out / "DXF"
    dxf_dir.mkdir(parents=True, exist_ok=True)

    raw = list(results)
    stubs = [r for r in raw if _is_geometryless_stub(r)]
    drawable = [r for r in raw if not _is_geometryless_stub(r)]
    records = collect_records([_adapt_record(r) for r in drawable])
    bbs_records = records + stubs  # stubs -> HOLD rows in bar_items
    items = bar_items(bbs_records)

    # Staged paths: final name + literal ".tmp" suffix.  Detail sheets are
    # only staged for records that actually produce one (``ok_all`` and not
    # ``infeasible``); ``write_detail_sheet`` returns ``None`` on a skip.
    staged = {
        "layout": dxf_dir / "FOOTING_LAYOUT.dxf.tmp",
        "bbs_csv": dxf_dir / "FOOTING_BBS.csv.tmp",
        "bbs_dxf": dxf_dir / "FOOTING_BBS.dxf.tmp",
    }
    staged_sheets = {
        str(rec["name"]): dxf_dir / f"{rec['name']}_DETAIL.dxf.tmp"
        for rec in records
    }

    def _final(staged_path: Path) -> Path:
        name = staged_path.name
        return staged_path.with_name(name[:-4] if name.endswith(".tmp") else name)

    try:
        write_layout_dxf(records, staged["layout"])
        for rec in records:
            write_detail_sheet(rec, staged_sheets[str(rec["name"])])
        write_bbs_csv(items, staged["bbs_csv"])
        write_bbs_dxf(items, staged["bbs_dxf"])

        # Only files that were actually written take part in verification
        # and rename; skipped detail sheets leave no staged path behind.
        written = [staged["layout"], staged["bbs_csv"], staged["bbs_dxf"]]
        for rec in records:
            sheet = staged_sheets[str(rec["name"])]
            if sheet.exists():
                written.append(sheet)
        written = list(dict.fromkeys(written))  # dedupe, keep order

        report = verify_outputs(written, records)
    except Exception:
        for p in list(staged.values()) + list(staged_sheets.values()):
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass
        raise

    # Atomic staged -> final rename (same directory).
    finals = []
    for p in written:
        final = _final(p)
        p.replace(final)
        finals.append(final)

    # ---- A4 issued-detail sheets (STRUDWIN eccentric-drafting gap cover) ----
    # One footing per A4 landscape sheet, 15 mm margin, DXF + PDF twins.
    # Verification is intrinsic: a sheet that escapes the margin frame raises
    # SheetLayoutError and aborts the whole output set with staged files gone.
    import footing_sheet  # local import keeps the module optional for callers
    pdf_dir = dxf_dir.parent / "PDF"
    sheets: dict[str, dict] = {}
    for rec in records:
        got = footing_sheet.write_footing_sheet(
            rec,
            dxf_dir / f"{rec['name']}_SHEET.dxf",
            pdf_dir / f"{rec['name']}_SHEET.pdf",
        )
        if got:
            # The writer returns Path objects (its own callers need them); the
            # report is serialised to JSON, so store plain strings here.
            sheets[str(rec["name"])] = {
                k: (str(v) if isinstance(v, Path) else v)
                for k, v in got.items()
            }
            sheets[str(rec["name"])]["verified_dxf"] = (
                footing_sheet.verify_sheet_file(got["dxf"])
                if "dxf" in got else None)
    report["sheets"] = sheets

    report["status"] = "PASS"
    report["dxf_dir"] = str(dxf_dir)
    report["bar_row_count"] = len(items)
    for entry in report["files"]:
        final = _final(Path(entry["path"]))
        entry["file"] = final.name
        entry["path"] = str(final)
    report["outputs"] = sorted(f.name for f in finals)

    (dxf_dir / "verification_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    return report
