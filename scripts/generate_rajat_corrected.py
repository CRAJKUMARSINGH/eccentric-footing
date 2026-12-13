#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RAJAT VILLA — Corrected Perimeter-Frame Eccentric Footing + Column Design
IS 456 : 2000 | IS 1904 : 2021 | M25/Fe415 | SBC = 300 kN/m² gross

CORRECTED LAYOUT (from AGENTS.md geometry + STRUDS RAJATFDR/RAJATFCSH):
  X-grid:  5.569 m, 9.379 m, 13.189 m  (Δ = 3.810 m — 2 bays in X)
  Y-grid: -9.734 m,-13.794 m,-17.854 m,-21.914 m (Δ = 4.060 m — 3 bays in Y)

  ALL 10 COLUMNS ARE ON THE PERIMETER — NO INTERIOR COLUMN:

  Front row  Y=-9.734  : C1(X=5.569) C2(X=9.379) C3(X=13.189)
  Left col   X=5.569   : C4(Y=-13.794) C6(Y=-17.854)
  Right col  X=13.189  : C5(Y=-13.794) C7(Y=-17.854)
  Rear row   Y=-21.914 : C8(X=5.569)  C9(X=9.379)  C10(X=13.189)

  Plan dimensions: 7.620 m (X) × 12.180 m (Y)

BOUNDARY DIRECTIONS (every column is on at least one plot boundary):
  C1  = CORNER  (front + left)      FG1
  C2  = EDGE-Y  (front edge, mid)   FG2  — previously wrongly called interior
  C3  = CORNER  (front + right)     FG3
  C4  = EDGE-X  (left side)         FG4
  C5  = EDGE-X  (right side)        FG5
  C6  = EDGE-X  (left side)         FG6
  C7  = EDGE-X  (right side)        FG7
  C8  = CORNER  (rear + left)       FG8
  C9  = EDGE-Y  (rear edge, mid)    FG9
  C10 = CORNER  (rear + right)      FG10

COLUMN RATIONALISATION (user: width 230|300 mm, depth 300|450|525|600 mm):
  FG1/FG3  (C1,C3)   corners, light   → 230×300
  FG2      (C2)      edge-Y, heavy    → 300×450  (Pu=1612 kN)
  FG4/FG5  (C4,C5)   edge-X, medium  → 300×450
  FG6/FG7  (C6,C7)   edge-X, heavy   → 300×525
  FG8/FG10 (C8,C10)  corners, light  → 230×300
  FG9      (C9)      edge-Y, heavy   → 230×450

GROUPS (each group shares one footing size, one column section):
  Group A : C1, C3        → corners front  → CORNER footings FGA
  Group B : C2            → edge-Y front   → EDGE-Y footing  FGB  ← CORRECTED
  Group C : C4, C5, C6,C7→ edge-X sides   → EDGE-X footings FGC
  Group D : C8, C10       → corners rear   → CORNER footings FGD
  Group E : C9            → edge-Y rear    → EDGE-Y footing  FGE
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import math, os, sys
from datetime import datetime
from pathlib import Path

# ── dated output ──────────────────────────────────────────────────────────────
STAMP   = datetime.now().strftime("%Y%m%d_%H%M")
OUT_DIR = Path(__file__).resolve().parent.parent / "RAJAT VILLA" / "FOOTING DESIGN"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Constants ─────────────────────────────────────────────────────────────────
FCK      = 25.0        # M25
FY       = 415.0       # Fe415
SBC      = 300.0       # kN/m² gross (user confirmed)
LF       = 1.5
COV_F    = 0.050       # m footing cover
BAR_F    = 0.016       # m T16
PCC_T    = 0.100       # m blinding
PCC_EXT  = 0.150       # m wider all round
GC       = 25.0; GPS  = 24.0; GS = 18.0
DF       = 1.800       # m founding depth
OUTER    = COV_F       # 50 mm — column face on boundary
K_XU     = 0.479
R_COEF   = 0.36*FCK*K_XU*(1-0.42*K_XU)   # 3.445
TAU_T    = 1.92*1.25   # 2.40 M25
TAU_C    = 2.40*1.25   # 3.00
PT_MIN_F = 0.12        # % footing minimum steel

# Shear table IS 456 Table 19 (M25 — 10% higher than M20)
_TC = [(0.15,0.29),(0.25,0.36),(0.50,0.49),(0.75,0.57),(1.00,0.64),
       (1.25,0.70),(1.50,0.74),(1.75,0.78),(2.00,0.82),(2.50,0.86),(3.00,0.86)]
def tau_c(pt):
    if pt<=_TC[0][0]: return _TC[0][1]
    for i in range(len(_TC)-1):
        p1,t1=_TC[i]; p2,t2=_TC[i+1]
        if p1<=pt<=p2: return t1+(t2-t1)*(pt-p1)/(p2-p1)
    return _TC[-1][1]

def rndup(x, s=0.025): return math.ceil(x/s)*s

