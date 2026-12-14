"""Standard output pipeline: instruction lines -> per-segment sheets -> BINDER-A + BINDER-B.

Every element kind gets the same four-sheet family:
    <KIND>_SCHEDULE   bar schedule / quantities
    <KIND>_PLAN       grid plan
    <KIND>_SECTION    cross-section
    <KIND>_DETAIL     detailed drawing (junction detail)

BINDER-A (design issue) carries everything incl. GEN_NOTES, DESIGN_BASIS,
BBS_SUMMARY. BINDER-B (construction issue) carries schedules + plans +
sections + details only — the registry itself rejects calc sheets in B.

After sheet rendering the MILP optimiser (struds.opt.solve) runs over the
slab span bands and its report lands both as a plain-text file and as an
extra BBS_SUMMARY/OPT sheet in BINDER-A. Optimiser failure of any kind is
logged and skipped — it never blocks the binder.
"""
from __future__ import annotations

import logging
from pathlib import Path

from struds.binder import compile as binder_build
from struds.binder.registry import Registry, SheetRecord
from struds.design import adapter, marks, moment
from struds.draw import dispatch
from struds.ir import Slab

LOG = logging.getLogger("struds.pipeline")

# kind prefix -> (schedule, plan, section, detail) sheet types, in binder order
SHEET_FAMILY = {
    "COL": ("COL_SCHEDULE", "COL_PLAN", "COL_SECTION", "COL_DETAIL"),
    "BEAM": ("BEAM_SCHEDULE", "BEAM_PLAN", "BEAM_SECTION", "BEAM_DETAIL"),
    "SLAB": ("SLAB_SCHEDULE", "SLAB_PLAN", "SLAB_SECTION", "SLAB_DETAIL"),
    "FOOTING": ("FOOTING_SCHEDULE", "FOOTING_PLAN", "FOOTING_SECTION", "FOOTING_DETAIL"),
}
FRONT_SHEETS = (
    ("GEN_NOTES", "A"),
    ("DESIGN_BASIS", "A"),
    ("BBS_SUMMARY", "A"),
)

OPT_SHEET_TYPE = "BBS_SUMMARY"   # extra design-issue sheet carrying the MILP report
BAND_STEP_MM = 250       # slab span bands fed to the optimiser


class PipelineError(Exception):
    pass


def standard_registry(model, project: str, rev: str) -> Registry:
    """Register the full standard sheet set for the element kinds present."""
    reg = Registry()
    for t, inc in FRONT_SHEETS:
        reg.add(SheetRecord(t, "ALL", project, (inc,), "1:100", 0, rev, ""))
    kinds = set()
    for rows, prefix in ((model.columns, "COL"), (model.beams, "BEAM"),
                         (model.slabs, "SLAB"), (model.footings, "FOOTING")):
        if rows:
            kinds.add(prefix)
    for prefix in ("COL", "BEAM", "SLAB", "FOOTING"):
        if prefix not in kinds:
            continue
        for t in SHEET_FAMILY[prefix]:
            reg.add(SheetRecord(t, "ALL", project, ("A", "B"), "1:100", 0, rev, ""))
    return reg


def render_sheets(model, reg: Registry, out_dir: Path) -> list[Path]:
    """Render every registered sheet once. Returns the PDF paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    seen: set[tuple[str, str]] = set()
    for rec in reg.records():
        key = (rec.type, rec.scope)
        if key in seen:
            continue
        seen.add(key)
        rec.file = str(out_dir / f"{rec.type}-{rec.scope}.pdf")
        paths.append(dispatch.render_one(rec, model, out_dir))
    return paths


def build_model(nodes: list, project: str, rev: str, approver: str,
                ledger_path: Path) -> object:
    """Build the drawing model or propagate the adapter's blocking diagnostic."""
    return adapter.build(nodes, project, rev, approver, marks.Ledger(ledger_path))


# ── MILP optimiser wiring ─────────────────────────────────────────────────────
def slab_opt_inputs(nodes: list, model) -> tuple[list, dict]:
    """Group slabs into span bands; baseline = the adapter's current design."""
    from struds.opt import solve as opt_solve
    from struds.opt.checks_is456 import Candidate

    rows_by_mark = {r.get("mark"): r for r in model.slabs}
    bands: dict[int, dict] = {}
    for s in nodes:
        if not isinstance(s, Slab):
            continue
        span = max(s.span_a, s.span_b)
        band = int(round(span / BAND_STEP_MM) * BAND_STEP_MM)
        load = moment.slab_load(s.thick, s.dl, s.ll)
        entry = bands.setdefault(band, {"span": span, "load": load, "marks": []})
        entry["span"] = max(entry["span"], span)
        entry["load"] = max(entry["load"], load)
        entry["marks"].append(s.mark)

    groups, baseline = [], {}
    for band, e in sorted(bands.items()):
        gid = f"SLAB-BAND-{band}"
        groups.append(opt_solve.Group(id=gid, max_span=int(e["span"]),
                                      kind="SLAB", load=e["load"]))
        for mark in e["marks"]:
            row = rows_by_mark.get(mark) or {}
            spec = row.get("bottom_x") or row.get("bx")
            dia = spacing = None
            if isinstance(spec, tuple) and len(spec) == 3:
                _, dia, spacing = spec
            elif isinstance(spec, str) and "@" in spec:
                head = spec.split("@")[0]
                digits = "".join(ch for ch in head if ch.isdigit())
                dia = int(digits[-2:]) if len(digits) >= 2 else None
                try:
                    spacing = int(spec.split("@")[1])
                except (IndexError, ValueError):
                    spacing = None
            if dia and spacing:
                baseline[gid] = Candidate(
                    group=gid, thick=int(row.get("thick") or 0) or 150,
                    grade=row.get("grade") or "M25", dia=int(dia),
                    spacing=int(spacing), span=int(e["span"]), load=e["load"])
    return groups, baseline


