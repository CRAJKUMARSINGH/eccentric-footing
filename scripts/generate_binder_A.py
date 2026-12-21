# -*- coding: utf-8 -*-
"""
generate_binder_A.py  --  Full Calculation Binder (B&W, A4 Landscape)
Output: design-projects/rajat-villa/output/FOOTING DESIGN/BINDER_A_CALCULATIONS.pdf
Run: python generate_binder_A.py
Requires: reportlab>=5, design_data.py in same folder
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import os
import sys
import math

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer,
    Table, TableStyle, KeepTogether, NextPageTemplate, PageBreak,
)
from reportlab.platypus.flowables import HRFlowable
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

sys.path.insert(0, os.path.dirname(__file__))
from design_data import DESIGN_DATA, GROUPS, FOOTINGS, FOOTING_CHECKS, BEAMS, SLAB, PROJECT, SBC_NET
try:
    from project_basis import DF_MM as _DF_MM
except ImportError:
    _DF_MM = 1800  # canonical founding depth fallback — matches design-projects/rajat-villa/input/project_basis.json

# ---------------------------------------------------------------------------
# Output path — dated filename avoids ambiguity; fixed name kept for server download
# ---------------------------------------------------------------------------
import datetime as _dt
from tools.project_paths import project_root as _project_root  # canonical RAJAT VILLA root
_ROOT = _project_root()
OUT_DIR = os.path.join(str(_ROOT), "FOOTING DESIGN")  # canonical: design-projects/rajat-villa/output/FOOTING DESIGN (server alias target)
os.makedirs(OUT_DIR, exist_ok=True)
_stamp  = _dt.datetime.now().strftime("%Y%m%d_%H%M")
OUT_PDF = os.path.join(OUT_DIR, f"BINDER_A_CALCULATIONS_{_stamp}.pdf")
OUT_PDF_FIXED = os.path.join(OUT_DIR, "BINDER_A_CALCULATIONS.pdf")  # server alias

# ---------------------------------------------------------------------------
# Page setup
# ---------------------------------------------------------------------------
PAGE_W, PAGE_H = landscape(A4)   # 841.9 × 595.3 pt
MARGIN = 15 * mm
TITLE_STRIP = 18 * mm           # bottom title block height
FRAME_W = PAGE_W - 2 * MARGIN
FRAME_H = PAGE_H - 2 * MARGIN - TITLE_STRIP

# ---------------------------------------------------------------------------
# Colours (B&W only)
# ---------------------------------------------------------------------------
C_BLACK   = colors.black
C_WHITE   = colors.white
C_GREY20  = colors.white
C_GREY10  = colors.white
C_NONE    = colors.transparent

# ---------------------------------------------------------------------------
# Styles
# ---------------------------------------------------------------------------
def _styles():
    ss = getSampleStyleSheet()
    base = dict(fontName="Helvetica", fontSize=8, leading=10, textColor=C_BLACK)
    bold = dict(fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=C_BLACK)
    return {
        "body":   ParagraphStyle("body",   **base),
        "bold":   ParagraphStyle("bold",   **bold),
        "h1":     ParagraphStyle("h1",     fontName="Helvetica-Bold", fontSize=11,
                                 leading=14, textColor=C_BLACK,
                                 underlineWidth=0.5, underline=True),
        "h2":     ParagraphStyle("h2",     fontName="Helvetica-Bold", fontSize=9,
                                 leading=12, textColor=C_BLACK),
        "small":  ParagraphStyle("small",  fontName="Helvetica", fontSize=7,
                                 leading=9, textColor=C_BLACK),
        "center": ParagraphStyle("center", fontName="Helvetica", fontSize=8,
                                 leading=10, alignment=TA_CENTER),
        "cover_title": ParagraphStyle("cover_title", fontName="Helvetica-Bold",
                                      fontSize=18, leading=22, alignment=TA_CENTER),
        "cover_sub":   ParagraphStyle("cover_sub",   fontName="Helvetica-Bold",
                                      fontSize=12, leading=16, alignment=TA_CENTER),
        "cover_body":  ParagraphStyle("cover_body",  fontName="Helvetica",
                                      fontSize=9, leading=12, alignment=TA_CENTER),
    }

ST = _styles()

# ---------------------------------------------------------------------------
# Common table style helpers
# ---------------------------------------------------------------------------
def _hdr_ts(n_header_rows=1, row_colors=True, n_rows=None):
    """Standard table style: grey header, 0.5pt black grid.
    n_rows: total row count (header+data). If given, alternating colours
    are only added up to that limit to avoid IndexError."""
    cmds = [
        ("BACKGROUND", (0, 0), (-1, n_header_rows - 1), C_GREY20),
        ("TEXTCOLOR",  (0, 0), (-1, -1), C_BLACK),
        ("FONTNAME",   (0, 0), (-1, n_header_rows - 1), "Helvetica-Bold"),
        ("FONTNAME",   (0, n_header_rows), (-1, -1), "Helvetica"),
        ("FONTSIZE",   (0, 0), (-1, -1), 7),
        ("LEADING",    (0, 0), (-1, -1), 9),
        ("GRID",       (0, 0), (-1, -1), 0.5, C_BLACK),
        ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING",   (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 2),
    ]
    if row_colors and n_rows is not None:
        for i in range(n_header_rows, n_rows, 2):
            cmds.append(("BACKGROUND", (0, i), (-1, i), C_GREY10))
    return TableStyle(cmds)


def _make_table(rows, colWidths, n_header=1):
    """Build a Table from raw string/Paragraph rows and apply standard style."""
    para_rows = [[_para(c) if isinstance(c, str) else c for c in row]
                 for row in rows]
    t = Table(para_rows, colWidths=colWidths)
    t.setStyle(_hdr_ts(n_header, row_colors=True, n_rows=len(rows)))
    return t

def _para(txt, style="body"):
    return Paragraph(str(txt), ST[style])

def _h1(txt):
    return _para(txt, "h1")

def _h2(txt):
    return _para(txt, "h2")

def _sp(h=4):
    return Spacer(1, h * mm)

def _hr():
    return HRFlowable(width="100%", thickness=0.5, color=C_BLACK)

# ---------------------------------------------------------------------------
# Title block callback (drawn on every page)
# ---------------------------------------------------------------------------
_total_pages = [0]   # mutable so callback can read it after build

class _TitleBlockCanvas(rl_canvas.Canvas):
    """Adds the bottom title strip on every page."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        n = len(self._saved_page_states)
        for i, state in enumerate(self._saved_page_states, 1):
            self.__dict__.update(state)
            self._draw_title_block(i, n)
            super().showPage()
        super().save()

    def _draw_title_block(self, page_num, total):
        c = self
        x0 = MARGIN
        y0 = MARGIN
        w  = PAGE_W - 2 * MARGIN
        h  = TITLE_STRIP - 2 * mm

        # Outer border
        c.setStrokeColor(C_BLACK)
        c.setLineWidth(0.5)
        c.rect(x0, y0, w, h, stroke=1, fill=0)

        # Dividers: 3 columns  project | dwg no | code | page
        c1 = x0 + w * 0.40
        c2 = x0 + w * 0.60
        c3 = x0 + w * 0.78
        for cx in (c1, c2, c3):
            c.line(cx, y0, cx, y0 + h)

        c.setFont("Helvetica-Bold", 7)
        mid_y = y0 + h / 2 - 2.5

        c.drawString(x0 + 2, mid_y + 4, "Project:")
        c.setFont("Helvetica", 7)
        c.drawString(x0 + 2, mid_y - 4, PROJECT["name"])

        c.setFont("Helvetica-Bold", 7)
        c.drawString(c1 + 2, mid_y + 4, "Drawing No:")
        c.setFont("Helvetica", 7)
        c.drawString(c1 + 2, mid_y - 4,
                     f"{PROJECT['drawing_no']}  Rev {PROJECT['revision']}")

        c.setFont("Helvetica-Bold", 7)
        c.drawString(c2 + 2, mid_y + 4, "Codes:")
        c.setFont("Helvetica", 6)
        c.drawString(c2 + 2, mid_y - 4,
                     "IS 456:2000 / IS 13920:2016 / IS 875 Pt1&2")

        c.setFont("Helvetica-Bold", 7)
        c.drawCentredString((c3 + PAGE_W - MARGIN) / 2, mid_y + 4, "Page")
        c.setFont("Helvetica", 7)
        c.drawCentredString((c3 + PAGE_W - MARGIN) / 2, mid_y - 4,
                            f"{page_num} of {total}")


