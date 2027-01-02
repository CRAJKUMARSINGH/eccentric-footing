# -*- coding: utf-8 -*-
"""PEB detailed drawing generator.

Generates dimensioned SVG sheets from a PebInput.  Every function returns a
complete <svg> element as a string.  No external image dependencies — all
content is vector text, paths and lines.

Sheets produced
---------------
1.  general_arrangement  — building GA: plan + end elevation + side elevation
2.  portal_elevation     — primary frame, fully dimensioned
3.  column_detail        — built-up / ISMB column with brackets and stiffeners
4.  rafter_detail        — rafter (prismatic or tapered sketch) + haunch
5.  knee_connection      — eave (knee) gusset / haunch detail
6.  ridge_connection     — ridge splice and cover plate
7.  base_plate           — base plate + anchor bolt layout (pinned)
8.  purlin_layout        — roof purlin / sag rod plan
9.  girt_layout          — side wall girt arrangement
10. roof_bracing         — roof plan X-brace
11. wall_bracing         — end-wall and side-wall bracing elevation
12. crane_runway         — crane bracket, runway girder, rail and wheel plan
13. foundation_pedestal  — PEB column pedestal on RCC footing (schematic)
14. bolt_schedule        — bolt, weld and anchor schedule table
15. material_schedule    — primary steel take-off table

Sheets are declared in ``peb/drawing_catalog.py`` (tier + applicability
gate); ``sheet_records(p, selection)`` renders the resolved set and computes
the ``Sheet N of M`` title, so adding a sheet never leaves a stale count
behind.  Two setting-out sheets join the core set:
16. foundation_layout    — column & footing setting-out plan (F marks)
17. footing_detail       — plan + section of one footing with its verdicts

Design values used for sizing sketches are INDICATIVE — the geometry is
derived from the building envelope.  Every sheet carries a mandatory
"SCREENING ONLY — VERIFY IN STAAD" notice.

Usage
-----
    from peb.drawings import all_sheets
    sheets = all_sheets(peb_input)
    # sheets[i] = {"title": str, "svg": str, "slug": str}
"""
from __future__ import annotations
import html
import json
import math
import os
import re
import threading
import xml.etree.ElementTree as ET

from .generator import geometry, loads_kn_per_m, seismic, wind_pressure
from .schema import SECTIONS, SECTION_GEOMETRY, PebInput
from .sheet import Viewport

# ── Design system tokens (matches DESIGN.md / structcalc_landing.html CSS) ───
INK       = "#414141"
INK_MU    = "#737373"
PRIMARY   = "#f35815"
LINK      = "#0b6ec5"
CANVAS    = "#fafafa"
HAIRLINE  = "#c1c1c1"
RULE      = "#414141"
STEEL     = "#2c4a7c"      # steel members — dark engineering blue
DIM_CLR   = "#0b6ec5"      # dimension lines / annotations
WARN_CLR  = "#c0392b"      # warning / "not checked" callouts
MONO      = "ui-monospace,SFMono-Regular,Consolas,'Liberation Mono',monospace"
FS        = 11              # base font-size for drawing text (px)
FS_TITLE  = 13
FS_SM     = 9
LW_MAIN   = 3.5            # main structural line weight
LW_DIM    = 1.0
LW_THIN   = 1.5
STEEL_FILL = "#d0d8e8"     # default steel-member fill


# ── Helpers ───────────────────────────────────────────────────────────────────

def _open_holds() -> list:
    """Open holds for the current thread; safe under parallel runs."""
    return list(getattr(_HOLD_CONTEXT, "open_holds", []) or [])


def _svg(w: int, h: int, body: str, title: str) -> str:
    """Wrap body in a full <svg> with standard attributes and title block."""
    n_open = len(_open_holds())
    if n_open:
        hold_badge = f'  |  {n_open} OPEN HOLD{"S" if n_open != 1 else ""} - SEE HOLD_REGISTER.md'
    else:
        hold_badge = ""
    notice = (
        f"SCREENING ONLY - INDICATIVE OUTPUT{hold_badge}.  "
        "VERIFY IN STAAD / ENGINEERING DESIGN BEFORE CONSTRUCTION USE."
    )
    # bottom title block: 40 px
    tb_y = h - 36
    title_block = (
        f'<rect x="0" y="{tb_y}" width="{w}" height="36" '
        f'fill="#ebebeb" stroke="{RULE}" stroke-width="0.5"/>'
        f'<text x="8" y="{tb_y+15}" font-family="{MONO}" font-size="{FS_TITLE}" '
        f'font-weight="700" fill="{INK}">{html.escape(title, quote=False)}</text>'
        f'<text x="8" y="{tb_y+30}" font-family="{MONO}" font-size="{FS_SM}" '
        f'fill="{WARN_CLR}">{notice}</text>'
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'width="{w}" height="{h}" '
        f'style="background:{CANVAS};font-family:{MONO};display:block">'
        f'{body}{title_block}</svg>'
    )


def _hline(x1, y1, x2, y2, stroke=INK, sw=LW_MAIN, dash="") -> str:
    """Single line segment."""
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'stroke="{stroke}" stroke-width="{sw}"{da}/>'
    )


def _rect(x, y, w, h, fill="none", stroke=INK, sw=LW_THIN) -> str:
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
    )


def _text(x, y, s, fs=FS, fill=INK, anchor="middle", weight="400", rotate=0) -> str:
    rot = f' transform="rotate({rotate},{x:.1f},{y:.1f})"' if rotate else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{MONO}" font-size="{fs}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{rot}>'
        f'{html.escape(s, quote=False)}</text>'
    )


def _text_lines(x, y, lines, fs=FS, fill=INK, anchor="middle", weight="400",
                dy=None) -> str:
    """Multi-line text as one <text> of <tspan>s.

    SVG collapses a literal newline inside a <text>, so callers must never
    embed ``"\\n"`` in ``_text``; use this instead.
    """
    rows = list(lines) if not isinstance(lines, str) else [lines]
    step = dy if dy is not None else fs + 2
    spans = "".join(
        f'<tspan x="{x:.1f}" dy="{0 if i == 0 else step}">{html.escape(t, quote=False)}</tspan>'
        for i, t in enumerate(rows))
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{MONO}" font-size="{fs}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{spans}</text>'
    )


def _path(d: str, stroke=INK, sw=LW_MAIN, fill="none", dash="") -> str:
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<path d="{d}" stroke="{stroke}" stroke-width="{sw}" fill="{fill}"{da}/>'


def _dim(x1, y1, x2, y2, label: str, side=8, orient="h") -> str:
    """Draw a dimension line with ticks and a label."""
    parts = []
    if orient == "h":
        mx = (x1 + x2) / 2
        my = y1 + side
        parts.append(_hline(x1, y1, x2, y1, DIM_CLR, LW_DIM))
        parts.append(_hline(x1, y1 - 4, x1, y1 + 4, DIM_CLR, LW_DIM))
        parts.append(_hline(x2, y1 - 4, x2, y1 + 4, DIM_CLR, LW_DIM))
        parts.append(_text(mx, my + 10, label, FS_SM, DIM_CLR))
    else:
        mx = x1 + side
        my = (y1 + y2) / 2
        parts.append(_hline(x1, y1, x1, y2, DIM_CLR, LW_DIM))
        parts.append(_hline(x1 - 4, y1, x1 + 4, y1, DIM_CLR, LW_DIM))
        parts.append(_hline(x1 - 4, y2, x1 + 4, y2, DIM_CLR, LW_DIM))
        parts.append(_text(mx + 2, my + 4, label, FS_SM, DIM_CLR, rotate=-90))
    return "".join(parts)


def _arrow(x, y, direction="right", size=8, stroke=INK) -> str:
    """Small arrowhead."""
    if direction == "right":
        pts = f"{x},{y} {x-size},{y-size/2} {x-size},{y+size/2}"
    elif direction == "left":
        pts = f"{x},{y} {x+size},{y-size/2} {x+size},{y+size/2}"
    elif direction == "up":
        pts = f"{x},{y} {x-size/2},{y+size} {x+size/2},{y+size}"
    else:
        pts = f"{x},{y} {x-size/2},{y-size} {x+size/2},{y-size}"
    return f'<polygon points="{pts}" fill="{stroke}" stroke="none"/>'


def _bolt_circle(cx, cy, r=4, fill=STEEL) -> str:
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{fill}" stroke="{STEEL}" stroke-width="0.5"/>'


def _weld_symbol(x, y, size=6) -> str:
    """Schematic weld flag symbol."""
    s = size
    return (
        f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{x+s:.1f}" y2="{y-s:.1f}" '
        f'stroke="{INK}" stroke-width="1.2"/>'
        f'<line x1="{x+s:.1f}" y1="{y-s:.1f}" x2="{x+2*s:.1f}" y2="{y:.1f}" '
        f'stroke="{INK}" stroke-width="1.2"/>'
    )


def _notice(x, y, text, fs=FS_SM, fill=WARN_CLR) -> str:
    return _text(x, y, text, fs, fill, anchor="start")


def tapered_member(vp, p1, p2, d1_m, d2_m, fill=STEEL_FILL) -> str:
    """A tapered (or prismatic, when d1 == d2) member as one filled path.

    ``p1``/``p2`` are model-metre endpoints; ``d1_m``/``d2_m`` the member
    depths at each end, in metres.  Replaces the three ad-hoc taper sketches.
    """
    (x1, y1), (x2, y2) = vp.px(*p1), vp.px(*p2)
    L = math.hypot(x2 - x1, y2 - y1) or 1.0
    nx, ny = -(y2 - y1) / L, (x2 - x1) / L
    h1, h2 = vp.len(d1_m) / 2, vp.len(d2_m) / 2
    return _path(
        f"M{x1+nx*h1:.1f},{y1+ny*h1:.1f} L{x2+nx*h2:.1f},{y2+ny*h2:.1f} "
        f"L{x2-nx*h2:.1f},{y2-ny*h2:.1f} L{x1-nx*h1:.1f},{y1-ny*h1:.1f} Z",
        STEEL, LW_MAIN, fill=fill)


# ── Sheet helpers ─────────────────────────────────────────────────────────────

def _frame_path(span, eave, rise, ox, oy, scale) -> str:
    """Portal frame outline path: base-left → col top → apex → col top right → base-right."""
    bx, by = ox, oy + eave * scale
    apex_x, apex_y = ox + span * scale / 2, oy
    rx, ry = ox + span * scale, oy + eave * scale
    d = (f"M{bx:.1f},{oy+eave*scale:.1f} "
         f"L{bx:.1f},{oy:.1f} "   # left col
         f"L{apex_x:.1f},{apex_y:.1f} "   # left rafter to apex
         f"L{rx:.1f},{oy:.1f} "   # right rafter from apex
         f"L{rx:.1f},{oy+eave*scale:.1f}")  # right col
    return _path(d, STEEL, LW_MAIN)


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 1 — General arrangement
# ═══════════════════════════════════════════════════════════════════════════════

