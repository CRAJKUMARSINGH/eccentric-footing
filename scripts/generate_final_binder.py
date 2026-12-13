#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sys, io
# Force UTF-8 on Windows console so Unicode symbols in print() don't crash
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
"""
RAJAT VILLA — FINAL CORRECTED DESIGN BINDER  v2
IS 456:2000 | IS 1904:2021 | M25/Fe415 | SBC=250 kN/m² net (gross 263.5) | Df=750 mm

VERIFIED COLUMN LAYOUT (from RAJAT_FIXED.std SUPPORTS nodes 1-10):

   X →   5.569 m    9.379 m   13.189 m
Z ↓
-9.734   C1(cnr)   C2(int)   C3(cnr)   ← FRONT  row — 3 cols
-13.794  C4(edgeX)   NONE    C5(edgeX)  ← MID-1  row — 2 cols LEFT+RIGHT ONLY
-17.854  C6(edgeX)   NONE    C7(edgeX)  ← MID-2  row — 2 cols LEFT+RIGHT ONLY
-21.914  C8(cnr)   C9(int)   C10(cnr)   ← REAR   row — 3 cols

Total: 3+2+2+3 = 10 columns. NO column at mid X in rows 2 and 3.

FG mapping (STRUDS RAJATFDR.html — one-to-one):
  FG1→C1  FG2→C2  FG3→C3  FG4→C4  FG5→C5
  FG6→C6  FG7→C7  FG8→C8  FG9→C9  FG10→C10

Position type:
  C1,C3,C8,C10 = CORNER   (2 boundary sides each)
  C2,C9        = INTERIOR (concentric flat pad — user decision 2026-12-11)
  C4,C5,C6,C7  = EDGE-X   (left/right boundary)
"""

import math, os, shutil
from pathlib import Path
from datetime import datetime

from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, PageBreak, HRFlowable, KeepTogether)
from reportlab.platypus.flowables import Flowable
from reportlab.pdfgen import canvas as pdfcanvas
from reportlab.lib.enums import TA_CENTER, TA_LEFT

# ── Dated output ──────────────────────────────────────────────────────────────
STAMP    = datetime.now().strftime("%Y%m%d_%H%M")
BASE     = Path(__file__).resolve().parent.parent
OUT_DIR  = BASE / "RAJAT VILLA" / "FOOTING DESIGN"
OUT_DIR.mkdir(parents=True, exist_ok=True)
PDF_NAME  = f"RAJAT_VILLA_FINAL_BINDER_{STAMP}.pdf"
PDF_PATH  = OUT_DIR / PDF_NAME
PDF_FIXED = OUT_DIR / "RAJAT_VILLA_FINAL_BINDER.pdf"   # server alias

# ── Page: A4 landscape = 297×210 mm; 15 mm margins all round ─────────────────
PAGE = landscape(A4)   # 297 × 210 mm
PW, PH = PAGE          # 841.89 pt × 595.28 pt  (~297 mm × 210 mm)
ML = MR = 15*mm
MT = 15*mm
MB = 15*mm             # title block sits in the bottom 8 mm of the page canvas
# Title-block footer strip height on canvas (not consumed by flowable space)
TB_H = 8*mm
# Full content width for ALL flowables
CW = PW - ML - MR      # 297 - 15 - 15 = 267 mm
# Drawing dimensions
DRAW_W = CW            # 267 mm
DRAW_H = 150*mm        # fixed drawing height

# ── Black-and-white palette only ──────────────────────────────────────────────
BLK  = colors.black
WHT  = colors.white
HDR_FILL  = colors.HexColor('#333333')   # table header fill
ROW_ALT   = colors.HexColor('#f0f0f0')   # alternating row
GRID_LINE = colors.HexColor('#888888')   # grid lines in tables
D40  = colors.HexColor('#666666')        # secondary text
D80  = colors.HexColor('#cccccc')        # very light grey

# ── Styles ────────────────────────────────────────────────────────────────────
SS = getSampleStyleSheet()
def sty(n, **kw):
    return ParagraphStyle(n, parent=SS.get(kw.pop('parent','Normal')), **kw)

H1  = sty('H1',  fontSize=14, fontName='Helvetica-Bold', spaceAfter=3*mm,
           textColor=BLK)
# Section headings: bold 11pt, underlined, black
H2  = sty('H2',  fontSize=11, fontName='Helvetica-Bold', spaceBefore=3*mm,
           spaceAfter=1*mm, textColor=BLK,
           underline=True if hasattr(ParagraphStyle,'underline') else False)
H3  = sty('H3',  fontSize=9,  fontName='Helvetica-Bold', spaceAfter=1*mm,
           textColor=BLK)
# Body text: 8pt Helvetica regular
NRM = sty('NRM', fontSize=8,  spaceAfter=1*mm, textColor=BLK,
           fontName='Helvetica')
SML = sty('SML', fontSize=7,  textColor=D40, spaceAfter=0.5*mm,
           fontName='Helvetica')
CEN = sty('CEN', fontSize=8,  alignment=TA_CENTER, textColor=BLK,
           fontName='Helvetica')
BLD = sty('BLD', fontSize=8,  fontName='Helvetica-Bold', textColor=BLK)
NOTE= sty('NOTE',fontSize=7,  textColor=D40, spaceBefore=1*mm,
          fontName='Helvetica')

def P(t, s=NRM): return Paragraph(t, s)
def SP(h=3):     return Spacer(1, h*mm)
def HR():        return HRFlowable(width=CW, thickness=0.6, color=BLK, spaceAfter=1*mm)

# ── Design constants ──────────────────────────────────────────────────────────
# Revised project basis (RAJAT VILLA/project_basis.json): NET SBC 250 kPa,
# founding depth 750 mm. Gross allowable = net + γ_s·Df (IS 1904:2021 Cl 18),
# and every pressure check below compares the GROSS base pressure against it —
# the same convention used by generate_edge_footing_designs.py.
FCK=25.0; FY=415.0; LF=1.5
COV=0.050; BAR=0.016; PCC_T=0.100; PCC_EXT=0.150
GC=25.0; GPS=24.0; GS=18.0; OUTER=0.050
SBC_NET=250.0; DF=0.750
SBC=SBC_NET + GS*DF          # = 263.5 kPa gross allowable (was 300 gross)
SBC_LBL=f'{SBC_NET:.0f} kN/m² net (gross {SBC:.1f})'
K_XU=0.479; R_COEF=0.36*FCK*K_XU*(1-0.42*K_XU)  # 3.445
TAU_T=1.92*1.25; TAU_C=2.40*1.25

_TC=[(0.15,0.29),(0.25,0.36),(0.50,0.49),(0.75,0.57),(1.00,0.64),
     (1.25,0.70),(1.50,0.74),(1.75,0.78),(2.00,0.82),(2.50,0.86),(3.00,0.86)]