# ── STRUDS verified loads (from AGENTS.md / RAJATFDR.html) ───────────────────
# FG   col_b  col_l   P1(kN)    WMx    WMy   position    group
FOOTING_DATA = [
    ('FGA','C1,C3',   0.230,0.300,  694.227,  7.330, 5.814,'corner','A'),
    ('FGB','C2',      0.300,0.450, 1611.517, 25.237, 0.000,'edge_y','B'),
    ('FGC','C4-C7',   0.300,0.525, 1283.881,  6.611,36.533,'edge_x','C'),
    ('FGD','C8,C10',  0.230,0.300,  409.442,  3.433, 5.492,'corner','D'),
    ('FGE','C9',      0.230,0.450, 1079.369, 35.684, 0.000,'edge_y','E'),
]

# ── STRUDS column schedule (from RAJATFCSH.html) ─────────────────────────────
# Format: col_id, floor, b_mm, l_mm, bars
STRUDS_COLS = {
    'C1': [('F1',230,300,'#16-6'),  ('F2',230,300,'#16-6'),
           ('F3',230,300,'#16-6'),  ('F4',300,450,'#16-6')],
    'C2': [('F1',300,450,'#16-14'), ('F2',300,600,'#12-6+#16-4'),
           ('F3',300,600,'#16-8'),  ('F4',300,450,'#16-6')],
    'C3': [('F1',230,300,'#16-6'),  ('F2',230,300,'#16-6'),
           ('F3',230,300,'#16-6'),  ('F4',300,600,'#20-6')],
    'C4': [('F1',300,450,'#16-14'), ('F2',300,450,'#16-14'),
           ('F3',300,600,'#12-6+#16-4'), ('F4',300,600,'#20-10')],
    'C5': [('F1',300,450,'#16-14'), ('F2',300,450,'#16-14'),
           ('F3',300,450,'#16-10'), ('F4',300,600,'#20-10')],
    'C6': [('F1',300,450,'#16-14'), ('F2',300,600,'#16-10'),
           ('F3',300,650,'#16-8'),  ('F4',300,450,'#25-8')],
    'C7': [('F1',300,450,'#16-14'), ('F2',300,450,'#20-10'),
           ('F3',300,450,'#16-10'), ('F4',300,450,'#20-10')],
    'C8': [('F1',230,300,'#12-6'),  ('F2',230,300,'#16-4'),
           ('F3',230,300,'#20-4'),  ('F4',230,300,'#25-4')],
    'C9': [('F1',230,450,'#16-16'), ('F2',230,450,'#16-16'),
           ('F3',300,300,'#20-8'),  ('F4',300,450,'#20-8')],
    'C10':[('F1',230,300,'#12-6'),  ('F2',230,300,'#16-4'),
           ('F3',230,300,'#20-4'),  ('F4',300,300,'#20-4')],
}

# ── Rationalised column sections per group ────────────────────────────────────
# Width: 230 mm or 300 mm | Depth: 300/450/525/600 mm
# IS 456 Cl 39.3: Pu = 0.4·fck·Ac + 0.67·fy·Asc
# GF uses max STRUDS Pu across group; FF uses 60% (estimate — replace with per-floor STAAD)
RAT_COL = {
    'A': dict(b=230, l=300, Pu_GF=1019.858, Pu_FF=1019.858*0.6,
              cols='C1, C3', note='Front corners'),
    'B': dict(b=300, l=450, Pu_GF=1611.517, Pu_FF=1611.517*0.6,
              cols='C2',     note='Front edge mid — CORRECTED from Interior to Edge-Y'),
    'C': dict(b=300, l=525, Pu_GF=1984.881, Pu_FF=1984.881*0.6,
              cols='C4,C5,C6,C7', note='Left/right side columns'),
    'D': dict(b=230, l=300, Pu_GF=603.863,  Pu_FF=603.863*0.6,
              cols='C8, C10', note='Rear corners'),
    'E': dict(b=230, l=450, Pu_GF=1628.669, Pu_FF=1628.669*0.6,
              cols='C9',     note='Rear edge mid'),
}

def design_col(b_mm, l_mm, Pu_kN, fck=25, fy=415):
    Ag = b_mm*l_mm
    num = Pu_kN*1000 - 0.4*fck*Ag
    den = 0.67*fy - 0.4*fck
    Asc_req = max(0.008*Ag, min(0.045*Ag, num/den if den>0 else 0.008*Ag))
    # choose bar dia
    for dia in [12,16,20,25]:
        a1 = math.pi*dia**2/4
        n  = max(4, math.ceil(Asc_req/a1))
        if n%2: n+=1
        prov = n*a1
        if prov/Ag*100 <= 4.5:
            break
    Ac   = Ag - prov
    cap  = (0.4*fck*Ac + 0.67*fy*prov)/1000
    ties = int(min(b_mm, 16*dia, 300)/25)*25
    return dict(n=n, dia=dia, Asc_req=round(Asc_req,0),
                Asc_prov=round(prov,0), pt=round(prov/Ag*100,2),
                cap=round(cap,1), ties=f'T8@{ties}')

# ── Footing self-weight ───────────────────────────────────────────────────────
def footing_sw(L, B, D):
    rc   = GC  * L*B*D
    pcc  = GPS * (L+2*PCC_EXT)*(B+2*PCC_EXT)*PCC_T
    soil = GS  * L*B*max(0, DF-D)
    return rc+pcc+soil

