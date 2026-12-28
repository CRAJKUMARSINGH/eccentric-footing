#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A4 PORTRAIT footing sheets: PLAN + SECTION, one footing per page, 20 mm border.

Sibling of ``footing_sheet`` (A4 landscape, 15 mm, four panels, issued set). This module
reuses its helpers (``_text_width``, ``_column_offset_mm``, ``_mm``) and the drafting
helpers (``_adapt_record``, ``_bar_spec``, ``COVER_MM``, ``DF_MM``); it does not change them.

Contract (checked before any file is written, and again by :func:`verify_dxf`):

* page 210 x 297 mm portrait, one footing per page;
* border exactly 20 mm from every page edge; every primitive (text included) is inside it;
* PLAN and SECTION share ONE scale, the largest of 1:10, 1:20, 1:25, 1:30, 1:40, 1:50, 1:75,
  1:100, 1:150, 1:200 that fits the printable area (scale is printed in the title block);
* DXF layers BORDER, PLAN, SECTION, DIMS, REBAR, TEXT, TITLE; one DXF per footing + a
  combined DXF (sheets side by side in model space, paper millimetres, 1 unit = 1 mm).

DWG is NOT written (no converter is bundled); open the DXF in any CAD and save as DWG.
Levels are indicative: founding level = underside of pad at -Df (``project_basis``), whose
reference level is still pending confirmation.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import sys
from datetime import date as _date
from pathlib import Path

from footing_drafting import COVER_MM, DF_MM, _adapt_record, _bar_spec
from footing_sheet import _column_offset_mm, _mm, _text_width
from struds_session import atomic_saveas

PAGE_W, PAGE_H, MARGIN = 210.0, 297.0, 20.0
FX0, FY0, FX1, FY1 = MARGIN, MARGIN, PAGE_W - MARGIN, PAGE_H - MARGIN
TOL = 0.05
TB_H = 30.0                                  # title block height (inside border)
NOTES_H = 33.0
AREA = (FX0 + 2.0, FY0 + TB_H + NOTES_H + 2.0, FX1 - 2.0, FY1 - 2.0)   # drawing area
SCALES = (10, 20, 25, 30, 40, 50, 75, 100, 150, 200)
LAYERS = {"BORDER": 7, "PLAN": 3, "SECTION": 5, "DIMS": 2, "REBAR": 1, "TEXT": 7, "TITLE": 7}
WIDTH = {"BORDER": 0.7, "PLAN": 0.5, "SECTION": 0.5, "REBAR": 0.3, "DIMS": 0.18,
         "TEXT": 0.18, "TITLE": 0.35}
PT = 72.0 / 25.4
TH_T, TH_L, TH_D, TH_N = 2.8, 1.7, 2.0, 2.0
MX, PLAN_TOP, PLAN_BOT, SEC_TOP, SEC_BOT, GAP = 17.0, 20.0, 9.0, 11.0, 16.0, 4.0
PCC_T, STUB = 100.0, 500.0                   # mm: blinding thickness, column stub above


class SheetError(Exception):
    """A primitive escaped the 20 mm border, or the input cannot be drawn."""


