#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FG Boundary Mapping Module — RAJAT VILLA.

Derives the footing-group → column-node position map directly from the three
source files:

* ``design-projects/rajat-villa/input/RAJAT_FIXED.std``           — STAAD joints and fixed supports
* ``design-projects/rajat-villa/input/RAJATFDR.html``             — STRUDS footing schedule (UTF-8)
* ``design-projects/rajat-villa/input/DETAILED FOOTING DESIGN.html`` — STRUDS detailed report (cp1252)

The module parses each source, derives the lattice (i, j) for every support
node, classifies each node's position (corner / edge_x / interior) and boundary
side list, cross-checks the derived map against the verified classification
already used by ``rajat_project`` and ``footing_drafting``, and writes
``fg_boundary_map.json`` atomically at the repo root.

Consumers call :func:`extract` to get the full result dict or :func:`load_map`
to read the persisted artifact.  ``footing_drafting.grid_node`` reads the
artifact when present and falls back to its built-in ``FG_NODE`` constant.

Usage (standalone)::

    python fg_boundary_map.py [--no-write]

Requirements implemented: 1.1–5.3 (see
``.kiro/specs/fg-boundary-mapping/requirements.md``).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# sys.path shim so this module runs standalone from any cwd
# ---------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).resolve().parent))

# ---------------------------------------------------------------------------
# Path constants
# ---------------------------------------------------------------------------

_REPO = Path(__file__).resolve().parent
_VILLA = _REPO / "design-projects/rajat-villa/input"

STAAD_MODEL: Path = _VILLA / "RAJAT_FIXED.std"
SCHEDULE_HTML: Path = _VILLA / "RAJATFDR.html"
DETAIL_REPORT: Path = _VILLA / "DETAILED FOOTING DESIGN.html"
MAP_ARTIFACT: Path = _REPO / "fg_boundary_map.json"

# Expected number of footing groups (FG1–FG10).
_EXPECTED_FGS: int = 10

# ---------------------------------------------------------------------------
# Custom exceptions   (tasks 1.2)
# ---------------------------------------------------------------------------


class ExtractionError(ValueError):
    """Raised when a required section is absent from a source file."""

    def __init__(self, source: "str | Path", section: str) -> None:
        self.source = Path(source)
        self.section = section
        super().__init__(
            f"Extraction failed: section {section!r} not found in {self.source.name!r}"
        )


class MismatchError(ValueError):
    """Raised when the derived map disagrees with the verified classification."""

    def __init__(self, fg: str, derived: object, verified: object) -> None:
        self.fg = fg
        self.derived = derived
        self.verified = verified
        super().__init__(
            f"Boundary map mismatch for {fg}: derived {derived!r} vs verified {verified!r}"
        )


# ---------------------------------------------------------------------------
# Data model   (task 1.3)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FGEntry:
    """One footing group's complete position record."""

    fg: str           # e.g. "FG1"
    column: str       # e.g. "C1"
    node: int         # STAAD support node number
    lattice_i: int    # column index in the support grid (0 = left boundary)
    lattice_j: int    # row index in the support grid (0 = front)
    x_mm: float       # plan X from front-left grid origin (mm)
    y_mm: float       # plan Y (depth from front) from front-left grid origin (mm)
    position: str     # "corner", "edge_x", or "interior"
    boundaries: list  # subset of ["left","right","front","rear"]


# ---------------------------------------------------------------------------
# Source parsing helpers   (tasks 2.1–2.3)
# ---------------------------------------------------------------------------