# ── Bearing pressure (rigid pad) ──────────────────────────────────────────────
def bearing(P, L, B, ex, ey):
    """Returns (qmax, qmin, frac, mode)"""
    A=L*B; kx=L/6; ky=B/6
    if abs(ex)<=kx and abs(ey)<=ky:
        q=P/A; qm=q*(1+6*abs(ex)/L+6*abs(ey)/B); qi=q*(1-6*abs(ex)/L-6*abs(ey)/B)
        return qm, qi, 1.0, 'trapezoidal'
    if abs(ex)/kx >= abs(ey)/ky:
        cx = max(0.0, 3*(L/2-abs(ex)))
        qm = 2*P/(B*cx) if cx>0 else 1e9
        return qm, 0.0, cx/L, 'triangular'
    cy = max(0.0, 3*(B/2-abs(ey)))
    qm = 2*P/(L*cy) if cy>0 else 1e9
    return qm, 0.0, cy/B, 'triangular'

# ── Footing design ─────────────────────────────────────────────────────────────
def design_footing(fg_id, cols_str, col_b, col_l, P1, WMx, WMy, pos, grp):
    """
    Full IS 456 footing design for one group.
    pos: corner | edge_x | edge_y
    For strap arrangement (all boundary): pad bears uniformly,
    strap carries P1·e + Mcol to adjacent column.
    """
    # Starting pad area
    Af = P1/SBC
    # Rationalised section
    rc = RAT_COL[grp]
    b_col, l_col = rc['b']/1000, rc['l']/1000  # m

    # Pad sizing — iterate D until punching + one-way pass
    if pos == 'corner':
        L0 = rndup(max(math.sqrt(Af)*1.1, l_col+2*OUTER+0.4))
        B0 = rndup(max(math.sqrt(Af)*1.1, b_col+2*OUTER+0.4))
    elif pos == 'edge_x':
        B0 = rndup(max(math.sqrt(Af*0.9), b_col+0.5))
        L0 = rndup(max(Af/B0, l_col+2*OUTER+0.4))
    else:  # edge_y
        L0 = rndup(max(math.sqrt(Af*0.9), l_col+0.5))
        B0 = rndup(max(Af/L0, b_col+2*OUTER+0.4))

    L, B = L0, B0
    D = 0.300

    for _ in range(120):
        Sw   = footing_sw(L, B, D)
        Ptot = P1 + Sw
        # strap: pad bears uniformly — grow until q ≤ SBC
        q_avg = Ptot/(L*B)
        while q_avg > SBC+1e-4:
            if pos == 'edge_x': B = round(B+0.025,3)
            elif pos == 'edge_y': L = round(L+0.025,3)
            else: L=round(L+0.025,3); B=round(B+0.025,3)
            Sw=footing_sw(L,B,D); Ptot=P1+Sw; q_avg=Ptot/(L*B)

        d = D - COV_F - BAR_F/2
        qu = LF * q_avg

        # Punching perimeter (reduced IS 456 Cl 31.6.2)
        betaC = min(b_col,l_col)/max(b_col,l_col)
        ks    = min(1.0, 0.5+betaC)
        tau_p_all = ks*0.25*math.sqrt(FCK)*1000  # kN/m²
        if pos=='corner':   per = (l_col+d)+(b_col+d)
        elif pos=='edge_x': per = (l_col+2*d)+2*(b_col+d)
        else:               per = 2*(l_col+d)+(b_col+2*d)
        Vp   = qu*max(0, L*B-min(l_col+d,L)*min(b_col+d,B))
        tv_p = Vp/(per*d) if per*d>0 else 1e9
        pun_ok = tv_p <= tau_p_all

        # Cantilevers
        if pos=='corner':
            cx = L - l_col/2 - OUTER; cy = B - b_col/2 - OUTER
        elif pos=='edge_x':
            cx = L - l_col/2 - OUTER; cy = (B-b_col)/2
        else:
            cx = (L-l_col)/2;         cy = B - b_col/2 - OUTER

        # Flexure steel
        Mux = qu*B*cx**2/2; Muy = qu*L*cy**2/2
        Ax  = max(ast(Mux,B,d), PT_MIN_F/100*B*1000*D*1000)
        Ay  = max(ast(Muy,L,d), PT_MIN_F/100*L*1000*D*1000)
        ptx = Ax/(B*1000*d*1000)*100; pty = Ay/(L*1000*d*1000)*100

        # One-way shear
        V1x = qu*B*max(0,cx-d); V1y = qu*L*max(0,cy-d)
        tv1x = V1x/(B*d); tv1y = V1y/(L*d)
        ok1w = tv1x<=tau_c(ptx)*1000 and tv1y<=tau_c(pty)*1000

        if pun_ok and ok1w: break
        D = round(D+0.025, 3)
        if D > 2.0: break

    D = rndup(D)
    d = D - COV_F - BAR_F/2
    Sw = footing_sw(L,B,D); Ptot=P1+Sw; q_avg=Ptot/(L*B); qu=LF*q_avg

    if pos=='corner':   cx=L-l_col/2-OUTER; cy=B-b_col/2-OUTER
    elif pos=='edge_x': cx=L-l_col/2-OUTER; cy=(B-b_col)/2
    else:               cx=(L-l_col)/2;     cy=B-b_col/2-OUTER

    Mux=qu*B*cx**2/2; Muy=qu*L*cy**2/2
    Ax=max(ast(Mux,B,d),PT_MIN_F/100*B*1000*D*1000)
    Ay=max(ast(Muy,L,d),PT_MIN_F/100*L*1000*D*1000)
    nx,Ax_p,spx=bars16(Ax,B); ny,Ay_p,spy=bars16(Ay,L)
    ptx=Ax_p/(B*1000*d*1000)*100; pty=Ay_p/(L*1000*d*1000)*100

    # One-way shear final
    V1x=qu*B*max(0,cx-d); V1y=qu*L*max(0,cy-d)
    tv1x=V1x/(B*d); tv1y=V1y/(L*d)
    tc1x=tau_c(ptx)*1000; tc1y=tau_c(pty)*1000

    # Punching final
    betaC=min(b_col,l_col)/max(b_col,l_col); ks=min(1.0,0.5+betaC)
    tau_p_all=ks*0.25*math.sqrt(FCK)*1000
    if pos=='corner':   per=(l_col+d)+(b_col+d)
    elif pos=='edge_x': per=(l_col+2*d)+2*(b_col+d)
    else:               per=2*(l_col+d)+(b_col+2*d)
    Vp=qu*max(0,L*B-min(l_col+d,L)*min(b_col+d,B))
    tv_p=Vp/(per*d); pun_ok=tv_p<=tau_p_all

    # Bearing IS 456 Cl 34.4
    A1=min((l_col+4*D)*(b_col+4*D),L*B); A2=l_col*b_col
    brat=min(2.0,math.sqrt(A1/A2))
    brg_act=P1*LF/A2; brg_all=0.45*FCK*brat*1000
    brg_ok=brg_act<=brg_all

    # Development length T16 + L-hook credit
    Ld   = (BAR_F*1000*0.87*FY)/(4*TAU_T)
    hook = 8*BAR_F*1000
    avx  = cx*1000-COV_F*1000+hook; avy = cy*1000-COV_F*1000+hook
    bk_ok= avx>=Ld and avy>=Ld

    Mulim_x=R_COEF*B*1000*(d*1000)**2/1e6
    Mulim_y=R_COEF*L*1000*(d*1000)**2/1e6
    mr_ok=Mux<=Mulim_x and Muy<=Mulim_y

    sbc_ok=q_avg<=SBC+1e-4
    all_ok=sbc_ok and pun_ok and tv1x<=tc1x and tv1y<=tc1y and brg_ok and bk_ok and mr_ok

    # Strap data
    e_strap = max(cx - (L-l_col/2-OUTER-l_col/2), 0) if pos!='edge_y' else \
              max(cy - (B-b_col/2-OUTER-b_col/2), 0)
    Mu_strap = P1 * max(cx-(L-l_col/2-OUTER),0) + (WMy if 'x' in pos else WMx)

    return dict(
        fg_id=fg_id, cols=cols_str, pos=pos, grp=grp,
        col_b=b_col, col_l=l_col, P1=P1, WMx=WMx, WMy=WMy,
        L=L, B=B, D=D, d=d, Ptot=round(Ptot,1),
        q_avg=round(q_avg,2), qu=round(qu,2),
        cx=cx, cy=cy, Mux=round(Mux,2), Muy=round(Muy,2),
        Mulim_x=round(Mulim_x,2), Mulim_y=round(Mulim_y,2), mr_ok=mr_ok,
        nx=nx, spx=round(spx,0), Ax_p=round(Ax_p,0),
        ny=ny, spy=round(spy,0), Ay_p=round(Ay_p,0),
        ptx=round(ptx,3), pty=round(pty,3),
        V1x=round(V1x,2), tv1x=round(tv1x,1), tc1x=round(tc1x,1),
        V1y=round(V1y,2), tv1y=round(tv1y,1), tc1y=round(tc1y,1),
        ok1wx=tv1x<=tc1x, ok1wy=tv1y<=tc1y,
        per=round(per,3), Vp=round(Vp,2), tv_p=round(tv_p,1),
        tau_p_all=round(tau_p_all,1), pun_ok=pun_ok,
        A1=round(A1,4), brat=round(brat,3),
        brg_act=round(brg_act,0), brg_all=round(brg_all,0), brg_ok=brg_ok,
        Ld=round(Ld,0), avx=round(avx,0), avy=round(avy,0), bk_ok=bk_ok,
        sbc_ok=sbc_ok, all_ok=all_ok,
        Mu_strap=round(abs(Mu_strap),1),
    )

