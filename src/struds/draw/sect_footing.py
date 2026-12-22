"""Footing section: depth, mesh, punching perimeter, blinding, DPC."""
from __future__ import annotations

from dataclasses import dataclass

from struds.draw import layers as L
from struds.draw.sheet import Sheet


@dataclass(slots=True)
class FootingSection:
    mark: str
    length: int
    depth: int
    col_b: int
    cover: int
    mesh: tuple[str, int, int]


def draw(sheet: Sheet, sec: FootingSection, x: float, y: float, scale: int = 25) -> None:
    k = 1.0 / scale
    w, h = sec.length * k, sec.depth * k
    sheet.rect(x, y, w, h, L.OUTLINE, fill="#eeeeee")
    sheet.rect(x - 2, y - 4, w + 4, 4, L.HATCH, fill="#d8d8d8")   # blinding

    cw = sec.col_b * k
    sheet.rect(x + (w - cw) / 2, y + h, cw, 40 * k, L.OUTLINE, fill="#d0d0d0")
    sheet.text(x + w / 2, y + h + 42 * k, "COL STUB", size=2.0, ha="center")

    c = sec.cover * k
    bm, dia, sp = sec.mesh
    n = max(2, int(w / (sp * k)))
    for i in range(n):
        sheet.ax.add_patch(__import__("matplotlib").patches.Circle(
            (x + (i + 0.5) * w / n, y + c), dia * k / 2, color=L.REBAR.color, zorder=L.REBAR.aci))

    d_eff = sec.depth - sec.cover - 8
    sheet.line(x, y + h - d_eff * k, x + w, y + h - d_eff * k, L.CENTER)
    sheet.text(x + 2, y + h - d_eff * k + 1.5, "d", size=1.8, layer=L.CENTER)

    sheet.bar_bubble(x + w + 16, y + c + 4, bm, dia, sp)
    sheet.leader(x + w + 16, y + c + 4, x + w / 2, y + c)
    sheet.dim(x - 12, y, x - 12, y + h, offset=4, label=f"{sec.depth} dp")
    sheet.dim(x, y - 8, x + w, y - 8, offset=4, label=f"{sec.length}")
    sheet.text(x, y + h + 46 * k, sec.mark, size=2.6)