class _Sheet:
    """Records primitives in page mm; checks the border; replays into backends."""

    def __init__(self):
        self.ops: list[tuple] = []
        self.bad: list[str] = []

    def _chk(self, x0, y0, x1, y1, what):
        if x0 < FX0 - TOL or y0 < FY0 - TOL or x1 > FX1 + TOL or y1 > FY1 + TOL:
            self.bad.append(f"{what}: [{x0:.2f},{y0:.2f}]-[{x1:.2f},{y1:.2f}]")

    def line(self, a, b, layer, dash=False):
        self.ops.append(("line", a, b, layer, dash))
        self._chk(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]), f"line@{layer}")

    def poly(self, pts, layer):
        self.ops.append(("poly", list(pts), layer))
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        self._chk(min(xs), min(ys), max(xs), max(ys), f"poly@{layer}")

    def circle(self, c, r, layer):
        self.ops.append(("circle", c, r, layer))
        self._chk(c[0] - r, c[1] - r, c[0] + r, c[1] + r, f"circle@{layer}")

    def text(self, s, x, y, h, layer, rot=0.0, max_w=None):
        s = str(s)
        if max_w is not None:                 # shrink to fit, never below 1.4 mm
            while _text_width(s, h) > max_w and h > 1.4:
                h -= 0.1
        w = _text_width(s, h)
        self.ops.append(("text", s, x, y, h, layer, rot))
        dx, dy = (w, h) if abs(rot) < 45 else (h, w)
        self._chk(x, y, x + dx, y + dy, f"text '{s[:24]}'")

    # -- annotation helpers ------------------------------------------------
    def dim_h(self, x0, x1, y, label, ext_from=None):
        t = 1.2
        if ext_from is not None:
            for x in (x0, x1):
                self.line((x, ext_from), (x, y + (1.0 if y > ext_from else -1.0)), "DIMS")
        self.line((x0, y), (x1, y), "DIMS")
        for x in (x0, x1):
            self.line((x - t, y - t), (x + t, y + t), "DIMS")
        w = _text_width(label, TH_D)
        self.text(label, (x0 + x1) / 2 - w / 2, y + 0.8, TH_D, "DIMS")

    def dim_v(self, y0, y1, x, label, ext_from=None):
        t = 1.2
        if ext_from is not None:
            for y in (y0, y1):
                self.line((ext_from, y), (x + (1.0 if x > ext_from else -1.0), y), "DIMS")
        self.line((x, y0), (x, y1), "DIMS")
        for y in (y0, y1):
            self.line((x - t, y - t), (x + t, y + t), "DIMS")
        w = _text_width(label, TH_D)
        self.text(label, x - 0.8, (y0 + y1) / 2 - w / 2, TH_D, "DIMS", rot=90.0)

    def verify(self):
        if self.bad:
            raise SheetError("; ".join(self.bad[:8]))


# -- geometry / scale --------------------------------------------------------
def _mesh(rec):
    r = _adapt_record(rec)
    out = {}
    for f in ("bars_x", "bars_y"):
        try:
            out[f] = _bar_spec(r[f], str(r["name"]), f)       # (dia, count, spacing)
        except Exception:                                      # noqa: BLE001 - draw without bars
            out[f] = None
    return out


def _levels(rec):
    D, Df = _mm(rec, "D"), float(DF_MM)
    base = -Df
    return {"base": base, "top": base + D, "pcc": base - PCC_T,
            "col_top": max(base + D, 0.0) + STUB}


def choose_scale(rec) -> int:
    """Smallest denominator (largest scale) where plan + section both fit the area."""
    L, B, lv = _mm(rec, "L"), _mm(rec, "B"), _levels(rec)
    aw, ah = AREA[2] - AREA[0], AREA[3] - AREA[1]
    for n in SCALES:
        pw = L / n + 2 * MX
        ph = B / n + PLAN_TOP + PLAN_BOT
        sh = (lv["col_top"] - lv["pcc"]) / n + SEC_TOP + SEC_BOT
        if pw <= aw and ph + sh + GAP <= ah:
            return n
    raise SheetError(f"{rec.get('name')}: no standard scale up to 1:{SCALES[-1]} fits")


def _fmt_m(v):
    return f"{v / 1000.0:+.3f}" if abs(v) > 1e-9 else "+0.000"