def tau_c(pt):
    if pt<=_TC[0][0]: return _TC[0][1]
    for i in range(len(_TC)-1):
        p1,t1=_TC[i]; p2,t2=_TC[i+1]
        if p1<=pt<=p2: return t1+(t2-t1)*(pt-p1)/(p2-p1)
    return _TC[-1][1]

def rndup(x,s=0.025): return math.ceil(x/s)*s

# ── Verified STRUDS data (RAJATFDR.html + RAJATFCSH.html) ────────────────────
# col_id, FG, col_b(m), col_l(m), P1(kN), WMx(kNm), WMy(kNm), pos, struds_bars_F1
COLUMNS = [
    ('C1', 'FG1', 0.230,0.300,  694.227,  7.330, 5.814,'corner', '230×300 | 6-T16 | T8@230'),
    ('C2', 'FG2', 0.300,0.450, 1611.517, 25.237, 0.000,'center', '300×450 | 14-T16 | T8@250'),
    ('C3', 'FG3', 0.230,0.300,  694.227,  7.330, 5.814,'corner', '230×300 | 6-T16 | T8@230'),
    ('C4', 'FG4', 0.380,0.450, 1250.567,  6.611,35.502,'edge_x', '300×450 | 14-T16 | T8@250'),
    ('C5', 'FG5', 0.380,0.450, 1250.567,  6.611,35.502,'edge_x', '300×450 | 14-T16 | T8@250'),
    ('C6', 'FG6', 0.380,0.450, 1283.881,  3.200,36.533,'edge_x', '300×450 | 14-T16 | T8@250'),
    ('C7', 'FG7', 0.305,0.525, 1283.881,  3.200,36.533,'edge_x', '300×450 | 14-T16 | T8@250'),
    ('C8', 'FG8', 0.230,0.300,  409.442,  3.433, 5.492,'corner', '230×300 | 6-T12  | T8@190'),
    ('C9', 'FG9', 0.230,0.450, 1079.369, 35.684, 0.000,'center', '230×450 | 16-T16 | T8@230'),
    ('C10','FG10',0.230,0.300,  409.442,  3.433, 5.492,'corner', '230×300 | 6-T12  | T8@190'),
]

# Rationalised sections (b:230|300 mm, l:300|450|525|600 mm)
RAT = {
    'C1' :dict(b=230,l=300), 'C2' :dict(b=300,l=450), 'C3' :dict(b=230,l=300),
    'C4' :dict(b=300,l=450), 'C5' :dict(b=300,l=450), 'C6' :dict(b=300,l=525),
    'C7' :dict(b=300,l=525), 'C8' :dict(b=230,l=300), 'C9' :dict(b=230,l=450),
    'C10':dict(b=230,l=300),
}

# Column grid (X, Z in mm from origin at node 1)
GRID = {
    'C1': (0,     0),     'C2': (3810,  0),     'C3': (7620,  0),
    'C4': (0,     4060),  'C5': (7620,  4060),
    'C6': (0,     8120),  'C7': (7620,  8120),
    'C8': (0,     12180), 'C9': (3810,  12180), 'C10':(7620,  12180),
}

# ── Design helpers ────────────────────────────────────────────────────────────
def footing_sw(L,B,D):
    return (GC*L*B*D + GPS*(L+2*PCC_EXT)*(B+2*PCC_EXT)*PCC_T
            + GS*L*B*max(0,DF-D))