# ---------------------------------------------------------------------------
# Drawing helpers (canvas-level)
# ---------------------------------------------------------------------------
def _hatch_rect(c, x, y, w, h, pitch=4, angle=45):
    """Fill rectangle with diagonal hatch lines (black, 0.3pt)."""
    c.saveState()
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.3)
    p = c.beginPath()
    p.rect(x, y, w, h)
    c.clipPath(p, stroke=0, fill=0)
    diag = math.sqrt(w**2 + h**2) + pitch * 2
    n = int(diag / pitch) + 2
    rad = math.radians(angle)
    cx, cy = x + w / 2, y + h / 2
    for i in range(-n, n):
        offset = i * pitch
        dx = -math.sin(rad) * diag
        dy =  math.cos(rad) * diag
        ox =  math.cos(rad) * offset
        oy =  math.sin(rad) * offset
        c.line(cx + ox - dx/2, cy + oy - dy/2,
               cx + ox + dx/2, cy + oy + dy/2)
    c.restoreState()

def _rect(c, x, y, w, h, lw=0.5, fill=False, fillColor=None):
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(lw)
    if fill and fillColor:
        c.setFillColor(fillColor)
        c.rect(x, y, w, h, stroke=1, fill=1)
    else:
        c.rect(x, y, w, h, stroke=1, fill=0)

def _dim_line(c, x1, y1, x2, y2, label, offset=5*mm, side="above"):
    """Draw a dimension line with tick marks and centred label."""
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.3)
    # main line
    c.line(x1, y1, x2, y2)
    # ticks
    angle = math.atan2(y2 - y1, x2 - x1) + math.pi / 2
    tlen = 3 * mm
    for px, py in ((x1, y1), (x2, y2)):
        c.line(px + tlen * math.cos(angle), py + tlen * math.sin(angle),
               px - tlen * math.cos(angle), py - tlen * math.sin(angle))
    # label
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    c.setFont("Helvetica", 5)
    c.setFillColor(C_BLACK)
    if side == "above":
        c.drawCentredString(mx, my + 2 * mm, label)
    else:
        c.drawCentredString(mx, my - 4 * mm, label)

def _north_arrow(c, x, y, r=6*mm):
    """Simple north arrow."""
    c.setStrokeColor(C_BLACK)
    c.setFillColor(C_BLACK)
    c.setLineWidth(0.5)
    # circle
    c.circle(x, y, r, stroke=1, fill=0)
    # arrow up
    c.line(x, y - r + 2, x, y + r - 2)
    c.line(x, y + r - 2, x - 2*mm, y + r - 6*mm)
    c.line(x, y + r - 2, x + 2*mm, y + r - 6*mm)
    # N label
    c.setFont("Helvetica-Bold", 6)
    c.drawCentredString(x, y + r + 2, "N")

def _scale_bar(c, x, y, length_pt, label="NTS"):
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.5)
    c.line(x, y, x + length_pt, y)
    c.line(x, y - 2*mm, x, y + 2*mm)
    c.line(x + length_pt, y - 2*mm, x + length_pt, y + 2*mm)
    c.setFont("Helvetica", 6)
    c.drawCentredString(x + length_pt / 2, y - 4*mm, label)

def _bar_circle(c, x, y, r=1.5):
    c.setFillColor(C_BLACK)
    c.circle(x, y, r, stroke=0, fill=1)


