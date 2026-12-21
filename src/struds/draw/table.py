"""Schedule table primitive. Fixed header, zebra rows, footer totals."""
from __future__ import annotations

from dataclasses import dataclass

from struds.draw import layers as L
from struds.draw.sheet import Sheet

ROW_H = 7.0
HEAD_H = 9.0


@dataclass(slots=True)
class Col:
    key: str
    head: str
    width: float
    align: str = "left"


def draw(sheet: Sheet, x: float, y: float, cols: list[Col],
         rows: list[dict], footer: dict | None = None) -> float:
    """Draw top-down from y. Returns the bottom y."""
    total_w = sum(c.width for c in cols)
    top = y
    sheet.rect(x, y - HEAD_H, total_w, HEAD_H, L.TITLE, fill="#e8eaed")

    cx = x
    for c in cols:
        sheet.text(cx + 1.6, y - HEAD_H + 2.4, c.head, size=1.9, layer=L.TITLE)
        cx += c.width
    y -= HEAD_H

    for i, row in enumerate(rows):
        if i % 2:
            sheet.rect(x, y - ROW_H, total_w, ROW_H, L.HATCH, fill="#f6f7f8")
        cx = x
        for c in cols:
            val = str(row.get(c.key, ""))
            tx = cx + 1.6 if c.align == "left" else cx + c.width - 1.6
            sheet.text(tx, y - ROW_H + 2.2, val, size=1.8, ha=c.align)
            cx += c.width
        y -= ROW_H

    if footer:
        sheet.rect(x, y - ROW_H, total_w, ROW_H, L.TITLE, fill="#e8eaed")
        cx = x
        for c in cols:
            val = str(footer.get(c.key, ""))
            tx = cx + 1.6 if c.align == "left" else cx + c.width - 1.6
            sheet.text(tx, y - ROW_H + 2.2, val, size=1.8, ha=c.align)
            cx += c.width
        y -= ROW_H

    cx = x
    for c in cols[:-1]:
        cx += c.width
        sheet.line(cx, top, cx, y, L.DIM)
    sheet.line(x, y, x + total_w, y, L.TITLE)
    return y