def design_footing(col_id, fg_id, cb, cl, P1, WMx, WMy, pos):
    b_col=RAT[col_id]['b']/1000; l_col=RAT[col_id]['l']/1000
    Af=P1/SBC
    # starting size
    if pos=='corner':
        L=rndup(max(math.sqrt(Af)*1.15, l_col+2*OUTER+0.4))
        B=rndup(max(math.sqrt(Af)*1.15, b_col+2*OUTER+0.4))
    elif pos=='edge_x':
        B=rndup(max(math.sqrt(Af*0.9), b_col+0.5))
        L=rndup(max(Af/B, l_col+2*OUTER+0.4))
    elif pos=='center':
        L=rndup(max(math.sqrt(Af), l_col+0.5)); B=rndup(max(math.sqrt(Af), b_col+0.5))
    else:  # edge_y
        L=rndup(max(math.sqrt(Af*0.9), l_col+0.5))
        B=rndup(max(Af/L, b_col+2*OUTER+0.4))

    D=0.300
    for _ in range(140):
        Sw=footing_sw(L,B,D); Ptot=P1+Sw; q=Ptot/(L*B)
        while q>SBC+1e-4:
            if pos=='edge_x': B=round(B+0.025,3)
            elif pos=='edge_y': L=round(L+0.025,3)
            else: L=round(L+0.025,3); B=round(B+0.025,3)
            Sw=footing_sw(L,B,D); Ptot=P1+Sw; q=Ptot/(L*B)

        d=D-COV-BAR/2; qu=LF*q
        # cantilevers
        if pos=='corner':   cx=L-l_col/2-OUTER; cy=B-b_col/2-OUTER
        elif pos=='edge_x': cx=L-l_col/2-OUTER; cy=(B-b_col)/2
        elif pos=='center': cx=(L-l_col)/2;     cy=(B-b_col)/2
        else:               cx=(L-l_col)/2;     cy=B-b_col/2-OUTER

        # punching
        betaC=min(b_col,l_col)/max(b_col,l_col); ks=min(1.0,0.5+betaC)
        tau_pa=ks*0.25*math.sqrt(FCK)*1000
        if pos=='corner':   per=(l_col+d)+(b_col+d)
        elif pos=='edge_x': per=(l_col+2*d)+2*(b_col+d)
        elif pos=='center': per=2*(l_col+d)+2*(b_col+d)
        else:               per=2*(l_col+d)+(b_col+2*d)
        Vp=qu*max(0,L*B-min(l_col+d,L)*min(b_col+d,B))
        tv_p=Vp/(per*d); pun_ok=tv_p<=tau_pa

        # one-way shear
        Mux=qu*B*cx**2/2; Muy=qu*L*cy**2/2
        def _ast(M,w,dv):
            if M<=0: return 0
            disc=1-(4.6*M*1e6)/(FCK*w*1000*(dv*1000)**2)
            return 0.5*(FCK/FY)*(1-math.sqrt(max(0,disc)))*w*1000*dv*1000
        Ax=max(_ast(Mux,B,d), 0.12/100*B*1000*D*1000)
        Ay=max(_ast(Muy,L,d), 0.12/100*L*1000*D*1000)
        a16=math.pi*BAR**2/4*1e6
        def _bars(A,w):
            n=max(2,math.ceil(A/a16))
            n=max(n, 2+math.ceil((w-2*COV)*1000/200))
            spc=(w-2*COV)*1000/(n-1) if n>1 else (w-2*COV)*1000
            return n,n*a16,min(200,spc)
        nx,Axp,spx=_bars(Ax,B); ny,Ayp,spy=_bars(Ay,L)
        ptx=Axp/(B*1000*d*1000)*100; pty=Ayp/(L*1000*d*1000)*100
        V1x=qu*B*max(0,cx-d); V1y=qu*L*max(0,cy-d)
        tv1x=V1x/(B*d); tv1y=V1y/(L*d)
        ok1w=(tv1x<=tau_c(ptx)*1000 and tv1y<=tau_c(pty)*1000)

        if pun_ok and ok1w: break
        D=round(D+0.025,3)
        if D>2.0: break

    D=rndup(D); d=D-COV-BAR/2
    Sw=footing_sw(L,B,D); Ptot=P1+Sw; q=Ptot/(L*B); qu=LF*q
    if pos=='corner':   cx=L-l_col/2-OUTER; cy=B-b_col/2-OUTER
    elif pos=='edge_x': cx=L-l_col/2-OUTER; cy=(B-b_col)/2
    elif pos=='center': cx=(L-l_col)/2;     cy=(B-b_col)/2
    else:               cx=(L-l_col)/2;     cy=B-b_col/2-OUTER
    Mux=qu*B*cx**2/2; Muy=qu*L*cy**2/2
    def _ast2(M,w,dv):
        if M<=0: return 0
        disc=1-(4.6*M*1e6)/(FCK*w*1000*(dv*1000)**2)
        return 0.5*(FCK/FY)*(1-math.sqrt(max(0,disc)))*w*1000*dv*1000
    Ax=max(_ast2(Mux,B,d),0.12/100*B*1000*D*1000)
    Ay=max(_ast2(Muy,L,d),0.12/100*L*1000*D*1000)
    a16=math.pi*BAR**2/4*1e6
    def _b(A,w):
        n=max(2,math.ceil(A/a16)); n=max(n,2+math.ceil((w-2*COV)*1000/200))
        spc=(w-2*COV)*1000/(n-1) if n>1 else (w-2*COV)*1000
        return n,n*a16,min(200,spc)
    nx,Axp,spx=_b(Ax,B); ny,Ayp,spy=_b(Ay,L)
    ptx=Axp/(B*1000*d*1000)*100; pty=Ayp/(L*1000*d*1000)*100
    V1x=qu*B*max(0,cx-d); V1y=qu*L*max(0,cy-d)
    tv1x=V1x/(B*d); tv1y=V1y/(L*d)
    tc1x=tau_c(ptx)*1000; tc1y=tau_c(pty)*1000
    betaC=min(b_col,l_col)/max(b_col,l_col); ks=min(1.0,0.5+betaC)
    tau_pa=ks*0.25*math.sqrt(FCK)*1000
    if pos=='corner':   per=(l_col+d)+(b_col+d)
    elif pos=='edge_x': per=(l_col+2*d)+2*(b_col+d)
    elif pos=='center': per=2*(l_col+d)+2*(b_col+d)
    else:               per=2*(l_col+d)+(b_col+2*d)
    Vp=qu*max(0,L*B-min(l_col+d,L)*min(b_col+d,B))
    tv_p=Vp/(per*d); pun_ok=tv_p<=tau_pa
    Mulim_x=R_COEF*B*1000*(d*1000)**2/1e6
    Mulim_y=R_COEF*L*1000*(d*1000)**2/1e6
    A1=min((l_col+4*D)*(b_col+4*D),L*B); A2=l_col*b_col
    brat=min(2.0,math.sqrt(A1/A2))
    brg_ok=(P1*LF/A2)<=0.45*FCK*brat*1000
    Ld=(BAR*1000*0.87*FY)/(4*TAU_T)
    hook=8*BAR*1000
    bk_ok=(cx*1000-COV*1000+hook>=Ld and cy*1000-COV*1000+hook>=Ld)
    all_ok=(q<=SBC+1e-4 and pun_ok and tv1x<=tc1x and tv1y<=tc1y
            and brg_ok and bk_ok and Mux<=Mulim_x and Muy<=Mulim_y)

    # ── TASK 2 — single eccentric pad vs strap decision ──────────────────────
    # Total eccentricity = geometric boundary offset + M/P.  The offset is the
    # essential term: with a cover-only boundary overhang the column centre sits
    # about L/2 from the pad centre, so e > L/6 and a single pad cannot comply
    # with IS 1904:2021 Cl 15 (contact >= 2/3).
    xp = (L - l_col) / 2 - OUTER if pos in ('edge_x', 'corner') else 0.0
    yp = (B - b_col) / 2 - OUTER if pos in ('edge_y', 'corner') else 0.0
    e_x = xp + (WMx / P1 if P1 > 0 else 0.0)   # L-direction eccentricity
    e_y = yp + (WMy / P1 if P1 > 0 else 0.0)   # B-direction eccentricity
    # Mx is resisted by L, My by B.
    e_gov = max(e_x, e_y)
    # governing plan dimension for eccentricity direction
    if e_x >= e_y:
        L_ecc = L   # L resists Mx
        e_dim = e_x
    else:
        L_ecc = B   # B resists My
        e_dim = e_y

    L6 = L_ecc / 6.0          # kern limit
    # contact fraction for single eccentric pad (trapezoidal / partial contact)
    # e/L ratio
    e_ratio = e_dim / L_ecc if L_ecc > 0 else 0
    if e_ratio <= 1/6:
        # full contact — trapezoidal
        contact_frac = 1.0
        q_max_ecc = (P1 / (L * B)) * (1 + 6 * e_dim / L_ecc)
        q_min_ecc = (P1 / (L * B)) * (1 - 6 * e_dim / L_ecc)
    elif e_ratio < 0.5:
        # partial contact — triangular zone
        x_c = L_ecc * (0.5 - e_ratio)   # extent of contact
        contact_frac = min(1.0, (3 * x_c) / L_ecc)
        q_max_ecc = 2 * P1 / (3 * x_c * (B if L_ecc == L else L))
        q_min_ecc = 0.0
    else:
        contact_frac = 0.0
        q_max_ecc = 999.0
        q_min_ecc = 0.0

    # Decision: single pad OK if e ≤ L/6, q_max ≤ SBC, contact ≥ 2/3
    single_pad_ok = (e_dim <= L6 + 1e-6 and
                     q_max_ecc <= SBC + 1e-4 and
                     contact_frac >= 2/3)
    if single_pad_ok:
        arrangement = 'SINGLE PAD'
    else:
        arrangement = 'STRAP BEAM'
        # strap Mu estimate: moment transferred = P1 * e_gov
        Mu_strap = P1 * e_gov   # kN·m (service; multiply by LF for ULS)
    # A footing that needs a strap is not "all pass" as an isolated pad.
    all_ok = all_ok and single_pad_ok

    return dict(col=col_id, fg=fg_id, pos=pos, b_col=b_col, l_col=l_col,
                P1=P1, WMx=WMx, WMy=WMy, L=L, B=B, D=D, d=d,
                Ptot=round(Ptot,1), q=round(q,2), qu=round(qu,2),
                cx=cx, cy=cy, Mux=round(Mux,2), Muy=round(Muy,2),
                Mulim_x=round(Mulim_x,2), Mulim_y=round(Mulim_y,2),
                nx=nx, spx=round(spx,0), Axp=round(Axp,0),
                ny=ny, spy=round(spy,0), Ayp=round(Ayp,0),
                ptx=round(ptx,3), pty=round(pty,3),
                V1x=round(V1x,2), tv1x=round(tv1x,1), tc1x=round(tc1x,1),
                V1y=round(V1y,2), tv1y=round(tv1y,1), tc1y=round(tc1y,1),
                ok1wx=tv1x<=tc1x, ok1wy=tv1y<=tc1y,
                per=round(per,3), Vp=round(Vp,2),
                tv_p=round(tv_p,1), tau_pa=round(tau_pa,1), pun_ok=pun_ok,
                brat=round(brat,3), brg_ok=brg_ok, Ld=round(Ld,0), bk_ok=bk_ok,
                all_ok=all_ok,
                # eccentric pad decision fields
                e_x=round(e_x*1000,1), e_y=round(e_y*1000,1),
                e_gov=round(e_gov*1000,1), L6=round(L6*1000,1),
                contact_frac=round(contact_frac*100,1),
                q_max_ecc=round(q_max_ecc,1),
                single_pad_ok=single_pad_ok, arrangement=arrangement,
                Mu_strap=round(P1*e_gov,1) if not single_pad_ok else 0.0)