# -- painters ----------------------------------------------------------------
def _plan(s: _Sheet, rec, n, x_c, y0, y1):
    L, B = _mm(rec, "L"), _mm(rec, "B")
    l, b = _mm(rec, "l"), _mm(rec, "b")
    dx, dy, sides = _column_offset_mm(rec)
    cy = (y0 + PLAN_BOT + y1 - PLAN_TOP) / 2.0
    T = lambda x, y: (x_c + x / n, cy + y / n)     # noqa: E731 - model mm -> page mm
    pad = [T(-L / 2, -B / 2), T(L / 2, -B / 2), T(L / 2, B / 2), T(-L / 2, B / 2)]
    s.poly(pad, "PLAN")
    s.poly([T(dx - l / 2, dy - b / 2), T(dx + l / 2, dy - b / 2),
            T(dx + l / 2, dy + b / 2), T(dx - l / 2, dy + b / 2)], "PLAN")
    mesh = _mesh(rec)
    cv = COVER_MM
    if mesh["bars_x"]:                              # along L, spread across B
        _d, cnt, _sp = mesh["bars_x"]
        for k in range(min(cnt, 80)):
            y = -B / 2 + cv + k * (B - 2 * cv) / max(cnt - 1, 1)
            s.line(T(-L / 2 + cv, y), T(L / 2 - cv, y), "REBAR")
    if mesh["bars_y"]:                              # along B, spread across L
        _d, cnt, _sp = mesh["bars_y"]
        for k in range(min(cnt, 80)):
            x = -L / 2 + cv + k * (L - 2 * cv) / max(cnt - 1, 1)
            s.line(T(x, -B / 2 + cv), T(x, B / 2 - cv), "REBAR")
    # centrelines: pad (dash) and column (dash) -> eccentricity visible
    s.line((T(0, 0)[0], T(0, -B / 2)[1] - 3), (T(0, 0)[0], T(0, B / 2)[1] + 3), "DIMS", True)
    s.line((T(-L / 2, 0)[0] - 3, T(0, 0)[1]), (T(L / 2, 0)[0] + 3, T(0, 0)[1]), "DIMS", True)
    s.line((T(dx, 0)[0], T(0, dy - b / 2)[1] - 3), (T(dx, 0)[0], T(0, dy + b / 2)[1] + 3), "DIMS", True)
    s.line((T(dx - l / 2, 0)[0] - 3, T(0, dy)[1]), (T(dx + l / 2, 0)[0] + 3, T(0, dy)[1]), "DIMS", True)
    px0, px1 = T(-L / 2, 0)[0], T(L / 2, 0)[0]
    py0, py1 = T(0, -B / 2)[1], T(0, B / 2)[1]
    cx0, cx1 = T(dx - l / 2, 0)[0], T(dx + l / 2, 0)[0]
    cy0, cy1 = T(0, dy - b / 2)[1], T(0, dy + b / 2)[1]
    mark = lambda side: " (BDY)" if side in sides else ""   # noqa: E731
    s.dim_h(px0, px1, py1 + 14.0, f"L = {L:.0f}", ext_from=py1)
    s.dim_h(px0, cx0, py1 + 7.0, f"{(cx0 - px0) * n:.0f}{mark('x0')}", ext_from=py1)
    s.dim_h(cx1, px1, py1 + 7.0, f"{(px1 - cx1) * n:.0f}{mark('x1')}", ext_from=py1)
    s.dim_v(py0, py1, px1 + 14.0, f"B = {B:.0f}", ext_from=px1)
    s.dim_v(py0, cy0, px1 + 7.0, f"{(cy0 - py0) * n:.0f}{mark('y0')}", ext_from=px1)
    s.dim_v(cy1, py1, px1 + 7.0, f"{(py1 - cy1) * n:.0f}{mark('y1')}", ext_from=px1)
    s.dim_h(cx0, cx1, py0 - 4.5, f"col {l:.0f}", ext_from=cy0)
    s.dim_v(cy0, cy1, px0 - 4.5, f"col {b:.0f}", ext_from=cx0)
    s.text(f"e(x)={dx:+.0f}  e(y)={dy:+.0f} mm (pad CL to col CL)", px0, py0 - 8.5, TH_L, "TEXT",
           max_w=(x_c - px0) * 2 + 2 * MX - 4)
    for idx, strap in enumerate(rec.get("straps") or [], start=1):
        axis = str(strap.get("dir", strap.get("axis", ""))).lower()
        reach = min(float(strap.get("span", 0) or 0) * 1000.0 / 4.0, L / 3.0) / n
        w = 250.0 / n
        if "x" in axis:
            pts = [(px1, T(0, 0)[1] - w / 2), (px1 + reach, T(0, 0)[1] - w / 2),
                   (px1 + reach, T(0, 0)[1] + w / 2), (px1, T(0, 0)[1] + w / 2)]
        else:
            pts = [(T(0, 0)[0] - w / 2, py1), (T(0, 0)[0] - w / 2, py1 + reach * 0.5),
                   (T(0, 0)[0] + w / 2, py1 + reach * 0.5), (T(0, 0)[0] + w / 2, py1)]
        s.poly(pts, "PLAN")
        s.text(f"S{idx}", pts[1][0] + 0.6, pts[1][1] + 0.6, TH_L, "TEXT")
    s.text(f"PLAN  (scale 1:{n})", FX0 + 3.0, y1 - 5.0, TH_D + 0.4, "TEXT")


