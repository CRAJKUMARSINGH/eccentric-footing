"""Slab plan: panels, mesh both ways, lap zones, support references."""
from __future__ import annotations

from dataclasses import dataclass

from struds.draw import layers as L
from struds.draw.grid import GridFrame
from struds.draw.sheet import Sheet


@dataclass(slots=True)
class SlabPanel:
    mark: str
    corners: list[str]           # 4 grid refs, clockwise
    thick: int
    bottom_x: tuple[str, int, int]   # (bar mark, dia, spacing)
    bottom_y: tuple[str, int, int]
    top_x: tuple[str, int, int] | None
    top_y: tuple[str, int, int] | None
    supports: list[str]
    lap_axis: str = "x"


def draw(sheet: Sheet, frame: GridFrame, panels: list[SlabPanel], scale: int = 100) -> None:
    k = 1.0 / scale
    ox, oy, ex, ey = frame.extents

    for a, x in frame._lx.items():
        sheet.line(x, oy - 8, x, ey + 8, L.GRID)
    for n, y in frame._ny.items():
        sheet.line(ox - 8, y, ex + 8, y, L.GRID)

    bubbles: list[tuple[float, float]] = []
    for p in panels:
        if not p.corners:
            continue
        pts = [frame.xy(c) for c in p.corners]
        xs = [x for x, _ in pts]
        ys = [y for _, y in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        sheet.rect(x0, y0, x1 - x0, y1 - y0, L.OUTLINE)

        # hatch a lap band at mid-span on the lap axis
        if p.lap_axis == "x":
            mid = (x0 + x1) / 2
            sheet.hatch(mid - 4, y0, 8, y1 - y0, spacing=2.0)
        else:
            mid = (y0 + y1) / 2
            sheet.hatch(x0, mid - 4, x1 - x0, 8, spacing=2.0)

        sheet.text((x0 + x1) / 2, (y0 + y1) / 2 + 3, p.mark, size=3.0, ha="center")
        sheet.text((x0 + x1) / 2, (y0 + y1) / 2 - 3, f"{p.thick} THK", size=2.0, ha="center")

        # mesh callouts, each with its own bubble
        callouts = [p.bottom_x, p.bottom_y]
        if p.top_x:
            callouts.append(p.top_x)
        if p.top_y:
            callouts.append(p.top_y)
        for i, (bm, dia, sp) in enumerate(callouts):
            bx = x0 + 8 + i * 16
            by = y1 + 18
            sheet.bar_bubble(bx, by, bm, dia, sp)
            bubbles.append((bx, by))
            sheet.leader(bx, by, (x0 + x1) / 2, y0 + 2)

        for s in p.supports:
            sheet.text(x0 + 2, y0 - 4, f"on {s}", size=1.8, layer=L.DIM)

    sheet.text(ox, ey + 30, f"SLAB PLAN — {len(panels)} panels — SCALE 1:{scale}", size=3.0)