def design_col(b_mm,l_mm,Pu_kN):
    Ag=b_mm*l_mm
    num=Pu_kN*1000-0.4*FCK*Ag; den=0.67*FY-0.4*FCK
    Asc=max(0.008*Ag, min(0.045*Ag, num/den if den>0 else 0.008*Ag))
    for dia in [12,16,20,25]:
        a1=math.pi*dia**2/4; n=max(4,math.ceil(Asc/a1))
        if n%2: n+=1
        prov=n*a1
        if prov/Ag*100<=4.5: break
    Ac=Ag-prov; cap=(0.4*FCK*Ac+0.67*FY*prov)/1000
    ties=int(min(b_mm,16*dia,300)/25)*25
    return dict(n=n,dia=dia,Asc=round(Asc,0),prov=round(prov,0),
                pt=round(prov/Ag*100,2),cap=round(cap,1),ties=f'T8@{ties}')

# ── Run designs ───────────────────────────────────────────────────────────────
FD={}; CD={}
for cid,fgid,cb,cl,P1,WMx,WMy,pos,struds in COLUMNS:
    FD[cid]=design_footing(cid,fgid,cb,cl,P1,WMx,WMy,pos)
    r=RAT[cid]; Pu=P1*LF
    gf=design_col(r['b'],r['l'],Pu)
    ff=design_col(r['b'],r['l'],Pu*0.6)
    if ff['n']>gf['n']:
        a1=math.pi*gf['dia']**2/4; gf['n']=ff['n']
        gf['prov']=round(ff['n']*a1,0); gf['pt']=round(gf['prov']/(r['b']*r['l'])*100,2)
    CD[cid]=dict(gf=gf,ff=ff,b=r['b'],l=r['l'])

# ── Title-block page template ─────────────────────────────────────────────────
# Thin black footer strip at the very bottom 8 mm of each page (canvas template)
class TBC:
    _pg=[0]
    def __call__(self,canv,doc):
        self._pg[0]+=1; pg=self._pg[0]
        canv.saveState()
        # Footer strip: full page width, 8 mm tall, bottom of page
        canv.setFillColor(BLK)
        canv.rect(0, 0, PW, TB_H, fill=1, stroke=0)
        canv.setFillColor(WHT); canv.setFont('Helvetica-Bold',7)
        canv.drawString(ML, TB_H*0.35,
            'RAJAT VILLA — STRUCTURAL DESIGN BINDER')
        canv.drawCentredString(PW/2, TB_H*0.35,
            f'IS 456:2000 | M25/Fe415 | SBC {SBC_LBL} | Df={DF*1000:.0f} mm | {STAMP[:4]}-{STAMP[4:6]}-{STAMP[6:8]}')
        canv.drawRightString(PW-MR, TB_H*0.35,
            f'DWG: RV-SD-01-R1  |  Page {pg}')
        # Top rule line
        canv.setStrokeColor(BLK); canv.setLineWidth(0.8)
        canv.line(ML, PH-MT+1*mm, PW-MR, PH-MT+1*mm)
        canv.restoreState()

# ── Table helper ──────────────────────────────────────────────────────────────
def T(data, cw, hdr=1, extra_cmds=None):
    """Full-width B&W table: black header fill, white header text, grey grid."""
    base=[
        # Header: black background, white text, Helvetica-Bold 7pt
        ('BACKGROUND',(0,0),(-1,hdr-1), HDR_FILL),
        ('TEXTCOLOR',  (0,0),(-1,hdr-1), WHT),
        ('FONTNAME',   (0,0),(-1,hdr-1), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0),(-1,hdr-1), 7),
        # Body: Helvetica 7pt, black text
        ('FONTNAME',   (0,hdr),(-1,-1), 'Helvetica'),
        ('FONTSIZE',   (0,hdr),(-1,-1), 7),
        ('TEXTCOLOR',  (0,hdr),(-1,-1), BLK),
        # Grid: grey 0.3pt
        ('GRID',       (0,0),(-1,-1), 0.3, GRID_LINE),
        # Alternating row: light grey
        ('ROWBACKGROUNDS',(0,hdr),(-1,-1),[WHT, ROW_ALT]),
        ('VALIGN',     (0,0),(-1,-1), 'MIDDLE'),
        ('LEFTPADDING',(0,0),(-1,-1), 3),
        ('RIGHTPADDING',(0,0),(-1,-1), 3),
        ('TOPPADDING', (0,0),(-1,-1), 2),
        ('BOTTOMPADDING',(0,0),(-1,-1), 2),
    ]
    if extra_cmds: base.extend(extra_cmds)
    t=Table(data, colWidths=cw)
    t.setStyle(TableStyle(base))
    return t

def sec(title, sub=''):
    """Section heading: bold 11pt, underlined look via H2 style, black."""
    # Underline via HTML markup as ParagraphStyle underline attr is not universal
    items=[HR(), P(f'<u><b>{title}</b></u>', H2)]
    if sub: items.append(P(sub, SML))
    items.append(SP(1))
    return items