def _section(s: _Sheet, rec, n, x_c, y0, y1):
    L, D = _mm(rec, "L"), _mm(rec, "D")
    l = _mm(rec, "l")
    dx = _column_offset_mm(rec)[0]
    lv = _levels(rec)
    zmin, zmax = lv["pcc"], lv["col_top"]
    cyb = (y0 + SEC_BOT + y1 - SEC_TOP) / 2.0 - ((zmin + zmax) / 2.0) / n   # centre on content
    T = lambda x, z: (x_c + x / n, cyb + z / n)    # noqa: E731
    pad = [T(-L / 2, lv["base"]), T(L / 2, lv["base"]), T(L / 2, lv["top"]), T(-L / 2, lv["top"])]
    s.poly(pad, "SECTION")
    s.poly([T(-L / 2 - 150, lv["pcc"]), T(L / 2 + 150, lv["pcc"]),
            T(L / 2 + 150, lv["base"]), T(-L / 2 - 150, lv["base"])], "SECTION")
    ctop = lv["col_top"]
    s.poly([T(dx - l / 2, lv["top"]), T(dx + l / 2, lv["top"]),
            T(dx + l / 2, ctop), T(dx - l / 2, ctop)], "SECTION")
    brk = T(dx, ctop)                               # break mark at the top of the stub
    s.line((brk[0] - l / 2 / n - 1.5, brk[1] - 0.8), (brk[0] + l / 2 / n + 1.5, brk[1] + 0.8), "SECTION")
    gl = T(0, 0)[1]
    s.line((T(-L / 2 - 400, 0)[0], gl), (T(L / 2 + 400, 0)[0], gl), "SECTION")
    for k in range(1, 6):                           # soil hatch beside the pad above founding level
        zz = lv["base"] + k * (0 - lv["base"]) / 6.0
        if zz <= lv["top"] + 1e-6 or True:
            for sx in (-1, 1):
                a = T(sx * (L / 2 + 120), zz)
                s.line(a, (a[0] + sx * 90.0 / n, a[1] + 60.0 / n), "SECTION")
    mesh = _mesh(rec)
    cv = COVER_MM
    if mesh["bars_x"]:
        dia, _c, _s = mesh["bars_x"]
        z = lv["base"] + cv + dia / 2.0
        s.line(T(-L / 2 + cv, z), T(L / 2 - cv, z), "REBAR")
        s.line(T(-L / 2 + cv, z), T(-L / 2 + cv, z + 150.0), "REBAR")      # end cranks
        s.line(T(L / 2 - cv, z), T(L / 2 - cv, z + 150.0), "REBAR")
    if mesh["bars_y"]:
        dia2, cnt, _sp = mesh["bars_y"]
        z = lv["base"] + cv + (mesh["bars_x"][0] if mesh["bars_x"] else 12) + dia2 / 2.0
        for k in range(min(cnt, 80)):
            x = -L / 2 + cv + k * (L - 2 * cv) / max(cnt - 1, 1)
            s.circle(T(x, z), max(dia2 / 2.0 / n, 0.35), "REBAR")
    # dimensions
    bx0, bx1 = T(-L / 2, 0)[0], T(L / 2, 0)[0]
    cx0, cx1 = T(dx - l / 2, 0)[0], T(dx + l / 2, 0)[0]
    yb = T(0, lv["pcc"])[1]
    s.dim_h(bx0, bx1, yb - 9.0, f"L = {L:.0f}", ext_from=yb)
    s.dim_h(bx0, cx0, yb - 4.0, f"{(cx0 - bx0) * n:.0f}", ext_from=yb)
    s.dim_h(cx1, bx1, yb - 4.0, f"{(bx1 - cx1) * n:.0f}", ext_from=yb)
    xr = bx1 + 9.0
    s.dim_v(T(0, lv["base"])[1], T(0, lv["top"])[1], xr, f"D = {D:.0f}", ext_from=bx1)
    s.dim_v(T(0, lv["pcc"])[1], T(0, lv["base"])[1], xr + 7.0, f"PCC {PCC_T:.0f}", ext_from=bx1 + 3.0)
    s.line((T(dx, 0)[0], T(0, lv["pcc"])[1] - 2), (T(dx, 0)[0], T(0, ctop)[1] + 2), "DIMS", True)
    s.line((T(0, 0)[0], T(0, lv["pcc"])[1] - 2), (T(0, 0)[0], T(0, lv["top"])[1]), "DIMS", True)
    s.text(f"e = {dx:+.0f}", T(0, 0)[0] + 1.0, T(0, ctop)[1] - 4.0, TH_L, "TEXT")
    # levels (m, relative to GL)
    lx = FX0 + 3.0
    last = None
    for name, z in (("UNDER PCC", lv["pcc"]), ("FOUNDING LVL", lv["base"]),
                    ("GL", 0.0), ("TOP OF PAD", lv["top"])):
        yy = T(0, z)[1]
        s.line((lx, yy), (lx + 7.0, yy), "DIMS")
        s.line((lx + 3.5, yy), (lx + 5.0, yy + 1.5), "DIMS")
        s.line((lx + 3.5, yy), (lx + 2.0, yy + 1.5), "DIMS")
        ty = yy + 0.6 if last is None or yy + 0.6 - last >= 3.0 else last + 3.0
        s.text(f"{name} {_fmt_m(z)}", lx + 8.0, ty, TH_L, "TEXT")
        last = ty
    s.text(f"SECTION X-X  (scale 1:{n})", FX0 + 3.0, y1 - 5.0, TH_D + 0.4, "TEXT")


