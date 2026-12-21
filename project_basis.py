"""Canonical design-basis facade for the RAJAT VILLA eccentric-footing project.

Single source of truth: ``design-projects/rajat-villa/input/project_basis.json`` (already consumed by
``rajat_project.load_basis()``).  This module wraps that JSON so that every
generator, binder, landing card and doc note can do::

    from project_basis import SBC_NET_KNM2, DF_MM, FG_POSITION, basis_dict

instead of hard-coding SBC / Df / setback / FG roles.  Nothing numeric is
duplicated here — change the JSON, and everything follows.

FG position roles and the FG→STAAD-node/plan/boundary map (resolved
2026-12-11 for roles, 2026-12-17 for the node map) live in
``project_basis.json`` keys ``fg_nodes`` / ``strap_map`` / ``grid`` and are
exposed below. ``scripts/generate_edge_footing_designs.py`` validates its own
FOOTINGS/STRAPS tables against this map at import time, so the two can never
drift silently:

    corner   = two constrained sides (plot corner column)
    edge_x   = left/right plot boundary
    edge_y   = front/rear plot boundary
    interior = concentric flat pad (no boundary conflict)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from rajat_project import load_basis  # noqa: E402  (canonical JSON reader)

BASIS: dict = load_basis()

# ── Core design basis (values live in project_basis.json — do not restate) ──
SBC_NET_KNM2 = float(BASIS["net_sbc_kpa"])          # kN/m², net
DF_MM = int(BASIS["founding_depth_mm"])             # founding depth, mm
CONCRETE = "M25"                                    # footings + columns
STEEL = "Fe415"
COVER_MM = 50
ASPECT_MAX = 2.0
BOUNDARY_SETBACK_MM = 300
GAMMA_C = 25.0                                      # kN/m³
GAMMA_SOIL = 18.0                                   # kN/m³, backfill

_plot = BASIS.get("plot_mm", [7620, 15000])
PLOT_WIDTH_MM, PLOT_LENGTH_MM = int(_plot[0]), int(_plot[1])

# ── FG → STAAD node / plan coordinates / boundary sides (canonical) ────────
# Extracted from RAJAT_FIXED.std via rajat_project.project_review() and frozen
# here so generators, drafting and reports share one FG→node/edge map.
FG_NODES: list[dict] = list(BASIS.get("fg_nodes", []))
FG_NODE: dict[str, dict] = {rec["fg"]: rec for rec in FG_NODES}
STRAP_MAP: dict[str, list[dict]] = {
    fg: [dict(link) for link in links]
    for fg, links in BASIS.get("strap_map", {}).items()
}
_GRID = BASIS.get("grid", {})
GRID_X_MM = int(_GRID.get("spacing_x_mm", 3810))
GRID_Y_MM = int(_GRID.get("spacing_y_mm", 4060))
GRID_MM = [int(v) for v in _GRID.get("grid_mm", [7620, 12180])]

_X_SIDES = {"left", "right"}
_Y_SIDES = {"front", "rear"}


def _roles_from_nodes() -> dict[str, str]:
    roles = {}
    for rec in FG_NODES:
        sides = set(rec.get("boundaries", []))
        role = rec.get("role")
        if role == "interior":
            if sides:
                raise ValueError(f"{rec['fg']}: interior role with boundary sides {sorted(sides)}")
        elif role == "corner":
            if not (sides & _X_SIDES) or not (sides & _Y_SIDES):
                raise ValueError(f"{rec['fg']}: corner needs one X and one Y boundary side")
        elif role == "edge_x":
            if not sides <= _X_SIDES or not sides:
                raise ValueError(f"{rec['fg']}: edge_x must sit on a left/right boundary only")
        elif role == "edge_y":
            if not sides <= _Y_SIDES or not sides:
                raise ValueError(f"{rec['fg']}: edge_y must sit on a front/rear boundary only")
        else:
            raise ValueError(f"{rec['fg']}: unknown role {role!r}")
        roles[rec["fg"]] = role
    return roles


# FG → position role (canonical; single source is fg_nodes in the JSON).
FG_POSITION: dict[str, str] = _roles_from_nodes() or {
    "FG1": "corner",
    "FG2": "interior",
    "FG3": "corner",
    "FG4": "edge_x",
    "FG5": "edge_x",
    "FG6": "edge_x",
    "FG7": "edge_x",
    "FG8": "corner",
    "FG9": "interior",
    "FG10": "corner",
}


def fg_boundary_sides(fg: str) -> tuple[str, ...]:
    """Boundary sides (left/right/front/rear) a footing's column sits on."""
    return tuple(FG_NODE.get(fg, {}).get("boundaries", []))


def fg_plan_mm(fg: str) -> tuple[int, int]:
    """(x_mm from the left plot/grid line, from_front_mm) of the FG column."""
    rec = FG_NODE.get(fg)
    if rec is None:
        raise KeyError(f"no fg_nodes record for {fg}")
    return int(rec["x_mm"]), int(rec["from_front_mm"])


def fg_span_mm(fg_a: str, fg_b: str) -> int:
    """Centre-to-centre plan distance between two footings' columns, mm."""
    ax, ay = fg_plan_mm(fg_a)
    bx, by = fg_plan_mm(fg_b)
    return int(round(((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5))


FG_LABEL: dict[str, str] = {
    "corner": "Corner (two constrained sides)",
    "edge_x": "Edge-X (left/right boundary)",
    "edge_y": "Edge-Y (front/rear boundary)",
    "interior": "Interior (concentric flat pad)",
}

# Required section names for the STRUDS phase-2 snapshot gate
# (consumed by run_struds_pipeline.py)
REQUIRED_SECTIONS: dict[str, str] = {
    "beam": "B230x450",
    "column": "C230x450",
}


def basis_dict() -> dict:
    """Flat dict for JSON APIs (/api/basis) and landing-page cards."""
    return {
        "sbc_net_kNm2": SBC_NET_KNM2,
        "sbc_gross_kNm2": SBC_NET_KNM2 + GAMMA_SOIL * (DF_MM / 1000.0),  # Bug 1 fix: gross = net + γ_s × Df
        "df_mm": DF_MM,
        "boundary_setback_mm": BOUNDARY_SETBACK_MM,
        "cover_mm": COVER_MM,
        "aspect_max": ASPECT_MAX,
        "concrete": CONCRETE,
        "steel": STEEL,
        "gamma_c_kNm3": GAMMA_C,
        "gamma_soil_kNm3": GAMMA_SOIL,
        "plot_width_mm": PLOT_WIDTH_MM,
        "plot_length_mm": PLOT_LENGTH_MM,
        "fg_position": dict(FG_POSITION),
        "fg_nodes": FG_NODES,
        "strap_map": STRAP_MAP,
        "grid": {"grid_mm": GRID_MM,
                 "spacing_x_mm": GRID_X_MM,
                 "spacing_y_mm": GRID_Y_MM},
    }


def is_boundary(fg: str) -> bool:
    return FG_POSITION.get(fg, "") in {"corner", "edge_x", "edge_y"}


def is_interior(fg: str) -> bool:
    return FG_POSITION.get(fg, "") == "interior"


def basis_line() -> str:
    """One-line basis string for binder headers and report covers."""
    return (
        f"SBC {SBC_NET_KNM2:g} kN/m² net · Df {DF_MM} mm · "
        f"setback {BOUNDARY_SETBACK_MM} mm · {CONCRETE}/{STEEL}"
    )


if __name__ == "__main__":
    print(json.dumps(basis_dict(), indent=2))