def ast(Mu_kNm, b_m, d_m):
    if Mu_kNm<=0: return 0.0
    b=b_m*1000; d=d_m*1000; Mu=Mu_kNm*1e6
    disc=1-(4.6*Mu)/(FCK*b*d*d)
    if disc<0: return 1e9
    return 0.5*(FCK/FY)*(1-math.sqrt(disc))*b*d

def bars16(Ast_mm2, width_m):
    a16=math.pi*BAR_F**2/4*1e6  # 201.1 mm²
    n=max(2,math.ceil(Ast_mm2/a16))
    avail=(width_m-2*COV_F)*1000
    n_spc=2+math.ceil(avail/200)
    n=max(n,n_spc)
    spc=avail/(n-1) if n>1 else avail
    return n, n*a16, min(200.0,spc)

# ── Run all groups ────────────────────────────────────────────────────────────
results = []
for fg_id, cols_str, col_b, col_l, P1, WMx, WMy, pos, grp in FOOTING_DATA:
    r = design_footing(fg_id, cols_str, col_b, col_l, P1, WMx, WMy, pos, grp)
    results.append(r)

# ── Design columns ────────────────────────────────────────────────────────────
col_results = {}
for grp_id, rc in RAT_COL.items():
    b, l = rc['b'], rc['l']
    gf = design_col(b, l, rc['Pu_GF'])
    ff = design_col(b, l, rc['Pu_FF'])
    # enforce GF ≥ FF
    if ff['n'] > gf['n']:
        gf['n']=ff['n']; gf['Asc_prov']=ff['Asc_prov']
        gf['pt']=round(ff['Asc_prov']/(b*l)*100,2)
        Ac=b*l-ff['Asc_prov']
        gf['cap']=round((0.4*FCK*Ac+0.67*FY*ff['Asc_prov'])/1000,1)
    col_results[grp_id] = dict(grp=grp_id, b=b, l=l,
                               cols=rc['cols'], note=rc['note'],
                               GF=gf, FF=ff)