# ── Layout drawing flowable ───────────────────────────────────────────────────
class LayoutDrawing(Flowable):
    """Full-page-width column/footing layout plan."""
    def __init__(self, avail_w=DRAW_W, avail_h=DRAW_H):
        super().__init__()
        self.width  = avail_w
        self.height = avail_h

    def draw(self):
        c = self.canv
        # grid extent: X 0..7620, Z 0..12180 mm
        pad = 20*mm
        gw = 7620; gh = 12180
        # scale: fit grid into (width-2*pad) × (height-2*pad)
        sc = min((self.width - 2*pad) / gw, (self.height - 2*pad) / gh)
        ox = pad
        oy = self.height - pad

        def gx(x): return ox + x*sc
        def gz(z): return oy - z*sc

        # outer boundary (plot edge) — black 1.2pt
        c.setStrokeColor(BLK); c.setLineWidth(1.2); c.setDash([])
        c.rect(gx(0), gz(gh), gw*sc, gh*sc, fill=0, stroke=1)

        # grid lines (dashed) — grey 0.3pt
        c.setStrokeColor(GRID_LINE); c.setLineWidth(0.3); c.setDash([3,2])
        for xv in [0,3810,7620]:
            c.line(gx(xv), gz(0), gx(xv), gz(gh))
        for zv in [0,4060,8120,12180]:
            c.line(gx(0), gz(zv), gx(gw), gz(zv))
        c.setDash([])

        # grid labels — 5pt grey
        c.setFont('Helvetica',5); c.setFillColor(D40)
        for i,xv in enumerate([0,3810,7620]):
            c.drawCentredString(gx(xv), gz(gh) + 3*mm, ['A','B','C'][i])
        for i,zv in enumerate([0,4060,8120,12180]):
            c.drawRightString(ox - 2*mm, gz(zv) - 1.5*mm, str(i+1))

        # dimension annotations — 5.5pt black
        c.setFont('Helvetica',5.5); c.setFillColor(BLK)
        c.drawCentredString(gx(1905), gz(gh) + 7*mm, '3810')
        c.drawCentredString(gx(5715), gz(gh) + 7*mm, '3810')
        c.drawRightString(ox - 6*mm, (gz(0)+gz(4060))/2,  '4060')
        c.drawRightString(ox - 6*mm, (gz(4060)+gz(8120))/2,'4060')
        c.drawRightString(ox - 6*mm, (gz(8120)+gz(12180))/2,'4060')

        # columns and footings
        col_sz = {
            'C1':(230,300),'C2':(300,450),'C3':(230,300),
            'C4':(300,450),'C5':(300,450),
            'C6':(300,450),'C7':(300,450),
            'C8':(230,300),'C9':(230,450),'C10':(230,300),
        }
        for cid,(cx,cz) in GRID.items():
            cb_sz,cl_sz=col_sz[cid]
            fd=FD[cid]
            L=fd['L']*1000; B=fd['B']*1000; fpos=fd['pos']

            # footing origin in plan
            if fpos=='corner':
                pad_x = cx - OUTER*1000 if cx==0 else cx + OUTER*1000 - L
                pad_z = cz - OUTER*1000 if cz==0 else cz + OUTER*1000 - B
            elif fpos=='edge_x':
                pad_x = cx - OUTER*1000 if cx==0 else cx + OUTER*1000 - L
                pad_z = cz - B/2
            elif fpos=='center':
                pad_x = cx - L/2
                pad_z = cz - B/2
            else:  # edge_y
                pad_x = cx - L/2
                pad_z = cz - OUTER*1000 if cz==0 else cz + OUTER*1000 - B

            # footing pad: light grey fill, grey border 0.4pt
            c.setFillColor(colors.HexColor('#e8e8e8'))
            c.setStrokeColor(D40); c.setLineWidth(0.4)
            c.rect(gx(pad_x), gz(pad_z+B), L*sc, B*sc, fill=1, stroke=1)

            # hatch pattern — 0.2pt grey
            c.setStrokeColor(D40); c.setLineWidth(0.2)
            px0=gx(pad_x); py0=gz(pad_z+B)
            pw_=L*sc;        ph_=B*sc
            step=2*mm; i_=0
            while i_ < pw_+ph_:
                x1=px0+i_; y1=py0
                x2=px0;    y2=py0+i_
                x1c=max(px0,min(px0+pw_,x1)); x2c=max(px0,min(px0+pw_,x2))
                y1c=max(py0,min(py0+ph_,y1)); y2c=max(py0,min(py0+ph_,y2))
                if abs(x1c-x2c)>0.1 or abs(y1c-y2c)>0.1:
                    c.line(x1c,y1c,x2c,y2c)
                i_+=step

            # column box: dark fill, black border 0.6pt
            c.setFillColor(HDR_FILL); c.setStrokeColor(BLK); c.setLineWidth(0.6)
            c.rect(gx(cx-cl_sz/2), gz(cz+cb_sz/2), cl_sz*sc, cb_sz*sc,
                   fill=1, stroke=1)

            # column label: white bold 5pt
            c.setFont('Helvetica-Bold',5); c.setFillColor(WHT)
            c.drawCentredString(gx(cx), gz(cz) - 1*mm, cid)

            # footing size annotation
            c.setFont('Helvetica',4); c.setFillColor(HDR_FILL)
            c.drawCentredString(gx(pad_x+L/2), gz(pad_z+B) + 2*mm,
                                f'{int(L)}×{int(B)}')

        # title
        c.setFont('Helvetica-Bold',7); c.setFillColor(BLK)
        c.drawCentredString(self.width/2, gz(gh) - 8*mm,
            'FOOTING LAYOUT PLAN — ALL FOOTINGS (hatched) | COLUMNS (solid) | '
            'dimensions in mm | NTS')
        c.setFont('Helvetica',5.5); c.setFillColor(D40)
        c.drawCentredString(self.width/2, gz(gh) - 12*mm,
            'NOTE: NO column at X=9.379 m in Y-rows 2 & 3 — left+right columns only')

# ── STORY ─────────────────────────────────────────────────────────────────────
story=[]

# ── COVER ─────────────────────────────────────────────────────────────────────
story += [SP(14),
    P('<font size="20"><b>RAJAT VILLA</b></font>', H1),
    P('<font size="14"><b>STRUCTURAL DESIGN BINDER — FINAL CORRECTED ISSUE</b></font>',
      sty('cv', fontSize=14, fontName='Helvetica-Bold', textColor=BLK)),
    SP(4), HR(), SP(2)]