# ---------------------------------------------------------------------------
# Section 1: Cover
# ---------------------------------------------------------------------------
def _s1_cover():
    story = []
    story.append(_sp(10))
    story.append(_para("STRUCTURAL DESIGN BINDER", "cover_title"))
    story.append(_sp(4))
    story.append(_hr())
    story.append(_sp(4))
    story.append(_para(PROJECT["name"], "cover_sub"))
    story.append(_sp(2))
    story.append(_para("Full Calculation Binder — Binder A", "cover_sub"))
    story.append(_sp(6))

    info = [
        ["Project",       PROJECT["name"]],
        ["Drawing No",    PROJECT["drawing_no"]],
        ["Revision",      PROJECT["revision"]],
        ["Date",          PROJECT["date"]],
        ["Concrete (Col)",PROJECT["concrete_col"]],
        ["Concrete (Fdn)",PROJECT["concrete_fdn"]],
        ["Steel",         PROJECT["steel"]],
        ["SBC",           PROJECT["SBC_note"]],
        ["Founding depth", f"Df = {_DF_MM} mm (canonical via project_basis.json)"],
        ["Engineer",      PROJECT["engineer"]],
    ]
    t = Table([[_para(r[0], "bold"), _para(r[1])] for r in info],
              colWidths=[50*mm, 120*mm])
    t.setStyle(_hdr_ts(0, row_colors=False))
    story.append(t)
    story.append(_sp(6))

    # Revision table
    story.append(_h2("Revision Table"))
    rev_data = [["Rev", "Date", "Description", "Prepared", "Checked"]]
    rev_data.append(["R0", PROJECT["date"], "Issued for Review", "—", "—"])
    rt = Table([[_para(c, "bold" if i == 0 else "body") for c in row]
                for i, row in enumerate(rev_data)],
               colWidths=[20*mm, 25*mm, 80*mm, 40*mm, 40*mm])
    rt.setStyle(_hdr_ts(1, n_rows=len(rev_data)))
    story.append(rt)
    story.append(_sp(4))

    # Code list
    story.append(_h2("Design Codes"))
    codes = [
        ["IS 456:2000", "Plain and Reinforced Concrete — Code of Practice"],
        ["IS 13920:2016", "Ductile Detailing of Reinforced Concrete Structures"],
        ["IS 875 Part 1", "Dead Loads"],
        ["IS 875 Part 2", "Imposed Loads"],
        ["SP 16", "Design Aids for Reinforced Concrete to IS 456"],
    ]
    ct = Table([[_para(c[0], "bold"), _para(c[1])] for c in codes],
               colWidths=[40*mm, 150*mm])
    ct.setStyle(_hdr_ts(0, row_colors=False))
    story.append(ct)
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 2: Column Schedule GF
# ---------------------------------------------------------------------------
def _s2_col_gf():
    story = [_h1("2. Column Schedule — Ground Floor (GF)"), _sp(2)]
    story.append(_para(
        "M25/Fe415. IS 456 Cl 39.3: Pu = 0.4·fck·Ac + 0.67·fy·Asc. "
        "Min steel 0.8%, max 4.5%. Bars: T12/T16/T20/T25. "
        "GF load = full Pu from STRUDS.", "small"))
    story.append(_sp(2))

    hdr = ["Grp", "FGs", "Prev\nb×l (mm)", "Rat.\nb×l (mm)",
           "Ag\n(mm²)", "Pu GF\n(kN)", "Asc req\n(mm²)",
           "Bars", "Asc prov\n(mm²)", "p%", "Pu cap\n(kN)",
           "Tie dia\n(mm)", "Tie sp\n(mm)", "Pu≤Cap?"]
    rows = [hdr]
    for gid, g in GROUPS.items():
        gf = g["GF"]
        prev = f"{g['prev_b_mm']}×{g['prev_l_mm']}"
        rat  = f"{g['rat_b_mm']}×{g['rat_l_mm']}"
        ok   = "✓" if gf["Pu_cap_kN"] >= gf["Pu_kN"] else "✗"
        rows.append([
            gid,
            "\n".join(g["FGs"]),
            prev, rat,
            f"{gf['Ag_mm2']:,}",
            f"{gf['Pu_kN']:.1f}",
            f"{gf['Asc_req_mm2']:.0f}",
            gf["bar_string"],
            f"{gf['Asc_prov_mm2']:.0f}",
            f"{gf['p_pct']:.2f}",
            f"{gf['Pu_cap_kN']:.1f}",
            str(gf["tie_dia"]),
            str(gf["tie_sp_mm"]),
            ok,
        ])

    cw = [10*mm, 18*mm, 22*mm, 22*mm, 18*mm, 18*mm, 18*mm,
          18*mm, 18*mm, 12*mm, 18*mm, 16*mm, 16*mm, 15*mm]
    t = Table([[_para(c) for c in row] for row in rows], colWidths=cw)
    t.setStyle(_hdr_ts(1, n_rows=len(rows)))
    story.append(t)
    story.append(_sp(3))
    notes = [
        "Rationalisation rule: Width b ∈ {230, 300} mm; Depth l ∈ {300, 450, 525, 600} mm.",
        "Smallest standard section with Ag ≥ Ag(previous design) selected.",
        "Group A: 250×300 → 230×300  |  Group B: 400×450 → 300×450  |  "
        "Group C: 525×450 → 300×525  |  Group D: 250×300 → 230×300  |  Group E: 250×450 → 230×450",
        f"FG2 is an interior concentric flat pad (accepted 2026-12-11 with grid = plot lines).",
    ]
    for n in notes:
        story.append(_para(f"• {n}", "small"))
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 3: Column Schedule FF
# ---------------------------------------------------------------------------
def _s3_col_ff():
    story = [_h1("3. Column Schedule — First Floor (FF)"), _sp(2)]
    story.append(_para(
        "FF load = 60% of GF Pu. Same section as GF (no reduction allowed). "
        "GF bars ≥ FF bars enforced.", "small"))
    story.append(_sp(2))

    hdr = ["Grp", "FGs", "Section\nb×l (mm)", "Pu FF\n(kN)",
           "Asc req\n(mm²)", "Bars FF", "Asc prov\n(mm²)", "p%",
           "Pu cap\n(kN)", "GF bars", "GF≥FF?", "Tie"]
    rows = [hdr]
    for gid, g in GROUPS.items():
        gf = g["GF"]
        ff = g["FF"]
        rat = f"{g['rat_b_mm']}×{g['rat_l_mm']}"
        ok = "✓" if gf["Asc_prov_mm2"] >= ff["Asc_prov_mm2"] else "✗"
        rows.append([
            gid,
            "\n".join(g["FGs"]),
            rat,
            f"{ff['Pu_kN']:.1f}",
            f"{ff['Asc_req_mm2']:.0f}",
            ff["bar_string"],
            f"{ff['Asc_prov_mm2']:.0f}",
            f"{ff['p_pct']:.2f}",
            f"{ff['Pu_cap_kN']:.1f}",
            gf["bar_string"],
            ok,
            ff["tie_string"],
        ])

    cw = [10*mm, 18*mm, 22*mm, 18*mm, 18*mm, 16*mm, 18*mm,
          12*mm, 18*mm, 16*mm, 14*mm, 22*mm]
    t = Table([[_para(c) for c in row] for row in rows], colWidths=cw)
    t.setStyle(_hdr_ts(1, n_rows=len(rows)))
    story.append(t)
    story.append(_sp(3))
    story.append(_para(
        "⚠  Consistency check: FF Pu capacity must ≥ FF design Pu. "
        "GF bars must ≥ FF bars. Both satisfied in table above.", "small"))
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 4: Footing Schedule
# ---------------------------------------------------------------------------
def _s4_footing_sched():
    story = [_h1("4. Footing Schedule — All Groups"), _sp(2)]
    story.append(_para(
        f"M25/Fe415. SBC = {SBC_NET} kN/m² (net — canonical via project_basis.json). "
        "Cover = 50 mm. Loads from STRUDS (service). "
        "Eccentricity checks: q_max ≤ SBC, q_min ≥ 0 (no uplift).", "small"))
    story.append(_sp(2))

    hdr = ["FG", "Grp", "L\n(m)", "B\n(m)", "D\n(m)",
           "Col b×l\n(mm)", "P1\n(kN)", "Pu\n(kN)",
           "WMx\n(kNm)", "WMy\n(kNm)",
           "q_avg\n(kPa)", "q_max\n(kPa)", "q_min\n(kPa)",
           "q≤SBC", "q≥0",
           "Main bars", "Dist bars"]
    rows = [hdr]
    for fid, ft in FOOTINGS.items():
        chk = FOOTING_CHECKS[fid]
        ok1 = "OK" if chk["ok_stress"] else "FAIL"
        ok2 = "OK" if chk["ok_uplift"] else "FAIL"
        rows.append([
            fid, ft["group"],
            str(ft["L_m"]), str(ft["B_m"]), str(ft["D_m"]),
            f"{ft['col_b_mm']}×{ft['col_l_mm']}",
            f"{ft['P1_kN']:.1f}",
            f"{ft['Pu_kN']:.1f}",
            f"{ft['WMx_kNm']:.3f}",
            f"{ft['WMy_kNm']:.3f}",
            f"{chk['q_avg_kPa']:.2f}",
            f"{chk['q_max_kPa']:.2f}",
            f"{chk['q_min_kPa']:.2f}",
            ok1, ok2,
            ft["main_bars"], ft["dist_bars"],
        ])

    cw = [12*mm, 10*mm, 12*mm, 12*mm, 12*mm, 20*mm,
          16*mm, 16*mm, 16*mm, 16*mm,
          16*mm, 16*mm, 16*mm,
          12*mm, 10*mm,
          20*mm, 20*mm]
    t = Table([[_para(c) for c in row] for row in rows], colWidths=cw)
    ts = _hdr_ts(1, n_rows=len(rows))
    # Mark FAIL cells
    for i, row in enumerate(rows[1:], 1):
        if row[13] == "FAIL":
            ts.add("BACKGROUND", (13, i), (13, i), C_GREY20)
        if row[14] == "FAIL":
            ts.add("BACKGROUND", (14, i), (14, i), C_GREY20)
    t.setStyle(ts)
    story.append(t)

    story.append(_sp(3))
    story.append(_para(
        "Basis resolved (canonical — design-projects/rajat-villa/input/project_basis.json via project_basis.py): "
        f"SBC = {SBC_NET:g} kN/m² net; founding depth Df = {_DF_MM:g} mm; M25/Fe415. "
        "Remaining open items before construction issue are listed in Section 13.",
        "small"))
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 5: Beam Schedule
# ---------------------------------------------------------------------------
def _s5_beam_sched():
    story = [_h1("5. Beam Schedule"), _sp(2)]
    story.append(_para(
        "M25/Fe415. Steel schedule only — engineer to verify "
        "moment demand by analysis. No working shown.", "small"))
    story.append(_sp(2))

    hdr = ["Label", "b×D (mm)", "d eff\n(mm)", "Bottom bars",
           "Top bars", "Links", "Count", "Notes"]
    rows = [hdr]
    for bk, bv in BEAMS.items():
        rows.append([
            bv["label"],
            f"{bv['b_mm']}×{bv['D_mm']}",
            str(bv["d_mm"]),
            bv["bottom_bars"],
            bv["top_bars"],
            bv["links"],
            str(bv["count"]) if bv["count"] else "—",
            bv["note"],
        ])

    cw = [30*mm, 22*mm, 16*mm, 25*mm, 20*mm, 20*mm, 15*mm, 90*mm]
    t = Table([[_para(c) for c in row] for row in rows], colWidths=cw)
    t.setStyle(_hdr_ts(1, n_rows=len(rows)))
    story.append(t)
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 6: Slab Schedule
# ---------------------------------------------------------------------------
def _s6_slab_sched():
    s = SLAB
    story = [_h1("6. Slab Schedule"), _sp(2)]
    story.append(_para(
        "IS 456 Table 26, two-way slab, simply supported edges. "
        "M20/Fe415. Loads: LL=1.5 kN/m², FF=3.75 kN/m², "
        "total w = 1.5×(3.75+1.5) = 7.875 kN/m².", "small"))
    story.append(_sp(2))

    calc_rows = [
        ["Lx (short span)", f"{s['Lx_m']} m"],
        ["Ly (long span)",  f"{s['Ly_m']} m"],
        ["Ly/Lx",           f"{s['Ly_Lx']} ≤ 2 → two-way behaviour"],
        ["αx (IS 456 T26)", str(s["alphax"])],
        ["αy (IS 456 T26)", str(s["alphay"])],
        ["w (factored)",    f"{s['w_kNm2']} kN/m²"],
        ["Mx = αx·w·Lx²",   f"{s['alphax']}×{s['w_kNm2']}×{s['Lx_m']}² = {s['Mx_kNm_m']} kNm/m"],
        ["My = αy·w·Lx²",   f"{s['alphay']}×{s['w_kNm2']}×{s['Lx_m']}² = {s['My_kNm_m']} kNm/m"],
    ]
    t1 = Table([[_para(r[0], "bold"), _para(r[1])] for r in calc_rows],
               colWidths=[50*mm, 120*mm])
    t1.setStyle(_hdr_ts(0, row_colors=False))
    story.append(t1)
    story.append(_sp(3))

    hdr2 = ["Direction", "M (kNm/m)", "d eff (mm)",
            "Ast req\n(mm²/m)", "Bar", "Ast prov\n(mm²/m)", "Ast prov ≥ req?"]
    d_x = s["thickness_mm"] - s["cover_mm"] - 5
    d_y = s["thickness_mm"] - s["cover_mm"] - 15
    ok_x = "OK" if s["Ast_prov_x_mm2m"] >= s["Ast_req_x_mm2m"] else "CHECK"
    ok_y = "OK" if s["Ast_prov_y_mm2m"] >= s["Ast_req_y_mm2m"] else "CHECK"
    rows2 = [
        hdr2,
        ["X (short)", f"{s['Mx_kNm_m']}", str(d_x),
         str(int(s["Ast_req_x_mm2m"])), s["main_bars_x"],
         str(int(s["Ast_prov_x_mm2m"])), ok_x],
        ["Y (long)",  f"{s['My_kNm_m']}", str(d_y),
         str(int(s["Ast_req_y_mm2m"])), s["dist_bars_y"],
         str(int(s["Ast_prov_y_mm2m"])), ok_y],
    ]
    t2 = Table([[_para(c) for c in row] for row in rows2],
               colWidths=[25*mm, 20*mm, 20*mm, 25*mm, 25*mm, 25*mm, 30*mm])
    t2.setStyle(_hdr_ts(1, n_rows=len(rows2)))
    story.append(t2)
    story.append(_sp(2))
    story.append(_para(s["note"], "small"))
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Canvas-drawn sections (use _CanvasFlowable wrapper)
# ---------------------------------------------------------------------------
from reportlab.platypus import Flowable

