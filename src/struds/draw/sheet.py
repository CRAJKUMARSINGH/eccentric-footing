"""Sheet canvas: frame, title block, bar bubbles, dimension chains, leader routing."""
from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

import ezdxf
import matplotlib
from ezdxf import units
from ezdxf.enums import TextEntityAlignment

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pymupdf as fitz  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402
from matplotlib.transforms import Bbox  # noqa: E402

from struds.binder.page_layout import HEIGHT, WIDTH  # noqa: E402
from struds.binder.page_layout import MARGIN as PRINT_MARGIN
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
    _furniture: tuple = field(default_factory=tuple, init=False)
    _leaders: list[tuple[float, float, float, float]] = field(default_factory=list)
    _bubbles: list[tuple[float, float, float]] = field(default_factory=list)

    def __post_init__(self) -> None:
        w, h = SIZES[self.size]
        if not self.landscape:
            w, h = h, w
        self.w, self.h = w, h
        # Agg allocates a full raster canvas to measure bounds, even for vector PDFs.
        dpi = int(os.environ.get("STRUDS_DPI", "150"))
        self.fig = plt.figure(figsize=(w / 25.4, h / 25.4), dpi=dpi)
        self.ax = self.fig.add_axes((0, 0, 1, 1))
        self.ax.set_xlim(0, w)
        self.ax.set_ylim(0, h)
        self.ax.set_aspect("equal")
        self.ax.axis("off")
        self._frame()
        self._title_block()
        self._furniture = (*self.ax.lines, *self.ax.patches, *self.ax.texts)

    # ---------- primitives ----------
    def _line(self, x1, y1, x2, y2, layer: L.Layer) -> None:
        ls = (0, layer.dash) if layer.dash else "solid"
        self.ax.plot([x1, x2], [y1, y2], color=layer.color, lw=layer.lw,
                     linestyle=ls, solid_capstyle="butt", zorder=layer.aci, gid=layer.name)

    def line(self, x1, y1, x2, y2, layer: L.Layer = L.OUTLINE) -> None:
        self._line(x1, y1, x2, y2, layer)

    def rect(self, x, y, w, h, layer: L.Layer = L.OUTLINE, fill: str | None = None) -> None:
        self.ax.add_patch(Rectangle((x, y), w, h, fill=fill is not None,
                                    facecolor="white" if fill is not None else "none",
                                    edgecolor=layer.color,
                                    lw=layer.lw, zorder=layer.aci, gid=layer.name))

    def text(self, x, y, s, size=SCALE_TEXT, layer: L.Layer = L.TEXT,
             ha="left", va="bottom", rot=0) -> None:
        self.ax.text(x, y, s, fontsize=size, color=layer.color, ha=ha, va=va,
                     rotation=rot, zorder=layer.aci, family="DejaVu Sans", gid=layer.name)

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
                                 lw=L.BUBBLE.lw, zorder=L.BUBBLE.aci, gid=L.BUBBLE.name))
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
        self.ax.add_patch(Circle((tx, ty), 0.7, color=L.BUBBLE.color,
                                 zorder=L.BUBBLE.aci, gid=L.BUBBLE.name))

    def hatch(self, x, y, w, h, spacing=3.0, angle=45.0) -> None:
        self.ax.add_patch(Rectangle((x, y), w, h, fill=False, hatch="///",
                                    edgecolor=L.HATCH.color, lw=0,
                                    zorder=L.HATCH.aci, gid=L.HATCH.name))

    # ---------- frame ----------
    def _frame(self) -> None:
        self.rect(MARGIN, MARGIN, self.w - 2 * MARGIN, self.h - 2 * MARGIN, L.OUTLINE)
        self.rect(MARGIN - 3, MARGIN - 3, self.w - 2 * MARGIN + 6,
                  self.h - 2 * MARGIN + 6, L.OUTLINE)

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
        self.ax.add_patch(Circle((cx, cy), 8, fill=False, edgecolor=L.TEXT.color,
                                 lw=0.4, gid=L.TEXT.name))
        self.ax.annotate("", xy=(cx, cy + 7), xytext=(cx, cy - 7),
                         arrowprops=dict(arrowstyle="-|>", color=L.TEXT.color, lw=0.6))
        self.text(cx, cy + 8.5, "N", size=3.0, ha="center")

    # ---------- output ----------
    def save_pdf(self, path: Path) -> Path:
        """Fit the drawing and its annotations independently of the source frame."""
        try:
            for artist in self._furniture:
                artist.set_visible(False)
            artists = [artist for artist in (*self.ax.lines, *self.ax.patches, *self.ax.texts)
                       if artist.get_visible()]
            for artist in artists:
                artist.set_clip_on(False)
            self.fig.canvas.draw()
            renderer = self.fig.canvas.get_renderer()
            bounds = [artist.get_window_extent(renderer) for artist in artists]
            bounds = [box for box in bounds if all(math.isfinite(v) for v in box.extents)]
            with fitz.open() as result:
                page = result.new_page(width=WIDTH, height=HEIGHT)
                m = PRINT_MARGIN
                frame = fitz.Rect(m + .25, m + .25, WIDTH - m - .25, HEIGHT - m - .25)
                page.draw_rect(frame, width=.5)
                footer = frame.y1 - 30
                page.draw_line((frame.x0, footer), (frame.x1, footer), width=.5)
                if bounds:
                    crop = Bbox.union(bounds).padded(self.fig.dpi / 72 * 2)
                    crop = crop.transformed(self.fig.dpi_scale_trans.inverted())
                    source = BytesIO()
                    self.fig.savefig(source, format="pdf", bbox_inches=crop, pad_inches=0)
                    with fitz.open(stream=source.getvalue(), filetype="pdf") as drawing:
                        page.show_pdf_page(
                            fitz.Rect(frame.x0 + 1, frame.y0 + 1, frame.x1 - 1, footer - 1),
                            drawing, 0, keep_proportion=True)
                page.insert_text((frame.x0 + 5, footer + 12),
                                 f"{self.meta.project}  |  {self.meta.title}", fontsize=9,
                                 fontname="hebo")
                page.insert_text((frame.x0 + 5, footer + 24),
                                 f"{self.meta.number}  |  REV {self.meta.rev}  |  "
                                 f"{self.meta.status}  |  FIT TO PAGE",
                                 fontsize=7)
                path.parent.mkdir(parents=True, exist_ok=True)
                result.save(path, garbage=4, deflate=True)
        finally:
            plt.close(self.fig)
        return path

    def save_dxf(self, path: Path) -> Path:
        """Export the rendered sheet as editable CAD entities in paper millimetres."""
        if not any(text.get_text() == "N" for text in self.ax.texts):
            self._north()
        doc = ezdxf.new("R2018", setup=True, units=units.MM)
        for layer in L.ALL:
            doc.layers.add(layer.name, color=7, lineweight=round(layer.lw * 100))
        model = doc.modelspace()
        for line in self.ax.lines:
            points = list(zip(line.get_xdata(), line.get_ydata(), strict=False))
            attrs = {"layer": line.get_gid() or L.OUTLINE.name}
            if len(points) == 2:
                model.add_line(*points, dxfattribs=attrs)
            elif points:
                model.add_lwpolyline(points, dxfattribs=attrs)
        for patch in self.ax.patches:
            if isinstance(patch, Rectangle):
                x, y = patch.get_xy()
                w, h = patch.get_width(), patch.get_height()
                vertices = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
                layer = patch.get_gid() or L.OUTLINE.name
                model.add_lwpolyline(vertices, close=True, dxfattribs={"layer": layer})
                if patch.get_hatch():
                    hatch = model.add_hatch(dxfattribs={"layer": layer})
                    hatch.set_pattern_fill("ANSI31", scale=2)
                    hatch.paths.add_polyline_path(vertices, is_closed=True)
            elif isinstance(patch, Circle):
                model.add_circle(patch.center, patch.radius,
                                 dxfattribs={"layer": patch.get_gid() or L.REBAR.name})
        horizontal = {"center": "CENTER", "left": "LEFT", "right": "RIGHT"}
        vertical = {"center": "MIDDLE", "top": "TOP", "bottom": "BOTTOM"}
        for item in self.ax.texts:
            # The north arrow's Annotation has an empty label; its CAD lines
            # are emitted below so the arrow stays editable.
            if not item.get_text():
                continue
            ha = horizontal.get(item.get_ha(), "LEFT")
            va = vertical.get(item.get_va())
            alignment = TextEntityAlignment[f"{va}_{ha}" if va else ha]
            tx, ty = item.get_position()
            lines = item.get_text().splitlines()
            height = item.get_fontsize() * 25.4 / 72
            for index, text in enumerate(lines):
                model.add_text(text, dxfattribs={
                    "layer": item.get_gid() or L.TEXT.name,
                    "height": height, "rotation": item.get_rotation(),
                }).set_placement((tx, ty - index * height * 1.2), align=alignment)
        cx, cy = self.w - MARGIN - 22, self.h - MARGIN - 22
        arrow = {"layer": L.TEXT.name}
        model.add_line((cx, cy - 7), (cx, cy + 7), dxfattribs=arrow)
        model.add_lwpolyline([(cx-2, cy+4), (cx, cy+7), (cx+2, cy+4)], dxfattribs=arrow)
        path.parent.mkdir(parents=True, exist_ok=True)
        doc.saveas(path)
        return path