def _notes(s: _Sheet, rec, n):
    m = _mesh(rec)
    bar = [f"{nm}: T{v[0]}@{v[2]} c/c, {v[1]} nos ({w})" for nm, v, w in
           (("Bars X", m["bars_x"], "along L, bottom layer"), ("Bars Y", m["bars_y"], "along B, over X"))
           if v]
    lines = [f"Pad {_mm(rec,'L'):.0f} x {_mm(rec,'B'):.0f} x {_mm(rec,'D'):.0f} mm; "
             f"column {_mm(rec,'l'):.0f} x {_mm(rec,'b'):.0f} mm; cover {COVER_MM:.0f} mm.",
             f"Load eccentricity (service): ex={float(rec.get('ex', 0) or 0):.3f} m, "
             f"ey={float(rec.get('ey', 0) or 0):.3f} m.",
             "(BDY) = boundary side: projection = cover only; inner projections unequal.",
             f"Levels in m rel. to GL; founding level = pad underside at -Df ({DF_MM} mm), "
             "reference level pending.",
             "Indicative detail from design record. Not for construction until verified."] + bar
    for st in rec.get("straps") or []:
        lines.insert(2, f"Strap to {st.get('target', '?')} ({st.get('dir', st.get('axis', '?'))}), "
                        f"span {float(st.get('span', 0) or 0):.2f} m: {st.get('nt', '?')} T20, "
                        f"stirrups @ {st.get('sv', '?')}.")
    y = FY0 + TB_H + NOTES_H - 3.5
    s.text("NOTES", FX0 + 3.0, y, TH_N + 0.3, "TEXT")
    for ln in lines[:8]:
        y -= 3.4
        s.text(ln, FX0 + 3.0, y, TH_N - 0.3, "TEXT", max_w=FX1 - FX0 - 6.0)


def _title_block(s: _Sheet, rec, n, idx, total, when, project):
    x0, x1, y0 = FX0, FX1, FY0
    h = TB_H / 3.0
    s.line((x0, y0 + TB_H), (x1, y0 + TB_H), "TITLE")
    s.line((x0, y0 + h), (x1, y0 + h), "TITLE")
    s.line((x0, y0 + 2 * h), (x1, y0 + 2 * h), "TITLE")
    status = "PASS" if (rec.get("ok_all") and not rec.get("infeasible")) else "REVIEW"
    W = x1 - x0
    rows = [
        (y0 + 2 * h, [("PROJECT", project, 1.0)]),
        (y0 + h, [("FOOTING MARK", str(rec["name"]), 0.22), ("SIZE L x B x D (mm)",
                  f"{_mm(rec,'L'):.0f} x {_mm(rec,'B'):.0f} x {_mm(rec,'D'):.0f}", 0.40),
                  ("SBC (net)", f"{_sbc():g} kN/m2", 0.20), ("STATUS", status, 0.18)]),
        (y0, [("CONCRETE / STEEL", _grades(), 0.30), ("DATE", when, 0.22),
              ("SCALE", f"1:{n}", 0.16), ("SHEET", f"{idx} of {total}", 0.32)]),
    ]
    for ry, cells in rows:
        x = x0
        for label, val, frac in cells:
            cw = W * frac
            if x > x0:
                s.line((x, ry), (x, ry + h), "TITLE")
            s.text(label, x + 1.0, ry + h - 3.0, 1.5, "TITLE", max_w=cw - 2.0)
            s.text(val, x + 1.0, ry + 1.8, TH_T - 0.4, "TITLE", max_w=cw - 2.0)
            x += cw


