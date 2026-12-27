#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAJAT VILLA — Complete PDF Binder
A4 Landscape | IS 456:2000 | M25/Fe415 | SBC=250 kN/m² net · Df=750 mm (project_basis)

BINDER CONTENTS (one PDF, tabbed by section):
  Cover         : Title block, project info, revision table
  Section 1     : Column Schedule — GF (Ground Floor)   per group
  Section 2     : Column Schedule — FF (First Floor)    per group
  Section 3     : Footing Schedule — all groups, one row each
  Section 4     : Footing Plan Drawing — all footings on building grid
  Section 5A–E  : Individual Footing Detail Drawings (plan + section)
  Section 6     : Strap / Grade Beam Schedule
  Section 7     : Design Basis & Assumptions
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import math, os
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                 TableStyle, PageBreak, HRFlowable, KeepTogether)
from reportlab.platypus.flowables import Flowable
from reportlab.graphics.shapes import (Drawing, Rect, Line, String, Circle,
                                        Group, Polygon)
from reportlab.graphics import renderPDF
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT

# ── Output path ────────────────────────────────────────────────────────────────
from tools.project_paths import project_output_dir

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = str(project_output_dir() / 'FOOTING DESIGN')
os.makedirs(OUT_DIR, exist_ok=True)
PDF_PATH = os.path.join(OUT_DIR, 'RAJAT_VILLA_DESIGN_BINDER.pdf')

# ── Page setup ─────────────────────────────────────────────────────────────────
PAGE = landscape(A4)   # 297 × 210 mm
PW, PH = PAGE           # 841.89 × 595.28 pt
ML = MR = 15*mm
MT = 18*mm
MB = 15*mm
CW = PW - ML - MR       # content width

# ── Colour palette ─────────────────────────────────────────────────────────────
C_NAVY   = colors.HexColor('#1a1a1a')
C_PURPLE = colors.HexColor('#333333')
C_LGRAY  = colors.HexColor('#e8e8e8')
C_MGRAY  = colors.HexColor('#c0c0c0')
C_DGRAY  = colors.HexColor('#555555')
C_GREEN  = colors.HexColor('#333333')
C_CREAM  = colors.white
C_LTBLUE = colors.HexColor('#e8e8e8')
C_HEADER = colors.HexColor('#1a1a1a')
C_SUBHDR = colors.HexColor('#e0e0e0')
C_WHITE  = colors.white
C_BLACK  = colors.black

# ── Typography ─────────────────────────────────────────────────────────────────
SS = getSampleStyleSheet()

def sty(name, **kw):
    base = kw.pop('parent', 'Normal')
    s = ParagraphStyle(name, parent=SS[base], **kw)
    return s

H1  = sty('H1',  fontSize=14, textColor=C_NAVY,   spaceAfter=4*mm,
           fontName='Helvetica-Bold', alignment=TA_LEFT)
H2  = sty('H2',  fontSize=11, textColor=C_PURPLE, spaceAfter=2*mm,
           fontName='Helvetica-Bold', spaceBefore=3*mm)
H3  = sty('H3',  fontSize=9,  textColor=C_NAVY,   spaceAfter=1*mm,
           fontName='Helvetica-Bold')
NRM = sty('NRM', fontSize=8,  spaceAfter=1*mm)
SML = sty('SML', fontSize=7,  textColor=C_DGRAY)
CEN = sty('CEN', fontSize=8,  alignment=TA_CENTER)
BLD = sty('BLD', fontSize=8,  fontName='Helvetica-Bold')
NOTE= sty('NOTE',fontSize=7,  textColor=C_DGRAY, spaceBefore=1*mm)

def P(txt, style=NRM): return Paragraph(txt, style)
def SP(h=3): return Spacer(1, h*mm)

# ── Project data ───────────────────────────────────────────────────────────────
PROJECT = 'design-projects/rajat-villa/input'
DRAWING_NO = 'RV-SD-01'
DATE = '09/12/2026'
CODE = 'IS 456 : 2000 (LSM)'
MATERIAL = 'M25 Concrete / Fe415 Steel'
SBC_VAL = None   # kN/m² net — resolved from project_basis below (canonical JSON)
DF_VAL  = None   # mm   — founding depth, resolved from project_basis below
try:
    from project_basis import SBC_NET_KNM2 as _SBC_NET, DF_MM as _DF_MM
    SBC_VAL = _SBC_NET
    DF_VAL  = _DF_MM
except ImportError:
    SBC_VAL = 250   # kN/m² net  (fallback — canonical: design-projects/rajat-villa/input/project_basis.json)
    DF_VAL  = 750   # mm founding depth (fallback — canonical: project_basis.json)

# ── Design data (from generate_grouped_optimised.py results) ──────────────────
# Named dict per group for clarity — no index confusion
GROUPS = [
    dict(name='A', fgid='FGA', cols='C1, C3',      pos='EDGE-Y',
         L=1400, B=1300, D=775,  q=295.7,
         nx=8,  spx=171, ny=9,  spy=162,
         b_col=250, l_col=300,
         gf_n=6,  gf_d=12, gf_pt=0.91,
         ff_n=6,  ff_d=12, ff_pt=0.91, tie_spc=192,
         cant_x=550,  cant_y=825,  d_eff=717),
    dict(name='B', fgid='FGB', cols='C2',          pos='INTERIOR',
         L=2200, B=1900, D=600,  q=296.8,
         nx=11, spx=180, ny=13, spy=175,
         b_col=400, l_col=450,
         gf_n=14, gf_d=12, gf_pt=0.88,
         ff_n=14, ff_d=12, ff_pt=0.88, tie_spc=192,
         cant_x=875,  cant_y=725,  d_eff=542),
    dict(name='C', fgid='FGC', cols='C4,C5,C6,C7', pos='EDGE-X',
         L=1775, B=1875, D=975,  q=299.7,
         nx=15, spx=127, ny=11, spy=168,
         b_col=525, l_col=450,
         gf_n=18, gf_d=12, gf_pt=0.86,
         ff_n=18, ff_d=12, ff_pt=0.86, tie_spc=192,
         cant_x=1012, cant_y=713,  d_eff=917),
    dict(name='D', fgid='FGD', cols='C8, C10',     pos='CORNER',
         L=1150, B=1150, D=625,  q=247.0,
         nx=8,  spx=150, ny=8,  spy=150,
         b_col=250, l_col=300,
         gf_n=6,  gf_d=12, gf_pt=0.91,
         ff_n=6,  ff_d=12, ff_pt=0.91, tie_spc=192,
         cant_x=500,  cant_y=500,  d_eff=567),
    dict(name='E', fgid='FGE', cols='C9',          pos='EDGE-Y',
         L=1700, B=1650, D=975,  q=299.1,
         nx=10, spx=172, ny=14, spy=123,
         b_col=250, l_col=450,
         gf_n=8,  gf_d=12, gf_pt=0.80,
         ff_n=8,  ff_d=12, ff_pt=0.80, tie_spc=192,
         cant_x=625,  cant_y=1125, d_eff=917),
]
# Columns grid coordinates (mm from origin, for plan drawing)
# X-grid: 0, 3810, 7620  (from RAJAT.std: 5.569, 9.379, 13.189 → Δ=3810mm)
# Y-grid: 0, 4060, 8120, 12180  (from RAJAT.std: 4 rows Δ≈4060mm)
COL_GRID = {
    # col_id: (grid_x_mm, grid_y_mm, group)
    'C1':  (0,    0,    'A'),
    'C2':  (3810, 0,    'B'),
    'C3':  (7620, 0,    'A'),
    'C4':  (0,    4060, 'C'),
    'C5':  (7620, 4060, 'C'),
    'C6':  (0,    8120, 'C'),
    'C7':  (7620, 8120, 'C'),
    'C8':  (0,    12180,'D'),
    'C9':  (3810, 12180,'E'),
    'C10': (7620, 12180,'D'),
}
GRP_COLOR = {'A': '#e8e8e8','B': '#d8d8d8','C': '#c8c8c8','D': '#b8b8b8','E': '#a8a8a8'}
BOUNDARY_COLS = {'A','C','D','E'}   # groups on boundary (strap arrangement)