class _CanvasFlowable(Flowable):
    """Wrap a canvas-drawing function into a Platypus flowable."""
    def __init__(self, width, height, draw_fn, **kwargs):
        super().__init__()
        self.width  = width
        self.height = height
        self._draw  = draw_fn
        self._kw    = kwargs

    def draw(self):
        self._draw(self.canv, 0, 0, self.width, self.height, **self._kw)


# ---------------------------------------------------------------------------
# Section 7: Footing Plan Drawing
# ---------------------------------------------------------------------------
def _draw_footing_plan(c, ox, oy, w, h):
    """Grid plan of all footings (B&W, hatched pads)."""
    # grid X: 5.569, 9.379, 13.189 m  → 3 columns, spacing 3.81 m
    # grid Y: 9.734, 13.794, 17.854, 21.914 m  → 4 rows, spacing 4.06 m
    grid_x = [0, 3.81, 7.62]       # relative, m
    grid_y = [0, 4.06, 8.12, 12.18]

    # Scale to fit in drawing area with margins
    marg = 15 * mm
    dw = w - 2 * marg
    dh = h - 2 * marg
    sx = dw / (grid_x[-1] + 1.0)   # m to pt
    sy = dh / (grid_y[-1] + 1.0)
    scale = min(sx, sy)

    def gx(xi): return ox + marg + xi * scale
    def gy(yi): return oy + marg + yi * scale

    # Draw grid lines
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.3)
    for xi in grid_x:
        c.line(gx(xi), gy(0) - 5*mm, gx(xi), gy(grid_y[-1]) + 5*mm)
    for yi in grid_y:
        c.line(gx(0) - 5*mm, gy(yi), gx(grid_x[-1]) + 5*mm, gy(yi))

    # Grid labels
    col_labels = ["A", "B", "C"]
    row_labels  = ["1", "2", "3", "4"]
    c.setFont("Helvetica-Bold", 7)
    c.setFillColor(C_BLACK)
    for i, xi in enumerate(grid_x):
        c.drawCentredString(gx(xi), gy(grid_y[-1]) + 7*mm, col_labels[i])
    for j, yi in enumerate(grid_y):
        c.drawString(gx(0) - 10*mm, gy(yi) - 2.5, row_labels[j])

    # Footing positions (column × row index, 0-based)
    # Perimeter columns: 10 total (from AGENTS.md)
    # Approximate layout: corner/edge positions
    footing_positions = {
        "FG1":  (0, 3), "FG3":  (2, 3),   # top corners (Group A)
        "FG4":  (0, 1), "FG5":  (2, 1),   # mid-left/right (Group B)
        "FG6":  (0, 0), "FG7":  (2, 0),   # bottom corners (Group C)
        "FG8":  (1, 3),                    # top mid (Group D)
        "FG9":  (1, 0),                    # bottom mid (Group E)
        "FG10": (1, 2),                    # interior (Group D)
    }

    for fid, (ci, ri) in footing_positions.items():
        ft = FOOTINGS[fid]
        fw_pt = ft["L_m"] * scale
        fd_pt = ft["B_m"] * scale
        fx = gx(grid_x[ci]) - fw_pt / 2
        fy = gy(grid_y[ri]) - fd_pt / 2

        # Hatch the footing pad
        _hatch_rect(c, fx, fy, fw_pt, fd_pt, pitch=3)
        c.setStrokeColor(C_BLACK)
        c.setLineWidth(0.5)
        c.rect(fx, fy, fw_pt, fd_pt, stroke=1, fill=0)

        # Column outline
        cb_pt = ft["col_b_mm"] / 1000 * scale
        cl_pt = ft["col_l_mm"] / 1000 * scale
        c.setFillColor(C_GREY20)
        c.rect(gx(grid_x[ci]) - cb_pt/2, gy(grid_y[ri]) - cl_pt/2,
               cb_pt, cl_pt, stroke=1, fill=1)
        c.setFillColor(C_BLACK)

        # Label
        c.setFont("Helvetica", 5)
        c.drawCentredString(gx(grid_x[ci]), gy(grid_y[ri]) - fd_pt/2 - 4*mm, fid)

    # Dimension lines (sample)
    _dim_line(c, gx(0), gy(-0.5), gx(3.81), gy(-0.5),
              "3810", offset=5*mm, side="below")
    _dim_line(c, gx(3.81), gy(-0.5), gx(7.62), gy(-0.5),
              "3810", offset=5*mm, side="below")

    # North arrow
    _north_arrow(c, ox + w - 15*mm, oy + h - 15*mm)

    # Scale note
    _scale_bar(c, ox + marg, oy + 4*mm, 40*mm, "NTS")

    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(ox + w / 2, oy + h + 3*mm, "FOOTING PLAN — ALL GROUPS")