def parse_staad_supports(
    path: "str | Path" = STAAD_MODEL,
) -> dict[int, tuple[float, float, float]]:
    """Parse fixed-support nodes from a STAAD .std file.

    Returns ``{node_id: (X, Y, Z)}`` for every node listed in ``SUPPORTS …
    FIXED``.  Raises :class:`ExtractionError` if ``JOINT COORDINATES`` or
    ``SUPPORTS`` sections yield zero entries.

    The file is read-only; it is never modified.
    """
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")

    # ---- parse JOINT COORDINATES -----------------------------------------
    joint_match = re.search(
        r"JOINT\s+COORDINATES\s*\n(.*?)(?=^\s*[A-Z])",
        text, re.M | re.S | re.I,
    )
    if not joint_match:
        raise ExtractionError(path, "JOINT COORDINATES")

    joints: dict[int, tuple[float, float, float]] = {}
    for row in re.split(r"[;\n]", joint_match.group(1)):
        fields = row.split()
        if len(fields) >= 4:
            try:
                node_id = int(fields[0])
                x, y, z = float(fields[1]), float(fields[2]), float(fields[3])
                joints[node_id] = (x, y, z)
            except ValueError:
                continue

    if not joints:
        raise ExtractionError(path, "JOINT COORDINATES")

    # ---- parse SUPPORTS section ------------------------------------------
    support_match = re.search(
        r"^\s*SUPPORTS\s*\n(.*?)(?=^\s*[A-Z]|\Z)",
        text, re.M | re.S | re.I,
    )
    if not support_match:
        raise ExtractionError(path, "SUPPORTS")

    supported_nodes: set[int] = set()
    for row in support_match.group(1).splitlines():
        row = row.strip()
        if not row:
            continue
        # "1 TO 10  FIXED" or "5 FIXED"
        m_range = re.match(r"(\d+)\s+TO\s+(\d+)\s+FIXED", row, re.I)
        m_single = re.match(r"(\d+)\s+FIXED", row, re.I)
        if m_range:
            first, last = int(m_range.group(1)), int(m_range.group(2))
            supported_nodes.update(range(first, last + 1))
        elif m_single:
            supported_nodes.add(int(m_single.group(1)))

    if not supported_nodes:
        raise ExtractionError(path, "SUPPORTS")

    result: dict[int, tuple[float, float, float]] = {}
    for node_id in sorted(supported_nodes):
        if node_id not in joints:
            raise ExtractionError(
                path,
                f"JOINT COORDINATES (node {node_id} listed in SUPPORTS but not found)",
            )
        result[node_id] = joints[node_id]

    return result


def parse_schedule(
    path: "str | Path" = SCHEDULE_HTML,
) -> dict[str, dict]:
    """Parse the footing design schedule from ``RAJATFDR.html`` (UTF-8).

    Returns ``{fg_name: {"column": ..., "axial_load_kn": ..., "mx_knm": ...,
    "my_knm": ...}}`` for each footing group row in the schedule table.

    Raises :class:`ExtractionError` if fewer than ``_EXPECTED_FGS`` rows are
    found.  The file is opened read-only.
    """
    path = Path(path)
    html = path.read_text(encoding="utf-8")
    # Strip all tags to plain text, preserving whitespace boundaries.
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"&nbsp;", " ", text)

    # Locate the schedule table rows: each row starts with "FGn" and
    # immediately has a "Cn" column number, then loads.
    # Pattern: FG1  C1  M20  Fe415  694.227  7.330  5.814  ...
    rows = re.findall(
        r"\b(FG\d+)\s+(C\d+)\s+M\d+\s+Fe\d+\s+"
        r"([\d.]+)\s+([\d.]+)\s+([\d.]+)",
        text,
    )

    if len(rows) < _EXPECTED_FGS:
        raise ExtractionError(path, "schedule table")

    result: dict[str, dict] = {}
    for fg, col, axial, mx, my in rows:
        result[fg] = {
            "column": col,
            "axial_load_kn": float(axial),
            "mx_knm": float(mx),
            "my_knm": float(my),
        }
    return result


def parse_detail_report(
    path: "str | Path" = DETAIL_REPORT,
) -> dict[str, dict]:
    """Parse per-FG column dimensions and loads from the STRUDS detailed report.

    The file is cp1252-encoded.  Returns ``{fg_name: {"col_b_m": ...,
    "col_l_m": ..., "pw_kn": ..., "pu_kn": ...}}``.

    Raises :class:`ExtractionError` if fewer than ``_EXPECTED_FGS`` groups are
    found.  The file is opened read-only.
    """
    path = Path(path)
    html = path.read_text(encoding="windows-1252")
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"\s+", " ", text)

    parts = re.split(r"Design of (FG\d+)", text)
    if len(parts) < 3:  # expect at least one "Design of FGn" split
        raise ExtractionError(path, "Design of FGn")

    result: dict[str, dict] = {}
    for idx in range(1, len(parts), 2):
        name = parts[idx]
        body = parts[idx + 1] if idx + 1 < len(parts) else ""

        col_m = re.search(
            r"\(\s*b\s*x\s*l\s*\)\s*=\s*([\d.]+)\s*x\s*([\d.]+)\s*m",
            body, re.I,
        )
        pw_m = re.search(
            r"Working axial load on column.*?=\s*([\d.]+)\s*kN",
            body, re.I,
        )
        pu_m = re.search(
            r"Factored axial load on column.*?=\s*([\d.]+)\s*kN",
            body, re.I,
        )

        result[name] = {
            "col_b_m": float(col_m.group(1)) if col_m else None,
            "col_l_m": float(col_m.group(2)) if col_m else None,
            "pw_kn": float(pw_m.group(1)) if pw_m else None,
            "pu_kn": float(pu_m.group(1)) if pu_m else None,
        }

    if len(result) < _EXPECTED_FGS:
        raise ExtractionError(path, "Design of FGn")

    return result