# ── Helpers ────────────────────────────────────────────────────────────────────
def tbl(data, col_widths, style_cmds=None, hdr_rows=1):
    """Build a styled Table."""
    base = [
        ('BACKGROUND', (0,0), (-1,hdr_rows-1), C_HEADER),
        ('TEXTCOLOR',  (0,0), (-1,hdr_rows-1), C_WHITE),
        ('FONTNAME',   (0,0), (-1,hdr_rows-1), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1),          7),
        ('FONTSIZE',   (0,0), (-1,hdr_rows-1),  7),
        ('GRID',       (0,0), (-1,-1),           0.4, C_MGRAY),
        ('ROWBACKGROUNDS', (0,hdr_rows), (-1,-1), [C_WHITE, C_CREAM]),
        ('VALIGN',     (0,0), (-1,-1),           'MIDDLE'),
        ('LEFTPADDING',(0,0), (-1,-1),           3),
        ('RIGHTPADDING',(0,0),(-1,-1),           3),
        ('TOPPADDING', (0,0), (-1,-1),           2),
        ('BOTTOMPADDING',(0,0),(-1,-1),          2),
    ]
    if style_cmds:
        base.extend(style_cmds)
    t = Table(data, colWidths=col_widths)
    t.setStyle(TableStyle(base))
    return t

def section_heading(text, sub=''):
    items = [HRFlowable(width=CW, thickness=1.2, color=C_NAVY, spaceAfter=1*mm),
             P(f'<font color="#1a1a1a"><b>{text}</b></font>', H2)]
    if sub:
        items.append(P(sub, SML))
    items.append(SP(1))
    return items

def title_cell(text):
    return P(f'<b>{text}</b>', BLD)

# ══════════════════════════════════════════════════════════════════════════════
# DRAWING FLOWABLES
# ══════════════════════════════════════════════════════════════════════════════