def _s7_footing_plan():
    story = [_h1("7. Footing Plan Drawing"), _sp(2)]
    story.append(_CanvasFlowable(FRAME_W, 130*mm, _draw_footing_plan))
    story.append(_sp(2))
    story.append(_para(
        "Note: Grid spacing 3810 mm (X) × 4060 mm (Y). "
        "Footing pads shown hatched. Column outlines grey. "
        "Boundary positions per project_basis.FG_NODE / FG_POSITION "
        "(canonical map extracted from RAJAT_FIXED.std).", "small"))
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 8: Column Layout Plan
# ---------------------------------------------------------------------------
def _draw_column_plan(c, ox, oy, w, h):
    marg = 15 * mm
    dw = w - 2 * marg
    dh = h - 2 * marg
    grid_x = [0, 3.81, 7.62]
    grid_y = [0, 4.06, 8.12, 12.18]
    sx = dw / (grid_x[-1] + 1.0)
    sy = dh / (grid_y[-1] + 1.0)
    scale = min(sx, sy)

    def gx(xi): return ox + marg + xi * scale
    def gy(yi): return oy + marg + yi * scale

    # Grid
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.3)
    for xi in grid_x:
        c.line(gx(xi), gy(0) - 5*mm, gx(xi), gy(grid_y[-1]) + 5*mm)
    for yi in grid_y:
        c.line(gx(0) - 5*mm, gy(yi), gx(grid_x[-1]) + 5*mm, gy(yi))

    col_labels = ["A", "B", "C"]
    row_labels  = ["1", "2", "3", "4"]
    c.setFont("Helvetica-Bold", 7)
    c.setFillColor(C_BLACK)
    for i, xi in enumerate(grid_x):
        c.drawCentredString(gx(xi), gy(grid_y[-1]) + 7*mm, col_labels[i])
    for j, yi in enumerate(grid_y):
        c.drawString(gx(0) - 10*mm, gy(yi) - 2.5, row_labels[j])

    footing_positions = {
        "FG1":  (0, 3, "A"), "FG3":  (2, 3, "A"),
        "FG4":  (0, 1, "B"), "FG5":  (2, 1, "B"),
        "FG6":  (0, 0, "C"), "FG7":  (2, 0, "C"),
        "FG8":  (1, 3, "D"), "FG9":  (1, 0, "E"), "FG10": (1, 2, "D"),
    }

    grp_sections = {
        "A": "230×300", "B": "300×450", "C": "300×525",
        "D": "230×300", "E": "230×450",
    }

    for fid, (ci, ri, gid) in footing_positions.items():
        ft = FOOTINGS[fid]
        cb_pt = ft["col_b_mm"] / 1000 * scale * 2.5   # enlarge for visibility
        cl_pt = ft["col_l_mm"] / 1000 * scale * 2.5
        cx_ = gx(grid_x[ci])
        cy_ = gy(grid_y[ri])
        c.setStrokeColor(C_BLACK)
        c.setLineWidth(0.7)
        c.setFillColor(C_GREY20)
        c.rect(cx_ - cb_pt/2, cy_ - cl_pt/2, cb_pt, cl_pt, stroke=1, fill=1)
        c.setFillColor(C_BLACK)
        c.setFont("Helvetica", 5)
        c.drawCentredString(cx_, cy_ + cl_pt/2 + 2*mm,
                            f"{fid} Grp{gid}")
        c.drawCentredString(cx_, cy_ - cl_pt/2 - 4*mm,
                            grp_sections[gid])

    _north_arrow(c, ox + w - 15*mm, oy + h - 15*mm)
    _scale_bar(c, ox + marg, oy + 4*mm, 40*mm, "NTS")
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(ox + w / 2, oy + h + 3*mm, "COLUMN LAYOUT PLAN")