# ---------------------------------------------------------------------------
# Lattice derivation and position classification   (tasks 3.1–3.3)
# ---------------------------------------------------------------------------


def _derive_lattice(
    support_coords: dict[int, tuple[float, float, float]],
) -> dict[int, tuple[int, int]]:
    """Derive (i, j) lattice indices for each support node.

    X coordinates are sorted ascending to give column index i (0 = left
    boundary).  Z coordinates are negated (since STAAD uses negative Z for
    "into the page") and sorted ascending to give row index j (0 = front).

    Returns ``{node_id: (i, j)}``.
    """
    # Round coordinates to 3 decimal places to collapse near-duplicate values.
    xs = sorted({round(x, 3) for x, _y, _z in support_coords.values()})
    zs = sorted({round(-z, 3) for _x, _y, z in support_coords.values()})

    x_rank = {v: i for i, v in enumerate(xs)}
    z_rank = {v: j for j, v in enumerate(zs)}

    lattice: dict[int, tuple[int, int]] = {}
    for node_id, (x, _y, z) in support_coords.items():
        i = x_rank[round(x, 3)]
        j = z_rank[round(-z, 3)]
        lattice[node_id] = (i, j)
    return lattice


def _classify_position(i: int, j: int, max_i: int, max_j: int) -> str:
    """Return position class string for a node at lattice position (i, j).

    * ``"corner"``  — on an X extreme AND the front grid line
    * ``"edge_x"``  — on one X extreme only (left/right wall)
    * ``"interior"`` — not on any X extreme

    Only the X extremes (left/right plot walls) and the FRONT grid line are
    plot boundaries.  The REAR grid line sits inside the rear plot set-back
    (the plot is 2,820 mm longer than the grid), so a rear-row column is an
    ``edge_x`` footing — its pad crosses the side grid line and the column
    sits at the pad edge — not a corner.  This is the corrected classification
    (user decision 2026-12-22): FG8/FG10 edge_x, FG9 interior.
    """
    on_x = i == 0 or i == max_i
    on_front = j == 0
    if on_x and on_front:
        return "corner"
    if on_x:
        return "edge_x"
    # Mid-X nodes on a front/rear grid line are concentric pads projecting
    # into the plot set-back and carry no constrained side (FG2, FG9).
    return "interior"


def _boundary_sides(i: int, j: int, max_i: int, max_j: int) -> list[str]:
    """Boundary side list for a node at lattice position (i, j).

    Returns a subset of ``["left", "right", "front"]`` (the rear grid line is
    inside the rear set-back and is NOT a boundary side).

    * Corner nodes (on an X extreme and the front line) return two sides.
    * Edge-X nodes (on one X extreme only) return one side.
    * Interior nodes return an empty list — even if they sit on a front/rear
      grid line, they are concentric pads projecting into the plot set-back
      and have no constrained side.  FG2 (j=0, i=1) and FG9 (j=3, i=1)
      are the RAJAT VILLA interior pads.
    """
    pos = _classify_position(i, j, max_i, max_j)
    if pos == "interior":
        return []
    sides: list[str] = []
    if i == 0:
        sides.append("left")
    if i == max_i:
        sides.append("right")
    if j == 0:
        sides.append("front")
    return sides


# ---------------------------------------------------------------------------
# Cross-check against verified classification   (task 4.1)
# ---------------------------------------------------------------------------