def _sbc():
    import project_basis
    return project_basis.SBC_NET_KNM2


def _grades():
    import project_basis
    return f"{project_basis.CONCRETE} / {project_basis.STEEL}"


def build_sheet(rec, idx, total, when, project) -> tuple[_Sheet, int]:
    n = choose_scale(rec)
    s = _Sheet()
    s.poly([(FX0, FY0), (FX1, FY0), (FX1, FY1), (FX0, FY1)], "BORDER")
    lv = _levels(rec)
    B = _mm(rec, "B")
    ph = B / n + PLAN_TOP + PLAN_BOT
    sh = (lv["col_top"] - lv["pcc"]) / n + SEC_TOP + SEC_BOT
    free = (AREA[3] - AREA[1]) - (ph + sh + GAP)
    plan_y1 = AREA[3]
    plan_y0 = plan_y1 - ph - free / 2.0
    sec_y1 = plan_y0 - GAP
    sec_y0 = AREA[1]
    xc = (FX0 + FX1) / 2.0 - 4.0                    # leave room for right-hand dims
    _plan(s, rec, n, xc, plan_y0, plan_y1)
    _section(s, rec, n, xc, sec_y0, sec_y1)
    _notes(s, rec, n)
    _title_block(s, rec, n, idx, total, when, project)
    s.verify()
    return s, n


# -- backends ------------------------------------------------------------------
def _replay_dxf(msp, s: _Sheet, ox=0.0, oy=0.0):
    P = lambda p: (p[0] + ox, p[1] + oy)            # noqa: E731
    for op in s.ops:
        k = op[0]
        if k == "line":
            a = {"layer": op[3]}
            if op[4]:
                a["linetype"] = "DASHDOT"
            msp.add_line(P(op[1]), P(op[2]), dxfattribs=a)
        elif k == "poly":
            msp.add_lwpolyline([P(p) for p in op[1]], close=True, dxfattribs={"layer": op[2]})
        elif k == "circle":
            msp.add_circle(P(op[1]), op[2], dxfattribs={"layer": op[3]})
        else:
            _, txt, x, y, h, layer, rot = op
            msp.add_text(txt, height=h, dxfattribs={"insert": P((x, y)), "layer": layer,
                                                    "rotation": rot})


def _new_dxf():
    import ezdxf
    from ezdxf import units
    doc = ezdxf.new("R2010", setup=True)
    doc.units = units.MM
    for name, color in LAYERS.items():
        if name not in doc.layers:
            doc.layers.new(name, dxfattribs={"color": color})
    return doc


