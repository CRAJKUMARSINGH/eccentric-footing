"""Standard output pipeline: instruction lines -> per-segment sheets -> BINDER-A + BINDER-B.

Every element kind gets the same four-sheet family:
    <KIND>_SCHEDULE   bar schedule / quantities
    <KIND>_PLAN       grid plan
    <KIND>_SECTION    cross-section
    <KIND>_DETAIL     detailed drawing (junction detail)

BINDER-A (design issue) carries everything incl. GEN_NOTES, DESIGN_BASIS,
BBS_SUMMARY. BINDER-B (construction issue) carries schedules + plans +
sections + details only — the registry itself rejects calc sheets in B.
"""
from __future__ import annotations

from pathlib import Path

from struds.binder import compile as binder_build
from struds.binder.registry import Registry, SheetRecord
from struds.design import adapter, marks
from struds.draw import dispatch
from struds.draw.grid import GridFrame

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
    """IR nodes -> draw Model. Falls back to an empty model if design is impossible."""
    try:
        return adapter.build(nodes, project, rev, approver, marks.Ledger(ledger_path))
    except adapter.AdapterError:
        return _empty_model(project, rev, approver)


def _empty_model(project: str, rev: str, approver: str):
    from struds.draw.dispatch import Model
    frame = GridFrame.from_axes("A", ["1"])
    from struds.draw.detail_junction import JunctionDetail
    return Model(frame=frame, columns=[], beams=[], slabs=[], footings=[], bbs=[],
                 junction=JunctionDetail("-", "-", 0, 0, 0, 0, 0, 0, "-"),
                 project=project, rev=rev, approver=approver)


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

    built = {}
    for code in codes:
        res = binder_build.build(binder_build.BuildRequest(
            code=code, project=project, rev=rev, title=title,
            approver=approver, pdfa=pdfa, out_dir=out_dir), reg)
        built[code] = res
    return {"model": model, "registry": reg, "sheets": sheet_paths, "binders": built}