# ── HTML generation ───────────────────────────────────────────────────────────
CSS = """
body{font-family:Verdana,Arial,sans-serif;font-size:11px;margin:16px;max-width:1100px}
h1{font-size:14px;font-weight:bold;color:#000;margin:4px 0}
h2{font-size:11px;font-weight:bold;background:#ddd;padding:3px 6px;margin:8px 0 3px}
table{border-collapse:collapse;width:100%;margin:3px 0}
td,th{border:1px solid #999;padding:3px 6px;font-size:10px;vertical-align:top}
th{background:#333;color:#fff;font-size:10px}
tr:nth-child(even) td{background:#f5f5f5}
.ok{color:#006600;font-weight:bold} .fail{color:#cc0000;font-weight:bold}
.note{font-size:9px;color:#555;margin:2px 0}
.res{border:2px solid #333;padding:6px 10px;margin:6px 0;background:#fafafa}
.corr{background:#fff9c4;border:2px solid #cc8800;padding:4px 8px;font-size:10px;margin:4px 0}
"""
def ck(v): return '<span class="ok">PASS</span>' if v else '<span class="fail">FAIL</span>'

POS_LABEL = {'corner':'CORNER (2 boundary sides)',
             'edge_x':'EDGE (X-side boundary)',
             'edge_y':'EDGE (Y-side boundary)'}

def footing_html(r, cd):
    gf=cd['GF']; ff=cd['FF']
    all_ok=r['all_ok']
    pos_lbl=POS_LABEL[r['pos']]
    corr = ''
    if r['grp']=='B':
        corr = ('<div class="corr"><b>CORRECTION:</b> C2 is an EDGE-Y column '
                '(front perimeter, mid-span) — NOT an interior column. '
                'Previous designs incorrectly treated this as concentric. '
                'All 10 columns in RAJAT VILLA are on the perimeter.</div>')
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>{r['fg_id']} — {STAMP}</title><style>{CSS}</style></head><body>
<h1>RAJAT VILLA — {r['fg_id']} | Group {r['grp']} | {pos_lbl}</h1>
<p class="note">IS 456:2000 | IS 1904:2021 | M25/Fe415 | SBC=300 kN/m² gross |
Df=1800 mm | Generated: {STAMP[:8][:4]}-{STAMP[4:6]}-{STAMP[6:8]} {STAMP[9:11]}:{STAMP[11:]}</p>
{corr}
<div class="res">
<b>FOOTING:</b> {r['L']*1000:.0f}×{r['B']*1000:.0f}×{r['D']*1000:.0f} mm |
T16 inward: {r['nx']} nos @ {r['spx']:.0f} mm c/c |
T16 across: {r['ny']} nos @ {r['spy']:.0f} mm c/c |
q={r['q_avg']:.1f}/{SBC:.0f} kN/m² | <b>{'ALL PASS' if all_ok else 'REVIEW'}</b><br>
<b>COLUMN GF:</b> {cd['b']}×{cd['l']} mm | {gf['n']}–T{gf['dia']} ({gf['pt']:.2f}%) |
Ties {gf['ties']} | Cap={gf['cap']:.0f} kN &gt; Pu={r['P1']*LF:.0f} kN &nbsp;{ck(gf['cap']>=r['P1']*LF)}<br>
<b>COLUMN FF:</b> {cd['b']}×{cd['l']} mm | {ff['n']}–T{ff['dia']} ({ff['pt']:.2f}%) |
Ties {ff['ties']} | Cap={ff['cap']:.0f} kN
</div>

