"""1:5 beam-column junction: anchorage, development length, chairs, spacers."""
from __future__ import annotations

from dataclasses import dataclass

from struds.draw import layers as L
from struds.draw.sheet import Sheet


@dataclass(slots=True)
class JunctionDetail:
    col_mark: str
    beam_mark: str
    col_b: int
    col_d: int
    beam_d: int
    cover: int
    ld: int
    bar_dia: int
    chair_mark: str


def draw(sheet: Sheet, d: JunctionDetail, x: float, y: float, scale: int = 5) -> None:
    k = 1.0 / scale
    cb, cd = d.col_b * k, d.col_d * k
    sheet.rect(x, y, cb, cd * 2, L.OUTLINE, fill="#f4f4f4")

    # beam stub off the right face
    bd = d.beam_d * k
    sheet.rect(x + cb, y + cd * 1.2, bd * 1.6, bd, L.OUTLINE, fill="#f4f4f4")

    # top bars anchored into the column with a hook
    c = d.cover * k
    ytop = y + cd * 1.2 + bd - c
    sheet.line(x + cb + bd * 1.6 - c, ytop, x + cb / 2, ytop, L.REBAR)
    sheet.line(x + cb / 2, ytop, x + cb / 2, ytop - 20 * d.bar_dia * k, L.REBAR)

    # development length dimension
    sheet.dim(x + cb / 2, ytop + 8, x + cb + bd * 1.6 - c, ytop + 8, offset=6, label=f"Ld={d.ld}")

    # chairs / spacers
    sheet.rect(x + cb + 8, y + cd * 1.2 + 3, 6, 6, L.BUBBLE)
    sheet.text(x + cb + 16, y + cd * 1.2 + 4, f"chair {d.chair_mark}", size=2.0, layer=L.BUBBLE)

    sheet.dim(x - 10, y, x - 10, y + cd * 2, offset=5, label=f"{d.col_d}")
    sheet.text(x, y + cd * 2 + 10,
               f"JUNCTION {d.beam_mark} / {d.col_mark} — 1:{scale} — cover {d.cover}", size=2.6)