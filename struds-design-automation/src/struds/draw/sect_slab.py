"""Slab section: thickness, mesh, cover, crank."""
from __future__ import annotations

from dataclasses import dataclass

from struds.draw import layers as L
from struds.draw.sheet import Sheet


@dataclass(slots=True)
class SlabSection:
    mark: str
    thick: int
    cover: int
    span: int
    bottom: tuple[str, int, int]
    top: tuple[str, int, int] | None


def draw(sheet: Sheet, sec: SlabSection, x: float, y: float, scale: int = 20) -> None:
    k = 1.0 / scale
    w, t = sec.span * k, sec.thick * k
    sheet.rect(x, y, w, t, L.OUTLINE, fill="#eeeeee")
    c = sec.cover * k

    def bars(spec, yy):
        bm, dia, sp = spec
        n = max(2, int(w / (sp * k)))
        for i in range(n):
            bx = x + (i + 0.5) * w / n
            sheet.ax.add_patch(__import__("matplotlib").patches.Circle(
                (bx, yy), dia * k / 2, color=L.REBAR.color, zorder=L.REBAR.aci))

    bars(sec.bottom, y + c)
    if sec.top:
        bars(sec.top, y + t - c)

    bx0 = x + w + 20
    sheet.bar_bubble(bx0, y + t + 10, *sec.bottom[:2], sec.bottom[2])
    sheet.leader(bx0, y + t + 10, x + w / 2, y + c)
    if sec.top:
        sheet.bar_bubble(bx0, y - 10, *sec.top[:2], sec.top[2])
        sheet.leader(bx0, y - 10, x + w / 2, y + t - c)

    sheet.dim(x - 12, y, x - 12, y + t, offset=5, label=f"{sec.thick} thk")
    sheet.dim(x, y - 6, x + w, y - 6, offset=5)
    sheet.text(x, y + t + 22, sec.mark, size=2.6)