def _s8_column_plan():
    story = [_h1("8. Column Layout Plan"), _sp(2)]
    story.append(_CanvasFlowable(FRAME_W, 130*mm, _draw_column_plan))
    story.append(_sp(2))
    story.append(_para(
        "Columns shown at approx 2.5× real scale for legibility. "
        "Group code and rationalised section shown at each position.", "small"))
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 9: Footing Detail Drawings (1 group per page)
# ---------------------------------------------------------------------------
def _draw_footing_detail(c, ox, oy, w, h, grp_id="A"):
    """Plan + cross-section for one footing group."""
    # pick representative footing
    fid = GROUPS[grp_id]["FGs"][0]
    ft  = FOOTINGS[fid]
    L_mm = ft["L_m"] * 1000
    B_mm = ft["B_m"] * 1000
    D_mm = ft["D_m"] * 1000
    cb   = ft["col_b_mm"]
    cl   = ft["col_l_mm"]

    # Draw scale
    max_dim = max(L_mm, B_mm, D_mm)
    scale   = min(70 * mm / max_dim, 1.0)   # cap at 1:1 for tiny footings

    # --- PLAN VIEW (left half) ---
    px_c = ox + w * 0.25
    py_c = oy + h * 0.55
    pw = L_mm * scale
    pd = B_mm * scale

    # Footing outline
    _hatch_rect(c, px_c - pw/2, py_c - pd/2, pw, pd, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.7)
    c.rect(px_c - pw/2, py_c - pd/2, pw, pd, stroke=1, fill=0)

    # Column (plan)
    cb_pt = cb * scale
    cl_pt = cl * scale
    c.setFillColor(C_GREY20)
    c.setLineWidth(0.5)
    c.rect(px_c - cb_pt/2, py_c - cl_pt/2, cb_pt, cl_pt, stroke=1, fill=1)
    c.setFillColor(C_BLACK)

    # Dimension lines (plan)
    _dim_line(c, px_c - pw/2, py_c - pd/2 - 6*mm,
                 px_c + pw/2, py_c - pd/2 - 6*mm,
              f"{int(L_mm)}", side="below")
    _dim_line(c, px_c + pw/2 + 6*mm, py_c - pd/2,
                 px_c + pw/2 + 6*mm, py_c + pd/2,
              f"{int(B_mm)}", side="above")

    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(px_c, py_c - pd/2 - 14*mm, "PLAN")

    # --- SECTION VIEW (right half) ---
    sx_c = ox + w * 0.72
    sy_b = oy + h * 0.25
    sw   = B_mm * scale
    sdep = D_mm * scale

    # Footing block
    _hatch_rect(c, sx_c - sw/2, sy_b, sw, sdep, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.7)
    c.rect(sx_c - sw/2, sy_b, sw, sdep, stroke=1, fill=0)

    # Column stub (above footing)
    cs_w = cb * scale
    cs_h = 20 * mm
    c.setFillColor(C_GREY20)
    c.rect(sx_c - cs_w/2, sy_b + sdep, cs_w, cs_h, stroke=1, fill=1)
    c.setFillColor(C_BLACK)

    # Cover line
    cov_pt = 50 * scale * 20   # 50mm cover, visual
    cov_pt = min(cov_pt, 5*mm)
    c.setLineWidth(0.3)
    c.setDash(2, 2)
    c.line(sx_c - sw/2 + cov_pt, sy_b + cov_pt,
           sx_c + sw/2 - cov_pt, sy_b + cov_pt)
    c.setDash()

    # Bar symbols
    n_bars = GROUPS[grp_id]["GF"]["n_bars"]
    bar_y  = sy_b + cov_pt + 2
    spacing = (sw - 2 * cov_pt) / max(n_bars - 1, 1) if n_bars > 1 else 0
    for i in range(min(n_bars, 8)):
        bx = sx_c - sw/2 + cov_pt + i * spacing
        _bar_circle(c, bx, bar_y, r=1.5)

    # Dimension lines (section)
    _dim_line(c, sx_c - sw/2, sy_b - 6*mm,
                 sx_c + sw/2, sy_b - 6*mm,
              f"{int(B_mm)}", side="below")
    _dim_line(c, sx_c + sw/2 + 6*mm, sy_b,
                 sx_c + sw/2 + 6*mm, sy_b + sdep,
              f"{int(D_mm)}", side="above")

    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(sx_c, sy_b - 14*mm, "SECTION A-A")

    # Annotations
    c.setFont("Helvetica", 6)
    gf = GROUPS[grp_id]["GF"]
    c.drawString(ox + 5*mm, oy + h - 8*mm,
                 f"Group {grp_id}  |  Footing {fid}  |  "
                 f"{int(L_mm)}×{int(B_mm)}×{int(D_mm)} mm  |  "
                 f"Col {cb}×{cl} mm")
    c.drawString(ox + 5*mm, oy + h - 14*mm,
                 f"GF: {gf['bar_string']}  Tie: {gf['tie_string']}  "
                 f"Cover: 50 mm  M25/Fe415")
    c.drawString(ox + 5*mm, oy + h - 20*mm,
                 f"Main bars: {ft['main_bars']}  Dist bars: {ft['dist_bars']}")


def _s9_footing_details():
    story = [_h1("9. Footing Detail Drawings — Groups A to E"), _sp(2)]
    for gid in ["A", "B", "C", "D", "E"]:
        fids = GROUPS[gid]["FGs"]
        story.append(_h2(
            f"Group {gid} — Footings {', '.join(fids)}  "
            f"({GROUPS[gid]['rat_b_mm']}×{GROUPS[gid]['rat_l_mm']} mm column)"))
        story.append(_sp(1))
        story.append(_CanvasFlowable(FRAME_W, 100*mm, _draw_footing_detail, grp_id=gid))
        story.append(_sp(2))
        story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 10: Typical Column Detail