cov=[['Drawing No.','RV-SD-01-R1','Date',f'{STAMP[:4]}-{STAMP[4:6]}-{STAMP[6:8]}'],
     ['Code','IS 456:2000 (LSM)','Foundation code','IS 1904:2021'],
     ['Concrete','M25 (fck=25 N/mm²)','Steel','Fe415 (fy=415 N/mm²)'],
     ['SBC',f'{SBC_LBL}','Founding depth',f'{DF*1000:.0f} mm'],
     ['Footing bars','T16 (16 mm dia)','Cover','50 mm bottom/sides'],
     ['Column widths','230 mm or 300 mm only','Col depths','300/450/525/600 mm only'],
     ['Grid X','7620 mm (2×3810 bays)','Grid Z','12180 mm (3×4060 bays)'],
     ['Total columns','10 — ALL ON PERIMETER','Layout','3+2+2+3 (see plan)'],
     ['THIS FILE','RAJAT_VILLA_FINAL_BINDER_'+STAMP+'.pdf','Revision','R1']]
story.append(T([[P(r[0],BLD), P(r[1]), P(r[2],BLD), P(r[3])] for r in cov],
               [32*mm, 58*mm, 32*mm, CW-122*mm], hdr=0,
               extra_cmds=[('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#eeeeee')),
                            ('GRID',(0,0),(-1,-1),0.4,GRID_LINE)]))
story += [SP(4),
    P('<b>Binder contents:</b> Cover · Column layout plan · Footing layout plan · '
      'Column schedules (GF + FF) · Footing schedule (10 footings) · '
      'Individual footing detail (10 × plan+checks) · Design basis & open items', SML),
    PageBreak()]

# ── SECTION 1 — COLUMN LAYOUT PLAN ───────────────────────────────────────────
story += sec('SECTION 1 — COLUMN LAYOUT PLAN',
             'Verified from RAJAT_FIXED.std SUPPORTS nodes 1–10 | '
             'All 10 columns on perimeter | No column at X=9.379m in mid rows')
story.append(LayoutDrawing(DRAW_W, DRAW_H))
story += [SP(2),
    P('Grid: X-direction 3810 mm bays (2 bays). Z-direction 4060 mm bays (3 bays). '
      'Rows 2 and 3 (Z=-13.794 and Z=-17.854) have LEFT and RIGHT columns only — '
      'NO column at mid X (9.379 m). Total columns C1–C10 = 10.',NOTE),
    PageBreak()]

# ── SECTION 2 — COLUMN SCHEDULE ──────────────────────────────────────────────
story += sec('SECTION 2 — COLUMN SCHEDULE',
             'IS 456:2000 Cl 39.3 | Pu=0.4·fck·Ac+0.67·fy·Asc | '
             'Rationalised sections: width 230|300 mm, depth 300|450|525|600 mm | '
             'GF bars ≥ FF bars | Max steel 4.5% | M25/Fe415')

for floor, fac, flbl in [('gf',1.0,'Ground Floor'), ('ff',0.6,'First Floor (60% load)')]:
    story.append(P(f'<b>{flbl}</b>', H3))
    hdr=['Col','FG','Pos','b×l\n(mm)','Pu\n(kN)',
         'STRUDS\nbars F1','Ag\n(mm²)','Asc req\n(mm²)',
         'Bars\nprovided','Asc prov\n(mm²)','pt\n(%)','Cap\n(kN)','Ties','Status']
    rows=[hdr]
    for cid,fgid,cb,cl,P1,WMx,WMy,pos,struds in COLUMNS:
        cd=CD[cid]; dat=cd[floor]
        Pu=P1*LF*fac
        mark='✓' if dat['cap']>=Pu*0.98 else '✗'
        rows.append([
            P(f'<b>{cid}</b>', BLD), P(fgid),
            P(pos.replace('_','-')),
            P(f"{cd['b']}×{cd['l']}"),
            P(f'{Pu:.0f}'),
            P(struds.split('|')[1].strip() if floor=='gf' else '—'),
            P(f"{cd['b']*cd['l']:,}"),
            P(f"{dat['Asc']:.0f}"),
            P(f"<b>{dat['n']}-T{dat['dia']}</b>", BLD),
            P(f"{dat['prov']:.0f}"),
            P(f"{dat['pt']:.2f}"),
            P(f"{dat['cap']:.0f}"),
            P(dat['ties']),
            P(f'<b>{mark}</b>', BLD),
        ])
    cw=[10*mm,10*mm,14*mm,14*mm,13*mm,22*mm,15*mm,14*mm,
        20*mm,15*mm,10*mm,13*mm,13*mm,12*mm]
    story.append(T(rows, cw))
    story.append(SP(2))

story += [P('Notes: (1) Section dimensions rationalised to allowed set only. '
            '(2) STRUDS design for reference — rationalised section may differ. '
            '(3) GF bar count ≥ FF bar count enforced. '
            '(4) Biaxial check (IS 456 Cl 39.6) must be verified with SP-16/spColumn.', NOTE),
          PageBreak()]

# ── SECTION 3 — FOOTING SCHEDULE ─────────────────────────────────────────────
story += sec('SECTION 3 — FOOTING SCHEDULE',
             'IS 456:2000 Cl 34 | IS 1904:2021 | M25/Fe415 | T16 bars | '
             f'SBC {SBC_LBL} | Df={DF*1000:.0f} mm | Arrangement per single-pad/strap decision')
fhdr=['FG','Col','Pos','Rat.\ncol b×l','P1\n(kN)',
      'L×B×D\n(mm)','q avg\n(kPa)','T16 inward\nn@spc','T16 across\nn@spc',
      'd eff\n(mm)','Punch\nτv/τc','1-way X\nτv/τc','1-way Y\nτv/τc',
      'Arrng.','Status']
frows=[fhdr]
for cid,fgid,cb,cl,P1,WMx,WMy,pos,struds in COLUMNS:
    fd=FD[cid]; r=RAT[cid]
    s='PASS' if fd['all_ok'] else 'REVIEW'
    frows.append([
        P(fgid), P(cid),
        P(pos.replace('_','-')),
        P(f"{r['b']}×{r['l']}"),
        P(f"{P1:.0f}"),
        P(f"<b>{fd['L']*1000:.0f}×{fd['B']*1000:.0f}×{fd['D']*1000:.0f}</b>", BLD),
        P(f"<b>{fd['q']:.1f}</b>", BLD),
        P(f"{fd['nx']}@{fd['spx']:.0f}"),
        P(f"{fd['ny']}@{fd['spy']:.0f}"),
        P(f"{fd['d']*1000:.0f}"),
        P(f"{fd['tv_p']:.0f}/{fd['tau_pa']:.0f}"),
        P(f"{fd['tv1x']:.0f}/{fd['tc1x']:.0f}"),
        P(f"{fd['tv1y']:.0f}/{fd['tc1y']:.0f}"),
        P(fd['arrangement']),
        P(f'<b>{s}</b>', BLD),
    ])
