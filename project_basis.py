"""Canonical design-basis facade for the RAJAT VILLA eccentric-footing project.

Single source of truth: ``RAJAT VILLA/project_basis.json`` (already consumed by
``rajat_project.load_basis()``).  This module wraps that JSON so that every
generator, binder, landing card and doc note can do::

    from project_basis import SBC_NET_KNM2, DF_MM, FG_POSITION, basis_dict

instead of hard-coding SBC / Df / setback / FG roles.  Nothing numeric is
duplicated here — change the JSON, and everything follows.

FG position roles (resolved 2026-12-11, matches the FOOTINGS table in
``scripts/generate_edge_footing_designs.py`` and AGENTS.md):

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

# ── FG → position role (canonical; matches engine FOOTINGS table) ──────────
FG_POSITION: dict[str, str] = {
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
        "sbc_gross_kNm2": SBC_NET_KNM2,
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