def run_optimiser(nodes: list, model, reg: Registry, project: str, rev: str,
                  out_dir: Path, sheets_dir: Path,
                  sheet_paths: list[Path]) -> dict:
    """Run the MILP slab optimiser; emit report + BBS_SUMMARY/OPT sheet.

    Returns {"status": ..., "report": Path|None, "solution": ...}. Any failure
    (incl. ``Infeasible``) is logged and returned as status "skipped"/"infeasible"
    — the caller proceeds with the original design either way.
    """
    report = out_dir / "OPTIMISATION.txt"
    try:
        from struds.opt import solve as opt_solve
        from struds.opt.checks_is456 import UNIT

        groups, baseline = slab_opt_inputs(nodes, model)
        if not groups:
            return {"status": "no-slabs", "report": None, "solution": None}
        baseline = {k: v for k, v in baseline.items()
                    if v.dia in UNIT and v.spacing >= 75}
        sol = opt_solve.solve(groups, baseline,
                              allow_thick_var=25, allow_grade_up=False,
                              seed=0)
    except Exception as e:                                          # noqa: BLE001
        status = "infeasible" if type(e).__name__ == "Infeasible" else "skipped"
        LOG.warning("slab optimiser %s (%s) — original design stands",
                    status, e)
        report.write_text(
            f"SLAB OPTIMISATION — {status.upper()}\nreason: {e}\n"
            "The adapter's original slab design is unchanged.\n",
            encoding="utf-8")
        return {"status": status, "report": report, "solution": None,
                "reason": str(e)}

    lines = [
        "SLAB OPTIMISATION REPORT — MILP minimum steel per span band",
        f"project {project} rev {rev}",
        f"bands: {len(sol.picks)}  baseline {sol.baseline_kg:.1f} kg -> "
        f"optimised {sol.steel_kg:.1f} kg ({sol.delta_pct:+.1f}%)",
        f"distinct bar signatures: {sol.types}",
    ]
    lines += sol.trace
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")

    for gid, c in sol.picks.items():
        model.bbs.append({
            "mark": f"OPT-{gid}", "dia": c.dia, "shape": "OPT_PICK",
            "len": str(c.span), "count": 1, "element": gid,
            "kg": f"{c.steel_kg:.2f}",
        })
    rec = SheetRecord("BBS_SUMMARY", "OPT", project, ("A",), "1:100", 0, rev, "")
    reg.add(rec)
    rec.file = str(sheets_dir / f"{rec.type}-{rec.scope}.pdf")
    sheet_paths.append(dispatch.render_one(rec, model, sheets_dir))
    return {"status": "optimised", "report": report,
            "solution": {"steel_kg": sol.steel_kg,
                         "baseline_kg": sol.baseline_kg,
                         "delta_pct": round(sol.delta_pct, 2),
                         "types": sol.types}}


def run(nodes: list, project: str, rev: str, title: str, approver: str,
        out_dir: Path, ledger_path: Path | None = None,
        codes: tuple[str, ...] = ("A", "B"), pdfa: str = "2b") -> dict:
    """Full standard output: sheets + both binders. Returns paths and counts."""
    out_dir = Path(out_dir)
    sheets_dir = out_dir / "sheets"
    model = build_model(nodes, project, rev, approver,
                        ledger_path or (out_dir / "marks.json"))
    reg = standard_registry(model, project, rev)
    sheet_paths = render_sheets(model, reg, sheets_dir)

    optimisation = {"status": "not-run"}
    if getattr(model, "slabs", None):
        optimisation = run_optimiser(nodes, model, reg, project, rev,
                                     out_dir, sheets_dir, sheet_paths)

    built = {}
    for code in codes:
        res = binder_build.build(binder_build.BuildRequest(
            code=code, project=project, rev=rev, title=title,
            approver=approver, pdfa=pdfa, out_dir=out_dir), reg)
        built[code] = res
    return {"model": model, "registry": reg, "sheets": len(sheet_paths),
            "sheet_paths": sheet_paths, "binders": built,
            "optimisation": optimisation}
