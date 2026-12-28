#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RAJAT VILLA shear walls — design records, schedules and A4 sets.

Wraps :func:`struds.components.shear_wall.design` (IS 456 Cl 32). Boundary
elements are flagged when the extreme-fibre compression exceeds 0.2 fck; the
elevation sheet calls them out so the flag cannot be missed on the drawing.

The trial actions in ``VARIANTS`` are placeholders. ``--actions`` overrides them
from a JSON file keyed by mark, which is how the real STAAD deck maxima get in:

    {"SW-1": {"Pu_kN": 210, "Mu_kNm": 95, "Vu_kN": 70}}

Modes:
    python shear_wall_design.py --actions output/runs/<id>/design/actions.json
    python shear_wall_design.py --from-due due.json --run-id <id>
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
_SRC = str(BASE / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from tools.project_paths import project_output_dir, project_root  # noqa: E402
from struds.components import shear_wall  # noqa: E402
import project_components  # noqa: E402

from design_pdf import (View, Footer, build_doc, schedule_table,  # noqa: E402
                        H2, NOTE, GREY, WHT, mm, PageBreak, Paragraph, Spacer)

PROJECT = project_root()
OUT = project_output_dir() / "SHEAR WALL DESIGN"
RUN_ROOT = Path("output") / "runs"
KIND = "shear_wall"
DWG_PREFIX = "RV-SW-01"

STEEL_KG_M3 = 7850.0
STOREY_MM = 3300.0

VARIANTS = [
    {"mark": "SW-1", "thickness_mm": 200.0, "wall_length_mm": 1200.0,
     "wall_height_mm": STOREY_MM, "Pu_kN": 180.0, "Mu_kNm": 60.0, "Vu_kN": 55.0,
     "bar_dia": 10.0},
    {"mark": "SW-2", "thickness_mm": 200.0, "wall_length_mm": 1800.0,
     "wall_height_mm": STOREY_MM, "Pu_kN": 250.0, "Mu_kNm": 120.0, "Vu_kN": 90.0,
     "bar_dia": 10.0},
    {"mark": "SW-3", "thickness_mm": 200.0, "wall_length_mm": 2400.0,
     "wall_height_mm": STOREY_MM, "Pu_kN": 320.0, "Mu_kNm": 190.0, "Vu_kN": 130.0,
     "bar_dia": 12.0},
]

ASSUMED = [
    "wall lengths 1200 / 1800 / 2400 mm; set the real lengths from the lift core "
    "and stair-wall layout before issue",
    "actions are trial values unless --actions supplies the STAAD deck maxima",
    "M25 / Fe415, 25 mm cover, 150 mm minimum thickness (Cl 32.1.3)",
    "boundary elements flagged by the component must be detailed if raised",
]


def _bar_area(dia_mm: float) -> float:
    return math.pi * dia_mm ** 2 / 4.0


def load_mark_map(path: Path) -> dict[str, list[int]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {mark: [int(i) for i in (v.get("members", []) if isinstance(v, dict) else v)]
            for mark, v in data.items()}


def apply_actions(variants: list[dict], path: Path, govern: str | None = None) -> list[dict]:
    """Override Pu/Mu/Vu from an actions file keyed by mark."""
    data = json.loads(path.read_text(encoding="utf-8"))
    patched = []
    for variant in variants:
        override = data.get(variant["mark"])
        if override:
            variant = {**variant, **{k: float(v) for k, v in override.items()
                                     if k in ("Pu_kN", "Mu_kNm", "Vu_kN")},
                       "actions_source": str(path),
                       "govern": govern or "moment"}
        patched.append(variant)
    return patched


def fail_findings(path: Path) -> dict[int, str]:
    """member -> FAIL issue text, from a staad_assess result."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {int(f["member"]): f["issue"]
            for f in data.get("findings", []) if f["severity"] == "FAIL"}


def filter_by_assess(variants: list[dict], findings: dict[int, str],
                     marks: dict[str, list[int]], keep_all: bool) -> list[dict]:
    """Keep walls whose members carry a FAIL finding; attach the finding text."""
    kept = []
    for variant in variants:
        hits = [findings[m] for m in marks.get(variant["mark"], []) if m in findings]
        if hits:
            kept.append({**variant, "assessment": "; ".join(hits)})
        elif keep_all:
            kept.append(variant)
    return kept


def build(variant: dict) -> dict:
    """Run the shear-wall design for one variant and package the record."""
    result = shear_wall.design(
        thickness_mm=variant["thickness_mm"],
        wall_length_mm=variant["wall_length_mm"],
        wall_height_mm=variant["wall_height_mm"],
        fck=variant.get("fck", 25.0), fy=variant.get("fy", 415.0),
        Pu_kN=variant["Pu_kN"], Mu_kNm=variant["Mu_kNm"], Vu_kN=variant["Vu_kN"],
        cover_mm=variant.get("cover_mm", 25.0), bar_dia=variant["bar_dia"],
    )
    basis = {**variant, "assumed": variant.get("assumed", ASSUMED)}
    return {
        "project": "design-projects/rajat-villa/input",
        "component": variant["mark"],
        "kind": KIND,
        "basis": basis,
        "design": result,
        "schedule": _schedule(variant, result),
        "quantities": _quantities(variant, result),
        "feasible": result["feasible"],
    }


def _schedule(variant: dict, result: dict) -> dict:
    g, vert, horiz, checks = (result["geometry"], result["web_vertical"],
                              result["web_horizontal"], result["checks"])
    return {
        "mark": variant["mark"],
        "type": result["type"],
        "length_mm": g["length_mm"],
        "thickness_mm": g["thickness_mm"],
        "height_mm": g["height_mm"],
        "effective_depth_mm": g["d_eff_mm"],
        "concrete_grade": f"M{int(variant.get('fck', 25.0))}",
        "steel_grade": f"Fe{int(variant.get('fy', 415.0))}",
        "cover_mm": variant.get("cover_mm", 25.0),
        "web_vertical": f"{vert['dia_mm']:.0f} mm dia @ {vert['spacing_mm']:.0f} c/c, "
                         f"{vert['n']} bars each face",
        "web_horizontal": f"{horiz['dia_mm']:.0f} mm dia @ {horiz['spacing_mm']:.0f} c/c, "
                           f"{horiz['n']} bars each face",
        "Pu_kN": result["actions"]["Pu_kN"],
        "Mu_kNm": result["actions"]["Mu_kNm"],
        "Vu_kN": result["actions"]["Vu_kN"],
        "actions_source": variant.get("actions_source", "trial values"),
        "govern": variant.get("govern", "moment"),
        "assessment": variant.get("assessment", "not screened"),
        "shear_stress": f"{checks['shear_stress_tv']:.3f} vs tc,max {checks['shear_tc_max']:.3f}",
        "boundary_elements": ("REQUIRED — detail per Cl 32.4.4"
                              if checks["boundary_elements_required"] else "not triggered"),
        "design_summary": "Feasible per IS 456" if result["feasible"] else "Review required",
    }


def _quantities(variant: dict, result: dict) -> dict:
    g, vert, horiz = result["geometry"], result["web_vertical"], result["web_horizontal"]
    t = g["thickness_mm"] / 1000.0
    L = g["length_mm"] / 1000.0
    H = g["height_mm"] / 1000.0
    concrete = t * L * H
    vert_kg = 2 * vert["n"] * H * _bar_area(vert["dia_mm"]) * 1e-6 * STEEL_KG_M3
    horiz_kg = 2 * horiz["n"] * L * _bar_area(horiz["dia_mm"]) * 1e-6 * STEEL_KG_M3
    total = vert_kg + horiz_kg
    return {
        "concrete_m3": round(concrete, 3),
        "formwork_m2": round(2 * L * H, 2),
        "steel_kg": round(total, 1),
        "steel_kg_per_m3": round(total / max(concrete, 1e-9), 1),
    }


# ── Drawing views ────────────────────────────────────────────────────────────
class _ElevationView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        self.boundary = record["design"]["checks"]["boundary_elements_required"]
        super().__init__((-900, -900, b["wall_length_mm"] + 1400,
                          b["wall_height_mm"] + 900),
                         f"{b['mark']} — ELEVATION",
                         "Wall panel, boundary zones, storey line · 1 unit = 1 mm · N.T.S.")

    def body(self, c):
        b = self.b
        L, H = b["wall_length_mm"], b["wall_height_mm"]
        self._rect(c, 0, 0, L, H, lw=0.8)
        self._hatch(c, 0, 0, L, H)
        self._rect(c, 0, 0, L, H, lw=0.8, fill=None)

        zone = min(0.1 * L, 300.0)
        for x0 in (0.0, L - zone):
            self._rect(c, x0, 0, x0 + zone, H, lw=0.6, fill=None)
            self._text(c, "BOUNDARY", x0 + zone / 2, H + 180, 6, color=GREY, anchor="c")

        self._line(c, -400, H, L + 400, H, lw=0.4, color=GREY, dash=[4, 3])
        self._text(c, f"STOREY {H / 1000:.2f} m", L + 500, H - 40, 7, color=GREY)
        self._line(c, -400, 0, L + 400, 0, lw=0.8)

        self._text(c, f"LENGTH {L:.0f}", L / 2, -300, 8, bold=True, anchor="c")
        self._text(c, f"THK {b['thickness_mm']:.0f}", L / 2, H + 380, 7, anchor="c")
        if self.boundary:
            self._text(c, "BOUNDARY ELEMENTS REQUIRED", L / 2, H + 620, 8,
                       bold=True, anchor="c")


class _SectionView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        super().__init__((-900, -900, b["thickness_mm"] + 900, 1300),
                         f"{b['mark']} — SECTION",
                         "Wall thickness, two faces of steel · mm")

    def body(self, c):
        b = self.b
        t = b["thickness_mm"]
        self._rect(c, 0, 0, t, 900, lw=0.8)
        self._hatch(c, 0, 0, t, 900)
        self._rect(c, 0, 0, t, 900, lw=0.8, fill=None)
        for x in (b.get("cover_mm", 25.0), t - b.get("cover_mm", 25.0)):
            self._line(c, x, 40, x, 860, lw=0.8)
            self._text(c, "MESH", x, 960, 6, color=GREY, anchor="c")
        self._text(c, f"{t:.0f} THK", t / 2, -300, 8, anchor="c")
        self._text(c, "STEEL BOTH FACES", t / 2, -480, 7, color=GREY, anchor="c")


class _RftView(View):
    def __init__(self, record):
        b = record["basis"]
        self.b = b
        self.vert = record["design"]["web_vertical"]
        self.horiz = record["design"]["web_horizontal"]
        super().__init__((-900, -1100, b["wall_length_mm"] + 900,
                          b["wall_height_mm"] + 900),
                         f"{b['mark']} — REINFORCEMENT",
                         "One face, mesh both ways, boundary concentration · mm")

    def body(self, c):
        b, vert, horiz = self.b, self.vert, self.horiz
        L, H = b["wall_length_mm"], b["wall_height_mm"]
        self._rect(c, 0, 0, L, H, lw=0.8, fill=None)

        for i in range(max(vert["n"], 2)):
            x = L * i / max(vert["n"] - 1, 1)
            self._line(c, x, 0, x, H, lw=0.5)
        rows = max(int(H // horiz["spacing_mm"]), 2)
        for i in range(rows):
            y = H * i / (rows - 1)
            self._line(c, 0, y, L, y, lw=0.4)

        self._text(c, f"VERTICAL {vert['dia_mm']:.0f} dia @ {vert['spacing_mm']:.0f} c/c "
                      f"— {vert['n']} each face", L / 2, H + 340, 8, anchor="c")
        self._text(c, f"HORIZONTAL {horiz['dia_mm']:.0f} dia @ {horiz['spacing_mm']:.0f} c/c "
                      f"— {horiz['n']} each face", L / 2, -320, 8, anchor="c")
        self._text(c, "MIRROR FOR FAR FACE", L / 2, H + 180, 7, color=GREY, anchor="c")


def _footer(record: dict) -> Footer:
    s = record["schedule"]
    return Footer(
        left=f"RAJAT VILLA — {record['component']} — RCC SHEAR WALL DRAWINGS",
        centre=f"IS 456:2000 Cl 32 | {s['concrete_grade']}/{s['steel_grade']} | "
               "A4 LANDSCAPE | B&W | N.T.S.",
        right=f"DWG {DWG_PREFIX} | Sheet {{page}}")


def write_pdf(record: dict, path: Path) -> Path:
    """Write the A4-landscape, black-and-white shear-wall drawing set."""
    story = [
        _ElevationView(record), PageBreak(),
        _SectionView(record), PageBreak(),
        _RftView(record), PageBreak(),
        Paragraph(f"{record['component']} — SCHEDULE", H2),
        Spacer(1, 2 * mm),
        schedule_table(record["schedule"]),
        Spacer(1, 4 * mm),
        Paragraph("<b>Assumptions to confirm before construction:</b> "
                  + "; ".join(record["basis"]["assumed"])
                  + ". Actions source: " + record["schedule"]["actions_source"]
                  + (". Assessment: " + record["schedule"]["assessment"]
                     if record["schedule"]["assessment"] != "not screened" else "")
                  + ". Detail any raised boundary element before issue.", NOTE),
        Spacer(1, 1 * mm),
        Paragraph("NOT a construction document — qualified structural engineer "
                  "sign-off required. IS 456:2000 Cl 32.", NOTE),
    ]
    return build_doc(path, story, _footer(record),
                     title=f"RAJAT VILLA — {record['component']} shear wall drawings")


def write_json(record: dict, path: Path) -> None:
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def write_schedule_csv(schedule: dict, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Item", "Value"])
        for key, value in schedule.items():
            writer.writerow([key, value if not isinstance(value, list)
                             else " x ".join(map(str, value))])


def write_all(record: dict, out: Path = OUT) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    mark = record["component"]
    files = {
        "json": out / f"{mark}_DESIGN.json",
        "schedule_csv": out / f"{mark}_SCHEDULE.csv",
        "pdf": out / f"{mark}_DRAWINGS.pdf",
    }
    write_json(record, files["json"])
    write_schedule_csv(record["schedule"], files["schedule_csv"])
    write_pdf(record, files["pdf"])
    return files


def run_all(variants: list[dict] | None = None, out: Path = OUT,
            register: Path | None = None, run_id: str | None = None) -> dict:
    """Design every selected variant, write it, and record it where asked."""
    out.mkdir(parents=True, exist_ok=True)
    records = {}
    for variant in variants or VARIANTS:
        record = build(variant)
        files = write_all(record, out)
        if register:
            entry = project_components.add(register, KIND, record["component"],
                                           record["basis"], record["design"])
            record["registered"] = bool(entry)
        if run_id:
            from tools import run_state
            run_state.append_evidence(run_id, "design",
                                      [str(p) for p in files.values()])
        records[record["component"]] = record
    return records


def due_kinds(path: Path) -> set[str]:
    """Kinds the LIST step marked as due."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {row["kind"] for row in data.get("due", [])}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=None,
                        help="output folder (default: design-projects/rajat-villa/output/SHEAR WALL "
                             "DESIGN, or output/runs/<id>/design with --run-id)")
    parser.add_argument("--mark", action="append", default=[],
                        help="design only this mark; repeatable")
    parser.add_argument("--from-due", type=Path, default=None,
                        help="skip when 'shear_wall' is not in this due-elements JSON")
    parser.add_argument("--actions", type=Path, default=None,
                        help="JSON of per-mark Pu/Mu/Vu from staad_actions.py")
    parser.add_argument("--assess", type=Path, default=None,
                        help="staad_assess JSON; restrict to walls with FAIL findings")
    parser.add_argument("--mark-map", type=Path, default=None,
                        help="mark -> member ids JSON, needed with --assess")
    parser.add_argument("--all-walls", action="store_true",
                        help="with --assess, keep walls that carry no FAIL finding")
    parser.add_argument("--allow-proposed", action="store_true",
                        help="accept an unconfirmed or edited wall map")
    parser.add_argument("--govern", default=None,
                        help="govern action recorded on the sheet (moment/shear/axial/auto)")
    parser.add_argument("--register", type=Path, default=None,
                        help="append each record to this component register")
    parser.add_argument("--run-id", default=None,
                        help="write into output/runs/<id>/design and append evidence")
    parser.add_argument("--stdout", action="store_true",
                        help="print the records instead of writing files")
    args = parser.parse_args(argv)

    if args.from_due and KIND not in due_kinds(args.from_due):
        print(f"{KIND}: not due — nothing to design")
        return 0

    variants = [v for v in VARIANTS if not args.mark or v["mark"] in args.mark]
    if not variants:
        print(f"{KIND}: no variant matched {args.mark}")
        return 1
    if args.actions:
        variants = apply_actions(variants, args.actions, args.govern)
    if args.assess:
        if not args.mark_map:
            parser.error("--assess needs --mark-map (mark -> member ids)")
        variants = filter_by_assess(variants, fail_findings(args.assess),
                                    load_mark_map(args.mark_map), args.all_walls)
        if not variants:
            print(f"{KIND}: no wall carries a FAIL finding — nothing to design")
            return 0

    if args.stdout:
        print(json.dumps({v["mark"]: build(v) for v in variants},
                         indent=2, ensure_ascii=False))
        return 0

    out = args.out or (RUN_ROOT / args.run_id / "design" if args.run_id else OUT)
    records = run_all(variants, out=out, register=args.register, run_id=args.run_id)
    for mark, record in records.items():
        s = record["schedule"]
        print(f"{mark}: feasible={record['feasible']}  "
              f"({s['length_mm']:.0f} x {s['thickness_mm']:.0f}, "
              f"boundary={s['boundary_elements']}, actions={s['actions_source']})")
    print(f"  wrote {len(records)} shear wall record(s) to {out}")
    return 0 if all(r["feasible"] for r in records.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