def general_arrangement(p: PebInput) -> str:
    W, H = 900, 540
    g   = geometry(p)
    span        = p.span
    bay_spacing = p.bay_spacing
    n_bays      = p.n_bays
    eave        = p.eave_height
    rise        = g["rise"]
    length      = bay_spacing * n_bays

    # Three views: plan (top), end elevation (bottom-left), side elevation (bottom-right)
    # ----- PLAN VIEW -----
    px, py = 60, 40          # plan origin
    p_scale = min(380 / span, 170 / length)
    p_w = span * p_scale
    p_h = length * p_scale

    parts = []
    # plan label
    parts.append(_text(px + p_w / 2, py - 10, "PLAN VIEW", FS, INK, weight="700"))
    # plan outline
    parts.append(_rect(px, py, p_w, p_h, fill="#e8f0fb", stroke=STEEL, sw=LW_MAIN))
    # frame lines (bays)
    for i in range(n_bays + 1):
        fy = py + i * bay_spacing * p_scale
        parts.append(_hline(px, fy, px + p_w, fy, STEEL, 1.5 if i in (0, n_bays) else 0.8, "" if i in (0, n_bays) else "4,3"))
    # ridge line
    parts.append(_hline(px + p_w / 2, py, px + p_w / 2, py + p_h, INK_MU, 0.8, "2,3"))
    # column dots at corners and frame intersections
    for i in range(n_bays + 1):
        for cx in (px, px + p_w):
            parts.append(_bolt_circle(cx, py + i * bay_spacing * p_scale, 3, STEEL))
    # dimensions
    parts.append(_dim(px, py + p_h + 10, px + p_w, py + p_h + 10, f"{span:.1f} m (span)", 8, "h"))
    parts.append(_dim(px - 24, py, px - 24, py + p_h, f"{length:.1f} m (length)", 10, "v"))
    # bay spacing
    if p_h > 50:
        parts.append(_dim(px + p_w + 10, py, px + p_w + 10, py + bay_spacing * p_scale, f"{bay_spacing:.1f} m (bay)", 8, "v"))

    # ----- END ELEVATION -----
    ex, ey = 60, py + p_h + 70
    e_scale = min(190 / span, 140 / (eave + rise))
    e_w = span * e_scale

    parts.append(_text(ex + e_w / 2, ey - 10, "END ELEVATION", FS, INK, weight="700"))
    # ground line
    parts.append(_hline(ex - 10, ey + eave * e_scale + 8, ex + e_w + 10, ey + eave * e_scale + 8, INK_MU, 1.0, "2,2"))
    # portal frame
    parts.append(_frame_path(span, eave, rise, ex, ey, e_scale))
    # GL label
    parts.append(_text(ex + e_w + 14, ey + eave * e_scale + 8, "GL", FS_SM, INK_MU, "start"))
    # eave dim
    parts.append(_dim(ex - 20, ey, ex - 20, ey + eave * e_scale, f"{eave:.1f} m", 8, "v"))
    # apex dim
    parts.append(_dim(ex - 20, ey, ex - 20, ey - rise * e_scale, f"rise {rise:.2f} m", 8, "v"))
    # span dim
    parts.append(_dim(ex, ey + eave * e_scale + 20, ex + e_w, ey + eave * e_scale + 20, f"{span:.1f} m", 8, "h"))

    # ----- SIDE ELEVATION -----
    sx, sy = ex + e_w + 60, ey
    s_scale = min(380 / length, 140 / (eave + rise + 5))
    s_w = length * s_scale
    s_h = eave * s_scale

    parts.append(_text(sx + s_w / 2, sy - 10, "SIDE ELEVATION", FS, INK, weight="700"))
    # ground line
    parts.append(_hline(sx - 10, sy + s_h + 8, sx + s_w + 10, sy + s_h + 8, INK_MU, 1.0, "2,2"))
    # building outline
    ridge_y_s = sy - rise * s_scale
    side_path = (f"M{sx:.1f},{sy+s_h:.1f} L{sx:.1f},{sy:.1f} "
                 f"L{sx+s_w/2:.1f},{ridge_y_s:.1f} "
                 f"L{sx+s_w:.1f},{sy:.1f} L{sx+s_w:.1f},{sy+s_h:.1f}")
    parts.append(_path(side_path, STEEL, LW_MAIN))
    # frame lines
    for i in range(n_bays + 1):
        fx = sx + i * bay_spacing * s_scale
        parts.append(_hline(fx, sy, fx, sy + s_h, STEEL, 1.5 if i in (0, n_bays) else 0.8, "" if i in (0, n_bays) else "4,3"))
    # GL
    parts.append(_text(sx + s_w + 14, sy + s_h + 8, "GL", FS_SM, INK_MU, "start"))
    # length dim
    parts.append(_dim(sx, sy + s_h + 20, sx + s_w, sy + s_h + 20, f"{length:.1f} m", 8, "h"))
    # eave dim
    parts.append(_dim(sx - 20, sy, sx - 20, sy + s_h, f"{eave:.1f} m eave", 8, "v"))

    # ----- title block labels -----
    parts.append(_text(50, H - 55, f"Project: {p.name}   Location: {p.location}   Span {p.span} m × {length:.0f} m length × {eave} m eave", FS, INK, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"General Arrangement  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 2 — Portal frame elevation (dimensioned)
# ═══════════════════════════════════════════════════════════════════════════════

def portal_elevation(p: PebInput) -> str:
    W, H = 900, 560
    g    = geometry(p)
    span, eave, rise = p.span, p.eave_height, g["rise"]
    cr   = p.crane
    eq   = seismic(p)
    ld   = loads_kn_per_m(p)
    wp   = wind_pressure(p)

    # drawing area occupies 60..840 × 40..460
    da_w, da_h = 780, 420
    ox, oy = 60, 40

    scale = min(da_w / (span + 4), da_h / (eave + rise + 2))
    frame_w = span * scale
    frame_h = eave * scale
    apex_x  = ox + frame_w / 2
    apex_y  = oy + 10
    col_bot = oy + 10 + frame_h + rise * scale

    # column depth indicator
    _, _, col_depth = SECTIONS.get(p.column, (None, None, 0.6))
    _, _, raf_depth = SECTIONS.get(p.rafter, (None, None, 0.5))
    cd = min(max(col_depth * scale * 15, 6), 40)   # visual thickness, canvas-safe
    rd = min(max(raf_depth * scale * 10, 4), 20)

    parts = []

    # ground hatching
    gl_y = col_bot + 10
    parts.append(_hline(ox - 20, gl_y, ox + frame_w + 20, gl_y, INK_MU, 1.0, "2,2"))
    for hx in range(int(ox - 20), int(ox + frame_w + 20), 10):
        parts.append(_hline(hx, gl_y, hx + 8, gl_y + 8, INK_MU, 0.6))
    parts.append(_text(ox + frame_w + 25, gl_y + 4, "G.L.", FS_SM, INK_MU, "start"))

    # columns (thick rect)
    left_cx  = ox
    right_cx = ox + frame_w
    # left column
    parts.append(_rect(left_cx - cd / 2, oy + 10, cd, frame_h, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    # right column
    parts.append(_rect(right_cx - cd / 2, oy + 10, cd, frame_h, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))

    # rafters (diagonal thick lines)
    # left rafter
    left_rafter = (f"M{left_cx:.1f},{oy+10:.1f} "
                   f"L{apex_x:.1f},{apex_y:.1f}")
    right_rafter = (f"M{apex_x:.1f},{apex_y:.1f} "
                    f"L{right_cx:.1f},{oy+10:.1f}")
    # draw as filled trapezoid (approximate)
    slope_ang = math.atan2(rise * scale, frame_w / 2)
    perp_dx = math.sin(slope_ang) * rd / 2
    perp_dy = math.cos(slope_ang) * rd / 2
    for cx, sign in ((left_cx, 1), (right_cx, -1)):
        d1 = (f"M{cx:.1f},{oy+10:.1f} "
              f"L{apex_x:.1f},{apex_y:.1f} "
              f"L{apex_x+sign*perp_dx:.1f},{apex_y+perp_dy:.1f} "
              f"L{cx+sign*perp_dx:.1f},{oy+10+perp_dy:.1f} Z")
        parts.append(_path(d1, STEEL, LW_MAIN, fill="#d0d8e8"))

    # haunch at eaves (triangular wedge)
    hf = p.haunch_factor
    if hf > 1.0:
        haunch_len = 0.1 * span * scale   # visual haunch length ~10% span
        haunch_ext = (hf - 1.0) * raf_depth * scale * 15  # extra depth
        for cx, ang_sign in ((left_cx, 1), (right_cx, -1)):
            hx2 = cx + ang_sign * haunch_len
            # wedge
            d_h = (f"M{cx:.1f},{oy+10+frame_h*0.0:.1f} "
                   f"L{hx2:.1f},{oy+10+haunch_ext:.1f} "
                   f"L{cx:.1f},{oy+10:.1f} Z")
            parts.append(_path(d_h, STEEL, 1.2, fill="#b0bed4"))
        parts.append(_text(left_cx - 20, oy + 10 + 14, f"haunch ×{hf:.2f}", FS_SM, INK_MU, "end"))

    # crane bracket
    bh = cr.bracket_height * scale + oy + 10 + rise * scale
    for cx, sign in ((left_cx, 1), (right_cx, -1)):
        bx = cx + sign * 18
        parts.append(_hline(cx, bh, bx, bh, STEEL, 2.0))
        parts.append(_rect(bx - 4, bh - 8, 8, 16, fill="#c0c8d8", stroke=STEEL, sw=1.5))
        parts.append(_text(cx + sign * 28, bh - 4, f"CRB @ {cr.bracket_height:.1f} m", FS_SM, INK_MU, "start" if sign > 0 else "end"))

    # pin supports (triangle at base)
    for cx in (left_cx, right_cx):
        pts = f"{cx},{col_bot} {cx-8},{col_bot+12} {cx+8},{col_bot+12}"
        parts.append(f'<polygon points="{pts}" fill="{CANVAS}" stroke="{STEEL}" stroke-width="{LW_THIN}"/>')
        # anchor dots
        parts.append(_bolt_circle(cx - 6, col_bot + 14, 3, STEEL))
        parts.append(_bolt_circle(cx + 6, col_bot + 14, 3, STEEL))

    # apex ridge
    parts.append(_bolt_circle(apex_x, apex_y, 4, STEEL))
    parts.append(_text(apex_x, apex_y - 8, "RIDGE SPLICE", FS_SM, INK_MU))

    # ----- DIMENSIONS -----
    # span
    parts.append(_dim(left_cx, col_bot + 32, right_cx, col_bot + 32, f"{span:.1f} m (span)", 10, "h"))
    # eave height
    parts.append(_dim(right_cx + 32, oy + 10, right_cx + 32, oy + 10 + frame_h, f"{eave:.1f} m eave", 10, "v"))
    # rise
    parts.append(_dim(right_cx + 32, apex_y, right_cx + 32, oy + 10, f"rise {rise:.2f} m", 10, "v"))
    # bracket height
    parts.append(_dim(left_cx - 32, oy + 10 + rise * scale + frame_h - cr.bracket_height * scale,
                      left_cx - 32, col_bot, f"{cr.bracket_height:.1f} m bracket", 10, "v"))

    # ----- LOAD ANNOTATIONS -----
    la_x = right_cx + 90
    la_y = oy + 10
    parts.append(_text(la_x, la_y, "DESIGN LOADS (unfactored line loads, internal frame)", FS, INK, "start", "700"))
    items = [
        f"Dead (DL):    {ld['dead']:.2f} kN/m",
        f"Live (LL):    {ld['live']:.2f} kN/m",
        f"Wind roof:    {ld['wind_roof']:.2f} kN/m",
        f"Wind WW wall: {ld['wind_wall_windward']:.2f} kN/m",
        f"Wind LW wall: {ld['wind_wall_leeward']:.2f} kN/m",
        f"Pz = {wp['pz']:.3f} kN/m²  Vz={wp['vz']:.1f} m/s",
        f"Seismic Ah = {eq['ah']:.4f}  T = {eq['T']:.3f} s",
        f"Base shear = {eq['base_shear_kn']:.1f} kN",
        f"EOT crane: {p.crane.capacity_kn:.0f} kN  Vmax={p.crane.vertical_kn:.0f} kN  H={p.crane.lateral_kn:.0f} kN",
        f"Sections:  col {p.column}  rafter {p.rafter}  haunch ×{p.haunch_factor:.2f}",
        f"Bay spacing: {p.bay_spacing:.1f} m × {p.n_bays} bays = {p.bay_spacing*p.n_bays:.1f} m",
        f"Code: {p.design_code}",
    ]
    for i, it in enumerate(items):
        parts.append(_text(la_x, la_y + 18 + i * 16, it, FS_SM, INK, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Portal Frame Elevation  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 3 — Column detail
# ═══════════════════════════════════════════════════════════════════════════════

def column_detail(p: PebInput) -> str:
    W, H = 760, 560
    _, _, depth = SECTIONS.get(p.column, (None, None, 0.6))
    bf, tf, tw, status = SECTION_GEOMETRY.get(p.column, (250.0, 16.0, 8.0, "approximate"))
    h = p.eave_height
    cr = p.crane
    bh = cr.bracket_height

    # Scale so the drawn column (eave height + base-plate / dimension allowance)
    # fits inside the sheet with margin, whatever the eave height or depth.
    sc = Viewport(W, H, pad=45).fit(max(depth * 1.8, bf / 1000.0) + 0.4, h + 1.2)._s
    ox, oy = 180, 40
    col_h = h * sc
    d_px  = max(depth * sc * 1.8, 20)  # column depth in px (exaggerated for clarity)
    flange_t = max(d_px * 0.08, 3)
    web_t    = max(d_px * 0.04, 2)

    parts = []
    parts.append(_text(ox, oy - 12, "COLUMN DETAIL — Elevation & Cross-section", FS_TITLE, INK, weight="700"))

    # ----- ELEVATION -----
    # outer column box
    cx = ox + 40
    parts.append(_rect(cx - d_px / 2, oy, d_px, col_h, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    # web centre line
    parts.append(_hline(cx, oy, cx, oy + col_h, INK_MU, 0.5, "4,2"))
    # flanges (horizontal lines at top and bottom)
    parts.append(_hline(cx - d_px / 2, oy, cx + d_px / 2, oy, STEEL, 2.5))
    parts.append(_hline(cx - d_px / 2, oy + col_h, cx + d_px / 2, oy + col_h, STEEL, 2.5))
    # intermediate stiffeners (at bracket level, 1/3 h, 2/3 h)
    for frac in (bh / h, 1 / 3, 2 / 3):
        sy_px = oy + frac * col_h
        parts.append(_hline(cx - d_px / 2, sy_px, cx + d_px / 2, sy_px, STEEL, 1.5, "2,2"))
        parts.append(_text(cx + d_px / 2 + 6, sy_px + 4, "STIFFENER PL.", FS_SM, INK_MU, "start"))

    # bracket at bracket_height
    bk_y = oy + bh * sc
    bk_ext = 36
    parts.append(_rect(cx + d_px / 2, bk_y - 12, bk_ext, 24, fill="#c0c8d8", stroke=STEEL, sw=1.5))
    parts.append(_text(cx + d_px / 2 + bk_ext + 4, bk_y + 4, f"CRANE BRACKET @ {bh:.2f} m", FS_SM, INK_MU, "start"))

    # base plate
    bp_w = d_px + 40
    parts.append(_rect(cx - bp_w / 2, oy + col_h, bp_w, 10, fill="#b0b8c8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_text(cx, oy + col_h + 20, "BASE PLATE (see Sheet 7)", FS_SM, INK_MU))

    # dimension lines
    parts.append(_dim(cx - d_px / 2 - 24, oy, cx - d_px / 2 - 24, oy + col_h, f"{h:.1f} m col ht.", 10, "v"))
    parts.append(_dim(cx - d_px / 2, oy + col_h + 28, cx + d_px / 2, oy + col_h + 28, f"{depth*1000:.0f} col depth (mm)", 8, "h"))
    parts.append(_dim(cx - d_px / 2 - 48, oy, cx - d_px / 2 - 48, oy + bh * sc, f"{bh:.2f} m bracket ht.", 10, "v"))

    # ----- CROSS SECTION (I-section) -----
    xs_cx = ox + 320
    xs_cy = oy + col_h / 2
    xs_sc = 40  # mm -> px for cross section
    # flanges
    bf_mm = bf      # from SECTION_GEOMETRY (no longer hardcoded 250)
    tf_mm = tf
    tw_mm = tw
    hw_mm = depth * 1000 - 2 * tf_mm

    bf_px = bf_mm * xs_sc / 400
    tf_px = tf_mm * xs_sc / 400
    tw_px = tw_mm * xs_sc / 400
    hw_px = hw_mm * xs_sc / 400

    parts.append(_text(xs_cx, oy - 12, "X-SECTION (indicative proportions)", FS, INK, weight="700"))
    # top flange
    parts.append(_rect(xs_cx - bf_px / 2, xs_cy - hw_px / 2 - tf_px, bf_px, tf_px, fill="#d0d8e8", stroke=STEEL, sw=1.5))
    # web
    parts.append(_rect(xs_cx - tw_px / 2, xs_cy - hw_px / 2, tw_px, hw_px, fill="#d0d8e8", stroke=STEEL, sw=1.5))
    # bottom flange
    parts.append(_rect(xs_cx - bf_px / 2, xs_cy + hw_px / 2, bf_px, tf_px, fill="#d0d8e8", stroke=STEEL, sw=1.5))

    # annotation
    ann = [
        f"Section: {p.column}",
        f"Depth d = {depth*1000:.0f} mm",
        f"Bf ≈ {bf:.0f} mm ({status})",
        f"Tf ≈ {tf:.0f} mm",
        f"Tw ≈ {tw:.0f} mm",
        "(Verify actual section properties)",
    ]
    for i, a in enumerate(ann):
        parts.append(_text(xs_cx + bf_px / 2 + 10, xs_cy - hw_px / 2 + i * 15, a, FS_SM, INK, "start"))

    # stiffener detail note
    parts.append(_notice(50, H - 60, "* Stiffener plates and bracket welded per IS 816. Weld size ≥ 6 mm fillet. Subject to connection design — not issued for construction."))
    parts.append(_notice(50, H - 44, f"* Section {p.column} used as prismatic column proxy — verify built-up member sizing with STAAD."))
    parts.append(_notice(50, H - 28, f"Section geometry status: {status} — verify against IS 808 / fabricator detail."))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Column Detail  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 4 — Rafter detail
# ═══════════════════════════════════════════════════════════════════════════════

def rafter_detail(p: PebInput) -> str:
    W, H = 900, 520
    g   = geometry(p)
    span, rise = p.span, g["rise"]
    raf_len = g["rafter_len"]
    hf  = p.haunch_factor
    _, _, raf_depth = SECTIONS.get(p.rafter, (None, None, 0.5))

    ox, oy = 60, 60
    sc = min(560 / span * 0.5, 300 / (rise + raf_depth * 3))
    rh = span / 2 * sc
    rv = rise * sc

    parts = []
    parts.append(_text(ox + rh, oy - 20, "RAFTER DETAIL — Half-span (symmetric)", FS_TITLE, INK, weight="700"))

    # half rafter outline
    # eave point (left), apex (right)
    ex, ey = ox, oy + rv + 20
    ax, ay = ox + rh, oy + 20
    slope = math.atan2(rise, span / 2)
    rd_px  = max(raf_depth * sc * 2.5, 8)
    perp_dx = math.sin(slope) * rd_px
    perp_dy = math.cos(slope) * rd_px

    # rafter trapezoid
    if hf > 1.0:
        # tapered: deeper at eave, shallow at apex
        hd_px = rd_px * hf
        rafter_path = (
            f"M{ex:.1f},{ey:.1f} L{ax:.1f},{ay:.1f} "
            f"L{ax+perp_dx:.1f},{ay+perp_dy:.1f} "
            f"L{ex+hd_px*math.sin(slope):.1f},{ey+hd_px*math.cos(slope):.1f} Z"
        )
    else:
        rafter_path = (
            f"M{ex:.1f},{ey:.1f} L{ax:.1f},{ay:.1f} "
            f"L{ax+perp_dx:.1f},{ay+perp_dy:.1f} "
            f"L{ex+perp_dx:.1f},{ey+perp_dy:.1f} Z"
        )
    parts.append(_path(rafter_path, STEEL, LW_MAIN, fill="#d0d8e8"))

    # web stiffeners (at 1/4 and 3/4 of half span)
    for frac in (0.25, 0.5, 0.75):
        sx = ex + frac * rh
        sy = ey - frac * rv
        # perpendicular stiffener line
        parts.append(_hline(sx - perp_dx * 0.6, sy - perp_dy * 0.6,
                             sx + perp_dx * 0.6, sy + perp_dy * 0.6,
                             STEEL, 1.5, "2,2"))

    # splice at mid span
    ms_x, ms_y = ox + rh * 0.5, oy + rv * 0.5 + 20
    parts.append(_bolt_circle(ms_x, ms_y, 5, INK_MU))
    parts.append(_text(ms_x, ms_y - 10, "SPLICE (if reqd)", FS_SM, INK_MU))

    # apex detail
    parts.append(_bolt_circle(ax, ay, 5, STEEL))
    parts.append(_text(ax + 10, ay, "RIDGE SPLICE (Sheet 6)", FS_SM, INK_MU, "start"))

    # dimensions
    parts.append(_dim(ex, ey + 28, ax, ey + 28, f"L/2 = {span/2:.2f} m", 8, "h"))
    parts.append(_dim(ax + 24, ay, ax + 24, ey, f"rise = {rise:.2f} m", 10, "v"))
    parts.append(_dim(ex - 20, ey, ex - 20, ey + rd_px * 1.5, f"rafter depth ≈ {raf_depth*1000:.0f} mm", 10, "v"))
    if hf > 1.0:
        parts.append(_dim(ex + 24, ey, ex + 24, ey + (hf - 1) * rd_px, f"haunch extra = ×{hf:.2f}", 10, "v"))

    # section info
    parts.append(_text(ox + rh + 60, oy + 40, f"Rafter section: {p.rafter}", FS, INK, "start", "700"))
    parts.append(_text(ox + rh + 60, oy + 60, f"Rafter length (half): {raf_len:.3f} m", FS_SM, INK, "start"))
    parts.append(_text(ox + rh + 60, oy + 76, f"Haunch factor: {hf:.2f}", FS_SM, INK, "start"))
    parts.append(_text(ox + rh + 60, oy + 92, f"Slope: {p.roof_slope_deg:.2f}°", FS_SM, INK, "start"))
    parts.append(_notice(ox + rh + 60, oy + 110, "Tapered depth is schematic only."))
    parts.append(_notice(ox + rh + 60, oy + 126, "Verify plate thicknesses in STAAD."))

    # weld symbols
    for wx, wy in ((ex + rh * 0.2, ey - rv * 0.2 + 10), (ex + rh * 0.6, ey - rv * 0.6 + 10)):
        parts.append(_weld_symbol(wx, wy))
    parts.append(_text(ox, H - 56, "* All web-flange welds: continuous fillet, ≥ 6 mm. Stiffeners: double-sided fillet. Connections per IS 816.", FS_SM, INK_MU, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Rafter Detail  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 5 — Knee connection (eave haunch)
# ═══════════════════════════════════════════════════════════════════════════════

def knee_connection(p: PebInput) -> str:
    W, H = 760, 580
    _, _, col_d = SECTIONS.get(p.column, (None, None, 0.6))
    _, _, raf_d = SECTIONS.get(p.rafter, (None, None, 0.5))
    bf, _tf, _tw, status = SECTION_GEOMETRY.get(p.column, (250.0, 16.0, 8.0, "approximate"))
    hf = p.haunch_factor
    slope = math.radians(p.roof_slope_deg)

    sc   = 180.0   # 1 m = 180 px
    cx, cy = 300, 300
    cd_px = col_d * sc
    rd_px = raf_d * sc * hf    # haunch depth
    bf_px = min(bf / 1000.0 * sc, 50)  # flange width from SECTION_GEOMETRY

    parts = []
    parts.append(_text(380, 20, "KNEE (EAVE) CONNECTION DETAIL", FS_TITLE, INK, weight="700"))
    parts.append(_text(380, 36, "(Left column–rafter joint, internal frame)", FS_SM, INK_MU))

    # column box
    parts.append(_rect(cx - cd_px / 2, cy - cd_px * 2, cd_px, cd_px * 2.5, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_text(cx, cy - cd_px * 2 - 10, "COLUMN", FS_SM, INK, weight="700"))

    # rafter outline departing at slope
    r_len = 160
    rax = cx + r_len * math.cos(slope)
    ray = cy - rd_px - r_len * math.sin(slope)
    rafter_path = (
        f"M{cx - cd_px*0.0:.1f},{cy - rd_px:.1f} "
        f"L{rax:.1f},{ray:.1f} "
        f"L{rax:.1f},{ray + rd_px:.1f} "
        f"L{cx:.1f},{cy:.1f} Z"
    )
    parts.append(_path(rafter_path, STEEL, LW_MAIN, fill="#d0d8e8"))
    parts.append(_text(rax + 10, (cy - rd_px + ray) / 2, "RAFTER", FS_SM, INK, "start", "700"))

    # end plate (vertical, at column face)
    ep_w = 10
    parts.append(_rect(cx + cd_px / 2, cy - rd_px - 4, ep_w, rd_px + 10, fill="#b8c4d8", stroke=STEEL, sw=1.5))
    parts.append(_text(cx + cd_px / 2 + ep_w + 4, cy - rd_px / 2, "END PLATE", FS_SM, INK_MU, "start"))

    # stiffener at top flange level
    parts.append(_hline(cx - cd_px / 2, cy - rd_px, cx + cd_px / 2, cy - rd_px, STEEL, 2.0))
    parts.append(_text(cx - cd_px / 2 - 4, cy - rd_px - 4, "STIFFENER", FS_SM, INK_MU, "end"))

    # bolts on end plate (3 rows, 2 columns)
    for row in range(3):
        bolt_y = cy - rd_px * 0.8 + row * rd_px * 0.3
        for bcol in (cx + cd_px / 2 + ep_w * 0.3, cx + cd_px / 2 + ep_w * 0.7):
            parts.append(_bolt_circle(bcol, bolt_y, 4))
    parts.append(_text_lines(cx + cd_px / 2 + ep_w + 4, cy + 20,
                             ["M20/M24 HSFG bolts", "(quantity from design)"],
                             FS_SM, INK_MU, "start"))

    # weld symbols on column-to-stiffener
    parts.append(_weld_symbol(cx - cd_px / 2 + 8, cy - rd_px + 4))
    parts.append(_weld_symbol(cx + cd_px / 2 - 24, cy - rd_px + 4))

    # dimensions
    parts.append(_dim(cx - cd_px / 2 - 28, cy - rd_px, cx - cd_px / 2 - 28, cy, f"{rd_px/sc*1000:.0f} mm haunch d", 10, "v"))
    parts.append(_dim(cx - cd_px / 2, cy + 20, cx + cd_px / 2, cy + 20, f"{col_d*1000:.0f} mm col d", 8, "h"))
    parts.append(_dim(cx + cd_px / 2, cy + 20, cx + cd_px / 2 + ep_w, cy + 20, "ep", 8, "h"))

    # notes
    notes = [
        "1. End plate full-penetration butt welds to rafter flanges.",
        "2. Web stiffeners aligned with rafter flanges (both sides of column web).",
        "3. Bolts: HSFG grade 8.8 / 10.9 — quantity and size from STAAD analysis.",
        "4. All plates grade IS 2062 E250. Weld electrodes E70.",
        "5. NOT ISSUED FOR CONSTRUCTION — verify all dimensions and forces.",
    ]
    for i, n in enumerate(notes):
        col_n = INK_MU if i < 4 else WARN_CLR
        parts.append(_text(60, H - 118 + i * 15, n, FS_SM, col_n, "start"))
    parts.append(_notice(60, H - 40, f"Section geometry status: {status} — verify against IS 808 / fabricator detail."))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Knee Connection Detail  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 6 — Ridge connection
# ═══════════════════════════════════════════════════════════════════════════════

def ridge_connection(p: PebInput) -> str:
    W, H = 760, 520
    _, _, raf_d = SECTIONS.get(p.rafter, (None, None, 0.5))
    slope = math.radians(p.roof_slope_deg)

    sc   = 200.0
    cx, cy = 380, 240
    rd_px = raf_d * sc * 0.7    # draw slightly smaller

    parts = []
    parts.append(_text(cx, 22, "RIDGE CONNECTION DETAIL", FS_TITLE, INK, weight="700"))
    parts.append(_text(cx, 38, "(Apex splice — symmetric)", FS_SM, INK_MU))

    r_len = 180
    for side, ang_sign in (("left", -1), ("right", 1)):
        rax = cx + ang_sign * r_len * math.cos(slope)
        ray = cy - r_len * math.sin(slope)
        perp_dx = math.sin(slope) * rd_px * ang_sign
        perp_dy = math.cos(slope) * rd_px
        path = (f"M{cx:.1f},{cy:.1f} "
                f"L{rax:.1f},{ray:.1f} "
                f"L{rax - perp_dx:.1f},{ray + perp_dy:.1f} "
                f"L{cx - perp_dx:.1f},{cy + perp_dy:.1f} Z")
        parts.append(_path(path, STEEL, LW_MAIN, fill="#d0d8e8"))
        parts.append(_text(cx + ang_sign * (r_len * 0.5), cy - r_len * 0.5 * math.sin(slope) - 12,
                           f"{side.upper()} RAFTER", FS_SM, INK, weight="700"))
        # end plate at apex
        ep_thick = 8
        ep_h = int(rd_px * 1.2)
        # rotate end plate to perpendicular to rafter
        ep_x = cx - perp_dx * 0.5
        ep_y = cy - rd_px * 0.3
        for n_bolt in range(2):
            by = cy - rd_px * 0.15 + n_bolt * rd_px * 0.5
            parts.append(_bolt_circle(cx + ang_sign * 5, by, 4))

    # cover plates top and bottom
    cp_len = 80
    cp_h   = 8
    parts.append(_rect(cx - cp_len / 2, cy - rd_px - cp_h, cp_len, cp_h, fill="#b0bdd0", stroke=STEEL, sw=1.5))
    parts.append(_rect(cx - cp_len / 2, cy + rd_px * 0.0, cp_len, cp_h, fill="#b0bdd0", stroke=STEEL, sw=1.5))
    parts.append(_text(cx + cp_len / 2 + 4, cy - rd_px - cp_h / 2 + 4, "COVER PL.", FS_SM, INK_MU, "start"))
    parts.append(_text(cx + cp_len / 2 + 4, cy + rd_px * 0.0 + cp_h / 2 + 4, "COVER PL.", FS_SM, INK_MU, "start"))

    # dimensions
    parts.append(_dim(cx - r_len * math.cos(slope) - 10, cy + rd_px + 20,
                      cx + r_len * math.cos(slope) + 10, cy + rd_px + 20,
                      f"cover plate L = {cp_len/sc*1000:.0f} mm (indicative)", 8, "h"))
    parts.append(_dim(cx - 20, cy - rd_px, cx - 20, cy + rd_px,
                      f"{raf_d*1000:.0f} mm rafter d", 10, "v"))

    notes = [
        "1. HSFG bolts — number and diameter from connection design.",
        "2. Cover plates 10 mm thick (verify under combined moment + shear).",
        "3. Flange welds: full penetration. Web plate: fillet weld both sides.",
        "4. NOT ISSUED FOR CONSTRUCTION.",
    ]
    for i, n in enumerate(notes):
        col_n = INK_MU if i < 3 else WARN_CLR
        parts.append(_text(60, H - 76 + i * 15, n, FS_SM, col_n, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Ridge Connection  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 7 — Base plate (pinned)
# ═══════════════════════════════════════════════════════════════════════════════

def base_plate(p: PebInput) -> str:
    W, H = 760, 580
    _, _, col_d = SECTIONS.get(p.column, (None, None, 0.6))
    bf, _tf, _tw, status = SECTION_GEOMETRY.get(p.column, (250.0, 16.0, 8.0, "approximate"))

    # indicative base-plate sizing
    bp_len = max(col_d * 1000 + 100, 400)   # mm
    bp_wid = max(bf + 100, 350)              # mm (flange width from SECTION_GEOMETRY)
    bp_thk = 20                             # mm (indicative)
    ab_dia = 24                             # mm anchor bolt
    ab_proj = 500                           # mm above footing
    ab_embed = 400                          # mm into concrete
    # 4 anchor bolts at corners
    ab_lx = bp_len - 100   # bolt gauge length
    ab_bx = bp_wid - 100   # bolt gauge width

    sc = 0.6   # mm -> px

    cx, cy = 380, 180

    parts = []
    parts.append(_text(cx, 22, "BASE PLATE DETAIL — Pinned Base", FS_TITLE, INK, weight="700"))

    # ----- PLAN VIEW -----
    parts.append(_text(cx, 48, "PLAN", FS, INK, weight="700"))
    bpl = bp_len * sc
    bpw = bp_wid * sc
    # plate
    parts.append(_rect(cx - bpl / 2, 56, bpl, bpw, fill="#d8dde8", stroke=STEEL, sw=LW_MAIN))
    # column footprint
    cd_px = col_d * 1000 * sc
    parts.append(_rect(cx - cd_px / 2, 56 + bpw / 2 - cd_px * 0.3, cd_px, cd_px * 0.6, fill="#c0c8d8", stroke=STEEL, sw=1.5))
    # anchor bolts
    for bx in (cx - ab_lx * sc / 2, cx + ab_lx * sc / 2):
        for by in (56 + (bpw - ab_bx * sc) / 2, 56 + (bpw + ab_bx * sc) / 2):
            parts.append(_bolt_circle(bx, by, ab_dia * sc / 2, STEEL))
            # bolt circle line
            parts.append(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="{ab_dia*sc*1.5:.1f}" fill="none" stroke="{HAIRLINE}" stroke-width="0.8" stroke-dasharray="2,2"/>')
    # centre lines
    parts.append(_hline(cx - bpl / 2 - 8, 56 + bpw / 2, cx + bpl / 2 + 8, 56 + bpw / 2, INK_MU, 0.5, "4,2"))
    parts.append(_hline(cx, 56 - 8, cx, 56 + bpw + 8, INK_MU, 0.5, "4,2"))
    # dimensions
    parts.append(_dim(cx - bpl / 2, 56 + bpw + 12, cx + bpl / 2, 56 + bpw + 12, f"{bp_len:.0f} mm", 8, "h"))
    parts.append(_dim(cx + bpl / 2 + 14, 56, cx + bpl / 2 + 14, 56 + bpw, f"{bp_wid:.0f} mm", 10, "v"))
    parts.append(_dim(cx - ab_lx * sc / 2, 56 + bpw + 28, cx + ab_lx * sc / 2, 56 + bpw + 28, f"{ab_lx:.0f} mm bolt gauge", 8, "h"))

    # ----- ELEVATION VIEW -----
    ev_y = 56 + bpw + 72
    parts.append(_text(cx, ev_y - 10, "ELEVATION", FS, INK, weight="700"))
    # pedestal
    ped_w = bpl + 60
    ped_h = 60
    parts.append(_rect(cx - ped_w / 2, ev_y, ped_w, ped_h, fill="#c8d0d8", stroke=RULE, sw=1.5))
    parts.append(_text(cx, ev_y + 36, "RCC PEDESTAL (see Sheet 13)", FS_SM, INK_MU))
    # grout line
    gl_y = ev_y - 6
    parts.append(_rect(cx - bpl / 2, gl_y, bpl, 6, fill="#b8bfc8", stroke=STEEL, sw=1.0))
    parts.append(_text(cx + bpl / 2 + 6, gl_y + 3, "GROUT BED (25–50 mm)", FS_SM, INK_MU, "start"))
    # base plate
    bp_y = gl_y - bp_thk * sc
    parts.append(_rect(cx - bpl / 2, bp_y, bpl, bp_thk * sc, fill="#d8dde8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_text(cx, bp_y - 6, f"BASE PLATE {bp_len}×{bp_wid}×{bp_thk} mm IS 2062 E250", FS_SM, INK))
    # column
    parts.append(_rect(cx - cd_px / 2, bp_y - 50, cd_px, 50, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    # anchor bolts in elevation
    for bx in (cx - ab_lx * sc / 2, cx + ab_lx * sc / 2):
        parts.append(_hline(bx, ev_y - 2, bx, ev_y + ped_h - ab_embed * sc, STEEL, 1.5))
        parts.append(_hline(bx - 6, ev_y + ped_h - ab_embed * sc, bx + 6, ev_y + ped_h - ab_embed * sc, STEEL, 1.5))
        parts.append(_text(bx + 6, ev_y + ped_h - ab_embed * sc - 6,
                           f"M{ab_dia} AB L={ab_embed+ab_proj}mm emb={ab_embed}mm", FS_SM, INK_MU, "start"))
    # plate dimension
    parts.append(_dim(cx + bpl / 2 + 14, bp_y, cx + bpl / 2 + 14, gl_y, f"{bp_thk} mm", 10, "v"))

    notes = [
        f"BASE PLATE: {bp_len}×{bp_wid}×{bp_thk} mm, IS 2062 E250. Sizes indicative — verify under axial+moment+shear.",
        f"ANCHOR BOLTS: 4 × M{ab_dia} IS 1367 grade 8.8, embed {ab_embed} mm + {ab_proj} mm above, with nuts + washers.",
        "GROUT: non-shrink cementitious grout, min 25 mm, max 50 mm, fc ≥ 30 MPa at 28 days.",
        "NOT ISSUED FOR CONSTRUCTION — confirm all anchor forces and pedestal design.",
    ]
    for i, n in enumerate(notes):
        col_n = INK_MU if i < 3 else WARN_CLR
        parts.append(_text(60, H - 76 + i * 15, n, FS_SM, col_n, "start"))
    parts.append(_notice(60, H - 14, f"Section geometry status: {status} — verify against IS 808 / fabricator detail."))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Base Plate & Anchor Bolts  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 8 — Purlin layout
# ═══════════════════════════════════════════════════════════════════════════════

def purlin_layout(p: PebInput) -> str:
    W, H = 900, 540
    span    = p.span
    bay_sp  = p.bay_spacing
    n_bays  = p.n_bays
    length  = bay_sp * n_bays
    slope   = math.radians(p.roof_slope_deg)

    # Indicative purlin spacing: IS 875-2 / typical ~1.5 m
    purlin_spacing_m = 1.5
    n_purlins = max(2, int(span / 2 / purlin_spacing_m) + 1)   # per half-rafter
    sag_rod_bays = max(1, n_bays // 3)   # sag rod every ~3 bays

    ox, oy = 50, 50
    sc_x = min(600 / span, 350 / length)
    # plan-view only (looking down)
    pw = span * sc_x
    ph = length * sc_x

    parts = []
    parts.append(_text(ox + pw / 2, oy - 14, "ROOF PURLIN LAYOUT — Plan (looking down)", FS_TITLE, INK, weight="700"))

    # building outline
    parts.append(_rect(ox, oy, pw, ph, fill="#e8f0fb", stroke=STEEL, sw=LW_MAIN))
    # ridge centre
    parts.append(_hline(ox + pw / 2, oy, ox + pw / 2, oy + ph, INK_MU, 0.8, "4,2"))
    parts.append(_text(ox + pw / 2, oy - 2, "RIDGE", FS_SM, INK_MU))

    # frame lines (bays)
    for i in range(n_bays + 1):
        fy = oy + i * bay_sp * sc_x
        lw = 2.0 if i in (0, n_bays) else 0.8
        parts.append(_hline(ox, fy, ox + pw, fy, STEEL, lw, "" if i in (0, n_bays) else "4,3"))

    # purlin lines (run longitudinally = along building length)
    purlin_xs = []
    for half, sign in ((0, 1), (1, -1)):
        for j in range(1, n_purlins + 1):
            px_offset = j * (span / 2) / (n_purlins + 1)
            purlin_x = ox + pw / 2 + sign * px_offset * sc_x
            purlin_xs.append(purlin_x)
            parts.append(_hline(purlin_x, oy, purlin_x, oy + ph, LINK, 1.2))
            if j == 1:
                parts.append(_text(purlin_x, oy + ph + 12, f"P{j+half*n_purlins}", FS_SM, INK_MU))

    # sag rods (across purlins, every sag_rod_bays bays)
    for i in range(1, n_bays):
        if i % sag_rod_bays == 0:
            sr_y = oy + i * bay_sp * sc_x
            for half, sign in ((0, 1), (1, -1)):
                for j in range(len(purlin_xs) // 2):
                    p1x = ox + pw / 2 + sign * (j + 0.5) * (span / 2) / (n_purlins + 1) * sc_x
                    p2x = ox + pw / 2 + sign * (j + 1.5) * (span / 2) / (n_purlins + 1) * sc_x
                    parts.append(_hline(p1x, sr_y, p2x, sr_y, PRIMARY, 1.2, "2,2"))
            parts.append(_text(ox + pw + 6, sr_y + 4, "SAG ROD", FS_SM, PRIMARY, "start"))

    # dimensions
    parts.append(_dim(ox, oy + ph + 24, ox + pw, oy + ph + 24, f"{span:.1f} m span", 8, "h"))
    parts.append(_dim(ox - 24, oy, ox - 24, oy + ph, f"{length:.1f} m", 10, "v"))
    if n_purlins > 0:
        # purlin_xs[0] is already absolute; dimension the true spacing from the
        # first purlin to the ridge rather than double-adding the plan origin.
        parts.append(_dim(purlin_xs[0], oy + ph + 42, ox + pw / 2, oy + ph + 42,
                          f"purlin sp. ≈ {span/2/(n_purlins+1):.2f} m", 8, "h"))

    # legend
    lx, ly = ox + pw + 50, oy + 30
    parts.append(_text(lx, ly, "LEGEND", FS, INK, "start", "700"))
    parts.append(_hline(lx, ly + 14, lx + 32, ly + 14, LINK, 1.5))
    parts.append(_text(lx + 36, ly + 18, f"Purlin (Z/C, sp. ≈ {span/2/(n_purlins+1):.2f} m)", FS_SM, INK, "start"))
    parts.append(_hline(lx, ly + 30, lx + 32, ly + 30, PRIMARY, 1.5, "2,2"))
    parts.append(_text(lx + 36, ly + 34, "Sag rod (every 3 bays approx.)", FS_SM, INK, "start"))
    parts.append(_hline(lx, ly + 46, lx + 32, ly + 46, STEEL, 2.0))
    parts.append(_text(lx + 36, ly + 50, "Primary frame", FS_SM, INK, "start"))

    notes = [
        f"Purlin spacing ≈ {span/2/(n_purlins+1):.2f} m (indicative — check IS 875-2 live load and tributary area).",
        "Z or C purlins: depth and thickness from purlin design — not included here (verify separately).",
        "Sag rods: Ø12 or Ø16 round rod (or angle), verify sag under wind uplift + live load.",
    ]
    for i, n in enumerate(notes):
        parts.append(_text(60, H - 56 + i * 15, n, FS_SM, INK_MU, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Purlin Layout  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 9 — Girt layout (side wall)
# ═══════════════════════════════════════════════════════════════════════════════

def girt_layout(p: PebInput) -> str:
    W, H = 760, 520
    h    = p.eave_height
    length = p.bay_spacing * p.n_bays
    n_bays = p.n_bays

    # Indicative girt spacing ~1.5 m
    girt_sp = 1.5
    n_girts = max(2, int(h / girt_sp))

    sc_x = min(500 / length, 350 / h)
    ox, oy = 80, 50
    sw = length * sc_x
    sh = h * sc_x

    parts = []
    parts.append(_text(ox + sw / 2, oy - 14, "GIRT LAYOUT — Side Wall Elevation", FS_TITLE, INK, weight="700"))

    # wall outline
    parts.append(_rect(ox, oy, sw, sh, fill="#f0f4f8", stroke=STEEL, sw=LW_MAIN))

    # ground line
    parts.append(_hline(ox - 10, oy + sh + 6, ox + sw + 10, oy + sh + 6, INK_MU, 1.0, "2,2"))
    parts.append(_text(ox + sw + 14, oy + sh + 10, "G.L.", FS_SM, INK_MU, "start"))

    # frame columns
    for i in range(n_bays + 1):
        fx = ox + i * p.bay_spacing * sc_x
        lw = 3.0 if i in (0, n_bays) else 2.0
        parts.append(_hline(fx, oy, fx, oy + sh, STEEL, lw))

    # girt lines
    for j in range(1, n_girts + 1):
        gy = oy + j * h / (n_girts + 1) * sc_x
        parts.append(_hline(ox, gy, ox + sw, gy, LINK, 1.5))
        parts.append(_text(ox - 6, gy + 4, f"G{j}", FS_SM, INK_MU, "end"))

    # sag rods (at mid-bay, every 3rd bay)
    sag_rod_bays = max(1, n_bays // 3)
    for i in range(1, n_bays):
        if i % sag_rod_bays == 0:
            sr_x = ox + i * p.bay_spacing * sc_x
            parts.append(_hline(sr_x, oy, sr_x, oy + sh, PRIMARY, 1.2, "3,2"))

    # man door (illustrative, in first bay)
    door_w = min(1.2 * sc_x, 20)
    door_h = min(2.1 * sc_x, 36)
    door_x = ox + p.bay_spacing * sc_x * 0.4
    parts.append(_rect(door_x - door_w / 2, oy + sh - door_h, door_w, door_h, fill="#ddeeff", stroke=INK, sw=1.5))
    parts.append(_text(door_x, oy + sh - door_h / 2, "DOOR", FS_SM, INK_MU))

    # dimensions
    parts.append(_dim(ox, oy + sh + 20, ox + sw, oy + sh + 20, f"{length:.1f} m building length", 8, "h"))
    parts.append(_dim(ox - 36, oy, ox - 36, oy + sh, f"{h:.1f} m eave height", 10, "v"))
    parts.append(_dim(ox, oy + sh + 36, ox + p.bay_spacing * sc_x, oy + sh + 36, f"{p.bay_spacing:.1f} m bay", 8, "h"))
    if n_girts > 0:
        parts.append(_dim(ox + sw + 14, oy, ox + sw + 14,
                          oy + h / (n_girts + 1) * sc_x,
                          f"{h/(n_girts+1):.2f} m girt sp.", 10, "v"))

    # legend
    lx, ly = 60, H - 86
    parts.append(_hline(lx, ly, lx + 24, ly, LINK, 1.5))
    parts.append(_text(lx + 28, ly + 4, f"Girt (Z/C, sp. ≈ {h/(n_girts+1):.2f} m)", FS_SM, INK, "start"))
    parts.append(_hline(lx, ly + 16, lx + 24, ly + 16, PRIMARY, 1.2, "3,2"))
    parts.append(_text(lx + 28, ly + 20, "Sag rod (every 3 bays)", FS_SM, INK, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Girt Layout  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 10 — Roof bracing
# ═══════════════════════════════════════════════════════════════════════════════

def roof_bracing(p: PebInput) -> str:
    W, H = 900, 540
    span   = p.span
    bay_sp = p.bay_spacing
    n_bays = p.n_bays
    length = bay_sp * n_bays

    ox, oy = 60, 50
    sc_x = min(640 / span, 360 / length)
    pw = span * sc_x
    ph = length * sc_x

    parts = []
    parts.append(_text(ox + pw / 2, oy - 14, "ROOF BRACING PLAN", FS_TITLE, INK, weight="700"))

    # building plan outline
    parts.append(_rect(ox, oy, pw, ph, fill="#f0f4f8", stroke=STEEL, sw=LW_MAIN))
    # ridge
    parts.append(_hline(ox + pw / 2, oy, ox + pw / 2, oy + ph, INK_MU, 0.8, "4,2"))
    # frame lines
    for i in range(n_bays + 1):
        fy = oy + i * bay_sp * sc_x
        lw = 2.0 if i in (0, n_bays) else 1.0
        parts.append(_hline(ox, fy, ox + pw, fy, STEEL, lw, "" if i in (0, n_bays) else "4,3"))

    # X-bracing in first and last bay (each half of roof)
    brace_color = PRIMARY
    for bay_idx in (0, n_bays - 1):
        y1 = oy + bay_idx * bay_sp * sc_x
        y2 = oy + (bay_idx + 1) * bay_sp * sc_x
        for xstart, xend in ((ox, ox + pw / 2), (ox + pw / 2, ox + pw)):
            parts.append(_hline(xstart, y1, xend, y2, brace_color, 1.5, "5,2"))
            parts.append(_hline(xstart, y2, xend, y1, brace_color, 1.5, "5,2"))
    # label
    parts.append(_text(ox + pw * 0.25, oy + bay_sp * sc_x * 0.5 + 4, "X-BRACE", FS_SM, brace_color))
    parts.append(_text(ox + pw * 0.25, oy + (n_bays - 0.5) * bay_sp * sc_x + 4, "X-BRACE", FS_SM, brace_color))

    # longitudinal struts at eaves
    parts.append(_hline(ox, oy, ox, oy + ph, STEEL, 2.0))
    parts.append(_hline(ox + pw, oy, ox + pw, oy + ph, STEEL, 2.0))

    # dimensions
    parts.append(_dim(ox, oy + ph + 16, ox + pw, oy + ph + 16, f"{span:.1f} m span", 8, "h"))
    parts.append(_dim(ox - 24, oy, ox - 24, oy + ph, f"{length:.1f} m length", 10, "v"))
    parts.append(_dim(ox, oy + ph + 32, ox + pw / 2, oy + ph + 32, f"L/2 = {span/2:.1f} m", 8, "h"))
    parts.append(_dim(ox - 40, oy, ox - 40, oy + bay_sp * sc_x, f"{bay_sp:.1f} m bay", 10, "v"))

    # notes
    notes = [
        "X-bracing in first and last bays (each roof half). Confirm bracing bays with STAAD lateral force analysis.",
        "Bracing members: Ø20 or Ø25 round rod (pretensioned) or angle L75×75×6 — verify under EL/WL.",
        "Ridge strut and eave strut (C/Z section) to run full length. Connections at every frame.",
        "NOT ISSUED FOR CONSTRUCTION.",
    ]
    for i, n in enumerate(notes):
        col_n = INK_MU if i < 3 else WARN_CLR
        parts.append(_text(60, H - 72 + i * 15, n, FS_SM, col_n, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Roof Bracing  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 11 — Wall bracing
# ═══════════════════════════════════════════════════════════════════════════════

def wall_bracing(p: PebInput) -> str:
    W, H = 900, 520
    h    = p.eave_height
    span = p.span
    bay_sp  = p.bay_spacing
    n_bays  = p.n_bays
    length  = bay_sp * n_bays

    # Two elevations: end wall (left) + side wall (right)
    ox_e, oy_e = 50, 60     # end wall origin
    sc_e = min(260 / span, 240 / (h + 2))
    ew = span * sc_e
    eh = h * sc_e

    ox_s, oy_s = ew + 120, 60
    sc_s = min(500 / length, 240 / (h + 2))
    sw = length * sc_s
    sh = h * sc_s

    parts = []
    parts.append(_text(ox_e + ew / 2, oy_e - 14, "END WALL BRACING", FS_TITLE, INK, weight="700"))
    parts.append(_text(ox_s + sw / 2, oy_s - 14, "SIDE WALL BRACING", FS_TITLE, INK, weight="700"))

    # end wall
    parts.append(_rect(ox_e, oy_e, ew, eh, fill="#f0f4f8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_hline(ox_e - 10, oy_e + eh + 6, ox_e + ew + 10, oy_e + eh + 6, INK_MU, 1.0, "2,2"))
    # end wall bracing columns (at span/4 and 3span/4 if span > 20 m, else just at edges)
    for cx in (ox_e, ox_e + ew / 2, ox_e + ew) if span > 20 else (ox_e, ox_e + ew):
        parts.append(_hline(cx, oy_e, cx, oy_e + eh, STEEL, 2.0))
    # X-brace end wall left half and right half
    for x1, x2 in ((ox_e, ox_e + ew / 2), (ox_e + ew / 2, ox_e + ew)):
        parts.append(_hline(x1, oy_e, x2, oy_e + eh, PRIMARY, 1.5, "5,2"))
        parts.append(_hline(x1, oy_e + eh, x2, oy_e, PRIMARY, 1.5, "5,2"))
    parts.append(_text(ox_e + ew / 2, oy_e + eh / 2 + 4, "X-BRACE", FS_SM, PRIMARY))
    parts.append(_dim(ox_e, oy_e + eh + 20, ox_e + ew, oy_e + eh + 20, f"{span:.1f} m span", 8, "h"))
    parts.append(_dim(ox_e - 24, oy_e, ox_e - 24, oy_e + eh, f"{h:.1f} m", 10, "v"))

    # side wall
    parts.append(_rect(ox_s, oy_s, sw, sh, fill="#f0f4f8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_hline(ox_s - 10, oy_s + sh + 6, ox_s + sw + 10, oy_s + sh + 6, INK_MU, 1.0, "2,2"))
    for i in range(n_bays + 1):
        fx = ox_s + i * bay_sp * sc_s
        lw = 2.5 if i in (0, n_bays) else 1.5
        parts.append(_hline(fx, oy_s, fx, oy_s + sh, STEEL, lw))
    # X-brace in first and last bays
    for bay_idx in (0, n_bays - 1):
        x1 = ox_s + bay_idx * bay_sp * sc_s
        x2 = ox_s + (bay_idx + 1) * bay_sp * sc_s
        parts.append(_hline(x1, oy_s, x2, oy_s + sh, PRIMARY, 1.5, "5,2"))
        parts.append(_hline(x1, oy_s + sh, x2, oy_s, PRIMARY, 1.5, "5,2"))
    parts.append(_text(ox_s + bay_sp * sc_s / 2, oy_s + sh / 2 + 4, "X-BRACE", FS_SM, PRIMARY))
    parts.append(_text(ox_s + (n_bays - 0.5) * bay_sp * sc_s, oy_s + sh / 2 + 4, "X-BRACE", FS_SM, PRIMARY))
    parts.append(_dim(ox_s, oy_s + sh + 20, ox_s + sw, oy_s + sh + 20, f"{length:.1f} m length", 8, "h"))
    parts.append(_dim(ox_s - 24, oy_s, ox_s - 24, oy_s + sh, f"{h:.1f} m", 10, "v"))
    parts.append(_dim(ox_s, oy_s + sh + 36, ox_s + bay_sp * sc_s, oy_s + sh + 36, f"{bay_sp:.1f} m bay", 8, "h"))

    notes = [
        "Bracing: round rod Ø20/Ø25 (pretensioned) or L75×75×6 angle — size from lateral force analysis.",
        "Bracing bays must align with roof bracing plan (Sheet 10). Confirm in STAAD.",
        "NOT ISSUED FOR CONSTRUCTION.",
    ]
    for i, n in enumerate(notes):
        col_n = INK_MU if i < 2 else WARN_CLR
        parts.append(_text(60, H - 56 + i * 15, n, FS_SM, col_n, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Wall Bracing  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 12 — Crane runway
# ═══════════════════════════════════════════════════════════════════════════════

def crane_runway(p: PebInput) -> str:
    W, H = 900, 580
    cr   = p.crane
    span = p.span
    bay_sp = p.bay_spacing
    n_bays = p.n_bays
    length = bay_sp * n_bays
    bh   = cr.bracket_height

    # Plan view + side elevation
    ox, oy = 60, 50
    sc_p = min(500 / span, 240 / length)
    pw = span * sc_p
    ph = length * sc_p

    parts = []
    parts.append(_text(ox + pw / 2, oy - 14, "CRANE RUNWAY — Plan & Elevation", FS_TITLE, INK, weight="700"))
    parts.append(_text(ox + pw / 2, oy, f"EOT Crane: {cr.capacity_kn:.0f} kN  Vmax={cr.vertical_kn:.0f} kN  H={cr.lateral_kn:.0f} kN  Bracket ht={bh:.1f} m", FS_SM, INK_MU))

    # ----- PLAN -----
    parts.append(_text(ox + pw / 2, oy + 14, "PLAN", FS, INK, weight="700"))
    plan_oy = oy + 24
    # building outline
    parts.append(_rect(ox, plan_oy, pw, ph, fill="#f8f8ff", stroke=HAIRLINE, sw=1.0))
    # runway rails (at ~1/4 and 3/4 span)
    r_offset_px = span * 0.1 * sc_p  # 10% inboard of column face approx
    for rx in (ox + r_offset_px, ox + pw - r_offset_px):
        parts.append(_hline(rx, plan_oy, rx, plan_oy + ph, STEEL, 2.0))
        parts.append(_text(rx, plan_oy - 4, "RUNWAY GIRDER / RAIL", FS_SM, INK_MU))
    # frame lines
    for i in range(n_bays + 1):
        fy = plan_oy + i * bay_sp * sc_p
        parts.append(_hline(ox, fy, ox + pw, fy, STEEL, 1.0, "4,3"))
    # crane bridge (illustrative, one position)
    bridge_y = plan_oy + ph * 0.4
    parts.append(_hline(ox + r_offset_px, bridge_y, ox + pw - r_offset_px, bridge_y, PRIMARY, 3.0))
    parts.append(_text((ox + r_offset_px + ox + pw - r_offset_px) / 2, bridge_y - 6, f"CRANE BRIDGE {cr.capacity_kn:.0f} kN", FS_SM, PRIMARY))
    # hoist trolley
    hoist_x = (ox + r_offset_px + ox + pw - r_offset_px) / 2
    parts.append(_bolt_circle(hoist_x, bridge_y, 7, PRIMARY))
    parts.append(_text(hoist_x, bridge_y + 16, "HOIST", FS_SM, PRIMARY))

    # plan dims
    parts.append(_dim(ox, plan_oy + ph + 12, ox + pw, plan_oy + ph + 12, f"{span:.1f} m span", 8, "h"))
    parts.append(_dim(ox - 24, plan_oy, ox - 24, plan_oy + ph, f"{length:.1f} m length", 10, "v"))
    rw = (pw - 2 * r_offset_px)
    parts.append(_dim(ox + r_offset_px, plan_oy + ph + 28, ox + pw - r_offset_px, plan_oy + ph + 28,
                      f"runway gauge ≈ {span - 2*span*0.1:.1f} m (indicative)", 8, "h"))

    # ----- SIDE ELEVATION -----
    se_ox = ox + pw + 60
    se_oy = plan_oy
    sc_s = min(240 / (p.eave_height + 1), 240 / length)
    se_w = length * sc_s
    se_h = p.eave_height * sc_s
    bk_y_px = se_oy + (p.eave_height - bh) * sc_s

    parts.append(_text(se_ox + se_w / 2, se_oy - 10, "SIDE ELEVATION (schematic)", FS, INK, weight="700"))
    # wall
    parts.append(_rect(se_ox, se_oy, se_w, se_h, fill="#f0f4f8", stroke=STEEL, sw=1.5))
    parts.append(_hline(se_ox - 10, se_oy + se_h + 6, se_ox + se_w + 10, se_oy + se_h + 6, INK_MU, 1.0, "2,2"))
    # bracket level
    parts.append(_hline(se_ox, bk_y_px, se_ox + se_w, bk_y_px, STEEL, 1.5, "2,2"))
    parts.append(_text(se_ox + se_w + 4, bk_y_px + 4, f"CRB @ {bh:.1f} m", FS_SM, INK_MU, "start"))
    # runway girder (at bracket level)
    rg_h = max(0.4 * sc_s, 6)
    parts.append(_rect(se_ox, bk_y_px - rg_h, se_w, rg_h, fill="#c0c8d8", stroke=STEEL, sw=1.5))
    parts.append(_text(se_ox + se_w / 2, bk_y_px - rg_h / 2, "RUNWAY GIRDER (ISMB / built-up)", FS_SM, INK_MU))
    # frame cols
    for i in range(n_bays + 1):
        fx = se_ox + i * bay_sp * sc_s
        lw = 2.0 if i in (0, n_bays) else 1.0
        parts.append(_hline(fx, se_oy, fx, se_oy + se_h, STEEL, lw))
    # dimensions
    parts.append(_dim(se_ox - 24, se_oy, se_ox - 24, se_oy + se_h, f"{p.eave_height:.1f} m eave", 10, "v"))
    parts.append(_dim(se_ox - 40, bk_y_px, se_ox - 40, se_oy + se_h, f"{bh:.1f} m bracket", 10, "v"))

    # notes
    notes = [
        f"Crane capacity: {cr.capacity_kn:.0f} kN. Max wheel load: {cr.vertical_kn:.0f} kN (impact included, verify IS 875-1 impact factor).",
        f"Runway gauge indicative: confirm with crane supplier drawing. Girder section from moving-load analysis.",
        f"Rail: CR80 or as per crane supplier. Clamps or clips; not welded to girder flange.",
        "NOT ISSUED FOR CONSTRUCTION — girder and bracket design from STAAD moving-load run.",
    ]
    for i, n in enumerate(notes):
        col_n = INK_MU if i < 3 else WARN_CLR
        parts.append(_text(60, H - 72 + i * 15, n, FS_SM, col_n, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Crane Runway  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 13 — Foundation / pedestal schematic
# ═══════════════════════════════════════════════════════════════════════════════

def foundation_pedestal(p: PebInput) -> str:
    W, H = 760, 580
    _, _, col_d = SECTIONS.get(p.column, (None, None, 0.6))

    # indicative foundation from column base load
    # very rough: Pu = DL × tributary area × 1.5 (worst case frame)
    trib_area = p.bay_spacing * p.span / 2
    pu_col  = (p.loads.dead + p.loads.live) * trib_area * 1.5  # kN, very rough
    # footing from the project basis bearing capacity (never hardcoded)
    safe_bc = float(p.foundation.sbc_kpa or 0)
    if safe_bc <= 0:
        raise ValueError(
            "foundation.sbc_kpa is unset — set the bearing capacity before "
            "drawing the foundation sheet")
    footing_area = pu_col / safe_bc   # m2
    footing_side = max(math.sqrt(footing_area) * 1.1, 1.0)  # m, square

    ped_w_mm   = max(col_d * 1000 + 200, 600)
    ped_h_mm   = 600
    footing_mm = footing_side * 1000
    cover_mm   = 50
    rebar_dia  = 12

    # Fit the whole plan + elevation stack inside the sheet: the scale is the
    # mm -> px factor bounded by width and by the vertical budget (plan pad,
    # pedestal height, 300 mm footing depth and the fixed margins between them).
    sc = min(0.4, 680.0 / max(footing_mm, 1.0),
             (H - 120.0) / (footing_mm + ped_h_mm + 300.0 + 180.0))
    cx = 380
    grade_y = 220

    parts = []
    parts.append(_text(cx, 22, "COLUMN PEDESTAL & FOOTING — Schematic", FS_TITLE, INK, weight="700"))
    parts.append(_text(cx, 38, "(Indicative proportions — foundation design is SEPARATE)", FS_SM, WARN_CLR))

    # ----- PLAN -----
    plan_y = 56
    parts.append(_text(cx, plan_y - 6, "PLAN", FS, INK, weight="700"))
    fp_px = footing_mm * sc
    pp_px = ped_w_mm * sc
    bp_px = max((col_d * 1000 + 100) * sc, 24)   # base plate
    # footing
    parts.append(_rect(cx - fp_px / 2, plan_y, fp_px, fp_px, fill="#e0d8c8", stroke=RULE, sw=1.5))
    # pedestal
    parts.append(_rect(cx - pp_px / 2, plan_y + (fp_px - pp_px) / 2, pp_px, pp_px, fill="#c8c0b0", stroke=RULE, sw=1.5))
    # base plate
    parts.append(_rect(cx - bp_px / 2, plan_y + (fp_px - bp_px) / 2, bp_px, bp_px, fill="#b8c8d8", stroke=STEEL, sw=1.5))
    # column footprint
    cd_px = col_d * 1000 * sc
    parts.append(_rect(cx - cd_px / 2, plan_y + (fp_px - cd_px) / 2, cd_px, cd_px, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    # centre lines
    parts.append(_hline(cx - fp_px / 2 - 8, plan_y + fp_px / 2, cx + fp_px / 2 + 8, plan_y + fp_px / 2, INK_MU, 0.5, "4,2"))
    parts.append(_hline(cx, plan_y - 8, cx, plan_y + fp_px + 8, INK_MU, 0.5, "4,2"))
    # dimensions
    parts.append(_dim(cx - fp_px / 2, plan_y + fp_px + 10, cx + fp_px / 2, plan_y + fp_px + 10, f"{footing_mm:.0f} mm footing", 8, "h"))
    parts.append(_dim(cx + fp_px / 2 + 14, plan_y, cx + fp_px / 2 + 14, plan_y + fp_px, f"{footing_mm:.0f} mm", 10, "v"))
    parts.append(_dim(cx - pp_px / 2, plan_y + fp_px + 28, cx + pp_px / 2, plan_y + fp_px + 28, f"{ped_w_mm:.0f} mm pedestal", 8, "h"))

    # ----- ELEVATION -----
    ev_y = plan_y + fp_px + 56
    parts.append(_text(cx, ev_y - 6, "ELEVATION / SECTION", FS, INK, weight="700"))
    # footing block
    ft_h = 300 * sc  # 300 mm deep
    ft_w = fp_px
    parts.append(_rect(cx - ft_w / 2, ev_y, ft_w, ft_h, fill="#e0d8c8", stroke=RULE, sw=1.5))
    # footing rebar (4 bottom bars)
    for rb_x in (cx - ft_w / 2 + cover_mm * sc, cx - ft_w / 4, cx + ft_w / 4, cx + ft_w / 2 - cover_mm * sc):
        parts.append(_bolt_circle(rb_x, ev_y + ft_h - cover_mm * sc, 2, RULE))
    # pedestal
    ped_h_px = ped_h_mm * sc
    ped_w_px = pp_px
    parts.append(_rect(cx - ped_w_px / 2, ev_y - ped_h_px, ped_w_px, ped_h_px, fill="#c8c0b0", stroke=RULE, sw=1.5))
    # anchor bolts in elevation
    ab_lx = (ped_w_mm - 100) * sc / 2
    for ab_x in (cx - ab_lx, cx + ab_lx):
        parts.append(_hline(ab_x, ev_y - ped_h_px - 20, ab_x, ev_y, STEEL, 1.5))
        parts.append(_hline(ab_x - 5, ev_y - ped_h_px + 20, ab_x + 5, ev_y - ped_h_px + 20, STEEL, 1.5))
    # base plate
    parts.append(_rect(cx - bp_px / 2, ev_y - ped_h_px - 8, bp_px, 8, fill="#b8c8d8", stroke=STEEL, sw=1.5))
    # ground level line
    parts.append(_hline(cx - ft_w / 2 - 20, ev_y, cx + ft_w / 2 + 20, ev_y, INK_MU, 1.0, "2,2"))
    parts.append(_text(cx + ft_w / 2 + 24, ev_y + 4, "F.G.L.", FS_SM, INK_MU, "start"))
    # dimensions
    parts.append(_dim(cx + ft_w / 2 + 14, ev_y, cx + ft_w / 2 + 14, ev_y + ft_h, f"{300} mm footing depth", 10, "v"))
    parts.append(_dim(cx + ped_w_px / 2 + 14, ev_y - ped_h_px, cx + ped_w_px / 2 + 14, ev_y, f"{ped_h_mm} mm pedestal ht.", 10, "v"))

    # indicative loads label
    parts.append(_text(60, ev_y + ft_h + 20, f"Indicative column base load: {pu_col:.0f} kN (factored, rough — from primary frame only)", FS_SM, INK_MU, "start"))
    parts.append(_notice(60, ev_y + ft_h + 36, f"Footing {footing_mm:.0f}×{footing_mm:.0f} mm: schematic only. Foundation MUST be designed separately on verified base reactions."))

    notes = [
        f"Footing size {footing_mm:.0f}×{footing_mm:.0f}×300 mm indicative (SBC = {safe_bc:.0f} kN/m² from project basis).",
        "Design separate RCC isolated footing per IS 456 on confirmed soil / SBC report.",
        "Confirm founding depth, groundwater, soil type and seismic zone before foundation design.",
    ]
    for i, n in enumerate(notes):
        parts.append(_text(60, H - 56 + i * 15, n, FS_SM, INK_MU, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Foundation & Pedestal  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 14 — Bolt, weld and anchor schedule
# ═══════════════════════════════════════════════════════════════════════════════

def bolt_schedule(p: PebInput) -> str:
    W, H = 900, 560
    parts = []
    parts.append(_text(450, 22, "BOLT, WELD & ANCHOR SCHEDULE", FS_TITLE, INK, weight="700"))
    parts.append(_text(450, 38, "(Quantities INDICATIVE — from connection design, NOT from this table)", FS_SM, WARN_CLR))

    # table header
    headers = ["Connection", "Bolt grade / dia.", "No. bolts (indicative)", "Weld / notes"]
    col_x  = [30, 240, 480, 640]
    col_w  = [210, 240, 160, 240]
    th_y   = 60

    # header row
    parts.append(_rect(30, th_y, W - 60, 24, fill="#ebebeb", stroke=RULE, sw=0.5))
    for i, (hdr, hx) in enumerate(zip(headers, col_x)):
        parts.append(_text(hx + 4, th_y + 15, hdr, FS, INK, "start", "700"))

    rows = [
        ["Knee (eave) end plate",          "M20 / M24 gr.8.8 HSFG",  "8–12 (design)",       "Full pen. butt @ flanges; 6mm fillet web"],
        ["Ridge splice",                    "M20 gr.8.8 HSFG",         "6–8 (design)",        "Cover plate: 10mm fillet"],
        ["Column base plate",               "M24 gr.8.8 anchor bolt",  "4 bolts (design)",    "Fillet @ col-to-plate; non-shrink grout"],
        ["Crane bracket–column",            "M24 gr.8.8 HSFG",         "6–8 (design)",        "Full pen. butt to col web / 8mm fillet"],
        ["Runway girder splice",            "M20 gr.8.8",              "4–6 (design)",        "Flange cover plates + web splice"],
        ["Purlin / girt to rafter / col",   "M12 gr.4.6",             "2 / connection",      "Cleated; self-tapping or bolt"],
        ["Bracing rod turnbuckle",          "M20–M25 grade 8.8 rod",   "1 / brace",           "Pin-pin; pretensioned"],
        ["Sag rod / bracing to purlins",    "M12 nut each end",        "per count",           "Round rod, nut both sides"],
        ["Anchor bolts (each column)",      f"M24 IS 1367 gr.8.8",    "4 bolts",             f"Embed {400} mm, {400+500} mm total"],
    ]

    row_h = 28
    for r_idx, row in enumerate(rows):
        ry = th_y + 24 + r_idx * row_h
        fill = CANVAS if r_idx % 2 == 0 else "#f4f4f4"
        parts.append(_rect(30, ry, W - 60, row_h, fill=fill, stroke=HAIRLINE, sw=0.5))
        for c_idx, (val, hx) in enumerate(zip(row, col_x)):
            parts.append(_text(hx + 4, ry + 17, val, FS_SM, INK, "start"))

    # weld schedule
    wy = th_y + 24 + len(rows) * row_h + 24
    parts.append(_text(30, wy, "WELD SCHEDULE (indicative)", FS, INK, "start", "700"))
    parts.append(_rect(30, wy + 8, W - 60, 24, fill="#ebebeb", stroke=RULE, sw=0.5))
    weld_hdrs = ["Weld location", "Type", "Size", "Notes"]
    weld_col_x = [30, 240, 400, 520]
    for i, (wh, wx) in enumerate(zip(weld_hdrs, weld_col_x)):
        parts.append(_text(wx + 4, wy + 23, wh, FS, INK, "start", "700"))
    weld_rows = [
        ["Flange–web (column built-up)",   "Fillet (continuous)", "8 mm",   "Both sides, full length"],
        ["Flange–web (rafter built-up)",   "Fillet (continuous)", "6 mm",   "Both sides, full length"],
        ["Web stiffener–web",              "Fillet (double-sided)", "6 mm", "Full height"],
        ["Bracket plate–column web",       "Butt + fillet",       "FP",    "Full pen. top / 8mm fillet sides"],
        ["Base plate–column",              "Fillet",              "10 mm", "All round, full length"],
    ]
    for r_idx, row in enumerate(weld_rows):
        ry2 = wy + 32 + r_idx * row_h
        fill = CANVAS if r_idx % 2 == 0 else "#f4f4f4"
        parts.append(_rect(30, ry2, W - 60, row_h, fill=fill, stroke=HAIRLINE, sw=0.5))
        for c_idx, (val, wx) in enumerate(zip(row, weld_col_x)):
            parts.append(_text(wx + 4, ry2 + 17, val, FS_SM, INK, "start"))

    notice_y = H - 72
    parts.append(_notice(30, notice_y, "All quantities, sizes and grades are INDICATIVE. Final bolt/weld schedule from connection design per IS 800 Cl 10/11 or AISC Ch.J."))
    parts.append(_notice(30, notice_y + 15, "HSFG bolts: pretorque as per IS 4000 / AISC Ch.J Table J3.1. Welds: IS 816 / AWS D1.1. Grade 8.8 bolts: not for slip-critical unless noted."))
    parts.append(_notice(30, notice_y + 30, "NOT ISSUED FOR CONSTRUCTION."))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Bolt, Weld & Anchor Schedule  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Sheet 15 — Material schedule (primary steel take-off)
# ═══════════════════════════════════════════════════════════════════════════════

def material_schedule(p: PebInput) -> str:
    W, H = 900, 580
    g = geometry(p)
    n_frames  = p.n_bays + 1
    span      = p.span
    eave      = p.eave_height
    bay_sp    = p.bay_spacing
    n_bays    = p.n_bays
    length    = bay_sp * n_bays
    raf_len   = g["rafter_len"]
    hf        = p.haunch_factor

    ax_c, _, col_d = SECTIONS.get(p.column, (0.015, None, 0.6))
    ax_r, _, raf_d = SECTIONS.get(p.rafter, (0.011, None, 0.5))

    # Approximate weights (kN/m -> kg/m: density 7850 kg/m3 * area)
    DENSITY = 7850   # kg/m3
    kg_m_col = ax_c * DENSITY
    kg_m_raf = ax_r * DENSITY

    # Primary frame quantities
    col_len_per_frame = eave          # 2 columns per frame but 1 column = 1 unit
    raf_len_per_frame = raf_len * 2   # both halves

    items = []
    # Columns
    col_total_len  = 2 * eave * n_frames
    col_total_kg   = col_total_len * kg_m_col
    items.append(("PRIMARY COLUMNS", p.column, 2 * n_frames, f"h = {eave:.1f} m",
                  f"{eave:.2f}", col_total_len, f"{col_total_kg:.0f}"))

    # Rafters
    raf_total_len = raf_len * 2 * n_frames
    raf_total_kg  = raf_total_len * kg_m_raf
    items.append(("PRIMARY RAFTERS", p.rafter, 2 * n_frames, f"L = {raf_len:.3f} m",
                  f"{raf_len:.3f}", raf_total_len, f"{raf_total_kg:.0f}"))

    # Haunch (additional material, approximate)
    if hf > 1.0:
        haunch_ext_len  = 2 * 0.1 * span    # ~10% span per rafter for haunch
        haunch_total_len = haunch_ext_len * n_frames
        haunch_kg = haunch_total_len * kg_m_raf * (hf - 1.0)
        items.append(("HAUNCH PLATES", "PLATE (see note)", 2 * n_frames, f"tapering ×{hf:.2f}",
                      f"{haunch_ext_len/n_frames:.2f}", haunch_total_len, f"{haunch_kg:.0f}"))

    # Crane runway girder (approximate ISMB500)
    ax_rg, _, _ = SECTIONS.get("ISMB500", (0.0110, None, 0.5))
    kg_m_rg     = ax_rg * DENSITY
    rg_total_len = length * 2    # both sides
    rg_total_kg  = rg_total_len * kg_m_rg
    items.append(("CRANE RUNWAY GIRDER", "ISMB500 (indicative)", 2, f"L = {length:.1f} m",
                  f"{length:.1f}", rg_total_len, f"{rg_total_kg:.0f}"))

    # Purlins (Z/C @ 1.5 m spacing — approximate ISMB200 equiv, 22 kg/m)
    n_purlins_total = int(span / 1.5) * (n_bays + 1)
    purlin_len = bay_sp
    purlin_kg_m = 22   # ~Z200 average
    purlin_total_kg = n_purlins_total * purlin_len * purlin_kg_m
    items.append(("ROOF PURLINS (Z/C)", "Z200 or equiv.", n_purlins_total, f"L = {bay_sp:.1f} m",
                  f"{bay_sp:.1f}", n_purlins_total * bay_sp, f"{purlin_total_kg:.0f}"))

    # Girts
    n_girts_per_side = max(2, int(eave / 1.5))
    n_girts_total = n_girts_per_side * 2 * (n_bays + 1)
    girt_len = bay_sp
    girt_total_kg = n_girts_total * girt_len * purlin_kg_m
    items.append(("SIDE GIRTS (Z/C)", "Z200 or equiv.", n_girts_total, f"L = {bay_sp:.1f} m",
                  f"{bay_sp:.1f}", n_girts_total * bay_sp, f"{girt_total_kg:.0f}"))

    # Bracing (round rod)
    brace_len = math.hypot(span, eave) * 2    # 2 bracing bays each face approx
    brace_kg  = brace_len * 2.47 * 2         # 2×2.47 kg/m for Ø20 rod ×2 for X in each bay
    items.append(("BRACING RODS (Ø20)", "Ø20 round rod IS 1786 Fe415", 8, "per brace run",
                  f"{brace_len/8:.2f}", brace_len, f"{brace_kg:.0f}"))

    # Base plates (1 per column)
    n_bp = 2 * n_frames
    bp_wt = 0.6 * 0.4 * 0.02 * 7850   # 600×400×20 mm
    items.append(("BASE PLATES", "IS 2062 E250 PLT 20 mm", n_bp, "600×400×20 mm",
                  "1 pc", n_bp, f"{n_bp * bp_wt:.0f}"))

    # Total primary steel
    total_prim = col_total_kg + raf_total_kg + (haunch_kg if hf > 1.0 else 0) + rg_total_kg
    total_all  = total_prim + purlin_total_kg + girt_total_kg + brace_kg + n_bp * bp_wt
    floor_area = span * length

    parts = []
    parts.append(_text(450, 22, "MATERIAL SCHEDULE — Primary Steel Take-off", FS_TITLE, INK, weight="700"))
    parts.append(_text(450, 38, "(INDICATIVE quantities — verify against fabrication drawings)", FS_SM, WARN_CLR))

    # table
    headers = ["Description", "Section", "No.", "Remark", "Unit L (m)", "Total L (m)", "Mass (kg)"]
    col_x  = [20, 160, 290, 350, 480, 570, 680]
    th_y   = 54
    parts.append(_rect(20, th_y, W - 40, 22, fill="#ebebeb", stroke=RULE, sw=0.5))
    for hx, hdr in zip(col_x, headers):
        parts.append(_text(hx + 2, th_y + 14, hdr, FS_SM, INK, "start", "700"))

    row_h = 24
    for r_idx, row in enumerate(items):
        ry = th_y + 22 + r_idx * row_h
        fill = CANVAS if r_idx % 2 == 0 else "#f4f4f4"
        parts.append(_rect(20, ry, W - 40, row_h, fill=fill, stroke=HAIRLINE, sw=0.4))
        for c_idx, (val, hx) in enumerate(zip(row, col_x)):
            parts.append(_text(hx + 2, ry + 15, str(val), FS_SM, INK, "start"))

    # summary
    sy = th_y + 22 + len(items) * row_h + 10
    parts.append(_rect(20, sy, W - 40, 22, fill="#d8dde8", stroke=RULE, sw=1.0))
    parts.append(_text(24, sy + 14, f"PRIMARY FRAME TOTAL (columns + rafters + haunch + runway girder):", FS_SM, INK, "start", "700"))
    parts.append(_text(W - 24, sy + 14, f"{total_prim:.0f} kg", FS_SM, INK, "end", "700"))
    parts.append(_rect(20, sy + 24, W - 40, 22, fill="#c8d0e0", stroke=RULE, sw=1.0))
    parts.append(_text(24, sy + 38, f"GRAND TOTAL (all items above, excl. connections, cladding, ancillary):", FS_SM, INK, "start", "700"))
    parts.append(_text(W - 24, sy + 38, f"{total_all:.0f} kg", FS_SM, INK, "end", "700"))
    parts.append(_text(24, sy + 56, f"Floor area: {floor_area:.0f} m²   →   {total_all/floor_area:.1f} kg/m² (indicative steel density)", FS_SM, INK_MU, "start"))

    notes = [
        "Connections (bolts, welds, end plates, stiffeners, brackets) are NOT included; allow +15–25% of primary frame.",
        "Purlins, girts: Z/C sizes to be confirmed from purlin design software. Weights based on Z200 average.",
        "Bracing: round rod weight; replace with angle weights if heavy bracing is required.",
        "NOT A BILL OF QUANTITIES — confirm with fabricator before procurement.",
    ]
    for i, n in enumerate(notes):
        col_n = INK_MU if i < 3 else WARN_CLR
        parts.append(_text(20, H - 72 + i * 15, n, FS_SM, col_n, "start"))

    body = "\n".join(parts)
    return _svg(W, H, body, f"Material Schedule  |  {p.name}")


# ── Foundation bridge sheets (sheets 16-17) ───────────────────────────────────

def _design_map(p: PebInput) -> tuple[dict, list[str]]:
    """node -> (SupportLoad, DesignResult | None); notes for anything undesignable.

    One bridge call, never raises: an unavailable engine shows up as an empty
    map plus notes, and the sheets degrade to clearly-marked schematics.
    """
    from . import foundation as bridge

    try:
        out = bridge.design_footings_for_peb(p)
    except Exception as exc:                    # ImportError, CodeViolation, ...
        return {}, [f"footing design unavailable: {exc}"]
    notes = [f"node {e['node']}: {e['error']}" for e in out.get("errors") or []]
    loads = [s for s in out.get("support_loads") or [] if s.N_kN > 0]
    results = list(out.get("results") or [])
    by_node: dict = {}
    for s, r in zip(loads, results):
        by_node[s.node] = (s, r)
    return by_node, notes


def foundation_layout(p: PebInput) -> str:
    """Sheet 16 — column and footing setting-out plan with F marks.

    Pad sizes in the schedule come from the foundation bridge.  Nodes the
    bridge cannot design keep a dashed mark and read "not designed" — the
    sheet never shows a size that was not calculated.
    """
    W, H = 900, 560
    span, bay_sp, n_bays = p.span, p.bay_spacing, p.n_bays
    length = bay_sp * n_bays
    bf, _tf, _tw, _st = SECTION_GEOMETRY.get(p.column, (200.0, 14.0, 8.0, "approximate"))
    _ax, _iz, d_m = SECTIONS[p.column]
    col_mark_m = max(d_m, bf / 1000.0)

    sc = min(500 / span, 360 / length, 20.0)
    ox, oy = 120, 100

    def pt(mx: float, my: float) -> tuple[float, float]:
        return (ox + mx * sc, oy + my * sc)

    by_node, design_notes = _design_map(p)

    parts: list[str] = []
    parts.append(_text(ox, 44, "COLUMN & FOOTING SETTING-OUT PLAN", FS_TITLE, INK, weight="700"))
    parts.append(_text(ox, 62,
                       f"{p.name} — grid 1-{n_bays + 1} x A-C, bay {bay_sp:.2f} m, "
                       f"span {span:.2f} m.  F marks per footing schedule.",
                       FS_SM, INK_MU, "start"))

    for i in range(n_bays + 1):
        x1, y1 = pt(0.0, i * bay_sp)
        x2, y2 = pt(span, i * bay_sp)
        parts.append(_hline(x1, y1, x2, y2, HAIRLINE, 0.9, "12,3,2,3"))
    for gx in (0.0, span / 2.0, span):
        x1, y1 = pt(gx, 0.0)
        x2, y2 = pt(gx, length)
        parts.append(_hline(x1, y1, x2, y2, HAIRLINE, 0.9, "12,3,2,3"))

    node = 0
    for i in range(n_bays + 1):
        for gx in (0.0, span / 2.0, span):
            node += 1
            cx, cy = pt(gx, i * bay_sp)
            half = max(col_mark_m * sc / 2.0, 4.0)
            parts.append(_rect(cx - half, cy - half, 2 * half, 2 * half,
                               fill=STEEL, stroke=STEEL, sw=1.0))
            _load, res = by_node.get(node, (None, None))
            fw = ((max(res.L, res.B) / 1000.0) * sc if res is not None else 2.0 * sc)
            parts.append(_path(
                f"M{cx - fw / 2:.1f},{cy - fw / 2:.1f} h{fw:.1f} v{fw:.1f} h{-fw:.1f} Z",
                INK, 1.0, dash="" if res is not None else "4,3"))
            if i == 0:
                parts.append(_text(cx + fw / 2 + 3, cy + 4, f"F{node}", FS_SM, INK, "start"))

    for label, gx in zip(("A", "B", "C"), (0.0, span / 2.0, span)):
        bx = ox + gx * sc
        parts.append(f'<circle cx="{bx:.1f}" cy="{oy - 26:.1f}" r="9" '
                     f'fill="{CANVAS}" stroke="{INK}" stroke-width="1"/>')
        parts.append(_text(bx, oy - 22, label, FS_SM, INK))
        parts.append(_hline(bx, oy - 17, bx, oy - 4, HAIRLINE, 0.9, "12,3,2,3"))
    for i in range(n_bays + 1):
        by_ = oy + i * bay_sp * sc
        parts.append(f'<circle cx="{ox - 30:.1f}" cy="{by_:.1f}" r="9" '
                     f'fill="{CANVAS}" stroke="{INK}" stroke-width="1"/>')
        parts.append(_text(ox - 30, by_ + 4, str(i + 1), FS_SM, INK))
        parts.append(_hline(ox - 21, by_, ox - 4, by_, HAIRLINE, 0.9, "12,3,2,3"))

    parts.append(_dim(ox, oy + length + 16, ox + span * sc, oy + length + 16,
                      f"{span * 1000:.0f} (span)", 8, "h"))
    parts.append(_dim(ox - 56, oy, ox - 56, oy + length, f"{length * 1000:.0f}", 10, "v"))
    parts.append(_dim(ox + span * sc + 26, oy, ox + span * sc + 26, oy + bay_sp * sc,
                      f"{bay_sp * 1000:.0f} typ", 8, "v"))

    sx = 660
    parts.append(_text(sx, 96, "FOOTING SCHEDULE", FS, INK, "start", "700"))
    parts.append(_text(sx, 112, "sizes from the foundation bridge only", FS_SM, INK_MU, "start"))
    for label, hx in (("node", sx), ("N kN", sx + 44),
                      ("BxLxD mm", sx + 92), ("qmax kPa", sx + 190)):
        parts.append(_text(hx, 132, label, FS_SM, INK_MU, "start"))
    parts.append(_hline(sx, 138, W - 40, 138, INK, 0.8))
    y = 154
    if not by_node:
        parts.append(_text(sx, y, "no design returned — pads not designed", FS_SM, WARN_CLR, "start"))
        y += 16
    for n in sorted(by_node, key=str)[:12]:
        load, res = by_node[n]
        pad = (f"{res.B:.0f}x{res.L:.0f}x{res.D:.0f}" if res is not None else "not designed")
        qmax = (f"{res.pressure.q_max_kpa:.0f}" if res is not None else "-")
        parts.append(_text(sx, y, f"F{n}", FS_SM, INK, "start"))
        parts.append(_text(sx + 44, y, f"{load.N_kN:.0f}", FS_SM, INK, "start"))
        parts.append(_text(sx + 92, y, pad, FS_SM, INK, "start"))
        parts.append(_text(sx + 190, y, qmax, FS_SM, INK, "start"))
        y += 16

    fd = float(p.foundation.founding_depth_m or 0.75) * 1000.0
    ny = H - 96
    parts.append(_notice(ox, ny,
                         f"Founding {fd:.0f} mm - SBC "
                         f"{float(p.foundation.sbc_kpa or 0):.0f} kN/m2 net - "
                         f"M{p.foundation.fck_mpa:.0f}/Fe{p.foundation.fy_mpa:.0f}."))
    if not p.foundation.verified:
        parts.append(_notice(ox, ny + 15,
                             "Soil data NOT verified — set foundation.source_ref "
                             "from the geotechnical report to clear the hold."))
    for i, n in enumerate(design_notes[:2]):
        parts.append(_notice(ox, ny + 30 + i * 15, n[:130]))

    return _svg(W, H, "\n".join(parts),
                f"Column & Footing Setting-Out  |  {p.name}")


def footing_detail(p: PebInput, node=None) -> str:
    """Sheet 17 — plan and section of one footing with its check verdicts.

    Defaults to the governing node (highest qmax).  With no design available
    the pad is drawn at constraint minimums and marked "not designed".
    """
    W, H = 900, 700
    by_node, design_notes = _design_map(p)
    if node is None and by_node:
        node = max(by_node, key=lambda n: (
            getattr(by_node[n][1].pressure, "q_max_kpa", -1.0)
            if by_node[n][1] is not None else -1.0))
    load, res = by_node.get(node, (None, None))

    _ax, _iz, col_d = SECTIONS[p.column]
    try:
        from .foundation import _column_stub_mm
        stub_b, stub_l = _column_stub_mm(p)
    except Exception:
        stub_b = stub_l = max(col_d * 1000.0, 300.0)

    designed = res is not None
    if designed:
        B, L, D = res.B, res.L, res.D
    else:
        B = L = 2000.0
        D = 300.0
    cover = 50.0
    bar = getattr(res.rebar, "bar_suggestion", "-") if designed else "-"
    as_x = getattr(res.rebar, "As_x_mm2", 0.0) if designed else 0.0
    as_y = getattr(res.rebar, "As_y_mm2", 0.0) if designed else 0.0
    ped_mm = float(p.foundation.pedestal_height_m or 0.6) * 1000.0
    fdn_mm = float(p.foundation.founding_depth_m or 0.75) * 1000.0

    parts: list[str] = []
    parts.append(_text(60, 30, f"FOOTING F{node if node is not None else '-'} — PLAN & SECTION",
                       FS_TITLE, INK, "start", "700"))
    parts.append(_text(60, 48,
                       f"{p.column} pedestal {stub_b:.0f}x{stub_l:.0f} - pad {B:.0f}x{L:.0f}x{D:.0f} - "
                       + (f"qmax {res.pressure.q_max_kpa:.0f} kPa" if designed
                          else "NOT DESIGNED"),
                       FS_SM, WARN_CLR if not designed else INK_MU, "start"))

    sc = min(300.0 / L, 180.0 / B)

    px0, py0 = 90, 100
    parts.append(_text(px0, py0 - 30, "PLAN", FS, INK, "start", "700"))
    parts.append(_rect(px0, py0, B * sc, L * sc, fill="#e0d8c8", stroke=RULE, sw=1.5))

    for gx in range(int(cover), int(B - cover) + 1, 150):
        parts.append(_hline(px0 + gx * sc, py0 + cover * sc,
                             px0 + gx * sc, py0 + (L - cover) * sc, STEEL, 0.8, "7,3"))
    for gy in range(int(cover), int(L - cover) + 1, 150):
        parts.append(_hline(px0 + cover * sc, py0 + gy * sc,
                             px0 + (B - cover) * sc, py0 + gy * sc, STEEL, 0.8, "7,3"))

    stub_x = px0 + (B - stub_b) / 2.0 * sc
    stub_y = py0 + (L - stub_l) / 2.0 * sc
    parts.append(_rect(stub_x, stub_y, stub_b * sc, stub_l * sc,
                       fill="#c8c0b0", stroke=RULE, sw=1.5))

    bp_mm = col_d * 1000.0 + 100.0
    bp_x = px0 + (B - bp_mm) / 2.0 * sc
    bp_y = py0 + (L - bp_mm) / 2.0 * sc
    parts.append(_rect(bp_x, bp_y, bp_mm * sc, bp_mm * sc, fill="#b8c8d8", stroke=STEEL, sw=1.2))
    gauge = bp_mm - 100.0
    for ax_ in (bp_x + 50 * sc, bp_x + (50 + gauge) * sc):
        for ay_ in (bp_y + 50 * sc, bp_y + (50 + gauge) * sc):
            parts.append(_bolt_circle(ax_, ay_, 3.2))

    parts.append(_dim(px0, py0 - 12, px0 + B * sc, py0 - 12, f"{B:.0f}", 8, "h"))
    parts.append(_dim(px0 + B * sc + 16, py0, px0 + B * sc + 16, py0 + L * sc, f"{L:.0f}", 10, "v"))
    parts.append(_dim(stub_x, py0 + L * sc + 12, stub_x + stub_b * sc, py0 + L * sc + 12,
                      f"stub {stub_b:.0f}", 8, "h"))
    parts.append(_dim(bp_x + 50 * sc, py0 + L * sc + 28, bp_x + (50 + gauge) * sc,
                      py0 + L * sc + 28, f"gauge {gauge:.0f}", 8, "h"))

    gnd = 380.0
    cx = 300.0
    parts.append(_text(60, gnd - 120, "SECTION", FS, INK, "start", "700"))
    parts.append(_hline(60, gnd, 560, gnd, INK_MU, 1.0, "3,2"))
    parts.append(_text(564, gnd + 4, "FGL", FS_SM, INK_MU, "start"))
    for hx in range(64, 560, 12):
        parts.append(_hline(hx, gnd, hx - 6, gnd + 7, HAIRLINE, 0.6))

    pad_top = gnd
    pad_bot = pad_top + D * sc
    parts.append(_rect(cx - B * sc / 2, pad_top, B * sc, D * sc,
                       fill="#e0d8c8", stroke=RULE, sw=1.5))
    parts.append(_rect(cx - B * sc / 2 - 6, pad_bot, B * sc + 12, 100 * sc,
                       fill="#d8d4c8", stroke=RULE, sw=1.0))

    for rb in range(int(cover), int(B - cover) + 1, 150):
        parts.append(_bolt_circle(cx - B * sc / 2 + rb * sc, pad_bot - cover * sc, 2.2, STEEL))

    ped_top = pad_top - ped_mm * sc
    parts.append(_rect(cx - stub_b * sc / 2, ped_top, stub_b * sc, ped_mm * sc,
                       fill="#c8c0b0", stroke=RULE, sw=1.5))
    parts.append(_rect(cx - bp_mm * sc / 2, ped_top - 8, bp_mm * sc, 8,
                       fill="#b8c8d8", stroke=STEEL, sw=1.2))
    parts.append(_rect(cx - col_d * 1000.0 * sc / 2, ped_top - 58,
                       col_d * 1000.0 * sc, 50, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_text(cx, ped_top - 66, p.column, FS_SM, INK))

    embed = 450.0
    for ax_ in (cx - (bp_mm - 100.0) * sc / 2, cx + (bp_mm - 100.0) * sc / 2):
        parts.append(_hline(ax_, ped_top - 20, ax_, ped_top + embed * sc, STEEL, 1.4))
        parts.append(_hline(ax_ - 5, ped_top + embed * sc, ax_ + 5, ped_top + embed * sc, STEEL, 1.4))
    parts.append(_text(cx + (bp_mm - 100.0) * sc / 2 + 8, ped_top + 10,
                       f"M24 x {embed + 500:.0f} emb {embed:.0f}", FS_SM, INK_MU, "start"))

    parts.append(_dim(cx + B * sc / 2 + 16, pad_top, cx + B * sc / 2 + 16, pad_bot,
                      f"{D:.0f}", 10, "v"))
    parts.append(_dim(cx - B * sc / 2 - 40, pad_top - fdn_mm * sc, cx - B * sc / 2 - 40,
                      pad_bot, f"{fdn_mm:.0f} below FGL", 10, "v"))
    parts.append(_dim(cx - stub_b * sc / 2 - 26, ped_top, cx - stub_b * sc / 2 - 26,
                      pad_top, f"{ped_mm:.0f} pedestal", 10, "v"))

    vy = 548
    parts.append(_text(60, vy, "CHECK VERDICTS", FS, INK, "start", "700"))
    if designed:
        rows = [
            ("bearing", f"qmax {res.pressure.q_max_kpa:.0f} / qmin {res.pressure.q_min_kpa:.0f} kPa",
             str(getattr(res.pressure.status, "value", res.pressure.status))),
            ("contact", f"{res.pressure.contact_fraction:.2f} of pad", ""),
            ("one-way shear", f"{res.shear.v_ed_one_way:.0f} / {res.shear.v_rd_one_way:.0f} kN",
             "ok" if res.shear.one_way_ok else "FAIL"),
            ("punching", f"{res.shear.v_ed_punch:.0f} / {res.shear.v_rd_punch:.0f} kN",
             "ok" if res.shear.punching_ok else "FAIL"),
            ("steel", f"As_x {as_x:.0f} / As_y {as_y:.0f} mm2/m — {bar}", ""),
            ("iterations", f"{res.iterations} growth steps", ""),
            ("strap", "recommended" if res.strap_recommended else "not required", ""),
        ]
    else:
        rows = [("bearing", "no design returned", "-"), ("steel", bar, "")]
    for i, (k, v, verdict) in enumerate(rows):
        ry = vy + 16 + i * 13
        parts.append(_text(60, ry, k, FS_SM, INK, "start"))
        parts.append(_text(190, ry, v, FS_SM, INK_MU, "start"))
        if verdict:
            parts.append(_text(560, ry, verdict, FS_SM,
                               WARN_CLR if str(verdict).startswith("FAIL") else INK, "start"))

    notes = design_notes + (list(res.warnings) if designed else [])
    for i, n in enumerate(notes[:3]):
        parts.append(_notice(60, H - 96 + i * 15, n[:130]))

    return _svg(W, H, "\n".join(parts),
                f"Footing Detail F{node if node is not None else '-'}  |  {p.name}")


def sheet_register(records: list) -> str:
    """Core register sheet: one row per issued sheet, in issue order.

    ``records`` may hold the full sheet dicts (slug + title) or bare title
    strings; render runs the latter so a referencing register never needs the
    rendered bodies.
    """
    W, H = 900, 560
    parts = [_text(30, 30, "DRAWING REGISTER", FS_TITLE, INK, "start", "700"),
             _text(30, 48, f"{len(records)} sheet(s) issued with this set",
                   FS_SM, INK_MU, "start")]
    for label, hx in (("no.", 40), ("slug", 80), ("title", 300)):
        parts.append(_text(hx, 76, label, FS_SM, INK, "start", "700"))
    parts.append(_hline(30, 84, W - 30, 84, INK, 0.8))
    y = 100
    for i, rec in enumerate(records, 1):
        slug = str(rec.get("slug", "-")) if isinstance(rec, dict) else "-"
        title = str(rec.get("title", "-")) if isinstance(rec, dict) else str(rec)
        parts.append(_text(40, y, f"{i:02d}", FS_SM, INK, "start"))
        parts.append(_text(80, y, slug, FS_SM, INK_MU, "start"))
        parts.append(_text(300, y, title, FS_SM, INK, "start"))
        y += 16
    parts.append(_notice(30, H - 60, "Register lists issued sheets only; skipped "
                         "sheets and their reasons live in drawing_index.json."))
    return _svg(W, H, "\n".join(parts), f"Drawing Register  |  set of {len(records)}")


# ── Shared helpers for the optional detail sheets ────────────────────────────

def _detail_area(title, subtitle, model_w, model_h, x=80, y=120, w=560, h=330):
    """Framed detail area in model millimetres; returns (parts, pt, scale)."""
    sc = min(w / model_w, h / model_h)

    def pt(mx, my):
        return (x + mx * sc, y + my * sc)

    return ([_text(x, y - 46, title, FS_TITLE, INK, "start", "700"),
             _text(x, y - 28, subtitle, FS_SM, INK_MU, "start"),
             _rect(x, y, model_w * sc, model_h * sc, fill=CANVAS, stroke=HAIRLINE, sw=0.8)],
            pt, sc)


def _table_sheet(W, H, title, subtitle, headers, col_x, rows, notes=()):
    parts = [_text(30, 28, title, FS_TITLE, INK, "start", "700"),
             _text(30, 46, subtitle, FS_SM, INK_MU, "start"),
             _rect(24, 62, W - 48, 20, fill="#ebebeb", stroke=RULE, sw=0.5)]
    for h, hx in zip(headers, col_x):
        parts.append(_text(hx, 76, h, FS_SM, INK, "start", "700"))
    for i, row in enumerate(rows):
        ry = 82 + i * 18
        parts.append(_rect(24, ry, W - 48, 18, fill=CANVAS if i % 2 == 0 else "#f4f4f4",
                           stroke=HAIRLINE, sw=0.4))
        for val, hx in zip(row, col_x):
            parts.append(_text(hx, ry + 13, str(val), FS_SM, INK, "start"))
    for i, n in enumerate(notes):
        parts.append(_notice(30, H - 56 + i * 15, n))
    return parts


def column_splice(p: PebInput) -> str:
    W, H = 760, 520
    _, _, col_d = SECTIONS[p.column]
    bf, tf, tw, _st = SECTION_GEOMETRY.get(p.column, (250.0, 16.0, 8.0, "approximate"))
    parts, pt, sc = _detail_area("COLUMN SPLICE", "Two-piece column - 2/3 eave height",
                                 bf + 400, col_d * 1000 + 500, w=380)
    cx = pt(bf / 2 + 200, 0)[0]
    top = pt(0, 60)[1]
    bot = pt(0, col_d * 1000 + 420)[1]
    half = bf * sc / 2
    for y1, y2 in ((top, top + 260 * sc), (top + 280 * sc, bot)):
        parts.append(_rect(cx - half, y1, 2 * half, y2 - y1, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_rect(cx - half - 14, top + 260 * sc, 2 * half + 28, 20 * sc,
                       fill="#b8c4d8", stroke=STEEL, sw=1.5))
    for row in range(5):
        by = top + (268 + row * 4) * sc
        for bx in (cx - half * 0.6, cx + half * 0.6):
            parts.append(_bolt_circle(bx, by, 3.4))
    parts.append(_dim(cx - half - 30, top + 260 * sc, cx - half - 30, top + 280 * sc, "20 ep", 10, "v"))
    parts.append(_text(cx, bot + 18, f"{p.column} - 10-M24 8.8 HSFG - stiffeners both sides", FS_SM, INK_MU))
    parts.append(_notice(60, H - 56, "Splice at 0.66 x eave height - verify under combined M + N from STAAD."))
    parts.append(_notice(60, H - 41, "End plates ground flush, full-pen butt to flanges, 8 mm fillet web."))
    return _svg(W, H, "\n".join(parts), f"Column Splice  |  {p.name}")


def bracing_connection(p: PebInput) -> str:
    W, H = 760, 500
    parts, pt, sc = _detail_area("BRACING GUSSET", "Rod brace to knee gusset - turnbuckle both ends",
                                 520, 420, w=380)
    gx, gy = pt(180, 300)
    parts.append(_path(f"M{gx:.1f},{gy:.1f} l120,{-70 * sc:.1f} l0,{140 * sc:.1f} Z",
                       STEEL, LW_MAIN, fill="#b0bed4"))
    parts.append(_hline(gx + 40, gy, gx + 260, gy - 150 * sc, STEEL, 2.2))
    parts.append(_bolt_circle(gx + 60, gy, 4.5))
    parts.append(_bolt_circle(gx + 90, gy, 4.5))
    parts.append(_text(gx + 270, gy - 150 * sc, "dia 20 rod", FS_SM, INK, "start"))
    parts.append(_text(gx + 100, gy + 40, "gusset 10 thk", FS_SM, INK_MU, "start"))
    parts.append(_dim(gx, gy, gx, gy + 120 * sc, "60 edge", 10, "v"))
    parts.append(_notice(60, H - 56, "Gusset 10 mm IS 2062 E250, 2-M20 8.8 HSFG to column web, 6 mm fillet all round."))
    parts.append(_notice(60, H - 41, "Rod pretensioned; turnbuckle both ends; align with roof bracing bay."))
    return _svg(W, H, "\n".join(parts), f"Bracing Gusset  |  {p.name}")


def purlin_sag_rod(p: PebInput) -> str:
    W, H = 760, 480
    parts, pt, sc = _detail_area("PURLIN SAG ROD", "Mid-bay sag rod, purlins at 1 500 c/c", 900, 420, w=440)
    for i, y in enumerate((60, 200, 340)):
        y0 = pt(0, y)[1]
        parts.append(_rect(pt(60, 0)[0], y0, 780 * sc, 40 * sc, fill="#d0d8e8", stroke=STEEL, sw=1.4))
        parts.append(_text(pt(20, 0)[0], y0 + 26 * sc, f"P{i + 1}", FS_SM, INK_MU))
    for x in (300, 600):
        x0 = pt(x, 0)[0]
        parts.append(_hline(x0, pt(0, 40)[1], x0, pt(0, 360)[1], PRIMARY, 2.0))
        for y in (60, 200, 340):
            parts.append(_bolt_circle(x0, pt(0, y + 20)[1], 3.6))
    parts.append(_text(pt(300, 0)[0] + 8, pt(0, 30)[1], "dia 12 sag rod + nut both sides", FS_SM, INK, "start"))
    parts.append(_notice(60, H - 56, "Sag rod at mid-bay of every purlin run, dia 12 with nut + washer both sides."))
    parts.append(_notice(60, H - 41, "Check sag rod tension under wind uplift - hold if not verified."))
    return _svg(W, H, "\n".join(parts), f"Purlin Sag Rod  |  {p.name}")


def crane_girder_splice(p: PebInput) -> str:
    W, H = 760, 520
    parts, pt, sc = _detail_area("RUNWAY GIRDER SPLICE", "Flange cover plates + web splice, bolted",
                                 600, 520, w=360)
    cx = pt(300, 0)[0]
    parts.append(_rect(cx - 90 * sc, pt(0, 80)[1], 180 * sc, 40 * sc, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_rect(cx - 5 * sc, pt(0, 120)[1], 10 * sc, 300 * sc, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_rect(cx - 90 * sc, pt(0, 420)[1], 180 * sc, 40 * sc, fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    for y in (100, 440):
        parts.append(_rect(cx - 130 * sc, pt(0, y)[1], 260 * sc, 12 * sc, fill="#b8c4d8", stroke=STEEL, sw=1.2))
        for x in (-110, -70, 70, 110):
            parts.append(_bolt_circle(cx + x * sc, pt(0, y + 6)[1], 3.2))
    for y in (150, 200, 250, 300, 350):
        for x in (-40, 40):
            parts.append(_bolt_circle(cx + x * sc, pt(0, y)[1], 3.2))
    parts.append(_text(cx + 140 * sc, pt(0, 106)[1], "cover plate 10", FS_SM, INK, "start"))
    parts.append(_notice(60, H - 56, "Splice at 1/5 span. M20 8.8 HSFG, cover plates 10 mm, web plates both faces."))
    parts.append(_notice(60, H - 41, "Verify splice under moving load envelope - not a nominal detail."))
    return _svg(W, H, "\n".join(parts), f"Runway Girder Splice  |  {p.name}")


def strap_beam(p: PebInput) -> str:
    W, H = 760, 540
    parts, pt, sc = _detail_area("STRAP BEAM - BOUNDARY COLUMN", "Internal pad tied to boundary pad",
                                 4200, 2600, w=470)
    for x0, w in ((200, 1200), (2800, 1200)):
        parts.append(_rect(pt(x0, 600)[0], pt(0, 600)[1], w * sc, 1000 * sc,
                           fill="#e0d8c8", stroke=RULE, sw=1.5))
        parts.append(_rect(pt(x0 + 500, 500)[0], pt(0, 500)[1], 200 * sc, 400 * sc,
                           fill="#c8c0b0", stroke=RULE, sw=1.5))
    parts.append(_rect(pt(1400, 1000)[0], pt(0, 1000)[1], 1400 * sc, 300 * sc,
                       fill="#d8dde8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_text(pt(2100, 0)[0], pt(0, 960)[1], "strap beam 300x600", FS_SM, INK))
    parts.append(_dim(pt(200, 0)[0], pt(0, 2400)[1], pt(4000, 0)[0], pt(0, 2400)[1], "c/c 3 800", 8, "h"))
    parts.append(_notice(60, H - 72, "Boundary pad is eccentric - the strap beam carries the moment back to the internal pad."))
    parts.append(_notice(60, H - 57, "Strap beam 300x600, top steel continuous into both pads, M25/Fe415."))
    parts.append(_notice(60, H - 42, "Check pad rotation and beam torsion; pressure must stay inside the kern."))
    return _svg(W, H, "\n".join(parts), f"Strap Beam  |  {p.name}")


def roof_slope_drainage(p: PebInput) -> str:
    W, H = 900, 520
    span, bays, bs = p.span, p.n_bays, p.bay_spacing
    length = bays * bs
    sc = min(620 / span, 360 / length)
    ox, oy = 120, 100
    parts = [_text(ox, 60, "ROOF SLOPE & DRAINAGE PLAN", FS_TITLE, INK, "start", "700")]
    parts.append(_rect(ox, oy, span * sc, length * sc, fill="#f0f4f8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_hline(ox + span * sc / 2, oy, ox + span * sc / 2, oy + length * sc, INK_MU, 0.9, "8,3"))
    run = (span / 2) / math.tan(math.radians(p.roof_slope_deg))
    for i in range(0, int(length) + 1, max(1, int(length / 6))):
        y = oy + i * sc
        parts.append(_arrow(ox + 10, y, "right", 7, DIM_CLR))
        parts.append(_arrow(ox + span * sc - 10, y, "left", 7, DIM_CLR))
    parts.append(_text(ox + span * sc / 2, oy - 8, "RIDGE", FS_SM, INK_MU))
    for x in (ox - 6, ox + span * sc - 2):
        parts.append(_rect(x, oy, 8, length * sc, fill="#b8c4d8", stroke=STEEL, sw=1.0))
    for i in range(0, int(length) + 1, max(1, int(length / 4))):
        parts.append(_bolt_circle(ox - 2, oy + i * sc, 4, STEEL))
    parts.append(_text(ox + span * sc / 2, oy + length * sc + 24,
                       f"slope 1:{run / 1000:.1f} - gutter both eaves - downspouts at 1/4 points",
                       FS_SM, INK_MU))
    parts.append(_notice(60, H - 56, f"Roof slope {p.roof_slope_deg:.2f} deg (1:{run / 1000:.1f}). Minimum 1:10 for sheeting."))
    parts.append(_notice(60, H - 41, "Gutter and downspout sizes by drainage design - not sized here."))
    return _svg(W, H, "\n".join(parts), f"Roof Slope & Drainage  |  {p.name}")


def expansion_joint(p: PebInput) -> str:
    W, H = 760, 500
    parts, pt, sc = _detail_area("EXPANSION JOINT", "Double frame at joint, 75 gap",
                                 1400, 700, w=420)
    for x in (150, 950):
        parts.append(_rect(pt(x, 100)[0], pt(0, 100)[1], 300 * sc, 500 * sc,
                           fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_rect(pt(450, 80)[0], pt(0, 80)[1], 500 * sc, 30 * sc, fill="#b8c4d8", stroke=STEEL, sw=1.2))
    parts.append(_dim(pt(450, 0)[0], pt(0, 660)[1], pt(950, 0)[0], pt(0, 660)[1], "75 gap", 8, "h"))
    parts.append(_notice(60, H - 72, "Two independent frames at the joint; cladding carried on a sliding cover flashing."))
    parts.append(_notice(60, H - 57, "No member crosses the joint. Bracing bays stop either side."))
    parts.append(_notice(60, H - 42, "Confirm joint spacing against IS 800 thermal movement."))
    return _svg(W, H, "\n".join(parts), f"Expansion Joint  |  {p.name}")


def wall_opening_framing(p: PebInput) -> str:
    W, H = 760, 520
    parts, pt, sc = _detail_area("WALL OPENING FRAMING", "Roller shutter opening, jamb columns + lintel",
                                 4200, 3600, w=400)
    parts.append(_rect(pt(600, 0)[0], pt(0, 2400)[1], 3000 * sc, 1200 * sc,
                       fill="#ddeeff", stroke=INK, sw=1.5))
    for x in (450, 3600):
        parts.append(_rect(pt(x, 0)[0], pt(0, 0)[1], 150 * sc, 3600 * sc,
                           fill="#d0d8e8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_rect(pt(600, 2300)[0], pt(0, 2300)[1], 3000 * sc, 200 * sc,
                       fill="#c0c8d8", stroke=STEEL, sw=LW_MAIN))
    parts.append(_dim(pt(600, 0)[0], pt(0, 3800)[1], pt(3600, 0)[0], pt(0, 3800)[1], "3 000 opening", 8, "h"))
    parts.append(_dim(pt(3600, 0)[0], pt(0, 2400)[1], pt(3600, 0)[0], pt(0, 3600)[1], "1 200", 10, "v"))
    parts.append(_notice(60, H - 56, "Jamb columns + lintel both sides of every opening; girts cut, not cantilevered."))
    parts.append(_notice(60, H - 41, "Opening in a bracing bay needs the brace re-routed - check before issue."))
    return _svg(W, H, "\n".join(parts), f"Wall Opening Framing  |  {p.name}")


def footing_schedule(p: PebInput) -> str:
    W, H = 900, 560
    by_node, notes = _design_map(p)
    rows = []
    for n in sorted(by_node):
        load, res = by_node[n]
        rows.append((f"F{n}", f"{load.N_kN:.0f}", f"{load.Mx_kNm:.0f}",
                     f"{res.B:.0f}x{res.L:.0f}x{res.D:.0f}" if res else "not designed",
                     f"{res.pressure.q_max_kpa:.0f}" if res else "-",
                     f"As {res.rebar.As_x_mm2:.0f}/{res.rebar.As_y_mm2:.0f}" if res else "-"))
    parts = _table_sheet(W, H, "FOOTING SCHEDULE", f"{p.name} - per-node pad, pressure and steel",
                         ["mark", "N kN", "Mx kNm", "BxLxD mm", "qmax kPa", "As mm2/m"],
                         [30, 100, 170, 250, 400, 500], rows,
                         ["Net SBC and founding depth per project basis; M25 / Fe415.",
                          "Rows marked 'not designed' hit a growth or code limit - see hold register."])
    return _svg(W, H, "\n".join(parts), f"Footing Schedule  |  {p.name}")


def pedestal_reinforcement(p: PebInput) -> str:
    W, H = 760, 520
    try:
        from .foundation import _column_stub_mm
        stub_b, _stub_l = _column_stub_mm(p)
    except Exception:
        stub_b = 600.0
    parts, pt, sc = _detail_area("PEDESTAL REINFORCEMENT", "Vertical bars + ties, 50 cover",
                                 stub_b + 400, 1100, w=340)
    parts.append(_rect(pt(200, 50)[0], pt(0, 50)[1], stub_b * sc, 900 * sc,
                       fill="#c8c0b0", stroke=RULE, sw=1.5))
    for x in (120, stub_b + 80):
        parts.append(_hline(pt(x, 0)[0], pt(0, 80)[1], pt(x, 0)[0], pt(0, 920)[1], STEEL, 2.0))
    for y in range(120, 900, 150):
        parts.append(_hline(pt(110, 0)[0], pt(0, y)[1], pt(stub_b + 90, 0)[0], pt(0, y)[1], STEEL, 1.2, "4,2"))
    parts.append(_text(pt(stub_b + 110, 0)[0], pt(0, 300)[1], "8-T12 vert.", FS_SM, INK, "start"))
    parts.append(_text(pt(stub_b + 110, 0)[0], pt(0, 340)[1], "T8 ties @150", FS_SM, INK, "start"))
    parts.append(_notice(60, H - 56, "8-T12 verticals, T8 ties @150, 50 cover, dowels into pad 40x dia."))
    parts.append(_notice(60, H - 41, "Anchor bolts inside the vertical cage with 75 clear to any bar."))
    return _svg(W, H, "\n".join(parts), f"Pedestal Reinforcement  |  {p.name}")


def anchor_template(p: PebInput) -> str:
    W, H = 760, 500
    _, _, col_d = SECTIONS[p.column]
    bp = col_d * 1000 + 100
    parts, pt, sc = _detail_area("ANCHOR BOLT TEMPLATE", "Set-out for casting, 4-M24",
                                 bp + 500, bp + 400, w=360)
    parts.append(_rect(pt(250, 200)[0], pt(0, 200)[1], bp * sc, bp * sc, fill="#d8dde8", stroke=STEEL, sw=1.5))
    g = bp - 100
    for x in (250 + 50, 250 + 50 + g):
        for y in (250, 250 + g):
            parts.append(_bolt_circle(pt(x, 0)[0], pt(0, y)[1], 5))
            parts.append(f'<circle cx="{pt(x, 0)[0]:.1f}" cy="{pt(0, y)[1]:.1f}" r="11" '
                         f'fill="none" stroke="{HAIRLINE}" stroke-width="0.8" stroke-dasharray="2,2"/>')
    parts.append(_dim(pt(300, 0)[0], pt(0, 560)[1], pt(300 + g, 0)[0], pt(0, 560)[1], f"gauge {g:.0f}", 8, "h"))
    parts.append(_notice(60, H - 56, "Template plate 6 mm, bolts tack-welded square, checked against base plate before pour."))
    parts.append(_notice(60, H - 41, "Bolt projection 500 above grout, embed 450 with hook."))
    return _svg(W, H, "\n".join(parts), f"Anchor Bolt Template  |  {p.name}")


def isometric(p: PebInput) -> str:
    W, H = 900, 560
    span, bays, bs = p.span, p.n_bays, p.bay_spacing
    length = bays * bs
    rise = span / 2 * math.tan(math.radians(p.roof_slope_deg))
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    margin = 46.0
    # Project the full model box and fit it, so a long bay run can never leave canvas.
    s = min((W - 2 * margin) / ((span + length) * c30),
            (H - 2 * margin) / ((span + length) * s30 + (p.eave_height + rise)))
    ox = margin + length * c30 * s
    oy = margin + (p.eave_height + rise) * s

    def pr(x, y, z):
        return (ox + (x - y) * c30 * s, oy + (x + y) * s30 * s - z * s)

    parts = [_text(60, 40, "ISOMETRIC - NOT TO SCALE", FS_TITLE, INK, "start", "700")]
    for fi in (0, bays // 2, bays):
        y = fi * bs
        pts = [pr(0, y, 0), pr(0, y, p.eave_height), pr(span / 2, y, p.eave_height + rise),
               pr(span, y, p.eave_height), pr(span, y, 0)]
        parts.append(_path("M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts), STEEL, 2.0))
    for edge in (0, span):
        parts.append(_hline(*pr(edge, 0, p.eave_height), *pr(edge, length, p.eave_height), STEEL, 1.2))
        parts.append(_hline(*pr(edge, 0, 0), *pr(edge, length, 0), STEEL, 1.2))
    n_p = max(2, int(span / 2 / 1.5))
    for i in range(1, n_p):
        for frac, edge in ((i / n_p, 0.0), (i / n_p, span)):
            x = edge + (span / 2 - edge) * frac
            z = p.eave_height + (rise * frac)
            parts.append(_hline(*pr(x, 0, z), *pr(x, length, z), LINK, 0.9))
    for y in (0, length):
        parts.append(_hline(*pr(0, y, 0), *pr(span, y, 0), INK_MU, 0.8, "3,2"))
    parts.append(_text(60, H - 56, "Pictorial only - no dimensions. Use the GA and elevation sheets for setting out."))
    return _svg(W, H, "\n".join(parts), f"Isometric  |  {p.name}")


def hold_register_sheet(p: PebInput) -> str:
    W, H = 900, 520
    holds = _open_holds()
    rows = [(f"H{i:02d}", h) for i, h in enumerate(holds, 1)] or [("-", "no open holds")]
    parts = _table_sheet(W, H, "OPEN HOLDS", f"{p.name} - resolve before construction use",
                         ["ref", "hold"], [30, 100], rows,
                         ["Issue status stays SCREENING-ONLY until every row is closed."])
    return _svg(W, H, "\n".join(parts), f"Open Holds  |  {p.name}")


# ═══════════════════════════════════════════════════════════════════════════════
# Public API
# ═══════════════════════════════════════════════════════════════════════════════


def _catalog():
    """Lazy import: the catalogue imports this module, so top-level would loop."""
    from . import drawing_catalog
    return drawing_catalog


def __getattr__(name):
    """Expose ``SHEET_FUNS`` lazily to avoid a drawings<->catalogue import loop.

    ``drawing_catalog`` imports this module, so building the slug/function map
    at import time would deadlock when the catalogue is the import entry point.
    A module-level ``__getattr__`` resolves it on first attribute access.
    """
    if name == "SHEET_FUNS":
        return [(entry.slug, entry.fn) for entry in _catalog().CATALOG]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def sheet_records(p: PebInput, selection: str = "core") -> tuple[list, dict]:
    """Render the resolved selection. Returns ``(records, selection_report)``.

    The ``Sheet N of M`` title is computed from the resolved set, so adding a
    sheet to the catalogue can never leave a stale count behind.  A
    ``needs_records`` sheet (the register) renders last, over the resolved set.
    """
    chosen, skipped, unknown = _catalog().resolve_selection(p, selection)
    records: list[dict] = []
    deferred: list = []
    for entry in chosen:
        if entry.needs_records:
            deferred.append(entry)
            continue
        records.append({"title": None, "slug": entry.slug, "group": entry.group,
                        "tier": entry.tier, "label": entry.title, "svg": entry.fn(p)})
    total = len(chosen)
    for i, rec in enumerate(records, 1):
        rec["title"] = f"Sheet {i:02d} of {total:02d} — {rec.pop('label')}  |  {p.name}"
    for j, entry in enumerate(deferred):
        i = total - len(deferred) + j + 1
        records.append({"title": f"Sheet {i:02d} of {total:02d} — {entry.title}  |  {p.name}",
                        "slug": entry.slug, "group": entry.group, "tier": entry.tier,
                        "svg": entry.fn(records)})
    report = {"requested": selection, "skipped": skipped, "unknown": unknown,
              "emitted": [r["slug"] for r in records],
              "core_count": sum(r["tier"] == "core" for r in records)}
    return records, report


def all_sheets(p: PebInput, selection: str = "all") -> list:
    """Return a list of {title, svg, slug} dicts, one per resolved sheet.

    Defaults to ``all`` — every applicable sheet, core plus optional.
    """
    records, _ = sheet_records(p, selection)
    return [{"title": r["title"], "svg": r["svg"], "slug": r["slug"]} for r in records]


# # File exports: SVG set, vector PDF and schematic DXF
# ═══════════════════════════════════════════════════════════════════════════════

_WARNING = ("SCREENING DRAWINGS — dimensions, member sizes, connection geometry "
            "and quantities are INDICATIVE. VERIFY IN STAAD / engineering design "
            "before construction; not issued for construction.")
_HOLDS = [
    "Primary frame geometry comes from the PEB input envelope; tapered members are schematic.",
    "Connection forces, bolt counts, weld sizes, base-plate sizes and pedestal sizes are indicative.",
    "Purlin/girt/bracing/runway sections and foundation sizes require separate verified design.",
    "PDF/DXF are review exports; confirm all dimensions and quantities before procurement.",
]

# Thread-local hold context — set by write_run_drawings before rendering sheets
# so every _svg title block can show the live open-hold count without changing
# the sheet-function call signatures.  A module-level dict would race under
# parallel runs.
_HOLD_CONTEXT = threading.local()


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("_") or "PEB"


def _write_text(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_svg_set(p: PebInput, out_dir: str, records: list | None = None) -> list:
    """Write one SVG per sheet plus a machine-readable index."""
    if records is None:
        records, _ = sheet_records(p)
    base = _safe_name(p.name)
    written = []
    for i, rec in enumerate(records, 1):
        filename = f"{base}_sheet_{i:02d}_{rec['slug']}.svg"
        path = os.path.join(out_dir, filename)
        _write_text(path, rec["svg"])
        written.append({"sheet": i, "title": rec["title"], "slug": rec["slug"], "file": filename})
    return written


def _svg_view_box(svg: str) -> tuple[float, float]:
    m = re.search(r'viewBox="([^"]+)"', svg)
    if not m:
        return 900.0, 540.0
    parts = m.group(1).split()
    return float(parts[2]), float(parts[3])


def pdf_bytes(records: list, project_name: str = "PEB") -> bytes:
    """Combine SVG sheets into one landscape PDF, preserving vector content."""
    import pymupdf as fitz

    page_w = 420 * 72 / 25.4   # A3 landscape
    page_h = 297 * 72 / 25.4
    margin = 12 * 72 / 25.4
    footer_h = 18 * 72 / 25.4
    out = fitz.open()
    try:
        for i, rec in enumerate(records, 1):
            svg_doc = fitz.open(stream=rec["svg"].encode("utf-8"), filetype="svg")
            src_pdf = fitz.open(stream=svg_doc.convert_to_pdf(), filetype="pdf")
            page = out.new_page(width=page_w, height=page_h)
            frame = fitz.Rect(margin, margin, page_w - margin, page_h - margin - footer_h)
            page.draw_rect(fitz.Rect(margin, margin, page_w - margin, page_h - margin),
                           color=(0, 0, 0), width=0.6)
            src = src_pdf[0].rect
            scale = min(frame.width / src.width, frame.height / src.height)
            w, h = src.width * scale, src.height * scale
            target = fitz.Rect(frame.x0 + (frame.width - w) / 2,
                               frame.y0 + (frame.height - h) / 2,
                               frame.x0 + (frame.width + w) / 2,
                               frame.y0 + (frame.height + h) / 2)
            page.show_pdf_page(target, src_pdf, 0)
            line_y = page_h - margin - 8
            page.draw_line((margin, line_y), (page_w - margin, line_y), color=(0, 0, 0), width=0.5)
            page.insert_text((margin, line_y + 10), f"{project_name}  |  {rec['title']}",
                             fontsize=8, fontname="hebo")
            page.insert_text((page_w - margin - 125, line_y + 10),
                             f"SHEET {i:02d}/{len(records)}  |  REVIEW ONLY", fontsize=7,
                             fontname="heit")
            src_pdf.close()
            svg_doc.close()
        out.set_metadata({"title": f"{project_name} PEB detailed drawings",
                          "author": "STRUDS Design Automation",
                          "subject": "Screening drawing set - verify before construction"})
        return out.tobytes()
    finally:
        out.close()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _num(value: str | None, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _pairs(values: list[float]) -> list[tuple[float, float]]:
    return [(values[i], values[i + 1]) for i in range(0, len(values) - 1, 2)]


def _path_subpaths(d: str) -> list[tuple[list[tuple[float, float]], bool]]:
    """Parse the simple M/L/Z paths emitted by this module."""
    out, current, closed = [], [], False
    for cmd, payload in re.findall(r"([MLZ])([^MLZ]*)", d):
        nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", payload)]
        if cmd == "M":
            if current:
                out.append((current, closed))
            current, closed = _pairs(nums)[:1], False
            current.extend(_pairs(nums)[1:])
        elif cmd == "L":
            current.extend(_pairs(nums))
        elif cmd == "Z":
            closed = True
    if current:
        out.append((current, closed))
    return out


def _layer_for(color: str | None) -> str:
    color = (color or "#414141").lower()
    table = {
        "#2c4a7c": "S-STEEL", "#d0d8e8": "S-STEEL", "#b0bed4": "S-STEEL",
        "#c0c8d8": "S-STEEL", "#b8c4d8": "S-STEEL", "#0b6ec5": "S-DIM",
        "#c0392b": "S-NOTE", "#f35815": "S-BRACE",
        "#414141": "S-OUTLINE", "#737373": "S-TEXT", "#c1c1c1": "S-HIDDEN",
        "#ebebeb": "S-HATCH", "#f0f4f8": "S-HATCH", "#f4f4f4": "S-HATCH",
        "#e8f0fb": "S-HATCH", "#f8f8ff": "S-HIDDEN", "#ddeeff": "S-HIDDEN",
        "#d8dde8": "S-PLATE", "#b8bfc8": "S-PLATE", "#c8d0d8": "S-PLATE",
        "#e0d8c8": "S-CONC", "#c8c0b0": "S-CONC", "#fafafa": "S-HIDDEN",
        "none": "S-HIDDEN",
    }
    return table.get(color, "S-TEXT")


def _dash_linetype(dash: str | None) -> str:
    if not dash:
        return "BYLAYER"
    if "4,3" in dash or "4,2" in dash:
        return "DASHDOT"
    return "DASHED"


def _transform_rotation(transform: str | None) -> float:
    if not transform:
        return 0.0
    m = re.search(r"rotate\(([-0-9.]+)", transform)
    return _num(m.group(1)) if m else 0.0


def svg_to_dxf_bytes(svg: str, title: str = "PEB sheet") -> bytes:
    """Convert one generated SVG sheet to a schematic DXF in millimetres."""
    import ezdxf
    from ezdxf import units
    from ezdxf.enums import TextEntityAlignment

    scale = 0.35                       # SVG px -> DXF mm (schematic paper scale)
    width_px, height_px = _svg_view_box(svg)
    height_dxf = height_px * scale
    doc = ezdxf.new("R2018", setup=True, units=units.MM)
    for name in ("S-OUTLINE", "S-STEEL", "S-PLATE", "S-CONC", "S-DIM", "S-TEXT",
                 "S-NOTE", "S-BRACE", "S-PURLIN", "S-HATCH", "S-HIDDEN"):
        doc.layers.add(name)
    msp = doc.modelspace()

    def xy(x: float, y: float) -> tuple[float, float]:
        return (x * scale, (height_px - y) * scale)

    root = ET.fromstring(svg)
    for el in root.iter():
        tag = _local(el.tag)
        a = el.attrib
        if tag == "line":
            p1 = xy(_num(a.get("x1")), _num(a.get("y1")))
            p2 = xy(_num(a.get("x2")), _num(a.get("y2")))
            msp.add_line(p1, p2, dxfattribs={
                "layer": _layer_for(a.get("stroke")),
                "linetype": _dash_linetype(a.get("stroke-dasharray"))})
        elif tag == "rect":
            x = _num(a.get("x")); y = _num(a.get("y"))
            w = _num(a.get("width")); h = _num(a.get("height"))
            pts = [xy(x, y + h), xy(x + w, y + h), xy(x + w, y), xy(x, y)]
            msp.add_lwpolyline(pts, close=True, dxfattribs={
                "layer": _layer_for(a.get("stroke") or a.get("fill")),
                "linetype": _dash_linetype(a.get("stroke-dasharray"))})
        elif tag == "polygon":
            vals = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", a.get("points", ""))]
            pts = [xy(x, y) for x, y in _pairs(vals)]
            if pts:
                msp.add_lwpolyline(pts, close=True, dxfattribs={
                    "layer": _layer_for(a.get("stroke") or a.get("fill")),
                    "linetype": _dash_linetype(a.get("stroke-dasharray"))})
        elif tag == "path":
            for points, closed in _path_subpaths(a.get("d", "")):
                if len(points) < 2:
                    continue
                pts = [xy(x, y) for x, y in points]
                msp.add_lwpolyline(pts, close=closed, dxfattribs={
                    "layer": _layer_for(a.get("stroke") or a.get("fill")),
                    "linetype": _dash_linetype(a.get("stroke-dasharray"))})
        elif tag == "circle":
            cx, cy, r = _num(a.get("cx")), _num(a.get("cy")), _num(a.get("r"))
            px, py = xy(cx, cy)
            msp.add_circle((px, py), max(r * scale, 0.2), dxfattribs={
                "layer": _layer_for(a.get("stroke") or a.get("fill"))})
        elif tag == "text":
            text = (el.text or a.get("data", "")).strip()
            if not text:
                continue
            x, y = xy(_num(a.get("x")), _num(a.get("y")))
            size = max(_num(a.get("font-size"), 11.0) * scale, 1.4)
            rotation = -_transform_rotation(a.get("transform"))
            anchor = a.get("text-anchor", "start")
            alignment = {
                "start": TextEntityAlignment.BOTTOM_LEFT,
                "middle": TextEntityAlignment.BOTTOM_CENTER,
                "end": TextEntityAlignment.BOTTOM_RIGHT,
            }.get(anchor, TextEntityAlignment.BOTTOM_LEFT)
            entity = msp.add_text(text.replace("\n", " "), dxfattribs={
                "layer": _layer_for(a.get("fill")), "height": size, "rotation": rotation})
            entity.set_placement((x, y), align=alignment)

    border = [(0, 0), (width_px * scale, 0), (width_px * scale, height_dxf), (0, height_dxf)]
    msp.add_lwpolyline(border, close=True, dxfattribs={"layer": "S-OUTLINE"})
    note = msp.add_text("SCHEMATIC DXF - NOT TO SCALE - VERIFY BEFORE USE", dxfattribs={
        "layer": "S-NOTE", "height": 2.2})
    note.set_placement((2, 2))
    stream = __import__("io").StringIO()
    doc.write(stream)
    return stream.getvalue().encode("utf-8")


def write_dxf_set(p: PebInput, out_dir: str, records: list | None = None) -> list:
    """Write one schematic DXF per sheet."""
    if records is None:
        records, _ = sheet_records(p)
    base = _safe_name(p.name)
    written = []
    for i, rec in enumerate(records, 1):
        filename = f"{base}_sheet_{i:02d}_{rec['slug']}.dxf"
        path = os.path.join(out_dir, filename)
        os.makedirs(out_dir, exist_ok=True)
        with open(path, "wb") as f:
            f.write(svg_to_dxf_bytes(rec["svg"], rec["title"]))
        written.append({"title": rec["title"], "slug": rec["slug"], "file": filename})
    return written


def _index_markdown(p: PebInput, index: dict) -> str:
    lines = [
        f"# {p.name} — PEB detailed drawing set",
        "",
        f"> {_WARNING}",
        "",
    ]
    if index.get("issue_status"):
        n_open = len(index.get("open_holds", []))
        lines += [
            f"**Issue status:** `{index['issue_status']}`  |  "
            f"**Open holds:** {n_open}  |  "
            f"**Force source:** `{index.get('force_source', '-')}`",
            "",
            f"See `../05_report/HOLD_REGISTER.md` for per-hold findings and the "
            f"required actions before any construction, procurement, or tendering use.",
            "",
        ]
    lines += [
        "| Sheet | Title | SVG | DXF |",
        "|---:|---|---|---|",
    ]
    svg_files = {s["title"]: s["file"] for s in index.get("svg_files", [])}
    dxf_files = {d["title"]: d["file"] for d in index.get("dxf_files", [])}
    for i, rec in enumerate(index.get("sheets", []), 1):
        lines.append(f"| {i} | {rec['title']} | `{svg_files.get(rec['title'], '-')}` | "
                     f"`{dxf_files.get(rec['title'], '-')}` |")
    lines += ["", "## Engineering holds", ""]
    lines += [f"- {h}" for h in index.get("engineering_holds", _HOLDS)]
    lines += ["", f"PDF: `{index.get('pdf', '-')}`", ""]
    return "\n".join(lines)


def write_exports(p: PebInput, out_dir: str, selection: str = "core",
                  metadata: dict | None = None) -> dict:
    """Write SVG sheets, one combined PDF and per-sheet DXF files."""
    os.makedirs(out_dir, exist_ok=True)
    records, report = sheet_records(p, selection)
    if not records:
        raise ValueError(f"selection '{selection}' resolved to no sheets")
    base = _safe_name(p.name)
    svg_files = write_svg_set(p, out_dir, records)
    dxf_files, pdf_file, errors = [], None, {}
    try:
        pdf_path = os.path.join(out_dir, f"{base}_DRAWINGS.pdf")
        data = pdf_bytes(records, p.name)
        with open(pdf_path, "wb") as f:
            f.write(data)
        pdf_file = os.path.relpath(pdf_path, out_dir).replace(os.sep, "/")
    except ImportError as e:
        errors["pdf"] = f"pymupdf unavailable: {e}"
    except Exception as e:  # keep SVG/DXF usable if PDF rendering fails
        errors["pdf"] = str(e)
    try:
        dxf_files = write_dxf_set(p, out_dir, records)
    except ImportError as e:
        errors["dxf"] = f"ezdxf unavailable: {e}"
    except Exception as e:
        errors["dxf"] = str(e)
    index = {
        "project": p.name,
        "status": "screening-only",
        "warning": _WARNING,
        "engineering_holds": _HOLDS,
        "selection": report,
        "sheets": [{"sheet": i, "title": r["title"], "slug": r["slug"],
                    "group": r["group"], "tier": r["tier"]}
                   for i, r in enumerate(records, 1)],
        "svg_files": svg_files,
        "dxf_files": dxf_files,
        "pdf": pdf_file,
        "errors": errors,
    }
    if metadata:
        index.update(metadata)
    payload = json.dumps(index, indent=2, sort_keys=True) + "\n"
    _write_text(os.path.join(out_dir, "drawing_index.json"), payload)
    _write_text(os.path.join(out_dir, "DRAWING_INDEX.md"), _index_markdown(p, index))
    return index


def drawing_input_for_run(out_dir: str, p: PebInput):
    """Prefer the optimized candidate input when --optimize wrote best.json."""
    from dataclasses import replace

    from .schema import validate

    best = os.path.join(out_dir, "06_optimization", "best.json")
    if not os.path.isfile(best):
        return p, None
    with open(best, encoding="utf-8") as f:
        data = json.load(f)
    q = validate(data.get("input", {}))
    return replace(q, name=p.name), "06_optimization/best.json"


def write_run_drawings(out_dir: str, p: PebInput, status: str,
                       hold_register: dict | None = None,
                       selection: str = "core") -> dict:
    """Write the 07_drawings export for a peb.run output folder."""
    q, source = drawing_input_for_run(out_dir, p)
    meta = {"run_status": status, "drawing_input_source": source}
    if hold_register is not None:
        holds = hold_register.get("holds", {})
        meta.update({
            "issue_status": hold_register.get("issue_status", "SCREENING-ONLY"),
            "force_source": hold_register.get("force_source"),
            "open_holds": hold_register.get("open_holds", []),
            "hold_register_file": "05_report/hold_register.json",
            "hold_register_markdown": "../05_report/HOLD_REGISTER.md",
            "engineering_holds": [
                f"{k}: {v['status']} — {v['detail']}" for k, v in holds.items()
            ] or _HOLDS,
        })
        # Seed the per-sheet title-block badges before any sheet renders.
        _HOLD_CONTEXT.open_holds = list(hold_register.get("open_holds", []))
        _HOLD_CONTEXT.issue_status = hold_register.get("issue_status", "SCREENING-ONLY")
    else:
        # No register supplied — reset so a previous run cannot bleed through.
        _HOLD_CONTEXT.open_holds = []
        _HOLD_CONTEXT.issue_status = "SCREENING-ONLY"
    return write_exports(q, os.path.join(out_dir, "07_drawings"), selection, meta)