def _cross_check(
    derived_entries: list[FGEntry],
) -> dict:
    """Compare derived map against ``rajat_project.FG_POSITION`` and
    ``footing_drafting.FG_NODE``.

    Returns a dict with keys ``"match_count"`` (int) and ``"mismatches"``
    (list of dicts).  Raises :class:`MismatchError` naming the first
    disagreement if any mismatches are found.
    """
    # Import here to avoid circular imports and to allow standalone use.
    try:
        from rajat_project import FG_POSITION as _RAJAT_POS  # type: ignore[attr-defined]
    except (ImportError, AttributeError):
        # rajat_project may not export FG_POSITION in all versions; fall back
        # to the classification already embedded in project_basis.json.
        _RAJAT_POS = {
            "FG1": "corner", "FG2": "interior", "FG3": "corner",
            "FG4": "edge_x", "FG5": "edge_x", "FG6": "edge_x", "FG7": "edge_x",
            "FG8": "edge_x", "FG9": "interior", "FG10": "edge_x",
        }

    try:
        from footing_drafting import FG_NODE as _FD_NODE  # type: ignore[attr-defined]
        from footing_drafting import FG_POSITION as _FD_POS  # type: ignore[attr-defined]
    except (ImportError, AttributeError):
        _FD_NODE = None
        _FD_POS = None

    mismatches: list[dict] = []
    for entry in derived_entries:
        fg = entry.fg

        # --- position class check ---
        verified_pos = _RAJAT_POS.get(fg)
        if verified_pos is not None and entry.position != verified_pos:
            mismatches.append({
                "fg": fg,
                "field": "position",
                "derived": entry.position,
                "verified": verified_pos,
                "source": "rajat_project.FG_POSITION",
            })

        # --- footing_drafting FG_POSITION check (if available) ---
        if _FD_POS is not None:
            fd_pos = _FD_POS.get(fg)
            # footing_drafting uses "center" for interior pads
            fd_pos_norm = "interior" if fd_pos == "center" else fd_pos
            if fd_pos_norm is not None and entry.position != fd_pos_norm:
                mismatches.append({
                    "fg": fg,
                    "field": "position (footing_drafting)",
                    "derived": entry.position,
                    "verified": fd_pos,
                    "source": "footing_drafting.FG_POSITION",
                })

        # --- lattice (i, j) vs footing_drafting.FG_NODE check ---
        if _FD_NODE is not None:
            fd_ij = _FD_NODE.get(fg)
            if fd_ij is not None and (entry.lattice_i, entry.lattice_j) != fd_ij:
                mismatches.append({
                    "fg": fg,
                    "field": "lattice_ij",
                    "derived": (entry.lattice_i, entry.lattice_j),
                    "verified": fd_ij,
                    "source": "footing_drafting.FG_NODE",
                })

    if mismatches:
        first = mismatches[0]
        raise MismatchError(first["fg"], first["derived"], first["verified"])

    return {
        "match_count": len(derived_entries),
        "mismatches": mismatches,
    }


# ---------------------------------------------------------------------------
# Atomic artifact writer   (task 5.2)
# ---------------------------------------------------------------------------


