# -*- coding: utf-8 -*-
"""
generate_binder_B.py  --  Schedules + Drawings Only (B&W, A4 Landscape)
Output: design-projects/rajat-villa/output/FOOTING DESIGN/BINDER_B_SCHEDULES_DRAWINGS.pdf
Run: python generate_binder_B.py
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
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer,
    Table, TableStyle, PageBreak,
)
from reportlab.platypus.flowables import HRFlowable, Flowable
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.enums import TA_CENTER, TA_LEFT

sys.path.insert(0, os.path.dirname(__file__))
from design_data import (
    DESIGN_DATA, GROUPS, FOOTINGS, FOOTING_CHECKS, BEAMS, SLAB, PROJECT, SBC_NET
)
try:
    from project_basis import DF_MM as _DF_MM
except ImportError:
    _DF_MM = 1800  # canonical founding depth fallback — matches design-projects/rajat-villa/input/project_basis.json

# ---------------------------------------------------------------------------
# Output path
# ---------------------------------------------------------------------------
from tools.project_paths import project_root as _project_root  # canonical RAJAT VILLA root
_ROOT = _project_root()
OUT_DIR = os.path.join(str(_ROOT), "FOOTING DESIGN")  # canonical: design-projects/rajat-villa/output/FOOTING DESIGN (server alias target)
os.makedirs(OUT_DIR, exist_ok=True)
import datetime as _dt
_stamp  = _dt.datetime.now().strftime("%Y%m%d_%H%M")
OUT_PDF = os.path.join(OUT_DIR, f"BINDER_B_SCHEDULES_DRAWINGS_{_stamp}.pdf")
OUT_PDF_FIXED = os.path.join(OUT_DIR, "BINDER_B_SCHEDULES_DRAWINGS.pdf")

# ---------------------------------------------------------------------------
# Page geometry
# ---------------------------------------------------------------------------
PAGE_W, PAGE_H = landscape(A4)
MARGIN      = 15 * mm
TITLE_STRIP = 18 * mm
FRAME_W     = PAGE_W - 2 * MARGIN
FRAME_H     = PAGE_H - 2 * MARGIN - TITLE_STRIP

# ---------------------------------------------------------------------------
# Colours
# ---------------------------------------------------------------------------
C_BLACK  = colors.black
C_WHITE  = colors.white
C_GREY20 = colors.white
C_GREY10 = colors.white

# ---------------------------------------------------------------------------
# Paragraph styles
# ---------------------------------------------------------------------------
def _styles():
    base = dict(fontName="Helvetica",      fontSize=8,  leading=10)
    bold = dict(fontName="Helvetica-Bold", fontSize=8,  leading=10)
    return {
        "body":  ParagraphStyle("Bb_body",  **base),
        "bold":  ParagraphStyle("Bb_bold",  **bold),
        "h1":    ParagraphStyle("Bb_h1",    fontName="Helvetica-Bold", fontSize=11,
                                leading=14, underlineWidth=0.5, underline=True),
        "h2":    ParagraphStyle("Bb_h2",    fontName="Helvetica-Bold", fontSize=9,
                                leading=12),
        "small": ParagraphStyle("Bb_small", fontName="Helvetica", fontSize=7,
                                leading=9),
        "center":ParagraphStyle("Bb_center",fontName="Helvetica", fontSize=8,
                                leading=10, alignment=TA_CENTER),
        "cov_title": ParagraphStyle("Bb_cov_title", fontName="Helvetica-Bold",
                                    fontSize=18, leading=22, alignment=TA_CENTER),
        "cov_sub":   ParagraphStyle("Bb_cov_sub",   fontName="Helvetica-Bold",
                                    fontSize=12, leading=16, alignment=TA_CENTER),
    }

ST = _styles()

def _para(txt, style="body"):
    return Paragraph(str(txt), ST[style])

def _h1(txt): return _para(txt, "h1")
def _h2(txt): return _para(txt, "h2")
def _sp(h=4): return Spacer(1, h * mm)
def _hr():    return HRFlowable(width="100%", thickness=0.5, color=C_BLACK)

# ---------------------------------------------------------------------------
# Table style
# ---------------------------------------------------------------------------
def _ts(n_hdr=1, n_rows=None):
    cmds = [
        ("BACKGROUND",    (0, 0), (-1, n_hdr - 1), C_GREY20),
        ("TEXTCOLOR",     (0, 0), (-1, -1), C_BLACK),
        ("FONTNAME",      (0, 0), (-1, n_hdr - 1), "Helvetica-Bold"),
        ("FONTNAME",      (0, n_hdr), (-1, -1), "Helvetica"),
        ("FONTSIZE",      (0, 0), (-1, -1), 7),
        ("LEADING",       (0, 0), (-1, -1), 9),
        ("GRID",          (0, 0), (-1, -1), 0.5, C_BLACK),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",   (0, 0), (-1, -1), 3),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 3),
        ("TOPPADDING",    (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    if n_rows is not None:
        for i in range(n_hdr, n_rows, 2):
            cmds.append(("BACKGROUND", (0, i), (-1, i), C_GREY10))
    return TableStyle(cmds)

def _mktbl(rows, cw, n_hdr=1):
    para_rows = [[_para(c) if isinstance(c, str) else c for c in row]
                 for row in rows]
    t = Table(para_rows, colWidths=cw)
    t.setStyle(_ts(n_hdr, n_rows=len(rows)))
    return t

# ---------------------------------------------------------------------------
# Canvas flowable wrapper
# ---------------------------------------------------------------------------
class _CF(Flowable):
    def __init__(self, width, height, fn, **kw):
        super().__init__()
        self.width  = width
        self.height = height
        self._fn    = fn
        self._kw    = kw
    def draw(self):
        self._fn(self.canv, 0, 0, self.width, self.height, **self._kw)

# ---------------------------------------------------------------------------
# Drawing utilities
# ---------------------------------------------------------------------------
def _hatch(c, x, y, w, h, pitch=4):
    c.saveState()
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.3)
    p = c.beginPath()
    p.rect(x, y, w, h)
    c.clipPath(p, stroke=0, fill=0)
    diag = math.sqrt(w**2 + h**2) + pitch * 2
    n    = int(diag / pitch) + 2
    rad  = math.radians(45)
    cx_, cy_ = x + w / 2, y + h / 2
    for i in range(-n, n):
        off = i * pitch
        dx  = -math.sin(rad) * diag
        dy  =  math.cos(rad) * diag
        ox  =  math.cos(rad) * off
        oy  =  math.sin(rad) * off
        c.line(cx_ + ox - dx/2, cy_ + oy - dy/2,
               cx_ + ox + dx/2, cy_ + oy + dy/2)
    c.restoreState()

def _dot(c, x, y, r=1.5):
    c.setFillColor(C_BLACK)
    c.circle(x, y, r, stroke=0, fill=1)

def _dim(c, x1, y1, x2, y2, label, above=True):
    c.saveState()
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.3)
    c.line(x1, y1, x2, y2)
    ang = math.atan2(y2 - y1, x2 - x1) + math.pi / 2
    tl  = 2.5 * mm
    for px, py in ((x1, y1), (x2, y2)):
        c.line(px + tl * math.cos(ang), py + tl * math.sin(ang),
               px - tl * math.cos(ang), py - tl * math.sin(ang))
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    c.setFont("Helvetica", 5)
    c.setFillColor(C_BLACK)
    if above:
        c.drawCentredString(mx, my + 2*mm, label)
    else:
        c.drawCentredString(mx, my - 4*mm, label)
    c.restoreState()

def _north(c, x, y, r=5*mm):
    c.saveState()
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.5)
    c.circle(x, y, r, stroke=1, fill=0)
    c.line(x, y - r + 1.5, x, y + r - 1.5)
    c.line(x, y + r - 1.5, x - 1.5*mm, y + r - 5*mm)
    c.line(x, y + r - 1.5, x + 1.5*mm, y + r - 5*mm)
    c.setFont("Helvetica-Bold", 6)
    c.setFillColor(C_BLACK)
    c.drawCentredString(x, y + r + 1.5, "N")
    c.restoreState()

def _scalebar(c, x, y, length=40*mm):
    c.saveState()
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.5)
    c.line(x, y, x + length, y)
    for ex in (x, x + length):
        c.line(ex, y - 1.5*mm, ex, y + 1.5*mm)
    c.setFont("Helvetica", 6)
    c.setFillColor(C_BLACK)
    c.drawCentredString(x + length / 2, y - 4*mm, "NTS")
    c.restoreState()

# ---------------------------------------------------------------------------
# Shared title-block canvas (identical approach to Binder A)
# ---------------------------------------------------------------------------
class _TBC(rl_canvas.Canvas):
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
            self._title_block(i, n)
            super().showPage()
        super().save()

    def _title_block(self, pg, total):
        c  = self
        x0 = MARGIN
        y0 = MARGIN
        w  = PAGE_W - 2 * MARGIN
        h  = TITLE_STRIP - 2 * mm

        c.setStrokeColor(C_BLACK)
        c.setLineWidth(0.5)
        c.rect(x0, y0, w, h, stroke=1, fill=0)

        c1 = x0 + w * 0.40
        c2 = x0 + w * 0.60
        c3 = x0 + w * 0.78
        for cx in (c1, c2, c3):
            c.line(cx, y0, cx, y0 + h)

        my = y0 + h / 2 - 2.5

        c.setFont("Helvetica-Bold", 7)
        c.drawString(x0 + 2, my + 4, "Project:")
        c.setFont("Helvetica", 7)
        c.drawString(x0 + 2, my - 4, PROJECT["name"])

        c.setFont("Helvetica-Bold", 7)
        c.drawString(c1 + 2, my + 4, "Drawing No:")
        c.setFont("Helvetica", 7)
        c.drawString(c1 + 2, my - 4,
                     "{} Rev {}".format(PROJECT["drawing_no"], PROJECT["revision"]))

        c.setFont("Helvetica-Bold", 7)
        c.drawString(c2 + 2, my + 4, "Codes:")
        c.setFont("Helvetica", 6)
        c.drawString(c2 + 2, my - 4, "IS 456:2000 / IS 13920:2016")

        c.setFont("Helvetica-Bold", 7)
        c.drawCentredString((c3 + PAGE_W - MARGIN) / 2, my + 4, "Page")
        c.setFont("Helvetica", 7)
        c.drawCentredString((c3 + PAGE_W - MARGIN) / 2, my - 4,
                            "{} of {}".format(pg, total))

# ---------------------------------------------------------------------------
# Drawing index for cover
# ---------------------------------------------------------------------------
_INDEX = [
    ("1",  "Cover Sheet — Drawing Index"),
    ("2",  "Footing Schedule"),
    ("3",  "Column Schedule (GF + FF)"),
    ("4",  "Beam Schedule"),
    ("5",  "Slab Schedule"),
    ("6",  "Footing Layout Plan"),
    ("7",  "Column Layout Plan"),
    ("8A", "Footing Detail — Group A (FG1, FG3)"),
    ("8B", "Footing Detail — Group B (FG4, FG5)"),
    ("8C", "Footing Detail — Group C (FG6, FG7)"),
    ("8D", "Footing Detail — Group D (FG8, FG10)"),
    ("8E", "Footing Detail — Group E (FG9)"),
    ("9",  "Column Section Details — All 5 Groups"),
    ("10", "Beam & Slab Details"),
]

# ---------------------------------------------------------------------------
# Page 1: Cover
# ---------------------------------------------------------------------------
def _p1_cover():
    story = []
    story.append(_sp(10))
    story.append(_para("design-projects/rajat-villa/input", "cov_title"))
    story.append(_sp(3))
    story.append(_hr())
    story.append(_sp(3))
    story.append(_para("Structural Drawings & Schedules", "cov_sub"))
    story.append(_para("Binder B  --  For Construction Review", "cov_sub"))
    story.append(_sp(6))

    info = [
        ["Project",        PROJECT["name"]],
        ["Drawing No",     PROJECT["drawing_no"]],
        ["Revision",       PROJECT["revision"]],
        ["Date",           PROJECT["date"]],
        ["Engineer",       PROJECT["engineer"]],
        ["Concrete (Col)", PROJECT["concrete_col"]],
        ["Concrete (Fdn)", PROJECT["concrete_fdn"]],
        ["Steel",          PROJECT["steel"]],
        ["SBC / Df", PROJECT["SBC_note"] + f" — founding depth Df = {_DF_MM} mm"],
    ]
    story.append(_mktbl(info, [45*mm, 110*mm], n_hdr=0))
    story.append(_sp(5))

    # Revision block
    story.append(_h2("Revision Register"))
    rev = [["Rev", "Date", "Description", "By", "Chk"],
           ["R0",  PROJECT["date"], "Issued for Review", "--", "--"]]
    story.append(_mktbl(rev, [15*mm, 22*mm, 100*mm, 25*mm, 25*mm], n_hdr=1))
    story.append(_sp(5))

    # Drawing index
    story.append(_h2("Drawing Index"))
    story.append(_mktbl(
        [["Sheet", "Title"]] + _INDEX,
        [20*mm, 170*mm], n_hdr=1))
    story.append(PageBreak())
    return story

# ---------------------------------------------------------------------------
# Page 2: Footing Schedule
# ---------------------------------------------------------------------------
def _p2_footing():
    story = [_h1("Footing Schedule"), _sp(2)]
    story.append(_para(
        "M25 / Fe415.  SBC = {} kN/m2 (net -- canonical via project_basis.json; "
        "founding depth Df = {} mm).  "
        "Cover = 50 mm.  Loads from STRUDS.".format(SBC_NET, _DF_MM), "small"))
    story.append(_sp(2))

    hdr = ["FG", "Group", "L (m)", "B (m)", "D (m)",
           "Col b x l\n(mm)", "P1\n(kN)", "Pu\n(kN)",
           "WMx\n(kNm)", "WMy\n(kNm)",
           "q_max\n(kPa)", "q_min\n(kPa)", "q<=SBC", "q>=0",
           "Main bars", "Dist bars"]
    rows = [hdr]
    for fid, ft in FOOTINGS.items():
        chk = FOOTING_CHECKS[fid]
        rows.append([
            fid, ft["group"],
            str(ft["L_m"]), str(ft["B_m"]), str(ft["D_m"]),
            "{}x{}".format(ft["col_b_mm"], ft["col_l_mm"]),
            "{:.1f}".format(ft["P1_kN"]),
            "{:.1f}".format(ft["Pu_kN"]),
            "{:.3f}".format(ft["WMx_kNm"]),
            "{:.3f}".format(ft["WMy_kNm"]),
            "{:.2f}".format(chk["q_max_kPa"]),
            "{:.2f}".format(chk["q_min_kPa"]),
            "OK" if chk["ok_stress"]  else "FAIL",
            "OK" if chk["ok_uplift"]  else "FAIL",
            ft["main_bars"], ft["dist_bars"],
        ])

    cw = [12*mm, 12*mm, 12*mm, 12*mm, 12*mm, 20*mm,
          16*mm, 16*mm, 16*mm, 16*mm,
          16*mm, 16*mm, 12*mm, 10*mm,
          20*mm, 20*mm]
    story.append(_mktbl(rows, cw))
    story.append(_sp(2))
    story.append(_para(
        "NOTE: Edge/corner footings follow scripts/generate_edge_footing_designs.py "
        "(cover-only boundary overhang, strap schedule). FG2/FG9 interior concentric pads.", "small"))
    story.append(PageBreak())
    return story

# ---------------------------------------------------------------------------
# Page 3: Column Schedule (GF + FF combined)
# ---------------------------------------------------------------------------
def _p3_columns():
    story = [_h1("Column Schedule  --  GF and FF"), _sp(2)]
    story.append(_para(
        "M25 / Fe415.  IS 456 Cl 39.3.  "
        "FF load = 60% GF.  Min steel 0.8%, max 4.5%.", "small"))
    story.append(_sp(2))

    hdr = ["Grp", "FGs", "b x l\n(mm)",
           "GF Pu\n(kN)", "GF bars", "GF p%", "GF cap\n(kN)",
           "FF Pu\n(kN)", "FF bars", "FF p%", "FF cap\n(kN)",
           "Tie", "GF>=FF?"]
    rows = [hdr]
    for gid, g in GROUPS.items():
        gf = g["GF"]
        ff = g["FF"]
        ok = "Yes" if gf["Asc_prov_mm2"] >= ff["Asc_prov_mm2"] else "No"
        rows.append([
            gid,
            "/".join(g["FGs"]),
            "{}x{}".format(g["rat_b_mm"], g["rat_l_mm"]),
            "{:.1f}".format(gf["Pu_kN"]),
            gf["bar_string"],
            "{:.2f}".format(gf["p_pct"]),
            "{:.1f}".format(gf["Pu_cap_kN"]),
            "{:.1f}".format(ff["Pu_kN"]),
            ff["bar_string"],
            "{:.2f}".format(ff["p_pct"]),
            "{:.1f}".format(ff["Pu_cap_kN"]),
            gf["tie_string"],
            ok,
        ])

    cw = [12*mm, 20*mm, 20*mm,
          18*mm, 18*mm, 14*mm, 18*mm,
          18*mm, 18*mm, 14*mm, 18*mm,
          18*mm, 15*mm]
    story.append(_mktbl(rows, cw))
    story.append(_sp(2))
    story.append(_para(
        "Rationalised sections: b in {230, 300} mm; l in {300, 450, 525, 600} mm. "
        "Smallest standard section with Ag >= Ag(previous design).", "small"))
    story.append(PageBreak())
    return story

# ---------------------------------------------------------------------------
# Page 4: Beam Schedule
# ---------------------------------------------------------------------------
def _p4_beams():
    story = [_h1("Beam Schedule"), _sp(2)]
    story.append(_para(
        "M25 / Fe415.  "
        "Steel provided by schedule -- moment demand to be verified by engineer.", "small"))
    story.append(_sp(2))

    hdr = ["Label", "b x D (mm)", "d (mm)",
           "Bottom", "Top", "Links", "Count", "Notes"]
    rows = [hdr]
    for bk, bv in BEAMS.items():
        rows.append([
            bv["label"],
            "{}x{}".format(bv["b_mm"], bv["D_mm"]),
            str(bv["d_mm"]),
            bv["bottom_bars"],
            bv["top_bars"],
            bv["links"],
            str(bv["count"]) if bv["count"] else "--",
            bv["note"],
        ])
    story.append(_mktbl(rows, [28*mm, 22*mm, 16*mm,
                                22*mm, 18*mm, 20*mm, 14*mm, 100*mm]))
    story.append(PageBreak())
    return story

# ---------------------------------------------------------------------------
# Page 5: Slab Schedule
# ---------------------------------------------------------------------------
def _p5_slab():
    s = SLAB
    story = [_h1("Slab Schedule"), _sp(2)]
    story.append(_para(
        "M20 / Fe415.  IS 456 Table 26, two-way, simply supported.  "
        "Thickness {} mm all panels.".format(s["thickness_mm"]), "small"))
    story.append(_sp(2))

    params = [
        ["Span Lx (short)", "{} m".format(s["Lx_m"])],
        ["Span Ly (long)",  "{} m".format(s["Ly_m"])],
        ["Ly/Lx",           "{} <= 2 (two-way)".format(s["Ly_Lx"])],
        ["Alpha-x",         str(s["alphax"])],
        ["Alpha-y",         str(s["alphay"])],
        ["w factored",      "{} kN/m2".format(s["w_kNm2"])],
        ["Mx",              "{} kNm/m".format(s["Mx_kNm_m"])],
        ["My",              "{} kNm/m".format(s["My_kNm_m"])],
        ["Cover",           "{} mm".format(s["cover_mm"])],
    ]
    story.append(_mktbl(params, [45*mm, 90*mm], n_hdr=0))
    story.append(_sp(3))

    hdr2 = ["Direction", "M\n(kNm/m)", "Ast req\n(mm2/m)",
            "Bar", "Ast prov\n(mm2/m)", "OK?"]
    d_x = s["thickness_mm"] - s["cover_mm"] - 5
    d_y = s["thickness_mm"] - s["cover_mm"] - 15
    rows2 = [hdr2,
             ["X (short)", str(s["Mx_kNm_m"]),
              str(int(s["Ast_req_x_mm2m"])), s["main_bars_x"],
              str(int(s["Ast_prov_x_mm2m"])),
              "OK" if s["Ast_prov_x_mm2m"] >= s["Ast_req_x_mm2m"] else "CHECK"],
             ["Y (long)",  str(s["My_kNm_m"]),
              str(int(s["Ast_req_y_mm2m"])), s["dist_bars_y"],
              str(int(s["Ast_prov_y_mm2m"])),
              "OK" if s["Ast_prov_y_mm2m"] >= s["Ast_req_y_mm2m"] else "CHECK"]]
    story.append(_mktbl(rows2, [22*mm, 22*mm, 25*mm, 25*mm, 25*mm, 18*mm]))
    story.append(PageBreak())
    return story

# ---------------------------------------------------------------------------
# Page 6: Footing Layout Plan
# ---------------------------------------------------------------------------
def _draw_footing_layout(c, ox, oy, w, h):
    mg   = 18 * mm
    dw   = w - 2 * mg
    dh   = h - 2 * mg
    gx_m = [0.0, 3.81, 7.62]
    gy_m = [0.0, 4.06, 8.12, 12.18]
    sc   = min(dw / (gx_m[-1] + 1.0), dh / (gy_m[-1] + 1.0))

    def gx(xi): return ox + mg + xi * sc
    def gy(yi): return oy + mg + yi * sc

    # Grid lines
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.3)
    for xi in gx_m:
        c.line(gx(xi), gy(0) - 6*mm, gx(xi), gy(gy_m[-1]) + 6*mm)
    for yi in gy_m:
        c.line(gx(0) - 6*mm, gy(yi), gx(gx_m[-1]) + 6*mm, gy(yi))

    # Bubble labels
    for i, xi in enumerate(gx_m):
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(C_BLACK)
        c.drawCentredString(gx(xi), gy(gy_m[-1]) + 8*mm, chr(65 + i))  # A B C
    for j, yi in enumerate(gy_m):
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(C_BLACK)
        c.drawString(gx(0) - 11*mm, gy(yi) - 2.5, str(j + 1))

    # Grid dimension lines (bottom and left)
    for k in range(len(gx_m) - 1):
        _dim(c, gx(gx_m[k]), gy(0) - 10*mm,
                gx(gx_m[k+1]), gy(0) - 10*mm,
             "3810", above=False)
    for k in range(len(gy_m) - 1):
        _dim(c, gx(gx_m[-1]) + 10*mm, gy(gy_m[k]),
                gx(gx_m[-1]) + 10*mm, gy(gy_m[k+1]),
             "4060", above=True)

    # Footing pads
    positions = {
        "FG1":  (0, 3), "FG3":  (2, 3),
        "FG4":  (0, 1), "FG5":  (2, 1),
        "FG6":  (0, 0), "FG7":  (2, 0),
        "FG8":  (1, 3), "FG9":  (1, 0), "FG10": (1, 2),
    }
    for fid, (ci, ri) in positions.items():
        ft = FOOTINGS[fid]
        fw = ft["L_m"] * sc
        fb = ft["B_m"] * sc
        fx = gx(gx_m[ci]) - fw / 2
        fy = gy(gy_m[ri]) - fb / 2

        _hatch(c, fx, fy, fw, fb, pitch=3)
        c.setStrokeColor(C_BLACK)
        c.setLineWidth(0.5)
        c.rect(fx, fy, fw, fb, stroke=1, fill=0)

        # column centroid mark
        cb = ft["col_b_mm"] / 1000 * sc
        cl = ft["col_l_mm"] / 1000 * sc
        c.setFillColor(C_GREY20)
        c.rect(gx(gx_m[ci]) - cb/2, gy(gy_m[ri]) - cl/2,
               cb, cl, stroke=1, fill=1)
        c.setFillColor(C_BLACK)

        # label below pad
        c.setFont("Helvetica", 5.5)
        c.drawCentredString(gx(gx_m[ci]), fy - 4*mm,
                            "{} {}x{}x{}".format(
                                fid, ft["L_m"], ft["B_m"], ft["D_m"]))

    _north(c, ox + w - 12*mm, oy + h - 12*mm)
    _scalebar(c, ox + mg, oy + 3*mm)

    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(C_BLACK)
    c.drawCentredString(ox + w / 2, oy + h + 2*mm, "FOOTING LAYOUT PLAN")


def _p6_footing_plan():
    story = [_h1("Footing Layout Plan"), _sp(2)]
    story.append(_CF(FRAME_W, 135*mm, _draw_footing_layout))
    story.append(_sp(2))
    story.append(_para(
        "Hatched pads = isolated footings. Grey fill = column footprint. "
        "Grid 3810 mm (X) x 4060 mm (Y). Dims in mm. Scale NTS.", "small"))
    story.append(PageBreak())
    return story

# ---------------------------------------------------------------------------
# Page 7: Column Layout Plan
# ---------------------------------------------------------------------------
def _draw_column_layout(c, ox, oy, w, h):
    mg   = 18 * mm
    dw   = w - 2 * mg
    dh   = h - 2 * mg
    gx_m = [0.0, 3.81, 7.62]
    gy_m = [0.0, 4.06, 8.12, 12.18]
    sc   = min(dw / (gx_m[-1] + 1.0), dh / (gy_m[-1] + 1.0))

    def gx(xi): return ox + mg + xi * sc
    def gy(yi): return oy + mg + yi * sc

    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.3)
    for xi in gx_m:
        c.line(gx(xi), gy(0) - 6*mm, gx(xi), gy(gy_m[-1]) + 6*mm)
    for yi in gy_m:
        c.line(gx(0) - 6*mm, gy(yi), gx(gx_m[-1]) + 6*mm, gy(yi))

    for i, xi in enumerate(gx_m):
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(C_BLACK)
        c.drawCentredString(gx(xi), gy(gy_m[-1]) + 8*mm, chr(65 + i))
    for j, yi in enumerate(gy_m):
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(C_BLACK)
        c.drawString(gx(0) - 11*mm, gy(yi) - 2.5, str(j + 1))

    positions = {
        "FG1":  (0, 3, "A"), "FG3":  (2, 3, "A"),
        "FG4":  (0, 1, "B"), "FG5":  (2, 1, "B"),
        "FG6":  (0, 0, "C"), "FG7":  (2, 0, "C"),
        "FG8":  (1, 3, "D"), "FG9":  (1, 0, "E"), "FG10": (1, 2, "D"),
    }
    sect = {"A": "230x300", "B": "300x450", "C": "300x525",
            "D": "230x300", "E": "230x450"}

    for fid, (ci, ri, gid) in positions.items():
        ft  = FOOTINGS[fid]
        # draw column at 3x scale for visibility
        cb  = ft["col_b_mm"] / 1000 * sc * 3
        cl  = ft["col_l_mm"] / 1000 * sc * 3
        cx_ = gx(gx_m[ci])
        cy_ = gy(gy_m[ri])
        c.setStrokeColor(C_BLACK)
        c.setLineWidth(0.7)
        c.setFillColor(C_GREY20)
        c.rect(cx_ - cb/2, cy_ - cl/2, cb, cl, stroke=1, fill=1)
        c.setFillColor(C_BLACK)
        c.setFont("Helvetica", 5.5)
        c.drawCentredString(cx_, cy_ + cl/2 + 2*mm,
                            "{} Grp{}".format(fid, gid))
        c.drawCentredString(cx_, cy_ - cl/2 - 4*mm, sect[gid])

    _north(c, ox + w - 12*mm, oy + h - 12*mm)
    _scalebar(c, ox + mg, oy + 3*mm)
    c.setFont("Helvetica-Bold", 8)
    c.setFillColor(C_BLACK)
    c.drawCentredString(ox + w / 2, oy + h + 2*mm, "COLUMN LAYOUT PLAN")


def _p7_column_plan():
    story = [_h1("Column Layout Plan"), _sp(2)]
    story.append(_CF(FRAME_W, 135*mm, _draw_column_layout))
    story.append(_sp(2))
    story.append(_para(
        "Columns shown at 3x real scale for legibility. "
        "Group code and rationalised section at each position.", "small"))
    story.append(PageBreak())
    return story

# ---------------------------------------------------------------------------
# Pages 8A-8E: Footing Detail Drawings
# ---------------------------------------------------------------------------
def _draw_ft_detail(c, ox, oy, w, h, grp_id="A"):
    fid  = GROUPS[grp_id]["FGs"][0]
    ft   = FOOTINGS[fid]
    L_mm = ft["L_m"] * 1000
    B_mm = ft["B_m"] * 1000
    D_mm = ft["D_m"] * 1000
    cb   = ft["col_b_mm"]
    cl   = ft["col_l_mm"]
    gf   = GROUPS[grp_id]["GF"]

    max_plan = max(L_mm, B_mm)
    sc = min(70*mm / max_plan, 1.2)

    # ---- PLAN (left third) ----
    px_c = ox + w * 0.25
    py_c = oy + h * 0.52
    pw   = L_mm * sc
    pd   = B_mm * sc

    _hatch(c, px_c - pw/2, py_c - pd/2, pw, pd, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.7)
    c.rect(px_c - pw/2, py_c - pd/2, pw, pd, stroke=1, fill=0)

    cb_pt = cb * sc
    cl_pt = cl * sc
    c.setFillColor(C_GREY20)
    c.rect(px_c - cb_pt/2, py_c - cl_pt/2, cb_pt, cl_pt, stroke=1, fill=1)
    c.setFillColor(C_BLACK)

    # Dimension lines plan
    _dim(c, px_c - pw/2, py_c - pd/2 - 7*mm,
            px_c + pw/2, py_c - pd/2 - 7*mm, str(int(L_mm)), above=False)
    _dim(c, px_c + pw/2 + 7*mm, py_c - pd/2,
            px_c + pw/2 + 7*mm, py_c + pd/2, str(int(B_mm)), above=True)

    # Cover dims on plan
    cov_pt = min(50 * sc * 20, 4*mm)
    _dim(c, px_c - pw/2, py_c,
            px_c - pw/2 + cov_pt, py_c, "50", above=True)

    c.setFont("Helvetica-Bold", 7)
    c.setFillColor(C_BLACK)
    c.drawCentredString(px_c, py_c - pd/2 - 14*mm, "PLAN")

    # ---- SECTION (right half) ----
    sx_c  = ox + w * 0.70
    sy_b  = oy + h * 0.20
    sw    = B_mm * sc
    sdep  = D_mm * sc

    _hatch(c, sx_c - sw/2, sy_b, sw, sdep, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.7)
    c.rect(sx_c - sw/2, sy_b, sw, sdep, stroke=1, fill=0)

    # Column stub
    cs_w = cb * sc
    cs_h = 18*mm
    c.setFillColor(C_GREY20)
    c.rect(sx_c - cs_w/2, sy_b + sdep, cs_w, cs_h, stroke=1, fill=1)
    c.setFillColor(C_BLACK)

    # Cover dashed line
    cov_pt2 = min(50 * sc * 10, 4*mm)
    c.setLineWidth(0.3)
    c.setDash(2, 2)
    c.line(sx_c - sw/2 + cov_pt2, sy_b + cov_pt2,
           sx_c + sw/2 - cov_pt2, sy_b + cov_pt2)
    c.setDash()

    # Bar symbols in section
    n_b   = min(gf["n_bars"], 8)
    bar_y = sy_b + cov_pt2 + 1.5
    sp_b  = (sw - 2 * cov_pt2) / max(n_b - 1, 1) if n_b > 1 else 0
    for k in range(n_b):
        _dot(c, sx_c - sw/2 + cov_pt2 + k * sp_b, bar_y, r=1.5)

    # Dim lines section
    _dim(c, sx_c - sw/2, sy_b - 7*mm,
            sx_c + sw/2, sy_b - 7*mm, str(int(B_mm)), above=False)
    _dim(c, sx_c + sw/2 + 7*mm, sy_b,
            sx_c + sw/2 + 7*mm, sy_b + sdep, str(int(D_mm)), above=True)

    c.setFont("Helvetica-Bold", 7)
    c.setFillColor(C_BLACK)
    c.drawCentredString(sx_c, sy_b - 14*mm, "SECTION A-A")

    # Annotation box
    c.setFont("Helvetica-Bold", 7)
    c.drawString(ox + 4*mm, oy + h - 7*mm,
                 "Group {}  Footings {}  {}x{}x{} mm   Col {}x{} mm".format(
                     grp_id, "/".join(GROUPS[grp_id]["FGs"]),
                     int(L_mm), int(B_mm), int(D_mm), cb, cl))
    c.setFont("Helvetica", 6.5)
    c.drawString(ox + 4*mm, oy + h - 14*mm,
                 "GF: {}   Tie: {}   Cover 50 mm   M25/Fe415".format(
                     gf["bar_string"], gf["tie_string"]))
    c.drawString(ox + 4*mm, oy + h - 20*mm,
                 "Main bars: {}   Dist bars: {}".format(
                     ft["main_bars"], ft["dist_bars"]))

    _north(c, ox + w - 10*mm, oy + h - 10*mm, r=4*mm)
    _scalebar(c, ox + 4*mm, oy + 3*mm, 30*mm)


def _p8_footing_details():
    story = [_h1("Footing Detail Drawings  --  Groups A to E"), _sp(2)]
    for gid in ["A", "B", "C", "D", "E"]:
        fids = GROUPS[gid]["FGs"]
        story.append(_h2(
            "Group {}  --  {}  ({} x {} mm column)".format(
                gid, ", ".join(fids),
                GROUPS[gid]["rat_b_mm"], GROUPS[gid]["rat_l_mm"])))
        story.append(_sp(1))
        story.append(_CF(FRAME_W, 105*mm, _draw_ft_detail, grp_id=gid))
        story.append(_sp(2))
        story.append(PageBreak())
    return story

# ---------------------------------------------------------------------------
# Page 9: Column Section Details  --  all 5 groups side by side
# ---------------------------------------------------------------------------
def _draw_col_sect(c, ox, oy, w, h, grp_id="A"):
    g    = GROUPS[grp_id]
    b_mm = g["rat_b_mm"]
    l_mm = g["rat_l_mm"]
    gf   = g["GF"]

    sc   = min(80*mm / max(b_mm, l_mm), 1.5)
    bp   = b_mm * sc
    lp   = l_mm * sc
    cx_  = ox + w / 2
    cy_  = oy + h / 2

    _hatch(c, cx_ - bp/2, cy_ - lp/2, bp, lp, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(1.0)
    c.rect(cx_ - bp/2, cy_ - lp/2, bp, lp, stroke=1, fill=0)

    # Cover dashed
    cov = 40 * sc
    c.setLineWidth(0.3)
    c.setDash(2, 2)
    c.rect(cx_ - bp/2 + cov, cy_ - lp/2 + cov,
           bp - 2*cov, lp - 2*cov, stroke=1, fill=0)
    c.setDash()

    # Corner bars
    dia_sc = max(1.5, gf["bar_dia"] * sc * 0.35)
    corners = [
        (cx_ - bp/2 + cov, cy_ - lp/2 + cov),
        (cx_ + bp/2 - cov, cy_ - lp/2 + cov),
        (cx_ - bp/2 + cov, cy_ + lp/2 - cov),
        (cx_ + bp/2 - cov, cy_ + lp/2 - cov),
    ]
    for bx, by in corners:
        _dot(c, bx, by, r=dia_sc)

    # Side bars
    extra = max(0, gf["n_bars"] - 4)
    per_s = extra // 4
    if per_s > 0 and lp > 20*mm:
        sp = lp / (per_s + 1)
        for k in range(1, per_s + 1):
            _dot(c, cx_ - bp/2 + cov, cy_ - lp/2 + cov + k * sp, r=dia_sc)
            _dot(c, cx_ + bp/2 - cov, cy_ - lp/2 + cov + k * sp, r=dia_sc)

    # Tie
    tie_off = 4*mm
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.5)
    c.rect(cx_ - bp/2 + cov - tie_off, cy_ - lp/2 + cov - tie_off,
           bp - 2*cov + 2*tie_off, lp - 2*cov + 2*tie_off, stroke=1, fill=0)

    # Labels
    c.setFont("Helvetica", 6)
    c.setFillColor(C_BLACK)
    c.drawCentredString(cx_, cy_ - lp/2 - 7*mm, "{} mm".format(b_mm))
    c.drawString(cx_ + bp/2 + 2*mm, cy_, "{} mm".format(l_mm))
    c.setFont("Helvetica-Bold", 6)
    c.drawCentredString(cx_, oy + 4*mm,
                        "{}  {}".format(gf["bar_string"], gf["tie_string"]))


def _draw_all_col_sects(c, ox, oy, w, h):
    gids = ["A", "B", "C", "D", "E"]
    cw   = w / len(gids)
    for i, gid in enumerate(gids):
        _draw_col_sect(c, ox + i * cw, oy, cw, h, grp_id=gid)
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(C_BLACK)
        c.drawCentredString(ox + (i + 0.5) * cw, oy + h - 5*mm,
                            "Group {}  {}x{} mm".format(
                                gid,
                                GROUPS[gid]["rat_b_mm"],
                                GROUPS[gid]["rat_l_mm"]))


def _p9_col_sections():
    story = [_h1("Column Section Details  --  All 5 Groups"), _sp(2)]
    story.append(_para(
        "M25 / Fe415.  Cover 40 mm to ties.  "
        "GF bar arrangement shown.  Bars: filled circles.  Tie: dashed outline.", "small"))
    story.append(_sp(2))
    story.append(_CF(FRAME_W, 110*mm, _draw_all_col_sects))
    story.append(_sp(3))

    # callout table
    hdr = ["Group", "FGs", "b x l (mm)", "GF bars", "FF bars", "Tie", "Cover"]
    rows = [hdr]
    for gid, g in GROUPS.items():
        rows.append([
            gid,
            "/".join(g["FGs"]),
            "{}x{}".format(g["rat_b_mm"], g["rat_l_mm"]),
            g["GF"]["bar_string"],
            g["FF"]["bar_string"],
            g["GF"]["tie_string"],
            "40 mm",
        ])
    story.append(_mktbl(rows, [15*mm, 25*mm, 25*mm, 20*mm, 20*mm, 20*mm, 18*mm]))
    story.append(PageBreak())
    return story

# ---------------------------------------------------------------------------
# Page 10: Beam & Slab Details
# ---------------------------------------------------------------------------
def _draw_beam(c, ox, oy, w, h, bkey="main_beam"):
    bv   = BEAMS[bkey]
    b_mm = bv["b_mm"]
    D_mm = bv["D_mm"]
    sc   = min(60*mm / D_mm, 80*mm / b_mm, 1.5)
    bp   = b_mm * sc
    dp   = D_mm * sc
    cx_  = ox + w / 2
    by_  = oy + h / 2 - dp / 2
    cov  = 30 * sc

    _hatch(c, cx_ - bp/2, by_, bp, dp, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.7)
    c.rect(cx_ - bp/2, by_, bp, dp, stroke=1, fill=0)

    # Bottom bars
    nb  = int(bv["bottom_bars"].split("-")[0])
    sp  = (bp - 2*cov) / max(nb - 1, 1)
    for k in range(nb):
        _dot(c, cx_ - bp/2 + cov + k * sp, by_ + cov, r=2)

    # Top bars
    nt = int(bv["top_bars"].split("-")[0])
    sp2 = (bp - 2*cov) / max(nt - 1, 1)
    for k in range(nt):
        _dot(c, cx_ - bp/2 + cov + k * sp2, by_ + dp - cov, r=1.5)

    # Stirrup
    c.setLineWidth(0.4)
    c.setDash(1, 2)
    c.rect(cx_ - bp/2 + cov - 2, by_ + cov - 2,
           bp - 2*cov + 4, dp - 2*cov + 4, stroke=1, fill=0)
    c.setDash()

    _dim(c, cx_ - bp/2, by_ - 6*mm, cx_ + bp/2, by_ - 6*mm,
         str(b_mm), above=False)
    _dim(c, cx_ + bp/2 + 6*mm, by_, cx_ + bp/2 + 6*mm, by_ + dp,
         str(D_mm), above=True)

    c.setFont("Helvetica", 6)
    c.setFillColor(C_BLACK)
    c.drawCentredString(cx_, oy + 4*mm,
                        "Bot {} / Top {} / {}".format(
                            bv["bottom_bars"], bv["top_bars"], bv["links"]))


def _draw_slab(c, ox, oy, w, h):
    s    = SLAB
    thk  = s["thickness_mm"]
    # Section view
    sw   = 65*mm
    sdep = thk / 1000 * 400   # 400pt/m visual scale
    sdep = max(sdep, 15*mm)
    sx_  = ox + w / 2 - sw / 2
    sy_  = oy + h / 2 - sdep / 2

    _hatch(c, sx_, sy_, sw, sdep, pitch=3)
    c.setStrokeColor(C_BLACK)
    c.setLineWidth(0.5)
    c.rect(sx_, sy_, sw, sdep, stroke=1, fill=0)

    cov  = 20 / SLAB["thickness_mm"] * sdep
    # Cover line
    c.setLineWidth(0.3)
    c.setDash(2, 2)
    c.line(sx_, sy_ + cov, sx_ + sw, sy_ + cov)
    c.setDash()

    # Bars in section
    nb = 7
    sp = sw / (nb + 1)
    for k in range(1, nb + 1):
        _dot(c, sx_ + k * sp, sy_ + cov, r=1.5)

    _dim(c, sx_ + sw + 5*mm, sy_, sx_ + sw + 5*mm, sy_ + sdep,
         "{} mm".format(thk), above=True)

    c.setFont("Helvetica-Bold", 7)
    c.setFillColor(C_BLACK)
    c.drawCentredString(sx_ + sw / 2, oy + h - 5*mm, "SLAB SECTION")
    c.setFont("Helvetica", 6)
    c.drawCentredString(sx_ + sw / 2, oy + 4*mm,
                        "{} mm  M20  {}  {}  Cover {} mm".format(
                            thk, s["main_bars_x"], s["dist_bars_y"],
                            s["cover_mm"]))


def _p10_beam_slab():
    story = [_h1("Beam & Slab Details"), _sp(2)]

    def _draw_all(c, ox, oy, w, h):
        third = w / 3
        _draw_beam(c, ox,          oy, third, h, bkey="main_beam")
        _draw_beam(c, ox + third,  oy, third, h, bkey="secondary_beam")
        _draw_slab(c, ox + 2*third, oy, third, h)
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(C_BLACK)
        c.drawCentredString(ox + third * 0.5, oy + h - 5*mm, "Main Beam (MB)")
        c.drawCentredString(ox + third * 1.5, oy + h - 5*mm, "Secondary Beam (SB)")
        c.drawCentredString(ox + third * 2.5, oy + h - 5*mm, "Slab")

    story.append(_CF(FRAME_W, 110*mm, _draw_all))
    story.append(_sp(3))

    # Combined callout table
    brows = [
        ["Element", "b x D (mm)", "Bottom", "Top / Dist", "Links", "Note"],
        ["MB: Main Beam",
         "{}x{}".format(BEAMS["main_beam"]["b_mm"],BEAMS["main_beam"]["D_mm"]),
         BEAMS["main_beam"]["bottom_bars"],
         BEAMS["main_beam"]["top_bars"],
         BEAMS["main_beam"]["links"],
         "M25/Fe415"],
        ["SB: Secondary Beam",
         "{}x{}".format(BEAMS["secondary_beam"]["b_mm"],BEAMS["secondary_beam"]["D_mm"]),
         BEAMS["secondary_beam"]["bottom_bars"],
         BEAMS["secondary_beam"]["top_bars"],
         BEAMS["secondary_beam"]["links"],
         "M25/Fe415"],
        ["Slab (two-way)",
         "{} mm thk".format(SLAB["thickness_mm"]),
         SLAB["main_bars_x"],
         SLAB["dist_bars_y"],
         "--",
         "M20/Fe415"],
    ]
    story.append(_mktbl(brows,
                        [40*mm, 28*mm, 28*mm, 28*mm, 28*mm, 60*mm]))
    story.append(PageBreak())
    return story


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------
def _build():
    doc = BaseDocTemplate(
        OUT_PDF,
        pagesize=landscape(A4),
        leftMargin=MARGIN,  rightMargin=MARGIN,
        topMargin=MARGIN,   bottomMargin=MARGIN + TITLE_STRIP,
        title="RAJAT VILLA -- Binder B Schedules & Drawings",
        author="Structural Design",
    )
    frame = Frame(MARGIN, MARGIN + TITLE_STRIP, FRAME_W, FRAME_H,
                  leftPadding=0, rightPadding=0,
                  topPadding=0,  bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="main", frames=[frame])])

    story = []
    story += _p1_cover()
    story += _p2_footing()
    story += _p3_columns()
    story += _p4_beams()
    story += _p5_slab()
    story += _p6_footing_plan()
    story += _p7_column_plan()
    story += _p8_footing_details()
    story += _p9_col_sections()
    story += _p10_beam_slab()

    doc.build(story, canvasmaker=_TBC)
    import shutil as _sh
    _sh.copy2(OUT_PDF, OUT_PDF_FIXED)
    size = os.path.getsize(OUT_PDF)
    print("OK  BINDER_B_SCHEDULES_DRAWINGS_{}.pdf  --  {:,} bytes  -->  {}".format(
        _stamp, size, OUT_PDF))


if __name__ == "__main__":
    # Canonical hold gate (rajat_project): released 2026-12-11 per AGENTS.md;
    # re-imposes automatically if project_basis.json sets "issue_hold".
    from rajat_project import hold_reason
    _reason = hold_reason()
    if _reason:
        raise SystemExit(_reason)
    _build()