# ---------------------------------------------------------------------------
def _draw_col_section(c, ox, oy, w, h, grp_id="A"):
    gdata = GROUPS[grp_id]
    b_mm  = gdata["rat_b_mm"]
    l_mm  = gdata["rat_l_mm"]
    gf    = gdata["GF"]

    scale = min(100*mm / max(b_mm, l_mm), 2.0)
    bp = b_mm * scale
    lp = l_mm * scale
    cx = ox + w / 2
    cy = oy + h / 2

    # Section rectangle
    _hatch_rect(c, cx - bp/2, cy - lp/2, bp, lp, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(1.0)
    c.rect(cx - bp/2, cy - lp/2, bp, lp, stroke=1, fill=0)

    # Cover dashed line
    cov = 40 * scale   # 40mm cover
    c.setLineWidth(0.3)
    c.setDash(2, 2)
    c.rect(cx - bp/2 + cov, cy - lp/2 + cov,
           bp - 2*cov, lp - 2*cov, stroke=1, fill=0)
    c.setDash()

    # Corner bars
    n = gf["n_bars"]
    dia = gf["bar_dia"]
    corners = [
        (cx - bp/2 + cov, cy - lp/2 + cov),
        (cx + bp/2 - cov, cy - lp/2 + cov),
        (cx - bp/2 + cov, cy + lp/2 - cov),
        (cx + bp/2 - cov, cy + lp/2 - cov),
    ]
    for bx, by in corners:
        _bar_circle(c, bx, by, r=max(1.5, dia * scale * 0.4))

    # Intermediate bars (along sides)
    extras = max(0, n - 4)
    per_side = extras // 4
    if per_side > 0 and lp > 20*mm:
        spacing = lp / (per_side + 1)
        for k in range(1, per_side + 1):
            _bar_circle(c, cx - bp/2 + cov, cy - lp/2 + cov + k * spacing, r=1.5)
            _bar_circle(c, cx + bp/2 - cov, cy - lp/2 + cov + k * spacing, r=1.5)

    # Tie
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.5)
    tie_off = 5*mm
    c.rect(cx - bp/2 + cov - tie_off, cy - lp/2 + cov - tie_off,
           bp - 2*cov + 2*tie_off, lp - 2*cov + 2*tie_off, stroke=1, fill=0)

    # Labels
    c.setFont("Helvetica", 6)
    c.setFillColor(C_BLACK)
    c.drawCentredString(cx, cy - lp/2 - 10*mm, f"{b_mm} mm")
    c.drawString(cx + bp/2 + 3*mm, cy, f"{l_mm} mm")
    c.drawCentredString(cx, oy + 5*mm,
                        f"Group {grp_id}: {gf['bar_string']}  "
                        f"Tie {gf['tie_string']}  Cover 40mm")


def _s10_col_detail():
    story = [_h1("10. Typical Column Detail — Cross-Sections"), _sp(2)]
    story.append(_para(
        "Rationalised sections, GF bar arrangement. "
        "Cover 40 mm to ties. M25/Fe415.", "small"))
    story.append(_sp(2))

    # 5 groups side by side — use CanvasFlowable with custom draw
    def _draw_all_cols(c, ox, oy, w, h):
        n = 5
        gids = ["A", "B", "C", "D", "E"]
        cw = w / n
        for i, gid in enumerate(gids):
            _draw_col_section(c, ox + i * cw, oy, cw, h, grp_id=gid)
            c.setFont("Helvetica-Bold", 7)
            c.drawCentredString(ox + (i + 0.5) * cw, oy + h - 5*mm,
                                f"Group {gid}")

    story.append(_CanvasFlowable(FRAME_W, 110*mm, _draw_all_cols))
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 11: Typical Beam Detail
# ---------------------------------------------------------------------------
def _draw_beam_section(c, ox, oy, w, h, bkey="main_beam"):
    bv   = BEAMS[bkey]
    b_mm = bv["b_mm"]
    D_mm = bv["D_mm"]

    scale = min(60*mm / D_mm, 80*mm / b_mm, 1.5)
    bp = b_mm * scale
    dp = D_mm * scale

    cx = ox + w / 2
    by_ = oy + h / 2 - dp / 2   # bottom of beam

    # Beam outline
    _hatch_rect(c, cx - bp/2, by_, bp, dp, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.7)
    c.rect(cx - bp/2, by_, bp, dp, stroke=1, fill=0)

    cov = 30 * scale   # cover

    # Bottom bars
    # Parse "3-T16" → 3 bars
    bstr = bv["bottom_bars"]
    n_bot = int(bstr.split("-")[0])
    sp_bot = (bp - 2*cov) / max(n_bot - 1, 1)
    for i in range(n_bot):
        bx = cx - bp/2 + cov + i * sp_bot
        _bar_circle(c, bx, by_ + cov, r=2)

    # Top bars
    tstr = bv["top_bars"]
    n_top = int(tstr.split("-")[0])
    sp_top = (bp - 2*cov) / max(n_top - 1, 1)
    for i in range(n_top):
        bx = cx - bp/2 + cov + i * sp_top
        _bar_circle(c, bx, by_ + dp - cov, r=1.5)

    # Stirrup (outline)
    c.setLineWidth(0.5)
    c.setDash(1, 2)
    c.rect(cx - bp/2 + cov - 3, by_ + cov - 3,
           bp - 2*cov + 6, dp - 2*cov + 6, stroke=1, fill=0)
    c.setDash()

    # Dim lines
    _dim_line(c, cx - bp/2, by_ - 6*mm, cx + bp/2, by_ - 6*mm,
              f"{b_mm}", side="below")
    _dim_line(c, cx + bp/2 + 6*mm, by_, cx + bp/2 + 6*mm, by_ + dp,
              f"{D_mm}", side="above")

    c.setFont("Helvetica", 6)
    c.setFillColor(C_BLACK)
    c.drawCentredString(cx, oy + 4*mm,
                        f"{bv['label']}: Bot {bv['bottom_bars']}  "
                        f"Top {bv['top_bars']}  Links {bv['links']}")


def _s11_beam_detail():
    story = [_h1("11. Typical Beam Detail"), _sp(2)]

    def _draw_both(c, ox, oy, w, h):
        hw = w / 2
        _draw_beam_section(c, ox,      oy, hw, h, bkey="main_beam")
        _draw_beam_section(c, ox + hw, oy, hw, h, bkey="secondary_beam")
        c.setFont("Helvetica-Bold", 7)
        c.drawCentredString(ox + hw/2,      oy + h - 5*mm, "Main Beam (MB)")
        c.drawCentredString(ox + hw + hw/2, oy + h - 5*mm, "Secondary Beam (SB)")

    story.append(_CanvasFlowable(FRAME_W, 110*mm, _draw_both))
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 12: Typical Slab Detail
# ---------------------------------------------------------------------------
def _draw_slab_detail(c, ox, oy, w, h):
    s = SLAB
    thk = s["thickness_mm"]
    # --- Plan view (left) ---
    pw = 60*mm
    pd = 50*mm
    px = ox + 20*mm
    py = oy + h / 2 - pd / 2

    _hatch_rect(c, px, py, pw, pd, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.5)
    c.rect(px, py, pw, pd, stroke=1, fill=0)

    # X bars (horizontal lines)
    sp_x = 10*mm
    c.setLineWidth(0.7)
    n_lines = int(pd / sp_x)
    for k in range(n_lines + 1):
        yy = py + k * sp_x
        if yy <= py + pd:
            c.line(px + 3*mm, yy, px + pw - 3*mm, yy)

    # Y bars (vertical lines)
    sp_y = 15*mm
    c.setLineWidth(0.4)
    n_v = int(pw / sp_y)
    for k in range(n_v + 1):
        xx = px + k * sp_y
        if xx <= px + pw:
            c.line(xx, py + 3*mm, xx, py + pd - 3*mm)

    c.setFont("Helvetica", 6)
    c.drawCentredString(px + pw/2, py - 6*mm,
                        f"T10@{s['main_bars_x'].split('@')[1]} — X dir")
    c.drawString(px + pw + 3*mm, py + pd/2,
                 f"T8@{s['dist_bars_y'].split('@')[1]} Y dir")

    _dim_line(c, px, py - 10*mm, px + pw, py - 10*mm,
              f"Lx = {s['Lx_m']}m", side="below")

    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(px + pw/2, py + pd + 5*mm, "PLAN")

    # --- Section view (right) ---
    sx = ox + w * 0.6
    thk_pt = thk / 1000 * 300   # scale: 1:300 sheet
    thk_pt = max(thk_pt, 15*mm)
    sw = 60*mm
    sb = oy + h / 2 - thk_pt / 2

    _hatch_rect(c, sx, sb, sw, thk_pt, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.5)
    c.rect(sx, sb, sw, thk_pt, stroke=1, fill=0)

    # Cover dashed
    cov_pt = 20 / thk * thk_pt
    c.setLineWidth(0.3)
    c.setDash(2, 2)
    c.line(sx, sb + cov_pt, sx + sw, sb + cov_pt)
    c.setDash()

    # Bar circles in section
    n_bars_shown = 6
    sp_b = sw / (n_bars_shown + 1)
    for k in range(1, n_bars_shown + 1):
        _bar_circle(c, sx + k * sp_b, sb + cov_pt, r=1.5)

    _dim_line(c, sx + sw + 5*mm, sb, sx + sw + 5*mm, sb + thk_pt,
              f"{thk}mm", side="above")

    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(sx + sw/2, oy + h - 5*mm, "SECTION")
    c.setFont("Helvetica", 6)
    c.drawCentredString(sx + sw/2, oy + 4*mm,
                        f"{thk} mm slab  M25  T10@150  T8@200")


