"""Sheet dispatcher. Type -> renderer, scope resolution, atomic output."""
from __future__ import annotations

import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from struds.binder.registry import Registry, SheetRecord
from struds.draw import (
    detail_junction,
    notes,
    plan_beam,
    plan_column,
    plan_footing,
    plan_slab,
    sched_sheet,
    sect_beam,
    sect_column,
    sect_footing,
    sect_slab,
)
from struds.draw.grid import GridFrame
from struds.draw.sheet import Meta, Sheet


class DispatchError(Exception):
    pass


class Row(dict):
    """dict row that also supports attribute access (item.mark == item['mark'])."""
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(k) from None


SIZE = {
    "GEN_NOTES": "A3", "DESIGN_BASIS": "A3", "COL_SCHEDULE": "A3", "BEAM_SCHEDULE": "A3",
    "SLAB_SCHEDULE": "A3", "FOOTING_SCHEDULE": "A3", "BBS_SUMMARY": "A3",
    "COL_PLAN": "A1", "BEAM_PLAN": "A1", "SLAB_PLAN": "A1", "FOOTING_PLAN": "A1",
    "COL_SECTION": "A2", "BEAM_SECTION": "A2", "SLAB_SECTION": "A2", "FOOTING_SECTION": "A2",
    "COL_DETAIL": "A1", "BEAM_DETAIL": "A1", "SLAB_DETAIL": "A1", "FOOTING_DETAIL": "A1",
}


@dataclass(slots=True)
class Model:
    frame: GridFrame
    columns: list[dict]
    beams: list[dict]
    slabs: list[dict]
    footings: list[dict]
    bbs: list[dict]
    junction: detail_junction.JunctionDetail
    project: str
    rev: str
    approver: str


def _meta(rec: SheetRecord, m: Model) -> Meta:
    return Meta(project=m.project, title=rec.type.replace("_", " ").title(),
                number=rec.number or "TBA", rev=m.rev, scale=rec.scale,
                drawn="ST", checked="--", approved=m.approver)


def _scope(rec: SheetRecord, m: Model) -> list[dict]:
    pool = {"COL": m.columns, "BEAM": m.beams, "SLAB": m.slabs, "FOOT": m.footings}
    key = next((k for k in pool if rec.type.startswith(k)), None)
    if key is None:
        return []
    if rec.scope.upper() == "ALL":
        rows = pool[key]
    else:
        rows = [r for r in pool[key] if r.get("group") == rec.scope or r.get("mark") == rec.scope]
    return [r if isinstance(r, Row) else Row(r) for r in rows]


def _new(rec: SheetRecord, m: Model) -> Sheet:
    return Sheet(meta=_meta(rec, m), size=SIZE[rec.type])


def _sched(fn: Callable) -> Callable:
    def inner(rec, m, sheet):
        fn(sheet, _scope(rec, m))
    return inner


def _sect(render, key: str) -> Callable:
    def inner(rec, m, sheet):
        rows = _scope(rec, m)
        if not rows:
            raise DispatchError(f"{rec.type} scope {rec.scope!r} matched nothing")
        y = sheet.h - 90
        for r in rows:
            render(sheet, r["section"], 60, y)
            y -= 150
    return inner


RENDER: dict[str, Callable] = {
    "GEN_NOTES": lambda r, m, s: notes.general(s),
    "DESIGN_BASIS": lambda r, m, s: notes.basis(s, m.project, m.rev),
    "COL_SCHEDULE": _sched(sched_sheet.columns),
    "BEAM_SCHEDULE": _sched(sched_sheet.beams),
    "SLAB_SCHEDULE": _sched(sched_sheet.slabs),
    "FOOTING_SCHEDULE": _sched(sched_sheet.footings),
    "BBS_SUMMARY": _sched(sched_sheet.bbs),
    "COL_PLAN": lambda r, m, s: plan_column.draw(s, m.frame, _scope(r, m), 100),
    "BEAM_PLAN": lambda r, m, s: plan_beam.draw(s, m.frame, _scope(r, m), 100),
    "SLAB_PLAN": lambda r, m, s: plan_slab.draw(s, m.frame, _scope(r, m), 100),
    "FOOTING_PLAN": lambda r, m, s: plan_footing.draw(s, m.frame, _scope(r, m), 50),
    "COL_SECTION": _sect(sect_column.draw, "COL_SECTION"),
    "BEAM_SECTION": _sect(sect_beam.draw, "BEAM_SECTION"),
    "SLAB_SECTION": _sect(sect_slab.draw, "SLAB_SECTION"),
    "FOOTING_SECTION": _sect(sect_footing.draw, "FOOTING_SECTION"),
    "COL_DETAIL": lambda r, m, s: detail_junction.draw(s, m.junction, 60, 90, 5),
    "BEAM_DETAIL": lambda r, m, s: detail_junction.draw(s, m.junction, 60, 90, 5),
    "SLAB_DETAIL": lambda r, m, s: detail_junction.draw(s, m.junction, 60, 90, 5),
    "FOOTING_DETAIL": lambda r, m, s: detail_junction.draw(s, m.junction, 60, 90, 5),
}


def render_one(rec: SheetRecord, m: Model, out_dir: Path) -> Path:
    fn = RENDER.get(rec.type)
    if fn is None:
        raise DispatchError(f"no renderer for {rec.type}")
    sheet = _new(rec, m)
    fn(rec, m, sheet)
    dest = out_dir / f"{rec.type}-{rec.scope}.pdf"
    with tempfile.NamedTemporaryFile(suffix=".pdf", dir=out_dir, delete=False) as t:
        tmp = Path(t.name)
    sheet.save_pdf(tmp)
    tmp.replace(dest)
    rec.file = str(dest)
    return dest


def render_dxf(rec: SheetRecord, model: Model, path: Path) -> Path:
    """Export an individual sheet using the same renderer as the PDF."""
    renderer = RENDER.get(rec.type)
    if renderer is None:
        raise DispatchError(f"no renderer for {rec.type}")
    sheet = _new(rec, model)
    try:
        renderer(rec, model, sheet)
        return sheet.save_dxf(path)
    finally:
        from matplotlib import pyplot

        pyplot.close(sheet.fig)


def render_all(reg: Registry, m: Model, out_dir: Path, code: str = "A") -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = reg.for_binder(code)
    reg.number(rows)
    return [render_one(r, m, out_dir) for r in rows]