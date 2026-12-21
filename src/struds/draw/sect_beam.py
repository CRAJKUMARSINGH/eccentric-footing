"""Beam section: bars, stirrup, cover, anchorage."""
from __future__ import annotations

from dataclasses import dataclass

from struds.draw import layers as L
from struds.draw.sheet import Sheet


@dataclass(slots=True)
class BeamSection:
    mark: str
    b: int
    d: int
    cover: int
    top: tuple[str, int, int]
    bottom: tuple[str, int, int]
    stirrup: tuple[str, int, int]


def draw(sheet: Sheet, sec: BeamSection, x: float, y: float, scale: int = 20) -> None:
    k = 1.0 / scale
    w, h = sec.b * k, sec.d * k
    sheet.rect(x, y, w, h, L.OUTLINE, fill="#eeeeee")
    c = sec.cover * k
    sheet.rect(x + c, y + c, w - 2 * c, h - 2 * c, L.REBAR)
    sheet.rect(x + c, y + c, w - 2 * c, h - 2 * c, L.HIDDEN)

    def row(spec, yy):
        bm, dia, n = spec
        for i in range(n):
            bx = x + c + (w - 2 * c) * ((i + 0.5) / n)
            sheet.ax.add_patch(__import__("matplotlib").patches.Circle(
                (bx, yy), dia * k / 2, color=L.REBAR.color, zorder=L.REBAR.aci))

    row(sec.bottom, y + c)
    row(sec.top, y + h - c)

    bx0 = x + w + 20
    sheet.bar_bubble(bx0, y + h - 10, *sec.top[:2], sec.top[2])
    sheet.leader(bx0, y + h - 10, x + w, y + h - c)
    sheet.bar_bubble(bx0, y + 10, *sec.bottom[:2], sec.bottom[2])
    sheet.leader(bx0, y + 10, x + w, y + c)
    sm, sd, ss = sec.stirrup
    sheet.bar_bubble(bx0, y + h / 2, sm, sd, ss)
    sheet.leader(bx0, y + h / 2, x + w / 2, y)

    sheet.dim(x - 10, y, x - 10, y + h, offset=5)
    sheet.dim(x, y - 8, x + w, y - 8, offset=5)
    sheet.text(x, y + h + 8, f"{sec.mark}  {sec.b}x{sec.d}", size=2.6)