def _save_dxf(doc, path: Path):
    if doc.audit().errors:
        raise SheetError(f"DXF audit failed: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_saveas(doc, path)


def _draw_pdf_page(cv, s: _Sheet):
    p = lambda v: v * PT                             # noqa: E731
    for op in s.ops:
        k = op[0]
        if k == "line":
            cv.setLineWidth(p(WIDTH[op[3]]))
            if op[4]:
                cv.setDash(p(2.5), p(1.0))
            cv.line(p(op[1][0]), p(op[1][1]), p(op[2][0]), p(op[2][1]))
            cv.setDash()
        elif k == "poly":
            cv.setLineWidth(p(WIDTH[op[2]]))
            path = cv.beginPath()
            path.moveTo(p(op[1][0][0]), p(op[1][0][1]))
            for x, y in op[1][1:]:
                path.lineTo(p(x), p(y))
            path.close()
            cv.drawPath(path, stroke=1, fill=0)
        elif k == "circle":
            cv.setLineWidth(p(WIDTH[op[3]]))
            cv.circle(p(op[1][0]), p(op[1][1]), p(op[2]), stroke=1, fill=0)
        else:
            _, txt, x, y, h, layer, rot = op
            cv.setFont("Helvetica", h * PT)
            cv.saveState()
            cv.translate(p(x), p(y))
            if rot:
                cv.rotate(rot)
            cv.drawString(0, 0, txt)
            cv.restoreState()
    cv.showPage()


def verify_dxf(path) -> dict:
    """Re-open a written DXF and re-check the 20 mm border and the layer set."""
    import ezdxf
    from ezdxf import bbox
    doc = ezdxf.readfile(str(path))
    ext = bbox.extents(list(doc.modelspace()), fast=False)
    if (ext.extmin.x < FX0 - TOL or ext.extmin.y < FY0 - TOL
            or ext.extmax.x > FX1 + TOL or ext.extmax.y > FY1 + TOL):
        raise SheetError(f"{path}: content outside the 20 mm border")
    return {"extents": [round(v, 2) for v in (ext.extmin.x, ext.extmin.y, ext.extmax.x, ext.extmax.y)],
            "layers": sorted(l.dxf.name for l in doc.layers if l.dxf.name in LAYERS)}


# -- public API ----------------------------------------------------------------
def drawable(records):
    """Records with geometry (``design_pad`` stubs for infeasible pads have none)."""
    return [r for r in records if not (r.get("infeasible") and "L" not in r)]


def write_all(records, out_dir, when=None, project="RAJAT VILLA - ECCENTRIC FOOTINGS") -> dict:
    """Write ``FOOTINGS_A4P.pdf`` (one footing per page), one DXF per footing and a combined DXF."""
    from reportlab.pdfgen import canvas
    recs = drawable(records)
    if not recs:
        raise SheetError("no drawable footing records")
    when = when or _date.today().isoformat()
    out = Path(out_dir)
    (out / "DXF").mkdir(parents=True, exist_ok=True)
    sheets = [build_sheet(r, i, len(recs), when, project) for i, r in enumerate(recs, 1)]
    pdf = out / "FOOTINGS_A4P.pdf"
    cv = canvas.Canvas(str(pdf), pagesize=(PAGE_W * PT, PAGE_H * PT))
    cv.setTitle("Eccentric footing plan + section, A4 portrait")
    comb = _new_dxf()
    report = {"pdf": str(pdf), "pages": len(sheets), "dxf": {}, "scales": {}}
    for k, (rec, (s, n)) in enumerate(zip(recs, sheets)):
        name = str(rec["name"])
        _draw_pdf_page(cv, s)
        doc = _new_dxf()
        _replay_dxf(doc.modelspace(), s)
        p = out / "DXF" / f"{name}_A4P.dxf"
        _save_dxf(doc, p)
        report["dxf"][name] = {"path": str(p), **verify_dxf(p)}
        report["scales"][name] = f"1:{n}"
        _replay_dxf(comb.modelspace(), s, ox=k * (PAGE_W + 30.0))
    cv.save()
    cp = out / "DXF" / "FOOTINGS_A4P_COMBINED.dxf"
    _save_dxf(comb, cp)
    report["combined_dxf"] = str(cp)
    report["dwg"] = "not written: no DWG converter available; open the DXF and save as DWG"
    return report


def records_from_design():
    """The repo's own FG1..FG10 design records (same recipe as ``tests/test_footing_drafting``)."""
    from scripts import generate_edge_footing_designs as g
    with contextlib.redirect_stdout(io.StringIO()):
        pads = [g.design_pad(nm, l, b, P1, wx, wy, pos, g.STRAPS.get(nm, []))
                for nm, l, b, P1, wx, wy, pos in g.FOOTINGS]
        n2, l2, b2, P12, wx2, wy2, m2 = g.FG2
        pads.append(g.design_pad(n2, l2, b2, P12, wx2, wy2, m2, []))
        strap_rows = g.checked_strap_rows(pads)
    review = {r["source"] for r in strap_rows if not r["ok_all"] or r.get("over")}
    for r in pads:
        if r["name"] in review:
            r["ok_all"] = False
    return sorted(pads, key=lambda r: int(str(r["name"])[2:]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--out", default="out/footing_a4p")
    ap.add_argument("--date", default=None, help="ISO date for the title block (default today)")
    a = ap.parse_args(argv)
    rep = write_all(records_from_design(), a.out, when=a.date)
    print(f"OK: {rep['pages']} pages -> {rep['pdf']}; DXF per footing + combined in {a.out}/DXF")
    print(rep["dwg"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
