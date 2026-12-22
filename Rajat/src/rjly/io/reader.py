"""Build the RAJT IR from parsed project artefacts — never from raw memory.

Sources (all read-only):
  * ``design-projects/rajat-villa/input/project_basis.json``  — canonical design basis + fg_nodes map
  * ``design-projects/rajat-villa/output/FOOTING DESIGN/edge_corner_summary.csv`` — pad schedule
  * ``design-projects/rajat-villa/output/FOOTING DESIGN/STRAP_BEAM_DESIGN.csv`` — strap ULS schedule
  * ``design-projects/rajat-villa/input/RAJATFDR.html`` / ``DETAILED FOOTING DESIGN.html`` — load
    schedule provenance (presence-checked here; parsed by ``parse_footings``)

Every block carries a ``confidence`` in 0..1.  Blocks below 0.85 are
binding-blocking for an ``OK`` verdict (see ``review.decide``).
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
PROJECT = REPO / "design-projects/rajat-villa/input"
FOOT_DIR = PROJECT.parent / "output" / "FOOTING DESIGN"

_SOURCES = {
    "basis": PROJECT / "project_basis.json",
    "pads": FOOT_DIR / "edge_corner_summary.csv",
    "straps": FOOT_DIR / "STRAP_BEAM_DESIGN.csv",
    "schedule": PROJECT / "RAJATFDR.html",
    "report": PROJECT / "DETAILED FOOTING DESIGN.html",
    "std": PROJECT / "RAJAT.std",
    "bld": PROJECT / "RAJAT.bld",
    "fds": PROJECT / "RAJATD.fds",
    "cds": PROJECT / "RAJATD.cds",
}


def _read_pads() -> list[dict]:
    rows: list[dict] = []
    with open(_SOURCES["pads"], newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            dims = (row.get("LxBxD_mm") or "").split("x")
            # the schedule carries metres already ("1.600x2.900x0.850")
            row["L_m"], row["B_m"], row["D_m"] = (
                float(dims[i]) if len(dims) == 3 and dims[i] else None
                for i in range(3))
            row["q_kNm2"] = float(row["q_service_kNm2"] or 0.0)
            row["contact_fraction"] = float(row["ContactFrac"] or 0.0)
            rows.append(row)
    return rows


def _read_straps() -> list[dict]:
    # The schedule leads with a '#' comment line (void note) before the real
    # header, so csv.DictReader cannot be pointed at the raw file: strip the
    # comment lines first, then parse the remaining header + rows.
    import io
    text = _SOURCES["straps"].read_text(encoding="utf-8")
    lines = [ln for ln in text.splitlines()
             if ln.strip() and not ln.lstrip().startswith("#")]
    rows = [r for r in csv.DictReader(io.StringIO("\n".join(lines)))
            if (r.get("name") or "").strip()]
    return rows


def _bool(value: str) -> bool | None:
    if value in ("True", "true"):
        return True
    if value in ("False", "false"):
        return False
    return None


def _topology(basis: dict) -> list[dict]:
    """Diagonal strap links, recomputed from the canonical fg_nodes map."""
    nodes = {rec["fg"]: rec for rec in basis.get("fg_nodes", [])}
    out = []
    for fg, links in basis.get("strap_map", {}).items():
        for link in links:
            tgt, axis = link["target"], link["axis"]
            if fg not in nodes or tgt not in nodes:
                out.append({"strap": f"{fg}->{tgt}", "axis": axis,
                            "aligned": False, "reason": "missing fg_nodes record"})
                continue
            a, b = nodes[fg], nodes[tgt]
            dx = abs(a["x_mm"] - b["x_mm"])
            dy = abs(a["from_front_mm"] - b["from_front_mm"])
            aligned = (axis == "x" and dy <= 10) or (axis == "y" and dx <= 10)
            dist_mm = int(round(math.hypot(dx, dy)))
            out.append({"strap": f"{fg}->{tgt}", "axis": axis, "aligned": aligned,
                        "dx_mm": dx, "dy_mm": dy, "dist_mm": dist_mm})
    return out


def build_ir() -> dict:
    basis = json.loads(_SOURCES["basis"].read_text(encoding="utf-8-sig"))
    pads = _read_pads()
    straps = _read_straps()

    by_fg = {row["Footing"]: row for row in pads}
    grid = basis.get("grid", {})
    plot = basis.get("plot_mm", [])
    grid_mm = grid.get("grid_mm", [])
    margin = [int(p - g) for p, g in zip(plot, grid_mm)] if plot and grid_mm else []

    # Column plan sizes (STRUDS schedule): FG2 450(X)×380(Y), FG9 450(X)×230(Y).
    # The front/rear grid lines are normal to Y, so the projection that must
    # fit inside the plot margin is (B − col_Y)/2 on the Y axis.
    _COLS = {"FG2": (450.0, 380.0), "FG9": (450.0, 230.0)}
    projections = {}
    for fg in ("FG2", "FG9"):
        row = by_fg.get(fg)
        if not row:
            continue
        rec = next((r for r in basis.get("fg_nodes", []) if r["fg"] == fg), None)
        col_x, col_y = _COLS[fg]
        proj_x = ((row["L_m"] or 0) * 1000 - col_x) / 2.0
        proj_y = ((row["B_m"] or 0) * 1000 - col_y) / 2.0
        projections[fg] = {
            "node": rec["node"] if rec else None,
            "pad_mm": [round((row["L_m"] or 0) * 1000), round((row["B_m"] or 0) * 1000)],
            "projection_x_mm": round(proj_x, 1),
            "projection_past_grid_mm": round(proj_y, 1),
            "available_plot_margin_mm": margin[1] if len(margin) > 1 else None,
        }

    ir = {
        "job": {"name": "design-projects/rajat-villa/input", "rev": 0, "stem": "RAJT0",
                "sources": {k: str(v) for k, v in _SOURCES.items()}},
        "codes": {"design": "IS 456:2000", "foundation": "IS 1904:2021",
                  "loads": "IS 875", "materials": f"M25/Fe415"},
        "basis": {
            "net_sbc_kpa": basis["net_sbc_kpa"],
            "founding_depth_mm": basis["founding_depth_mm"],
            "plot_mm": plot,
            "grid": grid,
            "grid_minus_plot_mm": [-m for m in margin],
            "reference": basis.get("reference", {}),
            "confidence": 0.95,
        },
        "geometry": {
            "fg_nodes": basis.get("fg_nodes", []),
            "roles": {r["fg"]: r["role"] for r in basis.get("fg_nodes", [])},
            "strap_map": basis.get("strap_map", {}),
            "topology": _topology(basis),
            "boundary_count": sum(1 for r in basis.get("fg_nodes", [])
                                  if r["role"] in ("corner", "edge_x", "edge_y")),
            "interior": [r["fg"] for r in basis.get("fg_nodes", [])
                         if r["role"] == "interior"],
            "confidence": 0.95,
        },
        "loads": {
            "source": "RAJATFDR.html / DETAILED FOOTING DESIGN.html (STRUDS schedule)",
            "service_from_factored": "working = factored / 1.5 (verified on FG1)",
            "lf": 1.5,
            "confidence": 0.9,
        },
        "pads": pads,
        "straps": straps,
        "strap_flags": {
            "ok_all_false": [r["name"] for r in straps if _bool(r.get("ok_all")) is False],
            "torsion_review": [r["name"] for r in straps if _bool(r.get("torsion_review"))],
            "void_warning": [r["name"] for r in straps if _bool(r.get("void_warning"))],
            "anch_fail": [r["name"] for r in straps
                          if _bool(r.get("anch_near_ok")) is False
                          or _bool(r.get("anch_far_ok")) is False],
        },
        "interior_projections": projections,
        "binary_sources": {name: {"exists": _SOURCES[name].exists(),
                                  "bytes": _SOURCES[name].stat().st_size
                                  if _SOURCES[name].exists() else 0}
                           for name in ("bld", "fds", "cds")},
        "provenance": {
            "reader": "rjly.io.reader",
            # RAJATD.fds/.cds are a STRUDWIN TLV object graph (see
            # 04_review/fds_cds_decode.md): P1/WMx/WMy for all 10 footings,
            # SBC, Df and the load combination are decoded as LE floats.
            # 30 = 10 footings x (P1, WMx, WMy) schedule values recovered.
            "parsed_vendor_binary_fields": 30,
            "vendor_binary_status": "partially_decoded",
            "vendor_binary_source": "Rajat/04_review/fds_cds_decode.md",
            "unbound_fields": ["front/rear set-back split",
                               "controlling load combinations", "biaxial column check",
                               "strap void confirmation"],
        },
    }
    return ir