fw=[9*mm,9*mm,13*mm,13*mm,12*mm,28*mm,12*mm,
    17*mm,17*mm,11*mm,16*mm,15*mm,15*mm,18*mm,13*mm]
story.append(T(frows, fw))
story += [SP(2),
    P('ARRANGEMENT: SINGLE PAD = no strap needed; eccentricity within kern (e ≤ L/6), '
      'q_max ≤ SBC, contact ≥ 2/3. STRAP BEAM = out-of-balance moment transferred to '
      'adjacent column via grade beam; 100 mm void below strap soffit.', NOTE),
    PageBreak()]

# ── SECTION 4 — FOOTING PLAN ──────────────────────────────────────────────────
story += sec('SECTION 4 — FOOTING LAYOUT PLAN',
             'All 10 footings | Hatched pads | Solid columns | '
             'NO column at mid-X in rows 2 & 3')
story.append(LayoutDrawing(DRAW_W, DRAW_H))
story += [SP(2), PageBreak()]

# ── SECTION 5 — INDIVIDUAL FOOTING DETAILS ────────────────────────────────────
for cid,fgid,cb,cl,P1,WMx,WMy,pos,struds in COLUMNS:
    fd=FD[cid]; r=RAT[cid]; cd=CD[cid]
    gf=cd['gf']; ff=cd['ff']
    pos_lbl={'corner':'CORNER (2 boundary sides)',
             'edge_x':'EDGE-X (left/right boundary)',
             'edge_y':'EDGE-Y (front/rear boundary)',
             'center':'INTERIOR (concentric flat pad)'}[pos]
    all_ok=fd['all_ok']

    story += sec(f'SECTION 5 — {fgid} / {cid} — {pos_lbl}',
                 f"L×B×D = {fd['L']*1000:.0f}×{fd['B']*1000:.0f}×{fd['D']*1000:.0f} mm | "
                 f"q = {fd['q']:.1f}/{SBC:.1f} kN/m² gross | "
                 f"Arrng: {fd['arrangement']} | "
                 f"{'ALL PASS' if all_ok else 'REVIEW'}")

    rows=[
        ['Loads','Col section (rat.)','Footing plan','Checks'],
        [P(f"P1 = {P1:.0f} kN\nPu = {P1*LF:.0f} kN\n"
           f"WMx = {WMx:.2f} kN·m\nWMy = {WMy:.2f} kN·m\n"
           f"STRUDS: {cb*1000:.0f}×{cl*1000:.0f} mm\n"
           f"Rat: {r['b']}×{r['l']} mm"),
         P(f"GF: {gf['n']}-T{gf['dia']} ({gf['pt']:.2f}%)\n"
           f"    Cap={gf['cap']:.0f} kN  Ties {gf['ties']}\n"
           f"FF: {ff['n']}-T{ff['dia']} ({ff['pt']:.2f}%)\n"
           f"    Cap={ff['cap']:.0f} kN  Ties {ff['ties']}\n"
           f"GF≥FF bars: {'YES' if gf['n']>=ff['n'] else 'NO'}"),
         P(f"L×B×D = {fd['L']*1000:.0f}×{fd['B']*1000:.0f}×{fd['D']*1000:.0f} mm\n"
           f"d_eff = {fd['d']*1000:.0f} mm\n"
           f"Cant X = {fd['cx']*1000:.0f} mm\n"
           f"Cant Y = {fd['cy']*1000:.0f} mm\n"
           f"Overhang on boundary = 50 mm\n"
           f"T16 inward: {fd['nx']} @ {fd['spx']:.0f} mm\n"
           f"T16 across: {fd['ny']} @ {fd['spy']:.0f} mm\n"
           f"Arrangement: {fd['arrangement']}\n"
           f"e_gov = {fd['e_gov']} mm  |  L/6 = {fd['L6']} mm\n"
           f"Contact = {fd['contact_frac']:.1f}%  q_max_ecc = {fd['q_max_ecc']:.1f} kPa"),
         P(f"Bearing: {fd['q']:.1f}/{SBC:.1f} kPa gross {'✓' if fd['q']<=SBC else '✗'}\n"
           f"Punching τv/τc: {fd['tv_p']:.0f}/{fd['tau_pa']:.0f} {'✓' if fd['pun_ok'] else '✗'}\n"
           f"1-way X: {fd['tv1x']:.0f}/{fd['tc1x']:.0f} {'✓' if fd['ok1wx'] else '✗'}\n"
           f"1-way Y: {fd['tv1y']:.0f}/{fd['tc1y']:.0f} {'✓' if fd['ok1wy'] else '✗'}\n"
           f"Bearing base: {'✓' if fd['brg_ok'] else '✗'}\n"
           f"Dev. length: {'✓' if fd['bk_ok'] else '✗'}\n"
           f"Mu/Mulim X: {fd['Mux']:.0f}/{fd['Mulim_x']:.0f} kN·m {'✓' if fd['Mux']<=fd['Mulim_x'] else '✗'}\n"
           f"Mu/Mulim Y: {fd['Muy']:.0f}/{fd['Mulim_y']:.0f} kN·m {'✓' if fd['Muy']<=fd['Mulim_y'] else '✗'}\n"
           f"<b>STATUS: {'ALL PASS' if all_ok else 'REVIEW'}</b>")]
    ]
    story.append(T(rows, [45*mm, 45*mm, 55*mm, CW-145*mm],
        extra_cmds=[('FONTSIZE',(0,1),(-1,-1),7),
                    ('VALIGN',(0,0),(-1,-1),'TOP')]))
    story += [SP(1),
        P(f'IS 456:2000 Cl 31.6 (punching), 33.2.4 (one-way), 34.2.3 (flexure), '
          f'34.4 (bearing), 26.2.1+26.2.2 (dev. length) | '
          f'IS 1904:2021 Cl 15 & 18 | Strap beam: 100 mm void below soffit.',NOTE),
        PageBreak()]

# ── SECTION 6 — DESIGN BASIS ──────────────────────────────────────────────────
story += sec('SECTION 6 — DESIGN BASIS, CORRECTIONS & OPEN ITEMS')

