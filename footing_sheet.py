#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A4 issued-detail sheets for eccentric footings (STRUDWIN drafting gap cover).

STRUDWIN's footing drawings assume concentric pads: the column sits central,
projections are equal on every side and no founding/ground-level information
is synchronised with the pad depth.  RAJAT VILLA pads are boundary-constrained
eccentric pads (cover-only projection on the boundary side, unequal inner
projections), so STRUDWIN's plan/section views are wrong for the boundary
groups.  This module is the permanent drafting augmentation: for every issued
footing record it renders ONE A4 landscape sheet carrying

* PLAN — pad outline, eccentric column outline, all four face projections
  dimensioned (boundary sides flagged ``COVER``), mesh bar marks both ways,
  strap stubs for strap-arrangement groups;
* SECTION X-X and SECTION Y-Y — cuts through the column along each axis,
  showing the true eccentric column position inside the pad, depth ``D``,
  bottom mesh band, cross-bar dots and cover;
* ELEVATION — pad, ground level, founding depth ``Df``, column stub and soil
  hatch, with ``D`` and ``Df`` dimensioned;
* notes strip — pad/column schedule line, both mesh callouts, strap line and
  the design-status stamp;
* title strip and title block — project, drawing number, true drawn scale,
  date, status.

Sheet contract (verified on every write, DXF and PDF alike):

* page = A4 landscape (297 x 210 mm);
* drawing content lies strictly inside the 15 mm margin frame
  (x in [15, 282], y in [15, 195] mm) within a 0.05 mm tolerance;
* each sheet holds exactly one footing — never a shared sheet;
* a record that is ``infeasible`` or not ``ok_all`` yields NO sheet.