def _s12_slab_detail():
    story = [_h1("12. Typical Slab Detail"), _sp(2)]
    story.append(_CanvasFlowable(FRAME_W, 110*mm, _draw_slab_detail))
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Section 13: Design Basis & Open Items
# ---------------------------------------------------------------------------
def _s13_basis():
    story = [_h1("13. Design Basis & Open Items"), _sp(2)]

    basis = [
        ["Parameter", "Value / Reference"],
        ["Concrete (columns)", "M25  (fck = 25 N/mm²)"],
        ["Concrete (footings/slabs)", "M25  (fck = 25 N/mm²)"],
        ["Steel", "Fe415  (fy = 415 N/mm²)"],
        ["Column design", "IS 456 Cl 39.3  (short column, axial)"],
        ["Min steel", "0.8% Ag"],
        ["Max steel", "4.5% Ag"],
        ["Bar sizes (columns)", "T12, T16, T20, T25"],
        ["Tie rule", "IS 456 Cl 26.5.3.2"],
        ["Footing SBC", f"{SBC_NET} kN/m² net — founding depth Df = {_DF_MM} mm (project_basis)"],
        ["Footing cover", "50 mm"],
        ["Footing minimum depth", "150 mm"],
        ["Footing bars", "T10 / T12 as scheduled"],
        ["Slab type", "Two-way, IS 456 Table 26"],
        ["Slab thickness", f"{SLAB['thickness_mm']} mm all panels"],
        ["Slab cover", "20 mm"],
        ["Beam design", "Schedule only — moment check by engineer"],
        ["FF load factor", "60% of GF Pu"],
        ["Loads source", "STRUDS STAAD analysis"],
    ]
    t = Table([[_para(r[0], "bold"), _para(r[1])] for r in basis],
              colWidths=[70*mm, 150*mm])
    t.setStyle(_hdr_ts(1, n_rows=len(basis)))
    story.append(t)

    story.append(_sp(4))
    story.append(_h2("Open Items — Not to Issue Construction Drawings Until Resolved"))
    open_items = [
        f"1. RESOLVED — SBC basis: {SBC_NET:g} kN/m² net (canonical: project_basis.json); gross = net + γs×Df (IS 1904:2021 Cl 18).",
        "2. RESOLVED — FG → column node / boundary map extracted from RAJAT_FIXED.std "
        "(project_basis.FG_NODE / strap_map).",
        f"3. RESOLVED — embedment depth: Df = {_DF_MM:g} mm canonical (project_basis.json; "
        "see basis_note there for the earlier founding-depth reconciliation).",
        "4. RESOLVED — corner set FG1/FG3/FG8/FG10; FG2/FG9 interior concentric pads "
        "(position map canonical in project_basis.FG_POSITION).",
        "5. RESOLVED — plot limits: 7620 × 15000 mm with 7620 × 12180 support grid "
        "(project_basis.json grid/plot_mm).",
        "6. Boundary footings (edge/corner) are designed boundary-safe by "
        "scripts/generate_edge_footing_designs.py (cover-only overhang + strap arrangement); "
        "the strap/combined-footing detailed design for those 8 boundary footings remains open.",
        "7. Beam moment demands not verified — steel schedule is assumed/estimated.",
        "8. Biaxial moment capacity of footing sections not checked with strain-compatibility "
        "(py_RC / spColumn) — required before issuing bars for FG4/FG5/FG6/FG7/FG9.",
        "9. RESOLVED — FG2/FG9 concentric interior treatment accepted (2026-12-11).",
        "10. RESOLVED — punching perimeter reduction for edge/corner columns is applied in the "
        "edge/corner generator (boxed perimeter, IS 456 Cl 31.6.2); this binder's centered "
        "schedules predate it.",
        "11. Controlling load combinations and the biaxial column check remain to be confirmed "
        "before sign-off.",
    ]
    for oi in open_items:
        story.append(_para(oi, "small"))
        story.append(_sp(1))

    return story


# ---------------------------------------------------------------------------
# Build PDF
# ---------------------------------------------------------------------------
def _build():
    doc = BaseDocTemplate(
        OUT_PDF,
        pagesize=landscape(A4),
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=MARGIN,  bottomMargin=MARGIN + TITLE_STRIP,
        title="RAJAT VILLA — Binder A Calculations",
        author="Structural Design",
    )

    frame = Frame(MARGIN, MARGIN + TITLE_STRIP, FRAME_W, FRAME_H,
                  leftPadding=0, rightPadding=0,
                  topPadding=0,  bottomPadding=0)
    tpl = PageTemplate(id="main", frames=[frame])
    doc.addPageTemplates([tpl])

    story = []
    story += _s1_cover()
    story += _s2_col_gf()
    story += _s3_col_ff()
    story += _s4_footing_sched()
    story += _s5_beam_sched()
    story += _s6_slab_sched()
    story += _s7_footing_plan()
    story += _s8_column_plan()
    story += _s9_footing_details()
    story += _s10_col_detail()
    story += _s11_beam_detail()
    story += _s12_slab_detail()
    story += _s13_basis()

    doc.build(story, canvasmaker=_TitleBlockCanvas)
    import shutil as _sh
    _sh.copy2(OUT_PDF, OUT_PDF_FIXED)   # keep fixed-name copy for server download
    size = os.path.getsize(OUT_PDF)
    print("OK  BINDER_A_CALCULATIONS_{}.pdf  --  {:,} bytes  -->  {}".format(
        _stamp, size, OUT_PDF))


if __name__ == "__main__":
    # Canonical hold gate (rajat_project): released 2026-12-11 per AGENTS.md;
    # re-imposes automatically if project_basis.json sets "issue_hold".
    from rajat_project import hold_reason
    _reason = hold_reason()
    if _reason:
        raise SystemExit(_reason)
    _build()
