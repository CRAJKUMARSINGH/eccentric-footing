"""Sheet canvas: frame, title block, bar bubbles, dimension chains, leader routing."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import ezdxf
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402

from struds.draw import layers as L  # noqa: E402

SIZES = {"A0": (1189, 841), "A1": (841, 594), "A2": (594, 420), "A3": (420, 297), "A4": (297, 210)}
MARGIN = 10.0
TB_W, TB_H = 180.0, 45.0
SCALE_TEXT = 2.5
BUBBLE_R = 4.5


@dataclass(slots=True)
class Meta:
    project: str
    title: str
    number: str
    rev: str
    scale: str
    discipline: str = "S"
    originator: str = "ST"
    status: str = "FOR REVIEW"
    drawn: str = ""
    checked: str = ""
    approved: str = ""


@dataclass(slots=True)
class Sheet:
    meta: Meta
    size: str = "A3"
    landscape: bool = True
    w: float = 0.0
    h: float = 0.0
    fig: object = None
    ax: object = None
    _leaders: list[tuple[float, float, float, float]] = field(default_factory=list)
    _bubbles: list[tuple[float, float, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        w, h = SIZES[self.size]
        if not self.landscape:
            w, h = h, w
        self.w, self.h = w, h
        self.fig = plt.figure(figsize=(w / 25.4, h / 25.4), dpi=300)
        self.ax = self.fig.add_axes((0, 0, 1, 1))
        self.ax.set_xlim(0, w)
        self.ax.set_ylim(0, h)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        self._frame()
        self._title_block()

    # ---------- primitives ----------
    def _line(self, x1, y1, x2, y2, layer: L.Layer) -> None:
        ls = (0, layer.dash) if layer.dash else "solid"
        self.ax.plot([x1, x2], [y1, y2], color=layer.color, lw=layer.lw,
                     linestyle=ls, solid_capstyle="butt", zorder=layer.aci)

    def line(self, x1, y1, x2, y2, layer: L.Layer = L.OUTLINE) -> None:
        self._line(x1, y1, x2, y2, layer)

    def rect(self, x, y, w, h, layer: L.Layer = L.OUTLINE, fill: str | None = None) -> None:
        self.ax.add_patch(Rectangle((x, y), w, h, fill=fill is not None,
                                    facecolor=fill or "none", edgecolor=layer.color,
                                    lw=layer.lw, zorder=layer.aci))

    def text(self, x, y, s, size=SCALE_TEXT, layer: L.Layer = L.TEXT,
             ha="left", va="bottom", rot=0) -> None:
        self.ax.text(x, y, s, fontsize=size, color=layer.color, ha=ha, va=va,
                     rotation=rot, zorder=layer.aci, family="DejaVu Sans")

    def dim(self, x1, y1, x2, y2, offset=8.0, label: str | None = None) -> None:
        """Aligned dimension with extension lines and ticks."""
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * offset, dx / ln * offset
        self._line(x1 + nx, y1 + ny, x2 + nx, y2 + ny, L.DIM)
        self._line(x1, y1, x1 + nx * 1.2, y1 + ny * 1.2, L.DIM)
        self._line(x2, y2, x2 + nx * 1.2, y2 + ny * 1.2, L.DIM)
        tick = 2.0
        for px, py in ((x1 + nx, y1 + ny), (x2 + nx, y2 + ny)):
            self._line(px - tick * 0.7, py - tick * 0.7, px + tick * 0.7, py + tick * 0.7, L.DIM)
        rot = math.degrees(math.atan2(dy, dx))
        if rot > 90 or rot < -90:
            rot += 180
        self.text((x1 + x2) / 2 + nx, (y1 + y2) / 2 + ny + 0.6,
                  label or f"{ln:.0f}", size=2.2, layer=L.DIM, ha="center", rot=rot)

    def bar_bubble(self, x, y, mark, dia, spacing, count=None) -> None:
        """One bubble, one leader. Caller must run _route() before save."""
        self.ax.add_patch(Circle((x, y), BUBBLE_R, fill=False, edgecolor=L.BUBBLE.color,
                                 lw=L.BUBBLE.lw, zorder=L.BUBBLE.aci))
        self.text(x, y + 1.1, mark, size=2.6, layer=L.BUBBLE, ha="center", va="center")
        sub = f"{count} nos" if count else f"@{spacing}"
        self.text(x, y - 1.6, f"T{dia} {sub}", size=1.9, layer=L.BUBBLE, ha="center", va="center")
        self._bubbles.append((x, y, BUBBLE_R))

    def leader(self, bx, by, tx, ty) -> None:
        """Leader from bubble edge to target, routed around other bubbles."""
        ang = math.atan2(ty - by, tx - bx)
        for _ in range(24):
            sx, sy = bx + math.cos(ang) * BUBBLE_R, by + math.sin(ang) * BUBBLE_R
            clash = any(
                math.dist((sx, sy), (cx, cy)) < r + 1.0 and math.dist((cx, cy), (bx, by)) > r
                for cx, cy, r in self._bubbles
            )
            if not clash:
                break
            ang += math.radians(15)
        self._line(sx, sy, tx, ty, L.BUBBLE)
        self.ax.add_patch(Circle((tx, ty), 0.7, color=L.BUBBLE.color, zorder=L.BUBBLE.aci))

    def hatch(self, x, y, w, h, spacing=3.0, angle=45.0) -> None:
        self.ax.add_patch(Rectangle((x, y), w, h, fill=False, hatch="///",
                                    edgecolor=L.HATCH.color, lw=0, zorder=L.HATCH.aci))

    # ---------- frame ----------
    def _frame(self) -> None:
        self.rect(MARGIN, MARGIN, self.w - 2 * MARGIN, self.h - 2 * MARGIN, L.OUTLINE)
        self.rect(MARGIN - 3, MARGIN - 3, self.w - 2 * MARGIN + 6, self.h - 2 * MARGIN + 6, L.OUTLINE)

    def _title_block(self) -> None:
        x, y = self.w - MARGIN - TB_W, MARGIN
        self.rect(x, y, TB_W, TB_H, L.TITLE)
        rows = [y + TB_H, y + TB_H * 0.62, y + TB_H * 0.30]
        for ry in rows:
            self._line(x, ry, x + TB_W, ry, L.TITLE)
        self._line(x + TB_W * 0.62, y, x + TB_W * 0.62, y + TB_H, L.TITLE)

        m = self.meta
        self.text(x + 3, y + TB_H - 7, m.project, size=4.2, layer=L.TITLE)
        self.text(x + 3, y + TB_H - 14, m.title, size=2.8, layer=L.TITLE)
        self.text(x + 3, y + TB_H * 0.62 - 6, f"DWG {m.number}", size=3.0, layer=L.TITLE)
        self.text(x + 3, y + TB_H * 0.62 - 12, f"REV {m.rev}", size=3.0, layer=L.TITLE)
        self.text(x + 3, y + 6, f"SCALE {m.scale}", size=2.6, layer=L.TITLE)
        self.text(x + TB_W * 0.66, y + 6, m.status, size=2.6, layer=L.TITLE)
        self.text(x + TB_W * 0.66, y + 13, f"DRN {m.drawn or '-'}", size=2.0, layer=L.TITLE)
        self.text(x + TB_W * 0.66, y + 18, f"CHK {m.checked or '-'}", size=2.0, layer=L.TITLE)
        self.text(x + TB_W * 0.66, y + 23, f"APP {m.approved or '-'}", size=2.0, layer=L.TITLE)

    def _north(self) -> None:
        cx, cy = self.w - MARGIN - 22, self.h - MARGIN - 22
        self.ax.add_patch(Circle((cx, cy), 8, fill=False, edgecolor=L.TEXT.color, lw=0.4))
        self.ax.annotate("", xy=(cx, cy + 7), xytext=(cx, cy - 7),
                         arrowprops=dict(arrowstyle="-|>", color=L.TEXT.color, lw=0.6))
        self.text(cx, cy + 8.5, "N", size=3.0, ha="center")

    # ---------- output ----------
    def save_pdf(self, path: Path) -> Path:
        self._north()
        path.parent.mkdir(parents=True, exist_ok=True)
        self.fig.savefig(path, format="pdf", dpi=600, facecolor="white")
        plt.close(self.fig)
        return path

    def save_dxf(self, path: Path) -> Path:
        doc = ezdxf.new("R2018", setup=True)
        for l in L.ALL:
            doc.layers.add(l.name, color=l.aci)
        path.parent.mkdir(parents=True, exist_ok=True)
        doc.saveas(path)
        return path