<h2>1. Loads — {r['cols']}</h2>
<table><tr><th>P1 service (kN)</th><th>Pu=1.5P1 (kN)</th><th>WMx (kN·m)</th>
<th>WMy (kN·m)</th><th>Self weight (kN)</th><th>Ptot (kN)</th></tr>
<tr><td>{r['P1']:.1f}</td><td>{r['P1']*LF:.1f}</td>
<td>{r['WMx']:.3f}</td><td>{r['WMy']:.3f}</td>
<td>{r['Ptot']-r['P1']:.1f}</td><td>{r['Ptot']:.1f}</td></tr></table>

<h2>2. Footing plan — Strap arrangement (pad bears uniformly)</h2>
<table><tr><th>L (mm)</th><th>B (mm)</th><th>D (mm)</th><th>d_eff (mm)</th>
<th>Boundary type</th><th>Overhang on boundary</th>
<th>Inward cant X (mm)</th><th>Inward cant Y (mm)</th></tr>
<tr><td><b>{r['L']*1000:.0f}</b></td><td><b>{r['B']*1000:.0f}</b></td>
<td><b>{r['D']*1000:.0f}</b></td><td>{r['d']*1000:.0f}</td>
<td>{pos_lbl}</td><td>{50:.0f} mm (cover only — col face on boundary)</td>
<td>{r['cx']*1000:.0f}</td><td>{r['cy']*1000:.0f}</td></tr></table>

<h2>3. Bearing — IS 1904:2021 Cl 15 & 18</h2>
<table><tr><th>q avg (kN/m²)</th><th>SBC gross</th><th>Contact</th><th>Status</th></tr>
<tr><td>{r['q_avg']:.2f}</td><td>{SBC:.0f}</td><td>100% (strap pad)</td>
<td>{ck(r['sbc_ok'])}</td></tr></table>

<h2>4. Punching shear — IS 456 Cl 31.6 ({r['pos'].replace('_','-')} reduced perimeter)</h2>
<table><tr><th>ks</th><th>τc,allow (kN/m²)</th><th>Perimeter b₀ (m)</th>
<th>Vp (kN)</th><th>τv (kN/m²)</th><th>Status</th></tr>
<tr><td>{min(1.0,0.5+min(r['col_b'],r['col_l'])/max(r['col_b'],r['col_l'])):.3f}</td>
<td>{r['tau_p_all']:.1f}</td><td>{r['per']:.3f}</td>
<td>{r['Vp']:.1f}</td><td>{r['tv_p']:.1f}</td><td>{ck(r['pun_ok'])}</td></tr></table>

<h2>5. Flexure — IS 456 Cl 34.2.3 & Annex G-1.1 (qu={r['qu']:.2f} kN/m²)</h2>
<table><tr><th>Direction</th><th>Mu (kN·m)</th><th>Mu,lim (kN·m)</th>
<th>Ast req (mm²)</th><th>Provide T16</th><th>Ast prov (mm²)</th><th>Status</th></tr>
<tr><td>Inward (over B={r['B']*1000:.0f}mm)</td>
<td>{r['Mux']:.2f}</td><td>{r['Mulim_x']:.2f}</td>
<td>calc</td><td><b>{r['nx']} nos @ {r['spx']:.0f} mm</b></td>
<td>{r['Ax_p']:.0f}</td><td>{ck(r['mr_ok'])}</td></tr>
<tr><td>Across (over L={r['L']*1000:.0f}mm)</td>
<td>{r['Muy']:.2f}</td><td>{r['Mulim_y']:.2f}</td>
<td>calc</td><td><b>{r['ny']} nos @ {r['spy']:.0f} mm</b></td>
<td>{r['Ay_p']:.0f}</td><td>{ck(r['mr_ok'])}</td></tr></table>

<h2>6. One-way shear — IS 456 Cl 33.2.4</h2>
<table><tr><th>Direction</th><th>V (kN)</th><th>τv (kN/m²)</th>
<th>τc (kN/m²)</th><th>Status</th></tr>
<tr><td>Inward (along L)</td><td>{r['V1x']:.1f}</td>
<td>{r['tv1x']:.1f}</td><td>{r['tc1x']:.1f}</td><td>{ck(r['ok1wx'])}</td></tr>
<tr><td>Across (along B)</td><td>{r['V1y']:.1f}</td>
<td>{r['tv1y']:.1f}</td><td>{r['tc1y']:.1f}</td><td>{ck(r['ok1wy'])}</td></tr></table>

<h2>7. Bearing at column base (IS 456 Cl 34.4) & Development length (Cl 26.2.1)</h2>
<table><tr><th>√(A1/A2)</th><th>Brg act (kN/m²)</th><th>Brg allow</th><th>Status</th>
<th>Ld T16 (mm)</th><th>Avail inward</th><th>Avail across</th><th>Bond status</th></tr>
<tr><td>{r['brat']:.3f}</td><td>{r['brg_act']:.0f}</td><td>{r['brg_all']:.0f}</td>
<td>{ck(r['brg_ok'])}</td>
<td>{r['Ld']:.0f}</td><td>{r['avx']:.0f} mm</td><td>{r['avy']:.0f} mm</td>
<td>{ck(r['bk_ok'])}</td></tr></table>

