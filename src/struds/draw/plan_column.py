"""Column plan: grid, columns, marks, dimension chains, bar bubbles."""
from __future__ import annotations

from dataclasses import dataclass

from struds.draw import layers as L
from struds.draw.grid import GridFrame
from struds.draw.sheet import Sheet


@dataclass(slots=True)
class ColumnPlanItem:
    mark: str
    grid: str
    b: int
    d: int
    main_bars: str
    ties: str
    bar_marks: list[tuple[str, int, int]]   # (mark, dia, count)


def draw(sheet: Sheet, frame: GridFrame, items: list[ColumnPlanItem], scale: int = 100) -> None:
    """Render at true scale. Sheet units are mm; plan units are mm/scale."""
    k = 1.0 / scale
    ox, oy, ex, ey = frame.extents

    for _a, x in frame._lx.items():
        sheet.line(x, oy - 10, x, ey + 10, L.GRID)
    for _n, y in frame._ny.items():
        sheet.line(ox - 10, y, ex + 10, y, L.GRID)
    for label, bx, by, rot in frame.bubble_positions():
        sheet.ax.add_patch(__import__("matplotlib").patches.Circle(
            (bx, by), 4.0, fill=False, edgecolor=L.GRID.color, lw=L.GRID.lw, zorder=L.GRID.aci))
        sheet.text(bx, by, label, size=2.6, layer=L.GRID, ha="center", va="center", rot=rot)

    bubble_y = ey + 46
    for item in items:
        cx, cy = frame.xy(item.grid)
        w, h = item.b * k, item.d * k
        sheet.rect(cx - w / 2, cy - h / 2, w, h, L.OUTLINE, fill="#d8d8d8")
        sheet.line(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, L.CENTER)
        sheet.line(cx - w / 2, cy + h / 2, cx + w / 2, cy - h / 2, L.CENTER)
        sheet.text(cx, cy - h / 2 - 3.5, item.mark, size=2.4, ha="center", va="top")
        sheet.text(cx, cy + h / 2 + 2.2, f"{item.b}x{item.d}", size=2.0, ha="center")

        # bar bubbles in a column above the plan, one leader each
        for i, (bm, dia, cnt) in enumerate(item.bar_marks):
            bx = cx - (len(item.bar_marks) - 1) * 7 + i * 14
            sheet.bar_bubble(bx, bubble_y, bm, dia, 0, cnt)
            sheet.leader(bx, bubble_y, cx, cy + h / 2)

        # ties note
        sheet.text(cx, cy - h / 2 - 8, item.ties, size=1.9, ha="center", va="top", layer=L.REBAR)

    # dimension chains along the bottom and left
    for a, x in list(frame._lx.items())[:-1]:
        nx = frame._lx[frame.letters[frame.letters.index(a) + 1]]
        sheet.dim(x, oy - 10, nx, oy - 10, offset=14)
    for n, y in list(frame._ny.items())[:-1]:
        ny = frame._ny[frame.numbers[frame.numbers.index(n) + 1]]
        sheet.dim(ox - 10, y, ox - 10, ny, offset=14)

    sheet.text(ox, ey + 62, f"COLUMN PLAN — {len(items)} cols — SCALE 1:{scale}", size=3.0)