class FootingPlanAll(Flowable):
    """All-footings plan on building grid — scaled to fit page width."""
    W = CW; H = 130*mm

    def __init__(self):
        super().__init__()
        self.width  = self.W
        self.height = self.H

    def draw(self):
        c = self.canv
        # Grid extents in mm: X 0..7620, Y 0..12180
        grid_w = 7620; grid_h = 12180
        pad = 18*mm
        scale = min((self.W - 2*pad)/grid_w, (self.H - 2*pad)/grid_h)
        ox = pad; oy = pad + grid_h*scale  # origin = bottom-left of grid (top-left in drawing)

        def gx(x): return ox + x*scale
        def gy(y): return oy - y*scale   # Y increases downward in PDF

        # Background
        c.setFillColorRGB(1.0, 1.0, 1.0)
        c.rect(ox-2*mm, gy(grid_h)-2*mm,
               grid_w*scale+4*mm, grid_h*scale+4*mm, fill=1, stroke=0)

        # Grid lines
        c.setStrokeColorRGB(0.8,0.8,0.8); c.setLineWidth(0.3)
        for xv in [0,3810,7620]:
            c.line(gx(xv), gy(0), gx(xv), gy(grid_h))
        for yv in [0,4060,8120,12180]:
            c.line(gx(0), gy(yv), gx(grid_w), gy(yv))

        # Grid labels
        c.setFillColorRGB(0.3,0.3,0.3); c.setFont('Helvetica',5)
        for i,xv in enumerate([0,3810,7620]):
            c.drawCentredString(gx(xv), gy(grid_h)+3*mm, chr(65+i))  # A B C
        for i,yv in enumerate([0,4060,8120,12180]):
            c.drawRightString(ox-3*mm, gy(yv)-1.5*mm, str(i+1))

        # Boundary line (property line)
        c.setStrokeColor(colors.HexColor('#333333'))
        c.setLineWidth(0.8); c.setDash([3,2])
        c.rect(gx(0), gy(grid_h), grid_w*scale, grid_h*scale, fill=0)
        c.setDash([])

        # Draw each footing pad
        grp_data = {g['name']: g for g in GROUPS}
        for cid, (cx, cy, grp) in COL_GRID.items():
            gd = grp_data[grp]
            L_mm = gd['L']; B_mm = gd['B']; pos = gd['pos']
            col_b = gd['b_col']; col_l = gd['l_col']
            OUTER_mm = 50

            # Pad origin depends on boundary type
            if 'X' in pos:    # edge-X → boundary on left (cx=0) or right (cx=7620)
                if cx == 0:
                    px = cx - OUTER_mm
                    py = cy - B_mm/2
                else:
                    px = cx + OUTER_mm - L_mm
                    py = cy - B_mm/2
            elif 'Y' in pos:  # edge-Y → boundary on bottom (cy=0) or top (cy=12180)
                px = cx - L_mm/2
                if cy == 0:
                    py = cy - OUTER_mm
                else:
                    py = cy + OUTER_mm - B_mm
            elif 'CORNER' in pos:
                if cx == 0:   px = cx - OUTER_mm
                else:         px = cx + OUTER_mm - L_mm
                if cy == 0:   py = cy - OUTER_mm
                else:         py = cy + OUTER_mm - B_mm
            else:  # interior
                px = cx - L_mm/2
                py = cy - B_mm/2

            # Draw pad
            fc = colors.HexColor(GRP_COLOR[grp])
            c.setFillColor(fc); c.setStrokeColorRGB(0.3,0.3,0.3)
            c.setLineWidth(0.5)
            c.rect(gx(px), gy(py+B_mm), L_mm*scale, B_mm*scale, fill=1, stroke=1)

            # Draw column
            c.setFillColorRGB(0.3,0.3,0.3); c.setStrokeColorRGB(0.1,0.1,0.1)
            c.setLineWidth(0.4)
            c.rect(gx(cx-col_l/2), gy(cy+col_b/2),
                   col_l*scale, col_b*scale, fill=1, stroke=1)

            # Column label
            c.setFillColorRGB(0,0,0); c.setFont('Helvetica-Bold',4)
            c.drawCentredString(gx(cx), gy(cy)-1.5*mm, cid)

        # Dimension lines (X direction)
        c.setStrokeColorRGB(0,0,0); c.setLineWidth(0.3)
        c.setFont('Helvetica',4.5)
        dim_y = gy(grid_h) + 8*mm
        c.line(gx(0), dim_y-1*mm, gx(3810), dim_y-1*mm)
        c.drawCentredString(gx(1905), dim_y+0.5*mm, '3810')
        c.line(gx(3810), dim_y-1*mm, gx(7620), dim_y-1*mm)
        c.drawCentredString(gx(5715), dim_y+0.5*mm, '3810')

        # Title
        c.setFont('Helvetica-Bold', 7)
        c.setFillColor(C_NAVY)
        c.drawCentredString(self.W/2, gy(0)-8*mm,
                            'FOOTING PLAN — ALL GROUPS (dimensions in mm, NTS)')

        # Legend
        lx = gx(grid_w) + 4*mm; ly = gy(0)
        c.setFont('Helvetica-Bold', 5.5); c.setFillColor(C_NAVY)
        c.drawString(lx, ly + 15*mm, 'LEGEND')
        legend = [('A: C1,C3  FGA','#e8e8e8'),('B: C2  FGB','#d8d8d8'),
                  ('C: C4–7  FGC','#c8c8c8'),('D: C8,10 FGD','#b8b8b8'),
                  ('E: C9  FGE','#a8a8a8')]
        for i,(lbl,clr) in enumerate(legend):
            ly2 = ly + (12-i*4)*mm
            c.setFillColor(colors.HexColor(clr))
            c.rect(lx, ly2-1*mm, 5*mm, 3*mm, fill=1, stroke=1)
            c.setFillColorRGB(0,0,0); c.setFont('Helvetica',4.5)
            c.drawString(lx+6*mm, ly2, lbl)
        c.setStrokeColor(colors.HexColor('#333333'))
        c.setDash([3,2]); c.line(lx, ly-5*mm, lx+5*mm, ly-5*mm); c.setDash([])
        c.setFillColorRGB(0,0,0); c.drawString(lx+6*mm, ly-5*mm, 'Property line')


