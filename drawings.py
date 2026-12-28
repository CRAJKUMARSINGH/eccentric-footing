"""Jinalaya (JINLY) — GA + FOUNDATION DXF DRAWINGS (Phase F).

Deterministic DXF generation for a regular RCC frame, built on the optional
``ezdxf`` dependency (v1.3.4).  Three deliverables are produced:

* :func:`ga_frame_plan`      — framing GA plan (grid + columns + beams).
* :func:`foundation_plan`    — foundation layout plan (grid + pads + marks).
* :func:`foundation_section` — a typical isolated-pad section (both mesh ways).

Units are **metres** and every file is byte-identical between runs: the DXF
header timestamps / GUIDs are pinned to fixed values and nothing else depends on
wall-clock time (no ``datetime``, no random values).  Geometry lives on named
layers (:data:`LAYERS`) and rectangles are closed ``LWPOLYLINE``s, so the output
can be diffed, audited and locked down by tests.

CLI
    python drawings.py --out out/07_drawings            # default brief
    python drawings.py --brief brief.json --out dir
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from struds_session import atomic_saveas  # noqa: E402  (needs repo root on path)


# ------------------------------------------------------------------- layers

LAYERS = {
    "GRID": 8,      # grey   — grid lines + bubbles
    "COLUMN": 1,    # red    — column footprints
    "BEAM": 3,      # green  — beam centrelines
    "DIM": 2,       # yellow — dimension lines
    "PAD": 5,       # blue   — footing pads
    "SECTION": 4,   # cyan   — concrete / PCC / soil outlines
    "TEXT": 7,      # neutral — labels
    "REBAR": 1,     # red    — reinforcement bars
}

DXF_VERSION = "R2010"

# ezdxf injects the current wall-clock time, random GUIDs and a version
# timestamp string into every file's header / objects.  ``ezdxf`` exposes this
# testing switch (fixed ``$TDCREATE``/``$TDUPDATE``/GUIDs + a constant marker)
# precisely so two runs serialise to identical bytes — the module's contract.
def _set_fixed_meta() -> None:
    import ezdxf

    ezdxf.options.write_fixed_meta_data_for_testing = True


# ------------------------------------------------------------------- defaults

def default_drawing_params() -> dict:
    """Drawing scale / text-height / paper defaults (metres, metres, sheet)."""
    return {
        "paper": "A1",
        "scale": 1.0,               # drawing units are metres
        "text_height_m": 0.15,
        "bubble_radius_m": 0.40,
        "margin_m": 1.20,
        "dim_tick_m": 0.15,
        "dim_offset_m": 0.60,       # dim line offset from the grid
        "column_mark_prefix": "C",
        "stub_width_m": 0.30,       # default column stub width on a section
        "stub_height_m": 1.00,      # column stub projection above the pad
        "cover_m": 0.050,
        "bar_marker_m": 0.010,      # rebar circle radius
        "pcc_thickness_m": 0.100,
        "pcc_extension_m": 0.150,
    }


# ------------------------------------------------------------------- doc core

def _new_doc():
    """Fresh R2010 metre document with the :data:`LAYERS` layers, fixed
    metadata and deterministic serialisation."""
    import ezdxf
    from ezdxf import units

    _set_fixed_meta()
    doc = ezdxf.new(DXF_VERSION, setup=True)
    doc.units = units.M
    for name, color in LAYERS.items():
        if name not in doc.layers:
            doc.layers.new(name, dxfattribs={"color": color})
    return doc


def _save_doc(doc, path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if doc.audit().errors:
        raise ValueError(f"Generated DXF failed its integrity audit: {path}")
    _set_fixed_meta()
    atomic_saveas(doc, path)
    return path


# --------------------------------------------------------------- primitives

def _line(msp, layer: str, a, b) -> None:
    msp.add_line((float(a[0]), float(a[1])), (float(b[0]), float(b[1])),
                 dxfattribs={"layer": layer})


def _rect(msp, layer: str, x0: float, y0: float, x1: float, y1: float) -> None:
    msp.add_lwpolyline(
        [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True,
        dxfattribs={"layer": layer})


def _text(msp, s, x: float, y: float, height: float, layer: str = "TEXT",
          rotation: float = 0.0) -> None:
    msp.add_text(str(s), height=height,
                 dxfattribs={"insert": (float(x), float(y)), "layer": layer,
                             "rotation": rotation})


def _circle(msp, layer: str, x: float, y: float, r: float) -> None:
    msp.add_circle((float(x), float(y)), float(r),
                   dxfattribs={"layer": layer})


def _dim_h(msp, x0: float, x1: float, y: float, label: str, tick: float,
           text_h: float, layer: str = "DIM") -> None:
    _line(msp, layer, (x0, y), (x1, y))
    _line(msp, layer, (x0 - tick, y + tick), (x0 + tick, y - tick))
    _line(msp, layer, (x1 - tick, y + tick), (x1 + tick, y - tick))
    _text(msp, label, (x0 + x1) / 2.0, y - 1.6 * text_h, text_h, layer)


def _dim_v(msp, y0: float, y1: float, x: float, label: str, tick: float,
           text_h: float, layer: str = "DIM") -> None:
    _line(msp, layer, (x, y0), (x, y1))
    _line(msp, layer, (x - tick, y0 + tick), (x + tick, y0 - tick))
    _line(msp, layer, (x - tick, y1 + tick), (x + tick, y1 - tick))
    _text(msp, label, x - 1.6 * text_h, (y0 + y1) / 2.0, text_h, layer,
          rotation=90.0)


def _letters(i: int) -> str:
    """0 -> A, 1 -> B, ... 25 -> Z, 26 -> AA."""
    s = ""
    i += 1
    while i > 0:
        i, r = divmod(i - 1, 26)
        s = chr(ord("A") + r) + s
    return s


# --------------------------------------------------------------- grid helper

def _grid(brief: dict) -> tuple:
    gx = [float(v) for v in brief.get("grid_x", [])]
    gz = [float(v) for v in brief.get("grid_z", [])]
    return gx, gz


def _draw_grid(msp, gx, gz, params: dict) -> None:
    """Grid lines + end bubbles + labels (A,B,C.. across X; 1,2,3.. along Z)."""
    th = params["text_height_m"]
    r = params["bubble_radius_m"]
    m = params["margin_m"]
    x0, x1 = min(gx), max(gx)
    z0, z1 = min(gz), max(gz)

    for ix, x in enumerate(gx):
        _line(msp, "GRID", (x, z0), (x, z1))
        cy = z1 + m
        _circle(msp, "GRID", x, cy, r)
        _text(msp, _letters(ix), x - 0.35 * th, cy - 0.5 * th, th, "GRID")

    for iz, z in enumerate(gz):
        _line(msp, "GRID", (x0, z), (x1, z))
        cx = x1 + m
        _circle(msp, "GRID", cx, z, r)
        _text(msp, str(iz + 1), cx - 0.35 * th, z - 0.5 * th, th, "GRID")


def _draw_overall_dims(msp, gx, gz, params: dict) -> None:
    th = params["text_height_m"]
    tick = params["dim_tick_m"]
    off = params["dim_offset_m"]
    x0, x1 = min(gx), max(gx)
    z0, z1 = min(gz), max(gz)
    _dim_h(msp, x0, x1, z0 - off, f"{x1 - x0:g}", tick, th)
    _dim_v(msp, z0, z1, x0 - off, f"{z1 - z0:g}", tick, th)


# ----------------------------------------------------------- footprint helper

def _column_dims(brief: dict) -> tuple:
    """Column footprint along X (``zd``) and along Z (``yd``), metres."""
    col = brief.get("column", {}) or {}
    yd = float(col.get("yd", 0.30))
    zd = float(col.get("zd", 0.30))
    return zd, yd   # (along X, along Z) — driver maps zd->X, yd->Z


# ------------------------------------------------------------------ GA plan

def ga_frame_plan(brief: dict, path, *, level_index: int = -1) -> Path:
    """Write the framing GA plan DXF and return ``path``.

    Grid lines with circular bubbles (A,B,C.. across X; 1,2,3.. along Z), a
    column rectangle at every grid intersection, beam centrelines at
    ``level_index`` (``-1`` = roof) and overall dimensions.
    """
    import building  # lazy: keeps the module importable without the pipeline

    params = default_drawing_params()
    gx, gz = _grid(brief)
    if not gx or not gz:
        raise ValueError("brief has an empty grid_x / grid_z")
    nx, nz = len(gx), len(gz)
    col_x, col_z = _column_dims(brief)
    levels = building.level_heights(brief)
    y = float(levels[level_index])

    doc = _new_doc()
    msp = doc.modelspace()

    _draw_grid(msp, gx, gz, params)

    # Column footprints + marks.
    th = params["text_height_m"]
    prefix = params["column_mark_prefix"]
    n = 0
    for iz in range(nz):
        for ix in range(nx):
            n += 1
            cx, cz = gx[ix], gz[iz]
            _rect(msp, "COLUMN", cx - col_x / 2.0, cz - col_z / 2.0,
                  cx + col_x / 2.0, cz + col_z / 2.0)
            _text(msp, f"{prefix}{n}", cx + col_x / 2.0 + 0.10, cz,
                  0.8 * th, "COLUMN")

    # Beam centrelines at the chosen level (both global directions).
    for iz in range(nz):
        for ix in range(nx - 1):
            _line(msp, "BEAM", (gx[ix], gz[iz]), (gx[ix + 1], gz[iz]))
    for ix in range(nx):
        for iz in range(nz - 1):
            _line(msp, "BEAM", (gx[ix], gz[iz]), (gx[ix], gz[iz + 1]))

    _draw_overall_dims(msp, gx, gz, params)

    _text(msp, f"{brief.get('name', 'building')} — FRAMING GA PLAN — "
               f"LEVEL {level_index} (Y={y:g} m) — UNITS: m",
          min(gx), max(gz) + 3.0 * params["margin_m"], 1.6 * th, "TEXT")

    return _save_doc(doc, path)


# ----------------------------------------------------------- foundation plan

def _row_grid_index(rows: list, seq_index: int, nx: int, nz: int):
    """(ix, iz) for a footing row, or ``None`` when it cannot be located.

    The driver's `preliminary_reactions` emits rows in iz-major order with
    marks ``F<ix+1><iz+1>``; we use the sequence when the count matches and
    fall back to parsing the mark otherwise.
    """
    if len(rows) == nx * nz and seq_index < nx * nz:
        iz, ix = divmod(seq_index, nx)
        return ix, iz
    mark = str(rows[seq_index].get("mark", ""))
    if mark.startswith("F") and mark[1:].isdigit() and len(mark) == 3:
        ix = int(mark[1]) - 1
        iz = int(mark[2]) - 1
        if 0 <= ix < nx and 0 <= iz < nz:
            return ix, iz
    return None


def _pad_rect(row: dict, ix: int, iz: int, gx, gz, col_x, col_z) -> tuple:
    """(x0, z0, x1, z1) for a pad: concentric for ``interior``; pinned to the
    boundary column face for ``edge_x`` / ``edge_z`` / ``corner``."""
    nx, nz = len(gx), len(gz)
    L = float(row["L_m"])
    B = float(row["B_m"])
    cx, cz = gx[ix], gz[iz]
    pos = str(row.get("position", "interior"))

    if pos in ("edge_x", "corner") and ix == 0:
        x0 = cx - col_x / 2.0
        x1 = x0 + L
    elif pos in ("edge_x", "corner") and ix == nx - 1:
        x1 = cx + col_x / 2.0
        x0 = x1 - L
    else:
        x0 = cx - L / 2.0
        x1 = cx + L / 2.0

    if pos in ("edge_z", "corner") and iz == 0:
        z0 = cz - col_z / 2.0
        z1 = z0 + B
    elif pos in ("edge_z", "corner") and iz == nz - 1:
        z1 = cz + col_z / 2.0
        z0 = z1 - B
    else:
        z0 = cz - B / 2.0
        z1 = cz + B / 2.0

    return x0, z0, x1, z1


def foundation_plan(brief: dict, footing_rows: list, path) -> Path:
    """Write the foundation layout plan DXF and return ``path``.

    Grid lines, one pad rectangle per footing row (concentric for
    ``interior``; pinned to the boundary column face for ``edge_x`` / ``edge_z``
    / ``corner``), pad mark labels and overall dimensions.
    """
    params = default_drawing_params()
    gx, gz = _grid(brief)
    if not gx or not gz:
        raise ValueError("brief has an empty grid_x / grid_z")
    nx, nz = len(gx), len(gz)
    col_x, col_z = _column_dims(brief)
    th = params["text_height_m"]

    doc = _new_doc()
    msp = doc.modelspace()

    _draw_grid(msp, gx, gz, params)

    # Column footprints (context).
    for iz in range(nz):
        for ix in range(nx):
            cx, cz = gx[ix], gz[iz]
            _rect(msp, "COLUMN", cx - col_x / 2.0, cz - col_z / 2.0,
                  cx + col_x / 2.0, cz + col_z / 2.0)

    # One pad per footing row.
    for i, row in enumerate(footing_rows):
        loc = _row_grid_index(footing_rows, i, nx, nz)
        if loc is None:
            continue
        ix, iz = loc
        x0, z0, x1, z1 = _pad_rect(row, ix, iz, gx, gz, col_x, col_z)
        _rect(msp, "PAD", x0, z0, x1, z1)
        mark = str(row.get("mark", ""))
        _text(msp, mark, (x0 + x1) / 2.0, (z0 + z1) / 2.0 - 0.5 * th,
              0.8 * th, "PAD")

    _draw_overall_dims(msp, gx, gz, params)

    _text(msp, f"{brief.get('name', 'building')} — FOUNDATION LAYOUT PLAN — "
               f"UNITS: m", min(gx), max(gz) + 3.0 * params["margin_m"],
          1.6 * th, "TEXT")

    return _save_doc(doc, path)


# --------------------------------------------------------- typical section

def _section_fields(rec: dict) -> dict:
    """Normalise a flat footing row or a rich foundation record."""
    if "L" in rec:                                    # rich record
        r = rec.get("reinforcement", {}) or {}
        return {"L": float(rec["L"]), "B": float(rec["B"]), "D": float(rec["D"]),
                "position": rec.get("position", "interior"),
                "bars_x": r.get("n_bars_x"), "bars_z": r.get("n_bars_z"),
                "mark": rec.get("mark", "")}
    return {"L": float(rec["L_m"]), "B": float(rec["B_m"]),
            "D": float(rec["D_m"]), "position": rec.get("position", "interior"),
            "bars_x": rec.get("bars_x"), "bars_z": rec.get("bars_z"),
            "mark": rec.get("mark", "")}


def _bar_row(msp, y: float, x0: float, x1: float, n, r: float) -> None:
    _line(msp, "REBAR", (x0, y), (x1, y))
    if not n or n < 1:
        return
    if n == 1:
        _circle(msp, "REBAR", (x0 + x1) / 2.0, y, r)
        return
    step = (x1 - x0) / (n - 1)
    for k in range(n):
        _circle(msp, "REBAR", x0 + k * step, y, r)


def foundation_section(rec: dict, path) -> Path:
    """Write a typical isolated-pad section DXF and return ``path``.

    Soil/PCC layer, the pad rectangle (``L`` wide x ``D`` deep), a column stub,
    the bottom reinforcement both ways and dimension lines.  ``rec`` may be a
    flat driver row (``L_m`` / ``B_m`` / ``D_m`` / ``bars_x`` / ``bars_z``) or a
    rich ``foundation.check_isolated`` record (``L`` / ``B`` / ``D``).
    """
    params = default_drawing_params()
    f = _section_fields(rec)
    L, D = f["L"], f["D"]
    th = params["text_height_m"]
    cover = params["cover_m"]
    r = params["bar_marker_m"]
    pcc_t = params["pcc_thickness_m"]
    pcc_e = params["pcc_extension_m"]
    stub_w = params["stub_width_m"]
    stub_h = params["stub_height_m"]

    doc = _new_doc()
    msp = doc.modelspace()

    # Pad outline: top of pad at y = 0, soffit at y = -D.
    _rect(msp, "SECTION", 0.0, -D, L, 0.0)
    # PCC blinding beneath the pad.
    _rect(msp, "SECTION", -pcc_e, -(D + pcc_t), L + pcc_e, -D)
    # Ground / soil line and a few soil hatch ticks to the left of the pad.
    _line(msp, "SECTION", (-2 * pcc_e, 0.0), (L + 2 * pcc_e, 0.0))
    for k in range(1, 4):
        yk = -0.12 * k
        _line(msp, "SECTION", (-2 * pcc_e, yk), (-2 * pcc_e + 0.10, yk))
    _text(msp, "GL / SOIL", L + 2 * pcc_e + 0.05, 0.0, 0.8 * th, "TEXT")
    _text(msp, "PCC", 0.02, -(D + pcc_t) + 0.02, 0.7 * th, "SECTION")

    # Column stub above the pad (centred on the pad).
    _rect(msp, "SECTION", L / 2.0 - stub_w / 2.0, 0.0,
          L / 2.0 + stub_w / 2.0, stub_h)
    _text(msp, "COLUMN", L / 2.0 + stub_w / 2.0 + 0.10, stub_h - 0.15,
          0.8 * th, "TEXT")

    # Bottom reinforcement both ways.
    y_x = -D + cover
    y_z = y_x + 2.2 * r
    _bar_row(msp, y_x, cover, L - cover, f["bars_x"], r)
    _bar_row(msp, y_z, cover, L - cover, f["bars_z"], r)
    _text(msp, f"BOTTOM MESH X (n={f['bars_x']})", cover,
          y_x - 1.8 * th, 0.7 * th, "REBAR")
    _text(msp, f"BOTTOM MESH Z (n={f['bars_z']})", cover,
          y_z + 0.6 * th, 0.7 * th, "REBAR")

    # Dimensions.
    _dim_h(msp, 0.0, L, -(D + pcc_t) - params["dim_offset_m"],
           f"L={L:g}", params["dim_tick_m"], th)
    _dim_v(msp, -D, 0.0, -0.9 * pcc_e - params["dim_offset_m"],
           f"D={D:g}", params["dim_tick_m"], th)

    _text(msp, f"TYPICAL FOOTING SECTION — {f['mark']} ({f['position']}) — "
               f"UNITS: m — NOT FOR CONSTRUCTION ISSUE",
          0.0, stub_h + 1.6 * th, 1.4 * th, "TEXT")

    return _save_doc(doc, path)


# --------------------------------------------------------------- orchestrator

def write_drawings(brief: dict, footing_rows: list, outdir) -> dict:
    """Write every Phase-F DXF into ``<outdir>/07_drawings`` and summarise.

    Returns ``{"dir", "files", "count"}``.
    """
    outdir = Path(outdir)
    ddir = outdir / "07_drawings"
    ddir.mkdir(parents=True, exist_ok=True)

    files: list = []
    files.append(str(ga_frame_plan(brief, ddir / "ga_frame_plan.dxf")))
    files.append(str(foundation_plan(brief, footing_rows,
                                     ddir / "foundation_plan.dxf")))
    if footing_rows:
        row = next((r for r in footing_rows if r.get("ok")), footing_rows[0])
        mark = str(row.get("mark") or "1")
        files.append(str(foundation_section(
            row, ddir / f"foundation_section_{mark}.dxf")))

    return {"dir": str(ddir), "files": files, "count": len(files)}


# -------------------------------------------------------------------------- CLI

def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brief", type=Path, help="brief JSON (default: built-in)")
    ap.add_argument("--out", type=Path, required=True,
                    help="output directory (files land in <out>/07_drawings)")
    args = ap.parse_args(argv)

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import building

    brief = (json.loads(args.brief.read_text(encoding="utf-8"))
             if args.brief else building.default_brief())

    # Build a small footing set from the preliminary reactions when callers do
    # not supply one (the driver passes the real rows in-process).
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from generate_building_design import _flat_footing, preliminary_reactions
    import foundation
    rows = [_flat_footing(r)
            for r in foundation.design_rows(preliminary_reactions(brief))]

    summary = write_drawings(brief, rows, args.out)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