<h2>8. Column design — IS 456 Cl 39.3 (rationalised section)</h2>
<p class="note">Section b×l = {cd['b']}×{cd['l']} mm | {cd['note']}</p>
<table><tr><th>Floor</th><th>Pu (kN)</th><th>Ag (mm²)</th>
<th>Asc req (mm²)</th><th>Bars provided</th><th>Asc prov (mm²)</th>
<th>pt (%)</th><th>Pu cap (kN)</th><th>Ties</th><th>Consistency</th></tr>
<tr><td><b>GF</b></td><td>{r['P1']*LF:.0f}</td><td>{cd['b']*cd['l']:,}</td>
<td>{gf['Asc_req']:.0f}</td><td><b>{gf['n']}–T{gf['dia']}</b></td>
<td>{gf['Asc_prov']:.0f}</td><td>{gf['pt']:.2f}</td>
<td>{gf['cap']:.0f}</td><td>{gf['ties']}</td>
<td>{ck(gf['n']>=ff['n'])} GF≥FF</td></tr>
<tr><td><b>FF</b></td><td>{r['P1']*LF*0.6:.0f}</td><td>{cd['b']*cd['l']:,}</td>
<td>{ff['Asc_req']:.0f}</td><td><b>{ff['n']}–T{ff['dia']}</b></td>
<td>{ff['Asc_prov']:.0f}</td><td>{ff['pt']:.2f}</td>
<td>{ff['cap']:.0f}</td><td>{ff['ties']}</td><td>—</td></tr></table>

<h2>9. Strap / grade beam note</h2>
<p class="note">Estimated Mu_strap ≈ {r['Mu_strap']:.0f} kN·m.
Strap carries out-of-balance moment from boundary column to adjacent column.
Section and bar schedule to be designed separately per STRUDS strap schedule.
Strap must NOT bear on soil — provide 100 mm void below soffit (fieldReady rule).</p>