basis=[
    ['Parameter','Value/Clause','Remark'],
    ['Code','IS 456:2000 (LSM) + IS 1904:2021','Mandatory'],
    ['Concrete','M25, fck=25 N/mm²','Footing + columns'],
    ['Steel','Fe415, fy=415 N/mm²','All reinforcement'],
    ['SBC',f'{SBC_LBL}','Confirmed net; gross = net + γ_s·Df (IS 1904:2021 Cl 18)'],
    ['Founding depth',f'{DF*1000:.0f} mm below GL','IS 1904:2021 Cl 15'],
    ['Load factor','1.5 (DL+LL)','IS 456 Cl 36.4.1'],
    ['Footing bars','T16 (16 mm dia), spacing ≤ 200 mm','fieldReady methodology'],
    ['Column widths','230 mm or 300 mm only','User rationalisation'],
    ['Column depths','300 / 450 / 525 / 600 mm only','User rationalisation'],
    ['Max column steel','4.5% (user cap; IS 456 max 6%)','IS 456 Cl 26.5.3.1'],
    ['Punching perimeter','3-sided (edge), 2-sided (corner)','IS 456 Cl 31.6.2'],
    ['One-way shear','Critical at d from column face','IS 456 Cl 33.2.4.1'],
    ['Flexure','Mu=qu·c²/2 at column face','IS 456 Cl 34.2.3.2 & Annex G-1.1'],
    ['Dev. length','Ld=602 mm (T16); L-hook 128 mm credited','IS 456 Cl 26.2.1 & 26.2.2.1'],
    ['Strap beam','Carries out-of-balance moment, 100 mm void below','fieldReady / IS 456 Cl 22'],
    ['Self weight','RC pad + PCC blinding + backfill (γ=18 kN/m³)','IS 1904:2021 Cl 18'],
    ['DECISION','C2/FG2 and C9/FG9 designed as INTERIOR concentric flat pads','User decision 2026-12-11'],
    ['CORRECTION','Rows 2&3 have no mid column — 10 cols total, all perimeter','Verified from RAJAT_FIXED.std'],
]
story.append(T([[P(r[0],BLD if i==0 else NRM), P(r[1]), P(r[2],SML)]
                for i,r in enumerate(basis)],
               [45*mm, 65*mm, CW-110*mm]))
story += [SP(3),
    P('<b>Open items before construction:</b>', H3),
    P(f'1. SBC basis confirmed NET {SBC_NET:.0f} kN/m² with Df={DF*1000:.0f} mm; '
      f'gross allowable = {SBC:.1f} kN/m² (IS 1904:2021 Cl 18). Verify against soil report.', NOTE),
    P('2. Per-floor column loads from STAAD — GF/FF 60% split is an estimate.', NOTE),
    P('3. Biaxial column check (IS 456 Cl 39.6) for C2,C4-C7,C9 with large moments.', NOTE),
    P('4. The single-pad check includes the cover-only boundary offset '
      '(e = L/2 − col/2 − 50 mm), so only the two interior footings (FG2, FG9) comply as '
      'single pads. The 8 boundary footings need a strap / combined footing '
      '(design in the edge/corner report set, STRAP_BEAM_DESIGN.html).', NOTE),
    P('5. FG2 is designed as an interior concentric pad, so its pad projects ~1300 mm past '
      'the front grid line. Valid provided the front plot line is at least 1300 mm beyond '
      'the grid line: the plot is 2820 mm longer than the grid, so a front set-back fits. '
      'Confirm the front set-back before construction.', NOTE),
    P('6. NOT a construction document — qualified structural engineer sign-off required.', NOTE)]

# ── Build PDF ─────────────────────────────────────────────────────────────────
# bottomMargin includes TB_H (8 mm) so the footer strip is outside the flowable area
doc=SimpleDocTemplate(str(PDF_PATH), pagesize=PAGE,
    leftMargin=ML, rightMargin=MR, topMargin=MT, bottomMargin=MB+TB_H,
    title='RAJAT VILLA — Final Corrected Structural Design Binder',
    author='StructCalc / Kiro')
tbc=TBC()
doc.build(story, onFirstPage=tbc, onLaterPages=tbc)

shutil.copy2(str(PDF_PATH), str(PDF_FIXED))

size=PDF_PATH.stat().st_size
print(f'PDF: {PDF_NAME}')
print(f'Size: {size:,} bytes  ({size//1024} KB)')
print(f'Path: {PDF_PATH}')
print()

# ── Console table — all 10 FG results ────────────────────────────────────────
print(f"{'='*105}")
print(f"{'FG':5} {'Col':4} {'Pos':8} {'Col bxl':9} {'LxBxD mm':22} "
      f"{'q kPa':7} {'Bars i/a':14} {'Status':10} {'Arrng':12}")
print('-'*105)
for cid,fgid,cb,cl,P1,WMx,WMy,pos,struds in COLUMNS:
    fd=FD[cid]; r=RAT[cid]
    print(f"{fgid:5} {cid:4} {pos:8} {r['b']}x{r['l']:4} "
          f"{fd['L']*1000:.0f}x{fd['B']*1000:.0f}x{fd['D']*1000:.0f}{'':4} "
          f"{fd['q']:6.1f}  "
          f"T16-{fd['nx']}@{fd['spx']:.0f}/T16-{fd['ny']}@{fd['spy']:.0f}{'':3} "
          f"{'ALL PASS' if fd['all_ok'] else 'REVIEW':10} "
          f"{fd['arrangement']}")
print(f"\nAll 10 footings. Layout: 3 front + 2 left + 2 right + 3 rear = 10 total.")
print(f"NO column at X=9.379m in Y-rows 2 and 3.")
print()

# ── TASK 2 — Single-pad vs Strap decision table ───────────────────────────────
print(f"{'='*95}")
print("TASK 2 — ECCENTRIC PAD DECISION: single pad vs strap beam")
print(f"{'='*95}")
print(f"{'FG':5} {'Pos':8} {'e_gov mm':9} {'L/6 mm':8} {'contact%':9} "
      f"{'q_max_ecc':10} {'SBC':7} {'Arrangement':14}")
print('-'*95)
for cid,fgid,cb,cl,P1,WMx,WMy,pos,struds in COLUMNS:
    fd=FD[cid]
    ok_sym = 'OK' if fd['single_pad_ok'] else '--'
    print(f"{fgid:5} {pos:8} {fd['e_gov']:>8.1f}  {fd['L6']:>7.1f}  "
          f"{fd['contact_frac']:>8.1f}  {fd['q_max_ecc']:>9.1f}  "
          f"{SBC:>6.0f}  {ok_sym} {fd['arrangement']}")
print()
single = [FD[c]['fg'] for c,*_ in [(cid,) for cid,*_ in COLUMNS] if FD[cid]['single_pad_ok']]
strap  = [FD[c]['fg'] for c,*_ in [(cid,) for cid,*_ in COLUMNS] if not FD[cid]['single_pad_ok']]
# rebuild properly
single = [fgid for cid,fgid,*_ in COLUMNS if FD[cid]['single_pad_ok']]
strap  = [fgid for cid,fgid,*_ in COLUMNS if not FD[cid]['single_pad_ok']]
print(f"Single eccentric pad OK : {', '.join(single) if single else 'none'}")
print(f"Strap beam required     : {', '.join(strap)  if strap  else 'none'}")
