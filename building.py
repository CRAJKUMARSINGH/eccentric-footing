"""Jinalaya building brief -> frame translator (Phase A).

High-level BUILDING BRIEF -> frame translator that emits a Jinalaya
``DESIGN_SPEC_SCHEMA.json`` spec (joints / members / supports), which the
existing :func:`generate_design.build_deck` renders to a deterministic
STAAD/STRUDS deck.

A *brief* is a small, human-editable description of a regular RCC frame::

    {
      "name": "task01", "unit": "METER KN", "input_width": 79,
      "material": "CONCRETE",
      "grid_x": [0.0, 4.089],
      "grid_z": [0.0, 3.050, 5.490, 8.080, 12.190],
      "base_y": 0.0, "storey_height": 3.0, "storeys": 5,
      "column": {"yd": 0.30, "zd": 0.60},
      "beam": {"yd": 0.45, "zd": 0.30},
      "support_type": "FIXED"
    }

A *spec* is the input contract consumed by ``generate_design.build_deck``::

    {
      "building": "task01", "unit": "METER KN", "input_width": 79,
      "material": "CONCRETE",
      "joints":  [{"id": 1, "x": 0.0, "y": 0.0, "z": 0.0}, ...],
      "members": [{"id": 1, "start": 1, "end": 11, "yd": 0.30, "zd": 0.60}, ...],
      "supports": [{"joints": [1, 2, ...], "type": "FIXED"}]
    }

Layout rules (deterministic, level-major)::

    nx = len(grid_x), nz = len(grid_z), n_pts = nx * nz
    joint id = k * n_pts + (iz * nx + ix) + 1       at (grid_x[ix], y_k, grid_z[iz])
    y_k      = base_y + k * storey_height           for k in 0 .. storeys

Members: columns at every grid point for every storey (vertical), then beams
at every floor/roof level along BOTH global directions (X and Z).

CLI
    python design-projects/rajat-villa/jinalaya/building.py --out spec.json
    python design-projects/rajat-villa/jinalaya/building.py --brief brief.json --out spec.json
    python design-projects/rajat-villa/jinalaya/building.py --example
    python design-projects/rajat-villa/jinalaya/building.py --deck out.std
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_design as gd  # noqa: E402


# --------------------------------------------------------------------- default

def default_brief() -> dict:
    """The canonical Task-01 two-by-five-bay, five-storey RCC frame brief."""
    return {
        "name": "task01",
        "unit": "METER KN",
        "input_width": 79,
        "material": "CONCRETE",
        "grid_x": [0.0, 4.089],
        "grid_z": [0.0, 3.050, 5.490, 8.080, 12.190],
        "base_y": 0.0,
        "storey_height": 3.0,
        "storeys": 5,
        "column": {"yd": 0.30, "zd": 0.60},
        "beam": {"yd": 0.45, "zd": 0.30},
        "support_type": "FIXED",
    }


# --------------------------------------------------------------------- builder

def level_heights(brief: dict) -> list[float]:
    """Absolute Y of every level, base first.

    ``brief["levels"]`` (explicit list, e.g. ``[0.0, 0.6, 3.6, ...]`` for a
    plinth + uniform storeys) wins; otherwise derived from
    ``base_y``/``storey_height``/``storeys``. ``levels[0]`` is the support
    level and should be ``0.0`` for STRUDS import.
    """
    if brief.get("levels"):
        return [float(v) for v in brief["levels"]]
    base_y = float(brief.get("base_y", 0.0))
    storey_height = float(brief.get("storey_height", 3.0))
    storeys = int(brief.get("storeys", 1))
    return [base_y + k * storey_height for k in range(storeys + 1)]


def build_spec(brief: dict) -> dict:
    """Translate a building *brief* into a DESIGN_SPEC_SCHEMA spec dict."""
    grid_x: list[float] = [float(v) for v in brief["grid_x"]]
    grid_z: list[float] = [float(v) for v in brief["grid_z"]]
    levels = level_heights(brief)

    col = brief.get("column", {})
    beam = brief.get("beam", {})
    col_yd = float(col.get("yd", 0.3))
    col_zd = float(col.get("zd", col_yd))
    beam_yd = float(beam.get("yd", 0.3))
    beam_zd = float(beam.get("zd", beam_yd))

    nx = len(grid_x)
    nz = len(grid_z)
    n_pts = nx * nz
    n_levels = len(levels)
    storeys = n_levels - 1  # column segments between consecutive levels

    def jid(k: int, iz: int, ix: int) -> int:
        """Level-major, deterministic joint id."""
        return k * n_pts + (iz * nx + ix) + 1

    # JOINT COORDINATES
    joints: list[dict] = []
    for k in range(n_levels):
        y_k = levels[k]
        for iz in range(nz):
            for ix in range(nx):
                joints.append({"id": jid(k, iz, ix),
                               "x": grid_x[ix], "y": y_k, "z": grid_z[iz]})

    # MEMBERS — columns first, then beams
    members: list[dict] = []
    mid = 0

    # COLUMNS: vertical, every grid point, every storey.
    for iz in range(nz):
        for ix in range(nx):
            for k in range(storeys):
                mid += 1
                members.append({"id": mid,
                                "start": jid(k, iz, ix),
                                "end": jid(k + 1, iz, ix),
                                "yd": col_yd, "zd": col_zd})

    # BEAMS: floor + roof levels, both global directions.
    for k in range(1, n_levels):
        # along X — adjacent grid_x pairs at each grid_z
        for iz in range(nz):
            for ix in range(nx - 1):
                mid += 1
                members.append({"id": mid,
                                "start": jid(k, iz, ix),
                                "end": jid(k, iz, ix + 1),
                                "yd": beam_yd, "zd": beam_zd})
        # along Z — adjacent grid_z pairs at each grid_x
        for ix in range(nx):
            for iz in range(nz - 1):
                mid += 1
                members.append({"id": mid,
                                "start": jid(k, iz, ix),
                                "end": jid(k, iz + 1, ix),
                                "yd": beam_yd, "zd": beam_zd})

    # SUPPORTS — every base-level joint in one group.
    support_joints = sorted(jid(0, iz, ix) for iz in range(nz) for ix in range(nx))
    supports = [{"joints": support_joints,
                 "type": str(brief.get("support_type") or "FIXED").upper()}]

    return {
        "building": str(brief.get("name", "task01")),
        "unit": str(brief.get("unit", "METER KN")),
        "input_width": int(brief.get("input_width", 79)),
        "material": str(brief.get("material", "CONCRETE")),
        "joints": joints,
        "members": members,
        "supports": supports,
    }


def spec_to_deck(spec: dict) -> str:
    """Render *spec* to a STAAD/STRUDS deck (thin wrapper over the generator)."""
    return gd.build_deck(spec)


def assemble_deck(brief: dict, params: dict | None = None,
                  with_seismic: bool = True, with_wind: bool = True) -> str:
    """Structure (Phase A) + loads (Phase B) + lateral cases (Phase C).

    Renders the bare frame with :func:`generate_design.build_deck` (no loads /
    no analysis), then splices in the IS 875 load block, the IS 1893 seismic
    and IS 875-3 wind definitions / cases / combinations, and the analysis
    footer, before ``FINISH``.
    """
    import loads as loads_mod
    import seismic as seismic_mod
    import wind as wind_mod

    structure = build_spec(brief)
    structure["analysis"] = {"perform": False, "print_results": False}
    text = gd.build_deck(structure)

    parts: list[str] = []
    if with_seismic:
        zone = float((params or {}).get("seismic_zone_z", 0.16))
        rf = float((params or {}).get("seismic_r", 5.0))
        i = float((params or {}).get("seismic_i", 1.2))
        parts.append(seismic_mod.seismic_define(zone=zone, rf=rf, i=i))
    if with_wind:
        vb = float((params or {}).get("wind_vb", 39.0))
        terrain = int((params or {}).get("wind_terrain", 2))
        parts.append(wind_mod.wind_define(vb=vb, terrain=terrain))
    parts.append(loads_mod.load_block(brief, params))
    if with_seismic:
        parts.append(seismic_mod.seismic_load_cases())
    if with_wind:
        parts.append(wind_mod.wind_load_cases())
    parts.append("LOAD COMBINATION 3 1.5(DL+LL)\n1 1.5 2 1.5\n")
    parts.append("LOAD COMBINATION 4 1.2(DL+LL)\n1 1.2 2 1.2\n")
    design_list = "1 2 3 4"
    if with_seismic:
        parts.append(seismic_mod.seismic_combinations())
        design_list += " 7 TO 14"
    if with_wind:
        parts.append(wind_mod.wind_combinations())
        design_list += " 17 TO 20"
    parts.append(
        "PERFORM ANALYSIS\n"
        "LOAD LIST 1 2\n"
        "PRINT SUPPORT REACTION ALL\n"
        "CHANGE\n"
        f"LOAD LIST {design_list}\n"
        "PRINT SUPPORT REACTION ALL\n"
        "CHANGE\n"
        "PERFORM ANALYSIS\n"
        "PRINT ANALYSIS RESULTS\n")

    return text.replace("FINISH", "".join(parts) + "FINISH", 1)


def _counts(spec: dict) -> dict:
    return {
        "joints": len(spec["joints"]),
        "members": len(spec["members"]),
        "supports": sum(len(s["joints"]) for s in spec["supports"]),
    }


# -------------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brief", type=Path, help="brief JSON file (default: built-in)")
    ap.add_argument("--out", type=Path, help="write the spec JSON here")
    ap.add_argument("--deck", type=Path, help="write the rendered STAAD deck here")
    ap.add_argument("--full", action="store_true",
                    help="with --deck, include loads (B) + seismic/wind (C)")
    ap.add_argument("--example", action="store_true",
                    help="print the default brief JSON and exit")
    args = ap.parse_args(argv)

    if args.example:
        print(json.dumps(default_brief(), indent=2))
        return 0

    brief = (json.loads(args.brief.read_text(encoding="utf-8"))
             if args.brief else default_brief())
    spec = build_spec(brief)
    deck = assemble_deck(brief) if args.full else spec_to_deck(spec)

    if args.out:
        args.out.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    if args.deck:
        args.deck.write_text(deck, encoding="utf-8")

    c = _counts(spec)
    print(f"{spec['building']}: joints={c['joints']} members={c['members']} "
          f"supports={c['supports']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
