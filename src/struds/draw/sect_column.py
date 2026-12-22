"""Column section with real bar geometry."""
from __future__ import annotations

from dataclasses import dataclass

from struds.draw import layers as L
from struds.draw.sheet import Sheet


@dataclass(slots=True)
class ColumnSection:
    mark: str
    b: int
    d: int
    cover: int
    bars: list[tuple[str, int, int]]     # (mark, dia, count) per face
    ties: tuple[str, int, int]           # (mark, dia, spacing)


def draw(sheet: Sheet, sec: ColumnSection, x: float, y: float, scale: int = 20) -> None:
    k = 1.0 / scale
    w, h = sec.b * k, sec.d * k
    sheet.rect(x, y, w, h, L.OUTLINE, fill="#eeeeee")

    c = sec.cover * k
    sheet.rect(x + c, y + c, w - 2 * c, h - 2 * c, L.HIDDEN)

    # tie
    sheet.rect(x + c, y + c, w - 2 * c, h - 2 * c, L.REBAR)

    # bars: distributed on all four faces
    for i, (_bm, dia, n) in enumerate(sec.bars):
        r = dia * k / 2
        if i % 2 == 0:
            for j in range(n):
                bx = x + c + (w - 2 * c) * (j / max(n - 1, 1))
                by = y + c if i == 0 else y + h - c
                sheet.ax.add_patch(__import__("matplotlib").patches.Circle(
                    (bx, by), r, color=L.REBAR.color, zorder=L.REBAR.aci))
        else:
            for j in range(n):
                by = y + c + (h - 2 * c) * (j / max(n - 1, 1))
                bx = x + c if i == 1 else x + w - c
                sheet.ax.add_patch(__import__("matplotlib").patches.Circle(
                    (bx, by), r, color=L.REBAR.color, zorder=L.REBAR.aci))

    # bubbles to the right
    bx0 = x + w + 18
    for i, (bm, dia, n) in enumerate(sec.bars):
        by = y + h - 8 - i * 16
        sheet.bar_bubble(bx0, by, bm, dia, 0, n)
        sheet.leader(bx0, by, x + w, y + h / 2)

    tie_mark, tie_dia, tie_sp = sec.ties
    sheet.bar_bubble(bx0, y + 6, tie_mark, tie_dia, tie_sp)
    sheet.leader(bx0, y + 6, x + w / 2, y)

    sheet.dim(x, y - 10, x + w, y - 10, offset=6)
    sheet.dim(x - 10, y, x - 10, y + h, offset=6)
    sheet.dim(x, y, x + c, y, offset=3, label=f"c={sec.cover}")
    sheet.text(x, y + h + 6, f"{sec.mark}  {sec.b}x{sec.d}", size=2.6)