Layout arithmetic lives once here and feeds both backends (an ezdxf
paper-millimetre modelspace and a reportlab canvas), so the DXF and the PDF
are geometrically identical.  A backend-agnostic recorder tracks the extents
of every primitive drawn — text extents included, conservatively — and any
primitive that escapes the margin frame aborts the write with
:class:`SheetLayoutError` before a file reaches disk.
"""
from __future__ import annotations
import math
from collections.abc import Mapping as _Mapping  # runtime isinstance checks
from datetime import date as _date
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - typing only
    from collections.abc import Mapping

from footing_drafting import (  # single source for sides/specs/basis values
    COVER_MM, DF_MM, MissingDesignFieldError, _bar_spec, _boundary_sides,
    grid_node,
)
from struds_session import atomic_saveas

# ---------------------------------------------------------------------------
# Sheet contract constants (paper millimetres, A4 landscape)
# ---------------------------------------------------------------------------
PAGE_W_MM: float = 297.0
PAGE_H_MM: float = 210.0
MARGIN_MM: float = 15.0
FRAME_TOL_MM: float = 0.05
TB_H_MM: float = 8.0          # title-block strip inside the frame bottom
PANEL_PAD_MM: float = 3.0     # breathing room inside each drawing panel
T_PAD_MM: float = 11.0         # content inset inside a panel so pad-edge
                               # dimension ticks/labels always stay in-frame
NOTES_H_MM: float = 26.0      # left-column notes strip height

FRAME_X0, FRAME_X1 = MARGIN_MM, PAGE_W_MM - MARGIN_MM
FRAME_Y0, FRAME_Y1 = MARGIN_MM, PAGE_H_MM - MARGIN_MM
TITLE_H_MM = 8.0
TITLE_Y0 = FRAME_Y1 - TITLE_H_MM
MAIN_Y1 = TITLE_Y0 - 2.0
MAIN_Y0 = FRAME_Y0 + TB_H_MM

P_PLAN = (FRAME_X0, MAIN_Y0 + NOTES_H_MM, FRAME_X0 + 133.0, MAIN_Y1)
P_NOTES = (FRAME_X0, MAIN_Y0, FRAME_X0 + 133.0, MAIN_Y0 + NOTES_H_MM)
_RIGHT_X0 = FRAME_X0 + 137.0
_RIGHT_W = FRAME_X1 - _RIGHT_X0


def _stacked_panels(x0, w, y0, y1, n, gap=3.0):
    h = (y1 - y0 - gap * (n - 1)) / n
    return [(x0, y1 - (k + 1) * h - k * gap, x0 + w, y1 - k * (h + gap))
            for k in range(n)]


P_SEC_X, P_SEC_Y, P_ELEV = _stacked_panels(
    _RIGHT_X0, _RIGHT_W, MAIN_Y0, MAIN_Y1, 3)

DXF_VERSION = "R2010"
LAYERS = {
    "SHEET-FRAME": 7,
    "FOOT-PAD": 3,
    "FOOT-COL": 5,
    "FOOT-STRAP": 7,
    "SOIL": 8,
    "DIMS": 2,
    "NOTES": 2,
    "TITLE": 7,
}
TH_TITLE = 3.2   # mm text heights
TH_LABEL = 2.4
TH_DIM = 2.0
TH_NOTE = 1.9
PT_PER_MM = 72.0 / 25.4


class SheetLayoutError(Exception):
    """A primitive escaped the 15 mm margin frame — sheet aborted."""

    def __init__(self, violations: list[str]):
        self.violations = violations
        super().__init__("A4 footing sheet violates the 15 mm margin frame: "
                         + "; ".join(violations))


# ---------------------------------------------------------------------------
# Text metrics — ONE model for the writer and the on-disk re-check
# ---------------------------------------------------------------------------
_TEXT_FONT = None
_TEXT_FONT_READY = False


def _text_width(s: str, h: float) -> float:
    """Rendered text width in paper mm for a ``txt``-style DXF string.

    Uses the very same font metric that :func:`ezdxf.bbox.extents` applies to
    the written DXF (the ``txt`` STANDARD style), so the in-process recorder
    and :func:`verify_sheet_file` agree to the last decimal instead of the old
    hand-guessed glyph factor, which under-measured wide capitals and let a
    sheet pass the recorder only to fail on re-open.  ``text_width`` scales
    linearly with ``h``, so a unit-height font is cached and multiplied.
    Falls back to a monospace estimate when ezdxf (or its font backend) is
    absent — a path on which no DXF is written, so nothing re-checks it.
    """
    global _TEXT_FONT, _TEXT_FONT_READY
    text = str(s)
    if not _TEXT_FONT_READY:
        _TEXT_FONT_READY = True
        try:
            from ezdxf.fonts import fonts
            _TEXT_FONT = fonts.make_font("txt", 1.0, 1.0)
        except Exception:  # noqa: BLE001 - font metric backend is optional
            _TEXT_FONT = None
    if _TEXT_FONT is not None:
        try:
            return _TEXT_FONT.text_width(text) * h
        except Exception:  # noqa: BLE001 - never let a metric abort a sheet
            pass
    return 0.62 * h * len(text)


# ---------------------------------------------------------------------------
# Extents-tracking drawing core shared by both backends
# ---------------------------------------------------------------------------
class _SheetDraw:
    """Records extents for every primitive before dispatching to a backend."""

    def __init__(self, backend):
        self.be = backend
        self.min_x = self.min_y = math.inf
        self.max_x = self.max_y = -math.inf
        self.violations: list[str] = []

    def _touch(self, x0: float, y0: float, x1: float, y1: float,
               label: str) -> None:
        self.min_x, self.max_x = min(self.min_x, x0), max(self.max_x, x1)
        self.min_y, self.max_y = min(self.min_y, y0), max(self.max_y, y1)
        if (x0 < FRAME_X0 - FRAME_TOL_MM or x1 > FRAME_X1 + FRAME_TOL_MM
                or y0 < FRAME_Y0 - FRAME_TOL_MM or y1 > FRAME_Y1 + FRAME_TOL_MM):
            self.violations.append(
                f"{label}: [{x0:.2f},{y0:.2f}]-[{x1:.2f},{y1:.2f}] mm")

    def line(self, a, b, layer: str, width: float = 0.25) -> None:
        self.be.line(a, b, layer, width)
        self._touch(min(a[0], b[0]), min(a[1], b[1]),
                    max(a[0], b[0]), max(a[1], b[1]), f"line@{layer}")

    def poly(self, pts, layer: str, width: float = 0.35) -> None:
        self.be.poly(pts, layer, width)
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        self._touch(min(xs), min(ys), max(xs), max(ys), f"poly@{layer}")

    def circle(self, c, r: float, layer: str, width: float = 0.18) -> None:
        self.be.circle(c, r, layer, width)
        self._touch(c[0] - r, c[1] - r, c[0] + r, c[1] + r, "circle@" + layer)

    def text(self, s: str, x: float, y: float, h: float, layer: str,
             rotation: float = 0.0) -> None:
        s = str(s)
        self.be.text(s, x, y, h, layer, rotation)
        w = _text_width(s, h)          # same metric the DXF re-check applies
        dx, dy = (w, h) if abs(rotation) < 45.0 else (h, w)
        self._touch(x, y, x + dx, y + dy, f"text '{s[:24]}'")

    def dim_h(self, x0: float, x1: float, y: float, label: str,
              layer: str = "DIMS") -> None:
        t = 1.4
        self.line((x0, y), (x1, y), layer, 0.18)
        self.line((x0 - t, y + t), (x0 + t, y - t), layer, 0.18)
        self.line((x1 - t, y + t), (x1 + t, y - t), layer, 0.18)
        self.text(label, (x0 + x1) / 2.0 - _text_width(label, TH_DIM) / 2.0,
                  y + t + 0.4, TH_DIM, layer)

    def dim_v(self, y0: float, y1: float, x: float, label: str,
              layer: str = "DIMS") -> None:
        t = 1.4
        self.line((x, y0), (x, y1), layer, 0.18)
        self.line((x - t, y0 + t), (x + t, y0 - t), layer, 0.18)
        self.line((x - t, y1 + t), (x + t, y1 - t), layer, 0.18)
        self.text(label, x - t - 0.4,
                  (y0 + y1) / 2.0 + _text_width(label, TH_DIM) / 2.0,
                  TH_DIM, layer, rotation=90.0)

    def verify(self) -> None:
        if self.violations:
            raise SheetLayoutError(self.violations[:12])
        if not (math.isfinite(self.min_x) and self.min_x >= -FRAME_TOL_MM
                and self.max_x <= PAGE_W_MM + FRAME_TOL_MM
                and self.min_y >= -FRAME_TOL_MM
                and self.max_y <= PAGE_H_MM + FRAME_TOL_MM):
            raise SheetLayoutError([
                f"page extents escaped A4: "
                f"[{self.min_x:.1f},{self.min_y:.1f}]-"
                f"[{self.max_x:.1f},{self.max_y:.1f}] mm"])


# ---------------------------------------------------------------------------
# Backends — each is constructed against its final (staged) file path
# ---------------------------------------------------------------------------
class _DxfBackend:
    def __init__(self, path: Path):
        import ezdxf
        from ezdxf import units
        self.path = path
        self.doc = ezdxf.new(DXF_VERSION, setup=True)
        self.doc.units = units.MM
        for name, color in LAYERS.items():
            if name not in self.doc.layers:
                self.doc.layers.new(name, dxfattribs={"color": color})
        self.msp = self.doc.modelspace()

    def line(self, a, b, layer, width):
        self.msp.add_line(a, b, dxfattribs={"layer": layer})

    def poly(self, pts, layer, width):
        self.msp.add_lwpolyline(pts, close=True,
                                dxfattribs={"layer": layer})

    def circle(self, c, r, layer, width):
        self.msp.add_circle(c, r, dxfattribs={"layer": layer})

    def text(self, s, x, y, h, layer, rotation):
        self.msp.add_text(s, height=h, dxfattribs={
            "insert": (x, y), "layer": layer, "rotation": rotation})

    def save(self) -> None:
        if self.doc.audit().errors:
            raise ValueError(f"Sheet DXF failed audit: {self.path}")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_saveas(self.doc, self.path)


class _PdfBackend:
    """One-page A4-landscape reportlab canvas; inputs are paper millimetres."""

    def __init__(self, path: Path):
        from reportlab.pdfgen import canvas as _canvas
        self.path = path
        self.cv = _canvas.Canvas(
            str(path), pagesize=(PAGE_W_MM * PT_PER_MM, PAGE_H_MM * PT_PER_MM))

    @staticmethod
    def _p(v: float) -> float:
        return v * PT_PER_MM

    def _s(self, width: float) -> None:
        self.cv.setLineWidth(width * PT_PER_MM)
        self.cv.setStrokeGray(0)

    def line(self, a, b, layer, width):
        self._s(width)
        self.cv.line(self._p(a[0]), self._p(a[1]),
                     self._p(b[0]), self._p(b[1]))

    def poly(self, pts, layer, width):
        self._s(width)
        p = self.cv.beginPath()
        p.moveTo(self._p(pts[0][0]), self._p(pts[0][1]))
        for x, y in pts[1:]:
            p.lineTo(self._p(x), self._p(y))
        p.close()
        self.cv.drawPath(p, stroke=1, fill=0)

    def circle(self, c, r, layer, width):
        self._s(width)
        self.cv.circle(self._p(c[0]), self._p(c[1]), self._p(r),
                       stroke=1, fill=0)

    def text(self, s, x, y, h, layer, rotation):
        self.cv.setFont("Helvetica", h * PT_PER_MM)
        self.cv.saveState()
        self.cv.translate(self._p(x), self._p(y))
        if rotation:
            self.cv.rotate(rotation)
        self.cv.drawString(0, 0, s)
        self.cv.restoreState()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.cv.setTitle(self.path.stem)
        self.cv.showPage()
        self.cv.save()


# ---------------------------------------------------------------------------
# Record -> local plan geometry (single consumer of the design record schema)
# ---------------------------------------------------------------------------
def _mm(rec: Mapping, key: str) -> float:
    return float(rec[key]) * 1000.0


def _column_offset_mm(rec: Mapping):
    """Column-centre offset relative to the PAD centre, plus boundary sides.

    Mirrors ``footing_drafting._pad_centre_mm`` inverted: the pad is shifted
    inward from the node by (xp, yp) toward the open side, so relative to the
    pad the column sits at (+/-xp, +/-yp) with the same side rules — an ``x1``
    boundary means the pad moved −xp, placing the column at +xp.
    """
    i, j = grid_node(str(rec["name"]))
    sides = _boundary_sides(i, j, str(rec["pos"]))
    dx = _mm(rec, "xp") * (1.0 if "x1" in sides else -1.0)
    dy = _mm(rec, "yp") * (1.0 if "y1" in sides else -1.0)
    return dx, dy, sides


def _panel_transform(panel, content_w: float, content_h: float,
                     origin_x: float, origin_y: float):
    """Uniform model-mm -> paper-mm transform centred in the panel."""
    px0, py0, px1, py1 = panel
    avail_w = px1 - px0 - 2 * T_PAD_MM
    avail_h = py1 - py0 - 2 * T_PAD_MM
    s = min(avail_w / max(content_w, 1e-6), avail_h / max(content_h, 1e-6))
    cx = (px0 + px1) / 2.0 - s * origin_x
    cy = (py0 + py1) / 2.0 - s * origin_y
    return s, (lambda x, y: (cx + s * x, cy + s * y))


def _panel_title(d: _SheetDraw, panel, title: str) -> None:
    d.text(title, panel[0] + 1.0, panel[3] - 4.2, TH_LABEL, "TITLE")


# ---------------------------------------------------------------------------
# Panel painters
# ---------------------------------------------------------------------------
def _draw_frame(d: _SheetDraw, rec, status: str, scale_note: str) -> None:
    d.poly([(FRAME_X0, FRAME_Y0), (FRAME_X1, FRAME_Y0),
            (FRAME_X1, FRAME_Y1), (FRAME_X0, FRAME_Y1)], "SHEET-FRAME", 0.5)
    name = str(rec["name"])
    pos = str(rec.get("pos", ""))
    arr = str(rec.get("arrangement", ""))
    d.text(f"{name} — ECCENTRIC FOOTING DETAIL — {pos}"
           + (f" — {arr}" if arr else ""),
           FRAME_X0 + 2.0, TITLE_Y0 + 2.2, TH_TITLE, "TITLE")
    d.text(status, FRAME_X1 - _text_width(status, TH_TITLE) - 2.0,
           TITLE_Y0 + 2.2, TH_TITLE, "TITLE")
    y = FRAME_Y0 + 2.2
    cells = [
        ("PROJECT", "design-projects/rajat-villa/input"),
        ("DRG NO", f"{name}-S1"),
        ("SCALE", scale_note),
        ("DATE", _date.today().isoformat()),
        ("STATUS", f"{status} — PRELIM / NOT FOR CONSTRUCTION"),
    ]
    x = FRAME_X0 + 2.0
    for k, v in cells:
        label = f"{k}: {v}"
        d.text(label, x, y, TH_NOTE, "TITLE")
        x += _text_width(label, TH_NOTE) + 6.0


def _draw_plan(d: _SheetDraw, rec) -> None:
    L, B = _mm(rec, "L"), _mm(rec, "B")
    l, b = _mm(rec, "l"), _mm(rec, "b")
    dx, dy, sides = _column_offset_mm(rec)

    # Strap stubs reach out past the pad; collect them in model millimetres
    # first so the plan transform can fit the WHOLE plan (pad + stubs) inside
    # the panel.  A pad-only fit pushed the stub and its S<idx> label off the
    # top of the A4 margin frame.
    straps: list[tuple[int, list[tuple[float, float]]]] = []
    for idx, strap in enumerate(rec.get("straps") or [], start=1):
        if not isinstance(strap, _Mapping):
            continue
        axis = str(strap.get("dir", strap.get("axis", ""))).lower()
        span = float(strap.get("span", 0.0) or 0.0) * 1000.0
        reach = min(span / 4.0, L / 3.0) if span else L / 3.0
        wdt = 250.0
        if "x" in axis:
            pts = [(L / 2, -wdt / 2), (L / 2 + reach, -wdt / 2),
                   (L / 2 + reach, wdt / 2), (L / 2, wdt / 2)]
        else:
            pts = [(-wdt / 2, B / 2), (-wdt / 2, B / 2 + reach),
                   (wdt / 2, B / 2 + reach), (wdt / 2, B / 2)]
        straps.append((idx, pts))

    # Bounds must cover everything the transform will draw: pad, column
    # offset, strap stubs AND the dimension leaders, which reach 60 model-mm
    # past the pad faces (``T(-L/2 - 60, ...)`` / ``T(..., -B/2 - 60)``).
    # A pad+strap-only fit pushed those leader lines through the margin.
    xs, ys = [-L / 2 - 60.0, L / 2], [-B / 2 - 60.0, B / 2]
    xs += [dx - l / 2, dx + l / 2]
    ys += [dy - b / 2, dy + b / 2]
    for _idx, pts in straps:
        xs += [p[0] for p in pts]
        ys += [p[1] for p in pts]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    _s, T = _panel_transform(P_PLAN, maxx - minx, maxy - miny,
                             (minx + maxx) / 2.0, (miny + maxy) / 2.0)

    d.poly([T(-L / 2, -B / 2), T(L / 2, -B / 2),
            T(L / 2, B / 2), T(-L / 2, B / 2)], "FOOT-PAD")
    d.poly([T(dx - l / 2, dy - b / 2), T(dx + l / 2, dy - b / 2),
            T(dx + l / 2, dy + b / 2), T(dx - l / 2, dy + b / 2)], "FOOT-COL")
    d.line(T(dx, -B / 2 - 60), T(dx, dy), "DIMS", 0.15)
    d.line(T(-L / 2 - 60, dy), T(dx, dy), "DIMS", 0.15)

    Lp0, Lp1 = T(-L / 2, 0)[0], T(L / 2, 0)[0]
    cl0, cl1 = T(dx - l / 2, 0)[0], T(dx + l / 2, 0)[0]
    Bp0, Bp1 = T(0, -B / 2)[1], T(0, B / 2)[1]
    cb0, cb1 = T(0, dy - b / 2)[1], T(0, dy + b / 2)[1]

    # Dimension rows/columns hang off the pad but are clamped to the panel,
    # inboard of the strap stubs already reserved by the transform above.
    yd = min(T(0, B / 2)[1] + 7.0, P_PLAN[3] - PANEL_PAD_MM - TH_DIM)
    d.dim_h(Lp0, Lp1, yd, f"L {L:.0f}")
    d.dim_h(Lp0, cl0, yd - 4.5,
            f"{cl0 - Lp0:.0f}" + (" COVER" if "x0" in sides else ""))
    d.dim_h(cl1, Lp1, yd - 4.5,
            f"{Lp1 - cl1:.0f}" + (" COVER" if "x1" in sides else ""))

    xd = min(T(L / 2, 0)[0] + 8.0, P_PLAN[2] - PANEL_PAD_MM - TH_DIM)
    d.dim_v(Bp0, Bp1, xd, f"B {B:.0f}")
    d.dim_v(Bp0, cb0, xd - 5.0,
            f"{cb0 - Bp0:.0f}" + (" COVER" if "y0" in sides else ""))
    d.dim_v(cb1, Bp1, xd - 5.0,
            f"{Bp1 - cb1:.0f}" + (" COVER" if "y1" in sides else ""))

    d.text("X1 →", T(-L / 2, -B / 2)[0] + 1.0,
           T(-L / 2, -B / 2)[1] - 5.0, TH_NOTE, "NOTES")
    d.text("Y1 ↓", T(-L / 2, B / 2)[0] + 1.0,
           T(-L / 2, B / 2)[1] + 1.0, TH_NOTE, "NOTES")

    for idx, pts in straps:
        d.poly([T(*p) for p in pts], "FOOT-STRAP")
        d.text(f"S{idx}", T(*pts[1])[0], T(*pts[1])[1], TH_NOTE, "NOTES")

    _panel_title(d, P_PLAN, "PLAN")


def _draw_section(d: _SheetDraw, rec, panel, along_x: bool, title: str) -> None:
    L = _mm(rec, "L") if along_x else _mm(rec, "B")
    l = _mm(rec, "l") if along_x else _mm(rec, "b")
    off = (_column_offset_mm(rec)[0] if along_x
           else _column_offset_mm(rec)[1])
    D = _mm(rec, "D")
    stub_h = 400.0
    s, T = _panel_transform(panel, L + 200.0, D + stub_h + 150.0, 0.0, 0.0)

    d.poly([T(-L / 2, 0), T(L / 2, 0), T(L / 2, D), T(-L / 2, D)], "FOOT-PAD")
    d.poly([T(off - l / 2, D), T(off + l / 2, D),
            T(off + l / 2, D + stub_h), T(off - l / 2, D + stub_h)], "FOOT-COL")

    ybar = COVER_MM
    d.line(T(-L / 2 + COVER_MM, ybar), T(L / 2 - COVER_MM, ybar), "DIMS", 0.2)
    own = "bars_x" if along_x else "bars_y"
    cross = "bars_y" if along_x else "bars_x"
    try:
        spec = rec.get(own)
        if spec is not None:
            dia, _n, _sp = _bar_spec(spec, str(rec["name"]), own)
            d.line(T(-L / 2 + COVER_MM, ybar), T(L / 2 - COVER_MM, ybar + dia),
                   "FOOT-PAD", 0.3)
            other = rec.get(cross)
            if other is not None:
                dy2, _n2, sp2 = _bar_spec(other, str(rec["name"]), cross)
                usable = L - 2 * COVER_MM
                ndots = max(2, min(int(usable / max(sp2 or 150.0, 60.0)), 40))
                r = max(s * dy2 / 2.0, 0.35)
                for k in range(ndots):
                    bx = -L / 2 + COVER_MM + (k + 0.5) * usable / ndots
                    d.circle(T(bx, ybar + dia + dy2 / 2.0), r, "FOOT-PAD")
    except Exception:  # noqa: BLE001 - schematic marks never fail the sheet
        pass

    xd = min(T(L / 2, 0)[0] + 8.0, panel[2] - PANEL_PAD_MM - TH_DIM)
    base_y_paper = T(0, 0)[1]
    topD_paper = T(0, D)[1]
    d.dim_v(base_y_paper, topD_paper, xd, f"D {D:.0f}")
    cl0, cl1 = T(off - l / 2, D)[0], T(off + l / 2, D)[0]
    Lp0, Lp1 = T(-L / 2, 0)[0], T(L / 2, 0)[0]
    d.dim_h(Lp0, cl0, base_y_paper - 4.0, f"{cl0 - Lp0:.0f}")
    d.dim_h(cl1, Lp1, base_y_paper - 4.0, f"{Lp1 - cl1:.0f}")
    d.text("COV {0:.0f}".format(COVER_MM), Lp0, topD_paper + 1.0,
           TH_NOTE, "NOTES")
    _panel_title(d, panel, title)


def _draw_elevation(d: _SheetDraw, rec) -> None:
    L, D = _mm(rec, "L"), _mm(rec, "D")
    l = _mm(rec, "l")
    df = float(DF_MM)
    Df = df * 1000.0 if df < 10.0 else df
    stub_h = 600.0
    _s, T = _panel_transform(P_ELEV, L + 300.0, Df + stub_h + 200.0, 0.0, 0.0)

    d.poly([T(-L / 2, 0), T(L / 2, 0), T(L / 2, D), T(-L / 2, D)], "FOOT-PAD")
    d.poly([T(-l / 2, D), T(l / 2, D), T(l / 2, D + stub_h), T(-l / 2, D + stub_h)],
           "FOOT-COL")
    d.line(T(-L / 2 - 150, Df), T(L / 2 + 150, Df), "SOIL", 0.4)
    d.text("GL", T(-L / 2 - 150, Df)[0], T(0, Df)[1] + 0.8, TH_NOTE, "NOTES")
    d.text(f"FL −{Df:.0f}", T(L / 2 + 40, 0)[0], T(0, 0)[1] + 1.0,
           TH_NOTE, "NOTES")
    for k in range(1, 7):
        yy = D + k * (Df - D) / 7.0
        for sx in (-1, 1):
            x0 = sx * (L / 2 + 30)
            d.line(T(x0, yy), T(x0 - sx * 120.0, yy + 90.0), "SOIL", 0.12)
    xd = min(T(L / 2, 0)[0] + 8.0, P_ELEV[2] - PANEL_PAD_MM - TH_DIM)
    d.dim_v(T(0, 0)[1], T(0, D)[1], xd, f"D {D:.0f}")
    d.dim_v(T(0, 0)[1], T(0, Df)[1], xd + 5.0, f"Df {Df:.0f}")
    _panel_title(d, P_ELEV, "ELEVATION")


def _draw_notes(d: _SheetDraw, rec) -> None:
    name = str(rec["name"])
    L, B, D = _mm(rec, "L"), _mm(rec, "B"), _mm(rec, "D")
    l, b = _mm(rec, "l"), _mm(rec, "b")
    x = P_NOTES[0] + 2.0
    y = P_NOTES[3] - 3.2
    step = 3.4

    def note(s: str) -> None:
        nonlocal y
        d.text(s, x, y, TH_NOTE, "NOTES")
        y -= step

    note("NOTES")
    note(f"Pad {L:.0f} x {B:.0f} x {D:.0f} mm | Column {l:.0f} x {b:.0f} mm")
    for field, mark in (("bars_x", f"{name}-X1"), ("bars_y", f"{name}-Y1")):
        spec = rec.get(field)
        if spec is None:
            continue
        try:
            dia, n, spc = _bar_spec(spec, name, field)
            dim = "L" if field == "bars_x" else "B"
            note(f"{mark}: T{dia} — {n} nos @ {spc} c/c (along {dim})")
        except MissingDesignFieldError:
            pass
    for idx, strap in enumerate(rec.get("straps") or [], start=1):
        if not isinstance(strap, _Mapping):
            continue
        note(f"STRAP S{idx} → {strap.get('target', '?')} "
             f"({strap.get('dir', '?')}): span "
             f"{float(strap.get('span', 0.0) or 0.0):.2f} m")
    note("Boundary-side projection = cover only; inner projections unequal.")
    note("ULS biaxial + strap verification open — NOT FOR CONSTRUCTION.")


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def _status(rec) -> str:
    return "PASS" if (rec.get("ok_all") and not rec.get("infeasible")) else "REVIEW"


def _paint(d: _SheetDraw, rec) -> None:
    _draw_plan(d, rec)
    _draw_section(d, rec, P_SEC_X, True, "SECTION X-X")
    _draw_section(d, rec, P_SEC_Y, False, "SECTION Y-Y")
    _draw_elevation(d, rec)
    _draw_notes(d, rec)


def _plan_scale(rec) -> float:
    L, B = _mm(rec, "L"), _mm(rec, "B")
    avail_w = P_PLAN[2] - P_PLAN[0] - 2 * T_PAD_MM
    return avail_w / max(max(L, B), 1e-6)


def write_footing_sheet(rec, dxf_path=None, pdf_path=None):
    """Write ONE A4 footing detail sheet; return path map or ``None``.

    Returns ``None`` (writes nothing) for records that are ``infeasible`` or
    not ``ok_all`` — an unissued footing never gets a sheet.  Each backend
    writes to a ``*.tmpwrite`` stage; the file is renamed into place only
    after the margin-frame verification passes for that backend.
    """
    if rec.get("infeasible") or not rec.get("ok_all"):
        return None

    status = _status(rec)
    s_plan = _plan_scale(rec)
    scale_note = f"1:{max(int(round(1.0 / max(s_plan, 1e-6))), 1)}"
    out: dict[str, Path] = {}

    for backend_cls, key, raw in ((_DxfBackend, "dxf", dxf_path),
                                   (_PdfBackend, "pdf", pdf_path)):
        if raw is None:
            continue
        path = Path(raw)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmpwrite")
        try:
            d = _SheetDraw(backend_cls(tmp))
            _paint(d, rec)
            _draw_frame(d, rec, status, scale_note)
            d.verify()
            d.be.save()
            tmp.replace(path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        out[key] = path
    out["scale"] = scale_note  # type: ignore[assignment]
    return out


def write_sheets(records, out_dir):
    """Write an A4 sheet per issued record; returns per-group path map."""
    out_dir = Path(out_dir)
    dxf_dir = out_dir if out_dir.name.upper() == "DXF" else out_dir / "DXF"
    pdf_dir = dxf_dir.parent / "PDF"
    results: dict[str, dict] = {}
    for rec in records:
        got = write_footing_sheet(
            rec,
            dxf_dir / f"{rec['name']}_SHEET.dxf",
            pdf_dir / f"{rec['name']}_SHEET.pdf",
        )
        if got:
            results[str(rec["name"])] = got
    return results


def verify_sheet_file(path) -> dict:
    """Re-open a sheet DXF on disk and re-check the margin contract."""
    import ezdxf
    from ezdxf import bbox
    doc = ezdxf.readfile(str(path))
    entities = list(doc.modelspace())
    if not entities:
        raise SheetLayoutError([f"{path}: empty sheet"])
    ext = bbox.extents(entities, fast=False)
    if (ext.size.x > PAGE_W_MM + 2 * FRAME_TOL_MM
            or ext.size.y > PAGE_H_MM + 2 * FRAME_TOL_MM):
        raise SheetLayoutError([f"{path}: extents exceed A4 page"])
    if (ext.extmin.x < MARGIN_MM - FRAME_TOL_MM
            or ext.extmin.y < MARGIN_MM - FRAME_TOL_MM
            or ext.extmax.x > PAGE_W_MM - MARGIN_MM + FRAME_TOL_MM
            or ext.extmax.y > PAGE_H_MM - MARGIN_MM + FRAME_TOL_MM):
        raise SheetLayoutError(
            [f"{path}: content outside 15 mm margin "
             f"[{ext.extmin.x:.2f},{ext.extmin.y:.2f}]-"
             f"[{ext.extmax.x:.2f},{ext.extmax.y:.2f}]"])
    return {"path": str(path),
            "extents": [round(v, 2) for v in
                        (ext.extmin.x, ext.extmin.y, ext.extmax.x, ext.extmax.y)],
            "entities": len(entities)}
