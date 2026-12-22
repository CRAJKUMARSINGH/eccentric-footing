"""Footing plan: plan size, mesh, stub, cover."""
from __future__ import annotations

from dataclasses import dataclass

from struds.draw import layers as L
from struds.draw.grid import GridFrame
from struds.draw.sheet import Sheet


@dataclass(slots=True)
class FootingPlanItem:
    mark: str
    grid: str
    length: int
    w: int
    col_b: int
    col_d: int
    cover: int
    mesh_x: tuple[str, int, int]
    mesh_y: tuple[str, int, int]


def draw(sheet: Sheet, frame: GridFrame, items: list[FootingPlanItem], scale: int = 50) -> None:
    k = 1.0 / scale
    for it in items:
        cx, cy = frame.xy(it.grid)
        w, h = it.l * k, it.w * k
        sheet.rect(cx - w / 2, cy - h / 2, w, h, L.OUTLINE, fill="#f2f2f2")
        cw, ch = it.col_b * k, it.col_d * k
        sheet.rect(cx - cw / 2, cy - ch / 2, cw, ch, L.OUTLINE, fill="#d0d0d0")
        sheet.text(cx, cy - h / 2 - 4, it.mark, size=2.6, ha="center", va="top")

        # mesh indication
        sp = 6.0
        xx = cx - w / 2 + 4
        while xx < cx + w / 2 - 2:
            sheet.line(xx, cy - h / 2 + 2, xx, cy + h / 2 - 2, L.REBAR)
            xx += sp
        yy = cy - h / 2 + 4
        while yy < cy + h / 2 - 2:
            sheet.line(cx - w / 2 + 2, yy, cx + w / 2 - 2, yy, L.REBAR)
            yy += sp

        sheet.bar_bubble(cx + w / 2 + 14, cy + 10, *it.mesh_x[:2], it.mesh_x[2])
        sheet.leader(cx + w / 2 + 14, cy + 10, cx + w / 2 - 3, cy)
        sheet.bar_bubble(cx + w / 2 + 14, cy - 10, *it.mesh_y[:2], it.mesh_y[2])
        sheet.leader(cx + w / 2 + 14, cy - 10, cx, cy - h / 2 + 3)

        sheet.dim(cx - w / 2, cy - h / 2 - 12, cx + w / 2, cy - h / 2 - 12,
                  offset=4, label=f"{it.l}")
        sheet.dim(cx - w / 2 - 12, cy - h / 2, cx - w / 2 - 12, cy + h / 2,
                  offset=4, label=f"{it.w}")
        sheet.text(cx + 2, cy + 2, f"c={it.cover}", size=1.8, layer=L.DIM)

    sheet.text(min(frame._lx.values()), max(frame._ny.values()) + 34,
               f"FOOTING PLAN — {len(items)} — SCALE 1:{scale}", size=3.0)