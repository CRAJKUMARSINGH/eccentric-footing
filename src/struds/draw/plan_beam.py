"""Beam plan: lines, marks, support refs, steel callouts, stirrup zones."""
from __future__ import annotations

from dataclasses import dataclass

from struds.draw import layers as L
from struds.draw.grid import GridFrame
from struds.draw.sheet import Sheet


@dataclass(slots=True)
class BeamPlanItem:
    mark: str
    grid_from: str
    grid_to: str
    b: int
    top: tuple[str, int, int]
    bottom: tuple[str, int, int]
    stirrup_zones: list[tuple[float, float, str, int, int]]


def draw(sheet: Sheet, frame: GridFrame, items: list[BeamPlanItem], scale: int = 100) -> None:
    k = 1.0 / scale
    for _a, x in frame._lx.items():
        sheet.line(x, min(frame._ny.values()) - 8, x, max(frame._ny.values()) + 8, L.GRID)
    for _n, y in frame._ny.items():
        sheet.line(min(frame._lx.values()) - 8, y, max(frame._lx.values()) + 8, y, L.GRID)

    for it in items:
        x1, y1 = frame.xy(it.grid_from)
        x2, y2 = frame.xy(it.grid_to)
        w = it.b * k
        sheet.line(x1, y1, x2, y2, L.OUTLINE)
        sheet.line(x1, y1 - w / 2, x2, y2 - w / 2, L.OUTLINE)
        sheet.line(x1, y1 + w / 2, x2, y2 + w / 2, L.OUTLINE)
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        sheet.text(mx, my + w / 2 + 2.5, it.mark, size=2.6, ha="center")

        for i, (bm, dia, sp) in enumerate((it.top, it.bottom)):
            by = my + 20 + i * 14
            sheet.bar_bubble(mx, by, bm, dia, sp)
            sheet.leader(mx, by, mx, my + (w / 2 if i == 0 else -w / 2))

        for f0, _f1, _bm, dia, sp in it.stirrup_zones:
            zx = x1 + (x2 - x1) * f0
            sheet.line(zx, y1 - w / 2, zx, y1 + w / 2, L.HIDDEN)
            sheet.text(zx + 1, y1 + w / 2 + 1, f"T{dia}@{sp}", size=1.6, layer=L.REBAR)

    sheet.text(min(frame._lx.values()), max(frame._ny.values()) + 46,
               f"BEAM PLAN — {len(items)} beams — SCALE 1:{scale}", size=3.0)