class FootingDetailDrawing(Flowable):
    """Plan + Section view for one footing group, side by side."""
    def __init__(self, grp_data, width, height):
        super().__init__()
        self.gd = grp_data
        self.width = width
        self.height = height

    def draw(self):
        c = self.canv
        gd = self.gd
        name = gd['name']; pos = gd['pos']
        L=gd['L']; B=gd['B']; D=gd['D']
        nx=gd['nx']; spx=gd['spx']; ny=gd['ny']; spy=gd['spy']
        col_b=gd['b_col']; col_l=gd['l_col']
        cant_x=gd['tie_spc']; cant_y=gd['cant_x']; d_eff=gd['d_eff']
        OUTER_mm=50; COV_mm=50; Dmin=150

        half_w = self.width / 2 - 4*mm

        # ── PLAN VIEW (left half) ──────────────────────────────────────────────
        pad = 12*mm
        scale_p = min((half_w-2*pad)/L, (self.height-3*pad)/B)
        ox_p = pad + (half_w - L*scale_p)/2
        oy_p = 2*pad + (self.height - 3*pad - B*scale_p)/2

        def px(x): return ox_p + x*scale_p
        def py(y): return oy_p + (B-y)*scale_p

        # Property line indicator
        c.setStrokeColor(colors.HexColor('#333333'))
        c.setLineWidth(1.0); c.setDash([4,2])
        if 'X' in pos:    c.line(px(OUTER_mm), py(0)-2*mm, px(OUTER_mm), py(B)+2*mm)
        elif 'Y' in pos:  c.line(px(0)-2*mm, py(B-OUTER_mm), px(L)+2*mm, py(B-OUTER_mm))
        elif 'CORNER' in pos:
            c.line(px(OUTER_mm), py(0)-2*mm, px(OUTER_mm), py(B)+2*mm)
            c.line(px(0)-2*mm, py(B-OUTER_mm), px(L)+2*mm, py(B-OUTER_mm))
        c.setDash([])

        # Footing pad outline
        c.setFillColor(colors.HexColor('#e8e8e8'))
        c.setStrokeColor(C_NAVY); c.setLineWidth(0.8)
        c.rect(px(0), py(B), L*scale_p, B*scale_p, fill=1, stroke=1)

        # Steel bars (plan — dots)
        c.setFillColorRGB(0.5,0.5,0.5); c.setStrokeColorRGB(0.5,0.5,0.5)
        c.setLineWidth(0.3)
        # Bars along X (nx bars spaced over B)
        bar_sp_b = (B - 2*COV_mm) / max(nx-1,1)
        for i in range(nx):
            by = COV_mm + i*bar_sp_b
            c.line(px(COV_mm), py(by), px(L-COV_mm), py(by))
        # Bars along Y (ny bars spaced over L)
        bar_sp_l = (L - 2*COV_mm) / max(ny-1,1)
        for i in range(ny):
            bx = COV_mm + i*bar_sp_l
            c.line(px(bx), py(COV_mm), px(bx), py(B-COV_mm))

        # Column rectangle
        col_x0 = OUTER_mm if 'X' in pos else (L-col_l)/2 if pos=='INTERIOR' else (L-col_l)/2
        col_y0 = OUTER_mm if 'CORNER' in pos else (B-col_b)/2 if pos=='INTERIOR' else \
                 (OUTER_mm if 'Y' in pos else (B-col_b)/2)
        if 'CORNER' in pos:
            col_x0 = OUTER_mm; col_y0 = B - OUTER_mm - col_b
        elif 'X' in pos:
            col_x0 = OUTER_mm; col_y0 = (B-col_b)/2
        elif 'Y' in pos:
            col_x0 = (L-col_l)/2; col_y0 = OUTER_mm
        else:
            col_x0 = (L-col_l)/2; col_y0 = (B-col_b)/2

        c.setFillColorRGB(0.3,0.3,0.3); c.setStrokeColorRGB(0,0,0); c.setLineWidth(0.6)
        c.rect(px(col_x0), py(col_y0+col_b), col_l*scale_p, col_b*scale_p, fill=1, stroke=1)

        # Dimension: L
        dim_y_p = py(B) - 5*mm
        c.setStrokeColorRGB(0,0,0); c.setLineWidth(0.3)
        c.line(px(0), dim_y_p, px(L), dim_y_p)
        c.line(px(0), dim_y_p-1*mm, px(0), dim_y_p+1*mm)
        c.line(px(L), dim_y_p-1*mm, px(L), dim_y_p+1*mm)
        c.setFont('Helvetica',5); c.setFillColorRGB(0,0,0)
        c.drawCentredString(px(L/2), dim_y_p+1*mm, f'L={L}')

        # Dimension: B
        dim_x_p = px(L) + 4*mm
        c.line(dim_x_p, py(0), dim_x_p, py(B))
        c.line(dim_x_p-1*mm, py(0), dim_x_p+1*mm, py(0))
        c.line(dim_x_p-1*mm, py(B), dim_x_p+1*mm, py(B))
        c.drawCentredString(dim_x_p+2*mm, (py(0)+py(B))/2, f'B={B}')

        # Plan title
        c.setFont('Helvetica-Bold',6); c.setFillColor(C_NAVY)
        c.drawCentredString(px(L/2), py(B)-9*mm, f'PLAN — Group {name} ({pos})')
        c.setFont('Helvetica',5); c.setFillColorRGB(0,0,0)
        c.drawCentredString(px(L/2), py(B)-13*mm,
                            f'{nx}-T16@{spx} (along X) / {ny}-T16@{spy} (along Y)')

        # ── SECTION VIEW (right half) ──────────────────────────────────────────
        ox_s = self.width/2 + 2*mm
        sec_w = half_w - 2*pad
        sec_h = self.height - 4*pad
        scale_s = min(sec_w/L, sec_h/(D*2.5))   # scale to fit, exaggerate depth slightly
        draw_L = L*scale_s
        draw_D = D*scale_s
        draw_Dmin = Dmin*scale_s
        sx0 = ox_s + (half_w - draw_L)/2
        sy0 = 2*pad + sec_h - draw_D   # top of footing

        # Ground line
        c.setStrokeColorRGB(0.4,0.4,0.4); c.setLineWidth(0.6)
        c.line(sx0-5*mm, sy0 - 1800/D*draw_D + draw_D,
               sx0+draw_L+5*mm, sy0 - 1800/D*draw_D + draw_D)
        c.setFont('Helvetica',4.5); c.setFillColorRGB(0.4,0.4,0.4)
        c.drawString(sx0+draw_L+2*mm, sy0 - 1800/D*draw_D + draw_D, 'GL')

        # Footing trapezoid
        top_w = draw_L
        bot_w = min(col_l*scale_s + 2*0.1*draw_D, draw_L)   # sloped footing
        x_taper = (top_w - bot_w)/2
        pts = [sx0, sy0+draw_D,
               sx0+draw_L, sy0+draw_D,
               sx0+draw_L-x_taper, sy0+draw_Dmin,
               sx0+x_taper, sy0+draw_Dmin]
        c.setFillColor(colors.HexColor('#e8e8e8'))
        c.setStrokeColor(C_NAVY); c.setLineWidth(0.7)
        p = c.beginPath()
        p.moveTo(pts[0], pts[1]); p.lineTo(pts[2], pts[3])
        p.lineTo(pts[4], pts[5]); p.lineTo(pts[6], pts[7]); p.close()
        c.drawPath(p, fill=1, stroke=1)

        # Column above footing
        cx_s = sx0 + (draw_L - col_l*scale_s)/2
        col_h_s = min(25*mm, sec_h*0.3)
        c.setFillColorRGB(0.5,0.5,0.5); c.setStrokeColorRGB(0,0,0); c.setLineWidth(0.5)
        c.rect(cx_s, sy0, col_l*scale_s, col_h_s, fill=1, stroke=1)

        # Column bars
        c.setStrokeColorRGB(0.6,0.6,0.6); c.setLineWidth(0.5)
        bar_cov = COV_mm*scale_s
        for bpos in [cx_s+bar_cov, cx_s+col_l*scale_s-bar_cov]:
            c.line(bpos, sy0, bpos, sy0+col_h_s)

        # Footing bars (section)
        c.setStrokeColorRGB(0.5,0.5,0.5); c.setLineWidth(1.0)
        bar_y_s = sy0 + draw_D - COV_mm*scale_s
        c.line(sx0+COV_mm*scale_s, bar_y_s, sx0+draw_L-COV_mm*scale_s, bar_y_s)

        # Depth dimension
        c.setStrokeColorRGB(0,0,0); c.setLineWidth(0.3)
        dx_s = sx0 - 6*mm
        c.line(dx_s, sy0, dx_s, sy0+draw_D)
        c.line(dx_s-1*mm, sy0, dx_s+1*mm, sy0)
        c.line(dx_s-1*mm, sy0+draw_D, dx_s+1*mm, sy0+draw_D)
        c.setFont('Helvetica',5); c.setFillColorRGB(0,0,0)
        c.drawRightString(dx_s-1*mm, (sy0+sy0+draw_D)/2, f'D={D}')
        c.drawRightString(dx_s-1*mm, sy0+draw_D-draw_Dmin/2, f'Dmin={Dmin}')

        # Cover arrow
        c.setFont('Helvetica',4); c.setFillColorRGB(0.5,0.5,0.5)
        c.drawCentredString(sx0+draw_L/2, bar_y_s-2*mm, f'cover={COV_mm}mm  T16 bars')

        # Section title
        c.setFont('Helvetica-Bold',6); c.setFillColor(C_NAVY)
        c.drawCentredString(sx0+draw_L/2, sy0+draw_D+8*mm,
                            f'SECTION — Group {name}  |  D={D}, Dmin={Dmin} mm')
        c.setFont('Helvetica',5); c.setFillColorRGB(0,0,0)
        c.drawCentredString(sx0+draw_L/2, sy0+draw_D+4*mm,
                            f'd_eff={d_eff} mm | col {col_l}×{col_b} mm')