<p class="note" style="margin-top:8px">
IS 456:2000 Cl 22, 26.2, 26.5, 31.6, 34.1–34.3, 40, Table 19, Annex G |
IS 1904:2021 Cl 15 & 18 | NOT a construction document — engineer sign-off required.
</p></body></html>"""

# ── Summary HTML ──────────────────────────────────────────────────────────────
def summary_row(r, cd):
    gf=cd['GF']; ff=cd['FF']
    s='ALL PASS' if r['all_ok'] else 'REVIEW'
    c='green' if r['all_ok'] else 'red'
    corr=' ✓CORRECTED' if r['grp']=='B' else ''
    return (f"<tr><td><a href='{r['fg_id']}_{STAMP}.html'>{r['fg_id']}</a></td>"
            f"<td>Grp {r['grp']}{corr}</td>"
            f"<td>{r['cols']}</td>"
            f"<td>{POS_LABEL[r['pos']]}</td>"
            f"<td><b>{r['L']*1000:.0f}×{r['B']*1000:.0f}×{r['D']*1000:.0f}</b></td>"
            f"<td>{r['q_avg']:.1f}</td>"
            f"<td>T16–{r['nx']}@{r['spx']:.0f} / T16–{r['ny']}@{r['spy']:.0f}</td>"
            f"<td>{cd['b']}×{cd['l']}</td>"
            f"<td>GF:{gf['n']}–T{gf['dia']}({gf['pt']:.2f}%)</td>"
            f"<td>FF:{ff['n']}–T{ff['dia']}({ff['pt']:.2f}%)</td>"
            f"<td style='color:{c};font-weight:bold'>{s}</td></tr>")

# STRUDS column schedule table
def struds_col_table():
    rows=''
    for cid, floors in sorted(STRUDS_COLS.items()):
        for fl,b,l,bars in floors:
            rows+=f"<tr><td>{cid}</td><td>{fl}</td><td>{b}×{l}</td><td>{bars}</td></tr>"
    return rows

summ = f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>RAJAT VILLA Corrected Summary {STAMP}</title>
<style>{CSS}
.layout{{font-family:monospace;font-size:11px;background:#f0f0f0;padding:12px;
         border:1px solid #999;white-space:pre;display:inline-block;line-height:1.6}}
.corr{{background:#fff9c4;border:2px solid #cc8800;padding:6px 10px;margin:8px 0}}
</style></head><body>
<h1>RAJAT VILLA — Corrected Perimeter-Frame Design Summary</h1>
<p class="note">IS 456:2000 | M25/Fe415 | SBC=300 kN/m² gross | Date: {STAMP}</p>

<div class="corr">
<b>LAYOUT CORRECTION applied in this run:</b><br>
Previous outputs placed C2 as an INTERIOR column. This was wrong.<br>
RAJAT VILLA is a <b>perimeter frame</b> — ALL 10 columns are on the building boundary.<br>
C2 (front edge, mid-span) = <b>EDGE-Y</b> (boundary on front face, free on 3 sides).<br>
FG2 footing is now designed as an eccentric strap footing, NOT a concentric pad.
</div>

<h2>Actual Column Grid Layout</h2>
<div class="layout">
  FRONT (Y-boundary)
  ┌────────────────────────────────────────────┐
  │  C1 (corner)   C2 (edge-Y)   C3 (corner)  │  ← FGA, FGB, FGA
  │                                            │
  │  C4 (edge-X)                 C5 (edge-X)  │  ← FGC,       FGC
  │                                            │
  │  C6 (edge-X)                 C7 (edge-X)  │  ← FGC,       FGC
  │                                            │
  │  C8 (corner)   C9 (edge-Y)  C10 (corner)  │  ← FGD, FGE, FGD
  └────────────────────────────────────────────┘
  REAR  (Y-boundary)

  X-bays: 3.810 m × 2 = 7.620 m
  Y-bays: 4.060 m × 3 = 12.180 m
  Total columns: 10 — ALL ON PERIMETER
</div>

<h2>Footing + Column Design Results</h2>
<table>
<tr><th>Footing</th><th>Group</th><th>Columns</th><th>Position</th>
<th>L×B×D (mm)</th><th>q (kPa)</th><th>T16 bars (inward/across)</th>
<th>Col section</th><th>GF steel</th><th>FF steel</th><th>Status</th></tr>
{''.join(summary_row(r,col_results[r['grp']]) for r in results)}
</table>
<p class="note" style="margin-top:6px">
SBC=300 kN/m² gross confirmed by user. M25/Fe415. T16 footing bars. Df=1800mm.
Strap arrangement for all boundary footings — pad bears uniformly.
GF bar count ≥ FF bar count enforced. All sections rationalised (b:230|300, d:300|450|525|600 mm).
</p>

<h2>STRUDS Column Schedule (from RAJATFCSH.html — 4 floors)</h2>
<table>
<tr><th>Column</th><th>Floor</th><th>Section b×l (mm)</th><th>STRUDS bars</th></tr>
{struds_col_table()}
</table>
<p class="note">STRUDS design for reference. Rationalised sections in this design may differ — engineer to reconcile.</p>

<h2>Key corrections vs previous outputs</h2>
<table>
<tr><th>Item</th><th>Previous (wrong)</th><th>Corrected (this run)</th></tr>
<tr><td>C2 / FG2 position</td><td>Interior — concentric pad</td>
    <td><b>Edge-Y (front boundary) — strap footing</b></td></tr>
<tr><td>Column grid</td><td>3×4 with C2 interior</td>
    <td><b>Perimeter frame — all 10 on boundary</b></td></tr>
<tr><td>FGB footing</td><td>2200×1900 concentric, q=213 kPa (failing)</td>
    <td><b>See FGB_{STAMP}.html — edge-Y strap design</b></td></tr>
<tr><td>Output file names</td><td>Fixed names — no date stamp</td>
    <td><b>All files carry {STAMP} — unambiguous</b></td></tr>
<tr><td>SBC</td><td>250 kN/m² (net — open item)</td>
    <td><b>300 kN/m² gross (user confirmed)</b></td></tr>
<tr><td>Concrete</td><td>M20 (STRUDS default)</td>
    <td><b>M25 (fieldReady / user upgraded)</b></td></tr>
</table>
</body></html>"""

# ── Write files ───────────────────────────────────────────────────────────────
for r in results:
    fn = OUT_DIR / f"{r['fg_id']}_{STAMP}.html"
    fn.write_text(footing_html(r, col_results[r['grp']]), encoding='utf-8')

summ_path = OUT_DIR / f"RAJAT_VILLA_SUMMARY_{STAMP}.html"
summ_path.write_text(summ, encoding='utf-8')

# ── Console output ────────────────────────────────────────────────────────────
print(f"\nRAJAT VILLA Corrected Design — {STAMP}")
print(f"{'='*78}")
hdr=(f"{'FG':5} {'Grp':4} {'POS':8} {'L*B*D mm':22} "
     f"{'q kPa':7} {'Col b*l':9} {'GF bars':13} {'FF bars':13} STATUS")
print(hdr); print('-'*len(hdr))
for r in results:
    cd=col_results[r['grp']]; gf=cd['GF']; ff=cd['FF']
    print(f"{r['fg_id']:5} {r['grp']:4} {r['pos']:8} "
          f"{r['L']*1000:.0f}x{r['B']*1000:.0f}x{r['D']*1000:.0f}{'':4} "
          f"{r['q_avg']:6.1f}  {cd['b']}x{cd['l']:4} "
          f"{gf['n']}T{gf['dia']}({gf['pt']:.2f}%){'':3} "
          f"{ff['n']}T{ff['dia']}({ff['pt']:.2f}%){'':3} "
          f"{'OK' if r['all_ok'] else 'REVIEW'}")

print(f"\nFiles written ({STAMP}):")
for r in results:
    print(f"  {r['fg_id']}_{STAMP}.html")
print(f"  RAJAT_VILLA_SUMMARY_{STAMP}.html")
print(f"\nAll in: {OUT_DIR}")