def _atomic_write(path: Path, data: dict) -> None:
    """Write ``data`` as indented JSON to ``path`` atomically.

    Writes to ``path.parent / (path.name + '.tmp')`` then renames to ``path``
    so that an interrupted run never leaves a partial artifact.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
    # os.replace atomically replaces an existing destination on both POSIX
    # and Windows (Path.rename fails on Windows when the target exists).
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# Main extractor   (tasks 5.1, 5.3, 5.4)
# ---------------------------------------------------------------------------


def extract(
    write: bool = True,
    model: "Optional[str | Path]" = None,
    schedule: "Optional[str | Path]" = None,
    detail: "Optional[str | Path]" = None,
    artifact: "Optional[str | Path]" = None,
) -> dict:
    """Extract the FG boundary map from source files.

    Parses the STAAD model, footing schedule, and detailed STRUDS report;
    derives the lattice, position class and boundary sides for each FG group;
    cross-checks against the verified classification; and optionally writes
    ``fg_boundary_map.json`` atomically.

    Parameters
    ----------
    write:
        When ``True`` (default), persist the result to ``MAP_ARTIFACT``.
    model, schedule, detail:
        Override the default source file paths (useful for testing).
    artifact:
        Override the destination artifact path (default: ``MAP_ARTIFACT``).
        Tests use this to redirect writes into ``tmp_path``.

    Returns
    -------
    dict with keys:

    * ``"entries"``      — list of per-FG dicts (FGEntry fields)
    * ``"verification"`` — entry counts + cross-check status
    * ``"sources"``      — resolved paths and modification times
    """
    model_path = Path(model) if model else STAAD_MODEL
    sched_path = Path(schedule) if schedule else SCHEDULE_HTML
    detail_path = Path(detail) if detail else DETAIL_REPORT

    # --- parse sources -------------------------------------------------------
    support_coords = parse_staad_supports(model_path)
    sched_data = parse_schedule(sched_path)
    detail_data = parse_detail_report(detail_path)

    # --- derive lattice -------------------------------------------------------
    lattice = _derive_lattice(support_coords)
    max_i = max(i for i, _j in lattice.values())
    max_j = max(j for _i, j in lattice.values())

    # --- normalise plan coordinates to front-left origin ---------------------
    # Front-left node has the smallest X and the smallest negated-Z (j==0, i==0).
    origin_node = next(
        node for node, (i, j) in lattice.items() if i == 0 and j == 0
    )
    ox, _oy, oz = support_coords[origin_node]

    # --- build FGEntry list ---------------------------------------------------
    # The STRUDS footing number equals the STAAD support node number
    # (FG1 → node 1, … FG10 → node 10).
    entries: list[FGEntry] = []
    for node_id in sorted(support_coords.keys()):
        fg = f"FG{node_id}"
        col_data = sched_data.get(fg, {})
        column = col_data.get("column", f"C{node_id}")
        i, j = lattice[node_id]
        x, _y, z = support_coords[node_id]
        x_mm = round((x - ox) * 1000.0, 1)
        y_mm = round((-z - (-oz)) * 1000.0, 1)
        position = _classify_position(i, j, max_i, max_j)
        boundaries = _boundary_sides(i, j, max_i, max_j)

        entries.append(FGEntry(
            fg=fg,
            column=column,
            node=node_id,
            lattice_i=i,
            lattice_j=j,
            x_mm=x_mm,
            y_mm=y_mm,
            position=position,
            boundaries=boundaries,
        ))

    # --- cross-check ---------------------------------------------------------
    cross_check_result = _cross_check(entries)

    # --- verification report -------------------------------------------------
    verification = {
        "supports_parsed": len(support_coords),
        "schedule_groups_parsed": len(sched_data),
        "report_groups_parsed": len(detail_data),
        "cross_check": cross_check_result,
    }

    # --- sources record -------------------------------------------------------
    def _mtime(p: Path) -> str:
        try:
            return str(p.stat().st_mtime)
        except OSError:
            return "unavailable"

    sources = {
        "model": str(model_path),
        "model_mtime": _mtime(model_path),
        "schedule": str(sched_path),
        "schedule_mtime": _mtime(sched_path),
        "detail": str(detail_path),
        "detail_mtime": _mtime(detail_path),
    }

    # --- serialisable form ---------------------------------------------------
    entries_dicts = [
        {
            "fg": e.fg,
            "column": e.column,
            "node": e.node,
            "lattice_i": e.lattice_i,
            "lattice_j": e.lattice_j,
            "x_mm": e.x_mm,
            "y_mm": e.y_mm,
            "position": e.position,
            "boundaries": e.boundaries,
        }
        for e in entries
    ]

    result = {
        "entries": entries_dicts,
        "verification": verification,
        "sources": sources,
    }

    if write:
        _atomic_write(Path(artifact) if artifact else MAP_ARTIFACT, result)

    return result


def load_map(path: "Optional[str | Path]" = None) -> list[dict]:
    """Load and return the ``"entries"`` list from the Map Artifact.

    Parameters
    ----------
    path:
        Override the default artifact path (default: ``MAP_ARTIFACT``).

    Returns
    -------
    list of per-FG dicts, each with keys: ``fg``, ``column``, ``node``,
    ``lattice_i``, ``lattice_j``, ``x_mm``, ``y_mm``, ``position``,
    ``boundaries``.
    """
    artifact = Path(path) if path else MAP_ARTIFACT
    data = json.loads(artifact.read_text(encoding="utf-8"))
    return data["entries"]


# ---------------------------------------------------------------------------
# __main__ entry point   (task 6.1)
# ---------------------------------------------------------------------------


def main() -> None:  # pragma: no cover
    cli = argparse.ArgumentParser(
        description="Extract FG boundary map from RAJAT VILLA source files."
    )
    cli.add_argument("--model", type=Path, default=None,
                     help="Override STAAD model path")
    cli.add_argument("--schedule", type=Path, default=None,
                     help="Override footing schedule HTML path")
    cli.add_argument("--detail", type=Path, default=None,
                     help="Override detailed STRUDS report HTML path")
    cli.add_argument("--no-write", action="store_true",
                     help="Do not write fg_boundary_map.json")
    args = cli.parse_args()

    try:
        result = extract(
            write=not args.no_write,
            model=args.model,
            schedule=args.schedule,
            detail=args.detail,
        )
    except (ExtractionError, MismatchError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    entries = result["entries"]
    cc = result["verification"]["cross_check"]
    artifact_note = str(MAP_ARTIFACT) if not args.no_write else "(--no-write)"
    print(
        f"FG boundary map: {len(entries)} entries, "
        f"{cc['match_count']}/{len(entries)} cross-check matches, "
        f"artifact: {artifact_note}"
    )
    for e in entries:
        print(
            f"  {e['fg']:5s}  node={e['node']:2d}  "
            f"({e['lattice_i']},{e['lattice_j']})  "
            f"x={e['x_mm']:6.0f} mm  y={e['y_mm']:6.0f} mm  "
            f"{e['position']:10s}  boundaries={e['boundaries']}"
        )


if __name__ == "__main__":
    main()