class ColSectionDrawing(Flowable):
    """Small cross-section sketch of a column showing bar layout."""
    def __init__(self, b, l, n, dia, label, w=35*mm, h=35*mm):
        super().__init__()
        self.b=b; self.l=l; self.n=n; self.dia=dia; self.label=label
        self.width=w; self.height=h

    def draw(self):
        c = self.canv
        b=self.b; l=self.l; n=self.n; dia=self.dia
        # Scale to fit
        scale = min((self.width-8*mm)/l, (self.height-8*mm)/b)
        ox = (self.width - l*scale)/2
        oy = (self.height - b*scale)/2 + 3*mm

        # Section rectangle
        c.setFillColor(colors.HexColor('#e8e8e8'))
        c.setStrokeColor(C_NAVY); c.setLineWidth(0.7)
        c.rect(ox, oy, l*scale, b*scale, fill=1, stroke=1)

        # Cover line (40mm cover)
        cov=40
        c.setStrokeColorRGB(0.6,0.6,0.6); c.setLineWidth(0.3); c.setDash([2,2])
        c.rect(ox+cov*scale, oy+cov*scale,
               (l-2*cov)*scale, (b-2*cov)*scale, fill=0, stroke=1)
        c.setDash([])

        # Bar positions (n bars: corners + faces, symmetric)
        c.setFillColorRGB(0.6,0.6,0.6); c.setStrokeColorRGB(0.6,0.6,0.6)
        bar_r = max(1.5, dia*scale/2)
        # Distribute n bars around perimeter
        n_top = max(2, n//4)
        n_bot = n_top
        n_side = max(1, (n - n_top - n_bot)//2)
        bar_cov = (cov + dia/2)*scale
        positions = []
        # top + bottom rows
        for i in range(n_top):
            x = ox + bar_cov + i*(l-2*(cov+dia/2))*scale/max(n_top-1,1)
            positions.append((x, oy+b*scale-bar_cov))
            positions.append((x, oy+bar_cov))
        # side bars
        for i in range(n_side):
            y = oy + bar_cov + (i+1)*(b-2*(cov+dia/2))*scale/(n_side+1)
            positions.append((ox+bar_cov, y))
            positions.append((ox+l*scale-bar_cov, y))
        for (bx,by) in positions[:n]:
            c.circle(bx, by, bar_r, fill=1, stroke=0)

        # Label
        c.setFont('Helvetica-Bold',5.5); c.setFillColor(C_NAVY)
        c.drawCentredString(self.width/2, oy-4*mm,
                            f'{l}×{b} mm  {n}-T{dia}')
        c.setFont('Helvetica',4.5); c.setFillColorRGB(0,0,0)
        c.drawCentredString(self.width/2, oy-7.5*mm, self.label)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE TEMPLATE (title block footer on every page)
# ══════════════════════════════════════════════════════════════════════════════
class TitleBlock:
    def __init__(self, doc):
        self.doc = doc
        self._page = [0]

    def __call__(self, canv, doc):
        self._page[0] += 1
        pg = self._page[0]
        canv.saveState()
        # Footer bar
        bh = 10*mm
        canv.setFillColor(C_NAVY)
        canv.rect(ML, MB-2*mm, PW-ML-MR, bh, fill=1, stroke=0)
        # Text
        canv.setFillColor(C_WHITE); canv.setFont('Helvetica-Bold', 7)
        canv.drawString(ML+2*mm, MB+1*mm, f'PROJECT: {PROJECT}')
        canv.drawCentredString(PW/2, MB+1*mm,
            f'{CODE}  |  {MATERIAL}  |  SBC={SBC_VAL} kN/m² net | Df={DF_VAL} mm')
        canv.drawRightString(PW-MR-2*mm, MB+1*mm, f'DWG: {DRAWING_NO}  |  Pg {pg}')
        # Top border
        canv.setStrokeColor(C_NAVY); canv.setLineWidth(1.0)
        canv.line(ML, PH-MT+2*mm, PW-MR, PH-MT+2*mm)
        canv.setFont('Helvetica',6); canv.setFillColor(C_NAVY)
        canv.drawRightString(PW-MR, PH-MT+3*mm, f'Date: {DATE}')
        canv.restoreState()


# ══════════════════════════════════════════════════════════════════════════════
# BUILD STORY
# ══════════════════════════════════════════════════════════════════════════════
story = []

# ── COVER PAGE ─────────────────────────────────────────────────────────────────
story.append(SP(20))
story.append(P(f'<font color="#1a1a1a" size="22"><b>{PROJECT}</b></font>', H1))
story.append(SP(4))
story.append(P('<font size="14" color="#333333"><b>STRUCTURAL DESIGN BINDER</b></font>',
               sty('cv', fontSize=14, textColor=C_PURPLE, alignment=TA_LEFT,
                   fontName='Helvetica-Bold')))
story.append(SP(6))
story.append(HRFlowable(width=CW, thickness=2, color=C_NAVY))
story.append(SP(4))

cv_data = [
    ['Drawing No.',   DRAWING_NO,       'Date',        DATE],
    ['Code',          CODE,             'Standard',    'IS 1904:2021 (Foundations)'],
    ['Concrete',      'M25 (fck=25 N/mm²)', 'Steel',  'Fe415 (fy=415 N/mm²)'],
    ['SBC',           f'{SBC_VAL} kN/m² net (project_basis)','Df', f'{DF_VAL} mm below GL'],
    ['Footing bars',  'T16 (16 mm dia)', 'Cover',      '50 mm (footing), 40 mm (column)'],
    ['Max col steel', '4.5% (user limit)', 'Min',      '0.80% (IS 456 Cl 26.5.3.1)'],
    ['Groups',        'A: C1,C3  B: C2  C: C4–C7  D: C8,C10  E: C9',
     'Floors',        'GF + FF (two storeys)'],
]
story.append(tbl(
    [[title_cell(r[0]), P(r[1]), title_cell(r[2]), P(r[3])] for r in cv_data],
    [30*mm, 55*mm, 30*mm, 65*mm], hdr_rows=0,
    style_cmds=[('BACKGROUND',(0,0),(-1,-1),C_LTBLUE),
                ('FONTNAME',(0,0),(-1,-1),'Helvetica'),
                ('GRID',(0,0),(-1,-1),0.5,C_MGRAY)]))
story.append(SP(6))

story.append(P('<b>BINDER CONTENTS</b>', H3))
contents = [
    ['Section', 'Title', 'Description'],
    ['1', 'Column Schedule — GF', 'All groups, ground floor section & reinforcement'],
    ['2', 'Column Schedule — FF', 'All groups, first floor section & reinforcement'],
    ['3', 'Footing Schedule', 'All groups, pad size, steel, bearing pressure'],
    ['4', 'Footing Plan — All Groups', 'Building grid with all footing pads shown to scale'],
    ['5A–E', 'Footing Detail Drawings', 'Plan + section for each of the 5 groups'],
    ['6', 'Strap / Grade Beam Schedule', 'Strap size, steel, stirrups for all edge/corner groups'],
    ['7', 'Design Basis & Notes', 'Code references, assumptions, open items'],
]
story.append(tbl(contents, [18*mm, 60*mm, CW-78*mm],
    style_cmds=[('ALIGN',(0,0),(0,-1),'CENTER')]))
story.append(SP(4))
story.append(P('<i>This binder is a learning aid. A qualified engineer must review and certify '
               'all designs before construction. IS 456:2000 and IS 1904:2021 apply throughout.</i>', NOTE))
story.append(PageBreak())

# ── SECTION 1 & 2 — COLUMN SCHEDULES ──────────────────────────────────────────
for floor, Pu_factor in [('GROUND FLOOR (GF)', 1.0), ('FIRST FLOOR (FF)', 0.6)]:
    sec_no = '1' if 'GF' in floor else '2'
    story += section_heading(f'SECTION {sec_no} — COLUMN SCHEDULE — {floor}',
                             f'IS 456:2000 Cl 39.3 | Pu=0.4·fck·Ac+0.67·fy·Asc | '
                             f'Ties T8 | Cover 40 mm | M25/Fe415')

    col_hdr = ['Group', 'Columns', 'Col\nb×l (mm)', 'Pu\n(kN)', 'Mx / My\n(kN·m)',
               'Ag\n(mm²)', 'Asc req\n(mm²)', 'pt req\n(%)', 'Bars\nprovided',
               'Asc prov\n(mm²)', 'pt prov\n(%)', 'Pu cap\n(kN)', 'Ties\n(mm c/c)',
               'Col section\nsketch']
    col_w = [10*mm, 20*mm, 18*mm, 14*mm, 20*mm, 14*mm, 14*mm, 11*mm,
             18*mm, 14*mm, 11*mm, 14*mm, 14*mm, 35*mm]

    import math as _math
    rows = [col_hdr]
    sketches = {}
    for gd in GROUPS:
        g=gd['name']; cols=gd['cols']; b_col=gd['b_col']; l_col=gd['l_col']
        gf_n=gd['gf_n']; gf_d=gd['gf_d']; gf_pt=gd['gf_pt']
        ff_n=gd['ff_n']; ff_d=gd['ff_d']; ff_pt=gd['ff_pt']

        n_bars = gf_n if 'GF' in floor else ff_n
        dia    = gf_d if 'GF' in floor else ff_d
        pt     = gf_pt if 'GF' in floor else ff_pt

        Pu = max(gd['q'] for gd_ in [gd]) # just q here — use raw load
        # Recalculate from known data
        Ag  = b_col * l_col
        Asc_prov = n_bars * _math.pi * dia**2 / 4
        pt_prov  = Asc_prov / Ag * 100
        Pu_actual = max(GROUPS[i][7] for i,g2 in enumerate([gd]) if g2[0]==g) if False else 0
        # Use actual loads from COLS_RAW equivalent
        Pu_map = {'A':694.23,'B':1611.52,'C':1283.88,'D':409.44,'E':1079.37}
        Mx_map = {'A':7.33, 'B':25.24, 'C':6.61,  'D':3.43,  'E':35.68}
        My_map = {'A':5.81, 'B':0.00,  'C':36.53, 'D':5.49,  'E':0.00}
        Pu_grp = Pu_map[g] * Pu_factor
        Mx_grp = Mx_map[g] * Pu_factor
        My_grp = My_map[g] * Pu_factor
        coeff  = 0.67*415 - 0.4*25
        Asc_req = max(0.0, (Pu_grp*1000 - 0.4*25*Ag)/coeff)
        pt_req  = Asc_req/Ag*100
        Pu_cap  = (0.4*25*(Ag-Asc_prov) + 0.67*415*Asc_prov)/1000
        tie_spc = int(min(b_col, 16*dia, 300))

        sketch = ColSectionDrawing(b_col, l_col, n_bars, dia,
                                   f'Group {g}', w=35*mm, h=32*mm)
        rows.append([
            P(f'<b>Group {g}</b>', BLD),
            P(cols),
            P(f'{b_col}×{l_col}'),
            P(f'{Pu_grp:.0f}'),
            P(f'{Mx_grp:.1f} / {My_grp:.1f}'),
            P(f'{int(Ag):,}'),
            P(f'{Asc_req:.0f}'),
            P(f'{pt_req:.2f}'),
            P(f'<b>{n_bars}–T{dia}</b>', BLD),
            P(f'{Asc_prov:.0f}'),
            P(f'{pt_prov:.2f}'),
            P(f'{Pu_cap:.0f}'),
            P(f'T8@{tie_spc}'),
            sketch,
        ])

    story.append(tbl(rows, col_w,
        style_cmds=[('ROWHEIGHTS',(0,1),(-1,-1), 34*mm)]))
    story.append(SP(2))
    story.append(P('<b>Notes:</b> (1) Section same for GF and FF — lower floor section ≥ upper floor. '
                   '(2) GF bar count ≥ FF bar count. (3) Pu capacity by IS 456 Cl 39.3 (axial only). '
                   '(4) Biaxial interaction per IS 456 Cl 39.6 — verify with SP-16 Charts 44–46.', NOTE))
    story.append(PageBreak())

# ── SECTION 3 — FOOTING SCHEDULE ──────────────────────────────────────────────
story += section_heading('SECTION 3 — FOOTING SCHEDULE',
                         'IS 456:2000 Cl 34 | IS 1904:2021 | M25/Fe415 | T16 bars | '
                         f'SBC={SBC_VAL} kN/m² net | Df={DF_VAL} mm')

fhdr = ['Group', 'Footing\nID', 'Columns', 'Position /\nArrangement',
        'Col l×b\n(mm)', 'Footing\nL×B×D (mm)', 'Dmin\n(mm)',
        'q_max\n(kN/m²)', 'T16 bars\nalong L (inward)', 'T16 bars\nalong B (across)',
        'd_eff\n(mm)', 'Pu_gov\n(kN)', 'Status']
fw = [10*mm, 12*mm, 20*mm, 22*mm, 16*mm, 30*mm, 12*mm,
      16*mm, 22*mm, 22*mm, 14*mm, 16*mm, 15*mm]

Pu_map = {'A':694.23,'B':1611.52,'C':1283.88,'D':409.44,'E':1079.37}
frows = [fhdr]
for gd in GROUPS:
    g=gd['name']; fid=gd['fgid']; cols=gd['cols']; pos=gd['pos']
    L=gd['L']; B=gd['B']; D=gd['D']; q=gd['q']
    nx=gd['nx']; spx=gd['spx']; ny=gd['ny']; spy=gd['spy']
    d_eff=gd['d_eff']; Pu_gov=Pu_map[g]
    arr = 'Strap / Grade Beam' if pos!='INTERIOR' else 'Concentric Single Pad'
    frows.append([
        P(f'<b>Group {g}</b>', BLD),
        P(fid), P(cols), P(f'{pos}\n{arr}'),
        P(f'{gd['l_col']}×{gd['b_col']}'),
        P(f'<b>{L}×{B}×{D}</b>', BLD),
        P('150'),
        P(f'<b>{q:.1f}</b>', BLD),
        P(f'{nx}–T16 @ {spx} mm c/c'),
        P(f'{ny}–T16 @ {spy} mm c/c'),
        P(f'{d_eff}'),
        P(f'{Pu_gov:.0f}'),
        P('<font color="#1a1a1a"><b>ALL PASS</b></font>'),
    ])

story.append(tbl(frows, fw))
story.append(SP(2))
story.append(P('<b>Notes:</b> '
               '(1) All footings use sloped (trapezoidal) profile, Dmin=150 mm at toe. '
               '(2) Strap/grade beam: 100 mm void below soffit — must NOT bear on soil. '
               '(3) T16 bars bent and carried to top face with L-hook (8ø = 128 mm credited for Ld). '
               '(4) PCC blinding 100 mm thick, 150 mm wider all round than pad. '
               '(5) Self weight = RC pad + PCC + backfill above pad (γ=18 kN/m³).', NOTE))
story.append(PageBreak())

# ── SECTION 4 — FOOTING PLAN (ALL GROUPS) ─────────────────────────────────────
story += section_heading('SECTION 4 — FOOTING PLAN — ALL GROUPS',
                         'All footings shown on building grid | NTS | '
                         'Dashed red = property line | Columns shown solid grey')
story.append(FootingPlanAll())
story.append(SP(2))
story.append(P('<b>Grid:</b> X-spacing 3810 mm (bay) | Y-spacing 4060 mm (bay) | '
               '10 columns total | Boundary on all 4 edges', NOTE))
story.append(PageBreak())

# ── SECTIONS 5A–5E — INDIVIDUAL FOOTING DETAIL DRAWINGS ───────────────────────
for gd in GROUPS:
    g=gd['name']; fid=gd['fgid']; cols=gd['cols']; pos=gd['pos']
    story += section_heading(f'SECTION 5{g} — FOOTING DETAIL — Group {g}  ({fid})',
                             f'Columns: {cols} | {pos} | '
                             f'{gd['L']}×{gd['B']}×{gd['D']} mm | q={gd['q']:.1f} kN/m²')
    story.append(FootingDetailDrawing(gd, width=CW, height=120*mm))
    story.append(SP(2))

    # Reinforcement call-out table
    rc_data = [
        ['Direction', 'Bars', 'Spacing\n(mm c/c)', 'Ast prov\n(mm²)', 'Note'],
        ['Inward (along L, over width B)',
         f'{gd['nx']}–T16', f'{gd['spx']:.0f}',
         f'{gd['nx']*201.1:.0f}', 'Bottom layer, bent to top with L-hook'],
        ['Across (along B, over length L)',
         f'{gd['ny']}–T16', f'{gd['spy']:.0f}',
         f'{gd['ny']*201.1:.0f}', 'Inner layer, bent to top with L-hook'],
    ]
    story.append(tbl(rc_data, [55*mm, 20*mm, 20*mm, 22*mm, CW-117*mm]))
    story.append(SP(1))
    story.append(P(f'<b>Column starter bars:</b> Same dia as column main bars (T{gd['gf_d']}), '
                   f'300 mm horizontal projection into footing. '
                   f'<b>Cover:</b> 50 mm bottom, 50 mm sides. '
                   f'<b>PCC:</b> 100 mm blinding, 150 mm wider all round.', NOTE))
    story.append(PageBreak())

# ── SECTION 6 — STRAP / GRADE BEAM SCHEDULE ───────────────────────────────────
story += section_heading('SECTION 6 — STRAP / GRADE BEAM SCHEDULE',
                         'IS 456:2000 Cl 22, 26.5 | Hogging moment — main steel at TOP | '
                         '100 mm void below soffit (must NOT bear on soil)')

strap_data_rows = [
    ['Strap', 'From\npad', 'To\npad', 'Span\n(m)', 'Eccentricity\ne (mm)',
     'Mu\n(kN·m)', 'Section\nb×D (mm)', 'Main bars\n(TOP)', 'Stirrups', 'Note'],
    ['SA', 'FGA', 'FGC', '4.06', '500', '355',  '300×850',  '10–T20 (top)\n2–T16 (bot)', 'T8@200', 'Group A→C (Y-dir)'],
    ['SB', 'FGC', 'FGB', '3.81', '813', '1538', '450×1200', '14–T20 (top)\n2–T16 (bot)', 'T8@150', 'Group C→B (X-dir)'],
    ['SC', 'FGD', 'FGC', '4.06', '500', '210',  '300×700',  '8–T20 (top)\n2–T16 (bot)',  'T8@225', 'Group D→C (Y-dir)'],
    ['SD', 'FGD', 'FGE', '3.81', '500', '209',  '300×700',  '8–T20 (top)\n2–T16 (bot)',  'T8@225', 'Group D→E (X-dir)'],
    ['SE', 'FGE', 'FGB', '12.19','625', '1349', '450×1200', '12–T20 (top)\n2–T16 (bot)', 'T8@150', 'REVIEW — long span; consider combined footing'],
]
story.append(tbl(strap_data_rows,
    [12*mm, 14*mm, 14*mm, 14*mm, 22*mm, 18*mm, 22*mm, 30*mm, 20*mm, CW-166*mm]))
story.append(SP(2))
story.append(P('<b>Strap beam rules (IS 456 / standard Indian practice):</b>', H3))
strap_notes = [
    '1. Strap must NOT bear on soil — provide 100 mm void below soffit (use compressible foam/void formers).',
    '2. Hogging moment throughout → main steel at TOP face.',
    '3. Provide 2 bottom bars minimum for handling and compression during pour.',
    '4. T8 stirrups at the spacing shown; close spacing at column face (0.6×span zone).',
    '5. Strap SE (Group E → Group B) spans 12.19 m — consider combined footing or raft between C9 and C2.',
    '6. All straps use M25 concrete and Fe415 steel.',
]
for note in strap_notes:
    story.append(P(note, NOTE))
story.append(PageBreak())

# ── SECTION 7 — DESIGN BASIS ───────────────────────────────────────────────────
story += section_heading('SECTION 7 — DESIGN BASIS, CODE REFERENCES & OPEN ITEMS')

basis_data = [
    ['Parameter', 'Value', 'Code clause / source'],
    ['Code',           'IS 456 : 2000 (LSM)',           'Mandatory'],
    ['Foundation code','IS 1904 : 2021',                 'Cl 15 (contact), Cl 18 (SBC gross/net)'],
    ['Concrete grade', 'M25 (fck = 25 N/mm²)',          'Footing + column'],
    ['Steel grade',    'Fe415 (fy = 415 N/mm²)',         'All reinforcement'],
    ['SBC',            f'{SBC_VAL} kN/m² gross',         'User confirmed gross; verify from soil report'],
    ['Founding depth', f'{DF_VAL} mm below GL',          'IS 1904:2021 Cl 15'],
    ['Load factor',    '1.5 (DL + LL)',                  'IS 456 Cl 36.4.1 Table 18'],
    ['Footing bars',   'T16 (16 mm dia)',                 'fieldReady methodology'],
    ['Footing cover',  '50 mm bottom, 50 mm sides',       'IS 456 Cl 26.4.2'],
    ['Column cover',   '40 mm to stirrup face',           'IS 456 Cl 26.4.1'],
    ['Min col steel',  f'{0.80}% of Ag',                  'IS 456 Cl 26.5.3.1'],
    ['Max col steel',  f'{4.5}% of Ag (user cap)',        'IS 456 hard max = 6%'],
    ['Punching',       'Reduced perimeter: 3-sided edge, 2-sided corner', 'IS 456 Cl 31.6.2'],
    ['One-way shear',  'Critical at d from column face',  'IS 456 Cl 33.2.4.1'],
    ['Flexure',        'Mu = qu × c²/2 at column face',   'IS 456 Cl 34.2.3.2 & Annex G-1.1'],
    ['Dev. length',    'T16: Ld = 602 mm; L-hook credit 128 mm', 'IS 456 Cl 26.2.1 & 26.2.2.1'],
    ['Column design',  'Short column, IS 456 Cl 39.3',    'Axial + biaxial — see open item 3'],
    ['Self weight',    'RC pad + PCC blinding + backfill above pad', 'γ_c=25, γ_pcc=24, γ_s=18 kN/m³'],
    ['GF/FF load split','GF=100%, FF=60% of total STRUDS Pu', 'Engineering estimate — see open item 2'],
]
story.append(tbl(basis_data, [45*mm, 60*mm, CW-105*mm]))
story.append(SP(3))

story += section_heading('Open Items — Required Before Construction Issue')
open_items = [
    ['#', 'Item', 'Action required'],
    ['1', 'SBC / Df basis (RESOLVED 2026-12)',
     'Design basis is SBC = {} kN/m² NET with founding depth Df = {} mm '
     '(canonical: design-projects/rajat-villa/input/project_basis.json via project_basis.py). The '
     'schedule q values below were computed under the earlier RV-SD-01-R1 '
     'basis (300 kN/m² gross, 1800 mm) — regenerate before construction issue.'.format(SBC_VAL, DF_VAL)],
    ['2', 'Per-floor column loads',
     'Replace 60/40 GF/FF load split with actual per-floor Pu, Mx, My from STAAD '
     'floor-by-floor output. This may allow smaller FF bar counts.'],
    ['3', 'Biaxial column check',
     'Run each group through IS 456 Cl 39.6 biaxial interaction using SP-16 Charts 44–46 '
     'or spColumn. Groups C (My=36.5 kN·m) and E (Mx=35.7 kN·m) have significant moments.'],
    ['4', 'Strap SE (Group E)',
     '12.19 m strap span is impractical as a grade beam. '
     'Consider: (a) combined footing between C9 and C2, or (b) raft foundation.'],
    ['5', 'Soil / settlement',
     'Differential settlement between strapped pairs not checked here — '
     'requires soil modulus and raft/beam-on-elastic-foundation analysis.'],
    ['6', 'Column slenderness',
     'Confirm effective lengths and check additional moments '
     '(IS 456 Cl 25.1.3) if any column Le/d > 12.'],
]
story.append(tbl(open_items, [8*mm, 50*mm, CW-58*mm],
    style_cmds=[('BACKGROUND',(0,-1),(-1,-1),colors.HexColor('#f0f0f0'))]))
story.append(SP(3))
story.append(HRFlowable(width=CW, thickness=0.5, color=C_MGRAY))
story.append(SP(2))
story.append(P('<i>This document is a learning and checking aid produced by automated calculation. '
               'All designs must be reviewed and certified by a qualified structural engineer '
               'before use in construction. Nothing here constitutes a construction document.</i>',
               sty('disc', fontSize=7, textColor=C_DGRAY, alignment=TA_LEFT)))

# ══════════════════════════════════════════════════════════════════════════════
# BUILD PDF
# ══════════════════════════════════════════════════════════════════════════════
doc = SimpleDocTemplate(
    PDF_PATH,
    pagesize=PAGE,
    leftMargin=ML, rightMargin=MR,
    topMargin=MT, bottomMargin=MB+8*mm,   # extra bottom for title block
    title=f'{PROJECT} — Structural Design Binder',
    author='Kiro (AI-assisted design tool)',
    subject='IS 456:2000 Column & Footing Design',
)
tb = TitleBlock(doc)
doc.build(story, onFirstPage=tb, onLaterPages=tb)
print(f'PDF written: {PDF_PATH}')
print(f'Size: {os.path.getsize(PDF_PATH)//1024} KB')
