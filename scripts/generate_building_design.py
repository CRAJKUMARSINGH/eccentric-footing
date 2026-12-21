"""End-to-end RCC building design driver (phases A -> F).

Wires the Jinalaya building pipeline into a single command: a *brief* JSON in,
and the model deck, member schedules, preliminary foundation schedule and the
calculation report out.  This is the reusable counterpart of the one-off
TASK-01 generators: nothing here is case-specific.

    python scripts/generate_building_design.py --brief brief.json --outdir out

Pipeline
--------
A. ``building.build_spec``  -> joints / members / supports
   ``building.assemble_deck`` -> full ``.std`` (structure + loads + seismic + wind)
B. ``loads.beam_loads``     -> per-beam DL / LL / wall
D. ``foundation``           -> tributary column reactions -> isolated pad sizes
E. ``schedules``            -> beam / column / slab schedules (CSV + Markdown)
F. ``report``               -> calculation report (Markdown + HTML)

Reactions: a preliminary tributary-area set is derived from the brief.  Once the
deck has been analysed, pass the resolved service reactions with
``--reactions jan.json`` (``{"rows": [{"mark","l","b","p","mx","mz","position"}]}``)
to size the footings from the real analysis output instead.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT / "design-projects/rajat-villa/jinalaya")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import building  # noqa: E402
import drawings  # noqa: E402
import foundation  # noqa: E402
import loads  # noqa: E402
import report  # noqa: E402
import schedules  # noqa: E402


def _position(ix: int, iz: int, nx: int, nz: int, property_line: bool) -> str:
    """Footing position.  A standalone building uses concentric pads
    (``interior``) on every grid line; the boundary-pinned geometry
    (``edge_x``/``edge_z``/``corner``) applies only when the columns sit on a
    plot boundary (``brief["property_line"] is True``).
    """
    if not property_line:
        return "interior"
    edge_x = ix in (0, nx - 1)
    edge_z = iz in (0, nz - 1)
    if edge_x and edge_z:
        return "corner"
    if edge_x:
        return "edge_x"
    if edge_z:
        return "edge_z"
    return "interior"


def _trib(ix: int, iz: int, gx: list, gz: list) -> float:
    def half(lines, i):
        left = lines[i] - lines[i - 1] if i > 0 else 0.0
        right = lines[i + 1] - lines[i] if i < len(lines) - 1 else 0.0
        if left > 0 and right > 0:
            return 0.5 * (left + right)
        return 0.5 * max(left, right)

    return half(gx, ix) * half(gz, iz)


def preliminary_reactions(brief: dict, params: dict | None = None) -> list:
    """Tributary-area service column reactions (kN, kNm) for the base grid."""
    p = {**loads.default_loads(), **(params or {})}
    gx = [float(v) for v in brief["grid_x"]]
    gz = [float(v) for v in brief["grid_z"]]
    nx, nz = len(gx), len(gz)
    storeys = int(brief.get("storeys", 1))
    h = float(brief.get("storey_height", 3.0))
    col = brief.get("column", {})
    l, b = float(col.get("zd", 0.30)), float(col.get("yd", 0.30))

    s_floor = p["floor_finish_kpa"] + p["partition_kpa"] + p["floor_ll_kpa"]
    s_roof = p["roof_finish_kpa"] + p["roof_ll_kpa"]
    slab = (storeys - 1) * s_floor + s_roof                 # kPa (service)
    col_sw = l * b * 25.0 * h * storeys                     # kN
    min_ecc = 0.05                                          # m (nominal)
    wall_frac = 0.20                                        # wall DL allowance
    property_line = bool(brief.get("property_line", False))

    rows = []
    for iz in range(nz):
        for ix in range(nx):
            trib = _trib(ix, iz, gx, gz)
            # slab + a preliminary wall allowance (replace with analysed
            # reactions via --reactions once the deck has been run)
            p_axial = trib * slab * (1.0 + wall_frac) + col_sw
            rows.append({
                "mark": f"F{ix + 1}{iz + 1}",
                "l": l, "b": b,
                "p": round(p_axial, 2),
                "mx": round(p_axial * min_ecc, 2),
                "mz": round(p_axial * min_ecc, 2),
                "position": _position(ix, iz, nx, nz, property_line),
            })
    return rows


def _write_csv(rows: list, path: Path, columns: list | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    cols = columns or list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _flat_footing(rec: dict) -> dict:
    s, c = rec["service"], rec["checks"]
    return {
        "mark": rec["mark"], "position": rec["position"],
        "L_m": rec["L"], "B_m": rec["B"], "D_m": rec["D"],
        "p_kN": s["p_column_kN"], "qmax_kpa": s["qmax_kpa"],
        "qmin_kpa": s["qmin_kpa"], "sbc_gross_kpa": s["sbc_gross_kpa"],
        "contact": s["contact_fraction"], "utilisation": s["utilisation"],
        "bars_x": rec["reinforcement"]["n_bars_x"],
        "bars_z": rec["reinforcement"]["n_bars_z"],
        "ok": rec["ok"],
        **{f"chk_{k}": v for k, v in c.items()},
    }


def run(brief: dict, outdir: Path, reactions: list | None = None,
        params: dict | None = None) -> dict:
    outdir = Path(outdir)
    name = brief.get("name", "building")

    # A — model deck
    deck = building.assemble_deck(brief, params)
    model_dir = outdir / "02_model"
    model_dir.mkdir(parents=True, exist_ok=True)
    deck_path = model_dir / f"{name}.std"
    deck_path.write_text(deck, encoding="utf-8")
    spec = building.build_spec(brief)
    model_summary = {
        "joints": len(spec["joints"]),
        "members": len(spec["members"]),
        "supports": sum(len(s["joints"]) for s in spec["supports"]),
    }

    # E — member schedules
    beams = schedules.beam_schedule(brief, params)
    columns = schedules.column_schedule(brief, params)
    slabs = schedules.slab_schedule(brief, params)
    design_dir = outdir / "04_design"
    _write_csv(beams, design_dir / "beams.csv")
    _write_csv(columns, design_dir / "columns.csv")
    _write_csv(slabs, design_dir / "slabs.csv")
    (design_dir / "schedules.md").write_text(
        "\n\n".join([schedules.to_markdown(beams, "Beam schedule"),
                     schedules.to_markdown(columns, "Column schedule"),
                     schedules.to_markdown(slabs, "Slab schedule")]),
        encoding="utf-8")

    # D — foundation
    rx = reactions if reactions is not None else preliminary_reactions(brief, params)
    footing_records = foundation.design_rows(rx, params)
    footing_rows = [_flat_footing(r) for r in footing_records]
    found_dir = outdir / "05_foundation"
    _write_csv(footing_rows, found_dir / "footings.csv")
    (found_dir / "footings.md").write_text(
        report.markdown_table(footing_rows), encoding="utf-8")

    # F — GA + foundation DXF drawings (optional: a missing ezdxf must not
    # break the pipeline).
    try:
        drawings_summary = drawings.write_drawings(brief, footing_rows, outdir)
    except Exception as exc:  # pragma: no cover - defensive
        drawings_summary = {"error": f"{type(exc).__name__}: {exc}"}

    # B — load table (per-beam tributary loads)
    lres = loads.beam_loads(brief, params)
    load_rows = [
        {"member": mid, "span_m": lres["meta"]["beams"][mid]["span"],
         "trib_m": lres["meta"]["beams"][mid]["trib_width"],
         "dl_kn_m": lres["dl"][mid], "ll_kn_m": lres["ll"][mid],
         "wall_kn_m": lres["walls"][mid]}
        for mid in sorted(lres["dl"])
    ]

    # F — report
    report_dir = outdir / "08_report"
    report.write_report(
        brief, report_dir,
        model_summary=model_summary, load_table=load_rows,
        foundation_rows=footing_rows,
        member_schedules={"beams": beams, "columns": columns, "slabs": slabs},
        title=f"{name} — Calculation Report")

    return {
        "deck": str(deck_path),
        "model": model_summary,
        "footings": len(footing_rows),
        "footings_ok": sum(1 for r in footing_rows if r["ok"]),
        "beams": len(beams), "columns": len(columns), "slabs": len(slabs),
        "report": str(report_dir / "report.md"),
        "drawings": drawings_summary,
    }


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brief", type=Path, help="brief JSON (default: built-in)")
    ap.add_argument("--outdir", type=Path, required=True)
    ap.add_argument("--reactions", type=Path,
                    help='analysed service reactions {"rows": [...]}')
    args = ap.parse_args(argv)

    brief = (json.loads(args.brief.read_text(encoding="utf-8"))
             if args.brief else building.default_brief())
    reactions = None
    if args.reactions:
        data = json.loads(args.reactions.read_text(encoding="utf-8"))
        reactions = data["rows"] if isinstance(data, dict) else data

    summary = run(brief, args.outdir, reactions)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
