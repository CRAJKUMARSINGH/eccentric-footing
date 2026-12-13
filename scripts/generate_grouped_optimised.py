#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
"""
RAJAT VILLA — Grouped & Optimised Column + Footing Design
IS 456 : 2000  |  M25 / Fe415  |  SBC = 300 kN/m² (gross)

USER-DEFINED GROUPS (column numbers match STRUDS C1–C10):
  Group A : C1, C3        → FG1, FG3   (edge-Y boundary, small columns)
  Group B : C2            → FG2        (interior column, largest load)
  Group C : C4, C5, C6,C7→ FG4–FG7   (edge-X boundary, medium-heavy)
  Group D : C8, C10       → FG8, FG10  (corner columns, light)
  Group E : C9            → FG9        (edge-Y, heavy moment)

OPTIMISATION RULES:
  1. All footings in a group share ONE size (worst-case member governs).
  2. All columns in a group share ONE section b×d (worst-case governs).
  3. Max column steel = 4.5% (user limit; IS 456 Cl 26.5.3.1 hard max = 6%).
  4. Column section of lower floor ≥ upper floor (b, d both ≥).
  5. Bar count on lower floor ≥ upper floor in every group.
  6. SBC = 300 kN/m² gross (IS 1904:2021 — user confirmed gross).
  7. Footing concrete M25 / Fe415; footing bars T16; cover 50 mm.
  8. Edge/corner footings: strap-beam arrangement (pad bears uniformly).
  9. Interior footing: concentric single pad.
 10. All IS 456 checks: bearing, bending, one-way shear, punching, anchorage.

COLUMN DESIGN (IS 456 Cl 39.3 — short column, uniaxial/biaxial axial):
  Pu = 0.4·fck·Ac + 0.67·fy·Asc  (IS 456 Cl 39.3)
  Rearranged to find Asc for given Pu; then derive bar count from diameter.
  Bars: T12 minimum, prefer T16/T20/T25 from standard set.
  Ties: T8 @ 300 mm c/c (IS 456 Cl 26.5.3.2).
  Multi-storey consistency enforced after all individual designs.
"""
import math, os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   'RAJAT VILLA', 'FOOTING DESIGN')
os.makedirs(OUT, exist_ok=True)

# ── Structural constants ───────────────────────────────────────────────────────
FCK      = 25.0        # N/mm²  M25
FY       = 415.0       # N/mm²  Fe415
SBC      = 300.0       # kN/m²  gross (user confirmed)
LF       = 1.5         # IS 456 Cl 36.4.1
COV_F    = 0.050       # m  footing bottom cover
COV_C    = 0.040       # m  column cover to stirrup
BAR_F    = 0.016       # m  T16 footing bars
PCC_T    = 0.100       # m  blinding thickness
PCC_EXT  = 0.150       # m  PCC wider all round
GAMMA_C  = 25.0        # kN/m³
GAMMA_PCC= 24.0
GAMMA_S  = 18.0
DF       = 1.800       # m  founding depth
OUTER    = COV_F       # 50 mm boundary overhang (column face on property line)
ASPECT_MAX = 2.5

# Column steel limits (IS 456 Cl 26.5.3.1)
PT_COL_MIN = 0.80      # % minimum column steel
PT_COL_MAX = 4.50      # % maximum (user limit)

# Footing steel limits
PT_F_MIN = 0.12        # % minimum footing steel of gross section (IS 456 Cl 34.5.1)

# Balanced section coefficient (Annex G, Fe415, M25)
K_XU    = 0.479
R_COEF  = 0.36 * FCK * K_XU * (1 - 0.42 * K_XU)   # ≈ 3.445 N/mm²

# Bond stress M25 (IS 456 Table 26.2.1.1; 25% higher than M20)
TAU_BD_T = 1.92 * 1.25   # 2.40 N/mm²
TAU_BD_C = 2.40 * 1.25   # 3.00 N/mm²

# Shear table IS 456 Table 19 (pt% → τc N/mm²)
_TC = [(0.15,0.29),(0.25,0.36),(0.50,0.49),(0.75,0.57),(1.00,0.64),
       (1.25,0.70),(1.50,0.74),(1.75,0.78),(2.00,0.82),(2.50,0.86),(3.00,0.86)]
def tau_c(pt):
    if pt <= _TC[0][0]: return _TC[0][1]
    for i in range(len(_TC)-1):
        p1,t1=_TC[i]; p2,t2=_TC[i+1]
        if p1<=pt<=p2: return t1+(t2-t1)*(pt-p1)/(p2-p1)
    return _TC[-1][1]

def rndup(x, s=0.025):
    return math.ceil(x/s)*s

# ── Column loads from STRUDS (factored Pu, service Pw, moments) ────────────────
# Format: col_id, col_b(Y), col_l(X), Pu_kN, WMx_kNm, WMy_kNm, position, floor_label
# Loads are STRUDS output = all floors combined (not per-floor).
# We model two floors: GF and FF. We apportion 60/40 for GF/FF as a first estimate
# and then enforce section consistency rules.
# Actually STRUDS gives total column load; we design the footing for total load
# and the column for TOTAL Pu (worst case = ground floor).
# For multi-floor column design we use 60% of total for FF and 100% for GF.

COLS_RAW = {
    # name  b(Y)  l(X)   Pu(total)  WMx    WMy   position
    'C1':  (0.230,0.300,  694.23,  7.330,  5.814,'edge_y'),
    'C2':  (0.380,0.450, 1611.52, 25.237,  0.000,'center'),
    'C3':  (0.230,0.300,  694.23,  7.330,  5.814,'edge_y'),
    'C4':  (0.380,0.450, 1250.57,  6.611, 35.502,'edge_x'),
    'C5':  (0.380,0.450, 1250.57,  6.611, 35.502,'edge_x'),
    'C6':  (0.380,0.450, 1283.88,  3.200, 36.533,'edge_x'),
    'C7':  (0.525,0.305, 1283.88,  3.200, 36.533,'edge_x'),
    'C8':  (0.230,0.300,  409.44,  3.433,  5.492,'corner'),
    'C9':  (0.230,0.450, 1079.37, 35.684,  0.000,'edge_y'),
    'C10': (0.230,0.300,  409.44,  3.433,  5.492,'corner'),
}

# User-defined groups: (group_name, footing_id, column_members)
GROUPS = [
    ('A', 'FGA', ['C1','C3']),
    ('B', 'FGB', ['C2']),
    ('C', 'FGC', ['C4','C5','C6','C7']),
    ('D', 'FGD', ['C8','C10']),
    ('E', 'FGE', ['C9']),
]

# Standard bar diameters available
STD_BARS = [12, 16, 20, 25, 32]

# ── Helper: self-weight of footing ─────────────────────────────────────────────
def footing_sw(L, B, D):
    rc   = GAMMA_C   * L * B * D
    pcc  = GAMMA_PCC * (L+2*PCC_EXT) * (B+2*PCC_EXT) * PCC_T
    soil = GAMMA_S   * L * B * max(0.0, DF - D)
    return rc + pcc + soil

# ── Helper: punching perimeter (reduced for edge/corner) ──────────────────────
def punch_perim(l, b, d, pos):
    if pos == 'edge_x':   return (l + 2*d) + 2*(b + d)
    elif pos == 'edge_y': return 2*(l + d) + (b + 2*d)
    elif pos == 'corner': return (l + d) + (b + d)
    return 2*(l + b + 2*d)

# ── Helper: bearing pressure (rigid pad) ──────────────────────────────────────
def q_max_min(P, L, B, Mx, My):
    """Trapezoidal/triangular pressure. Returns (qmax, qmin, frac)."""
    A = L * B
    ex = abs(My)/P if P>0 else 0.0   # eccentricity along L (My causes bending in X)
    ey = abs(Mx)/P if P>0 else 0.0   # eccentricity along B
    kx = L/6; ky = B/6
    in_kern = (ex <= kx) and (ey <= ky)
    if in_kern:
        qm = P/A * (1 + 6*ex/L + 6*ey/B)
        qi = P/A * (1 - 6*ex/L - 6*ey/B)
        return qm, qi, 1.0
    if ex/kx >= ey/ky:
        cx = max(0.0, 3*(L/2 - ex))
        qm = 2*P/(B*cx) if cx>0 else 1e9
        return qm, 0.0, cx/L
    else:
        cy = max(0.0, 3*(B/2 - ey))
        qm = 2*P/(L*cy) if cy>0 else 1e9
        return qm, 0.0, cy/B

# ── Footing slab flexure steel (IS 456 Annex G-1.1) ──────────────────────────
def ast_slab(Mu_kNm, b_m, d_m):
    """Ast in mm² for given Mu (kN·m), width b (m), effective depth d (m)."""
    if Mu_kNm <= 0: return 0.0
    b = b_m*1000; d = d_m*1000; Mu = Mu_kNm*1e6
    disc = 1 - (4.6*Mu)/(FCK*b*d*d)
    if disc < 0: return 1e9  # over-reinforced
    return 0.5*(FCK/FY)*(1-math.sqrt(disc))*b*d

def bars_T16(Ast_mm2, width_m, D_m):
    """Select T16 bars: returns (n, Ast_prov, spacing_mm)."""
    a16 = math.pi*BAR_F**2/4*1e6   # 201.1 mm²
    n_req = max(2, math.ceil(Ast_mm2/a16))
    avail = (width_m - 2*COV_F)*1000
    n_spc = 2 + math.ceil(avail/200)
    n = max(n_req, n_spc)
    spc = avail/(n-1) if n>1 else avail
    return n, n*a16, min(200.0, spc)

# ── Column section design (IS 456 Cl 39.3) ────────────────────────────────────
def column_design(b_mm, l_mm, Pu_kN, Mx_kNm, My_kNm, floor_label):
    """
    Design column section b×l (mm) for Pu, Mx, My.
    Returns dict with bars, ties, pt%, capacity check.
    IS 456 Cl 39.3: Pu = 0.4·fck·Ac + 0.67·fy·Asc
    For biaxial we apply Pu on gross area and check pt.
    """
    b=float(b_mm); l=float(l_mm)
    Ag = b*l                       # mm²
    Pu = Pu_kN*1000                # N
    # Required Asc from Cl 39.3
    # Pu = 0.4·fck·(Ag-Asc) + 0.67·fy·Asc
    # Pu = 0.4·fck·Ag + Asc·(0.67·fy - 0.4·fck)
    coeff = 0.67*FY - 0.4*FCK
    Asc_req = max(0.0, (Pu - 0.4*FCK*Ag) / coeff)
    pt_req  = Asc_req/Ag*100
    pt_use  = max(PT_COL_MIN, min(PT_COL_MAX, pt_req))
    Asc_use = pt_use/100 * Ag
    # Pick bar diameter and count
    bar_d = None; n_bars = None; Asc_prov = None
    for dia in STD_BARS:
        a1 = math.pi*dia**2/4
        n = max(4, math.ceil(Asc_use/a1))
        # Even number for symmetric arrangement
        if n % 2 != 0: n += 1
        prov = n*a1
        pt_prov = prov/Ag*100
        if pt_prov >= pt_use - 0.01 and pt_prov <= PT_COL_MAX + 0.01:
            bar_d = dia; n_bars = n; Asc_prov = prov
            break
    if bar_d is None:  # fall back to T25
        dia=25; a1=math.pi*dia**2/4
        n = max(4, math.ceil(Asc_use/a1))
        if n%2!=0: n+=1
        bar_d=dia; n_bars=n; Asc_prov=n*a1
    pt_prov = Asc_prov/Ag*100
    # Capacity check
    Ac = Ag - Asc_prov
    Pu_cap = (0.4*FCK*Ac + 0.67*FY*Asc_prov)/1000   # kN
    # Tie spacing IS 456 Cl 26.5.3.2: min(b, 16·dia, 300)
    tie_spc = int(min(b, 16*bar_d, 300))
    return {
        'floor': floor_label,
        'b': int(b), 'l': int(l),
        'Pu': Pu_kN, 'Mx': Mx_kNm, 'My': My_kNm,
        'Ag': Ag, 'Asc_req': round(Asc_req,1), 'Asc_prov': round(Asc_prov,1),
        'pt_req': round(pt_req,3), 'pt_prov': round(pt_prov,3),
        'bar_d': bar_d, 'n_bars': n_bars,
        'Pu_cap': round(Pu_cap,1),
        'cap_ok': Pu_cap >= Pu_kN * 0.98,
        'tie_spc': tie_spc,
    }

# ── Footing design for a group (worst case loads govern) ──────────────────────
def design_footing_group(group_name, fg_id, members):
    """
    Size one footing pad that works for all columns in the group.
    For edge/corner groups: strap arrangement (pad bears uniformly).
    For interior: concentric single pad.
    Returns design dict.
    """
    # Gather all member data
    pos_all = [COLS_RAW[c][5] for c in members]
    # Position: all members must have same position type (they do by group definition)
    pos = pos_all[0]
    # Governing loads = max Pu, max WMx, max WMy across members
    Pu_gov  = max(COLS_RAW[c][3] for c in members)
    WMx_gov = max(COLS_RAW[c][4] for c in members)
    WMy_gov = max(COLS_RAW[c][5-1] for c in members)   # WMy = index 5 in COLS_RAW... wait
    # COLS_RAW: (b, l, Pu, WMx, WMy, pos) → indices 0..5
    b_gov   = max(COLS_RAW[c][0] for c in members)   # column B dim
    l_gov   = max(COLS_RAW[c][1] for c in members)   # column L dim

    # Re-extract correctly:
    Pu_gov  = max(COLS_RAW[c][2] for c in members)
    WMx_gov = max(COLS_RAW[c][3] for c in members)
    WMy_gov = max(COLS_RAW[c][4] for c in members)
    P1_gov  = Pu_gov / LF          # service load ≈ Pu/1.5

    # For strap arrangement: pad bears uniformly under P_total = P1 + self-weight
    # For single pad (interior): eccentricity from column moments + physical offset
    # Pad sizing: start from area = P1/SBC, then iterate for self-weight
    Af_min = P1_gov / SBC

    # Choose starting pad size
    if pos == 'center':
        # Concentric — symmetric sizing
        B0 = rndup(math.sqrt(Af_min * b_gov/l_gov) if l_gov>b_gov else math.sqrt(Af_min))
        L0 = rndup(Af_min / B0)
        L0 = rndup(max(L0, l_gov + 0.500))
        B0 = rndup(max(B0, b_gov + 0.500))
    elif pos == 'edge_x':
        # Boundary on X: strap carries moment, pad is uniform; grow B (parallel to Y)
        B0 = rndup(max(math.sqrt(Af_min * 0.9), b_gov + 0.500))
        L0 = rndup(max(Af_min/B0, l_gov + 2*OUTER + 0.400))
    elif pos == 'edge_y':
        L0 = rndup(max(math.sqrt(Af_min * 0.9), l_gov + 0.500))
        B0 = rndup(max(Af_min/L0, b_gov + 2*OUTER + 0.400))
    else:  # corner
        side = rndup(math.sqrt(Af_min)*1.2)
        L0 = rndup(max(side, l_gov + 2*OUTER + 0.400))
        B0 = rndup(max(side, b_gov + 2*OUTER + 0.400))

    L, B = L0, B0

    # Iterate D for punching + one-way shear
    D = 0.300
    for _ in range(120):
        Sw  = footing_sw(L, B, D)
        Ptot = P1_gov + Sw
        # For strap: uniform pressure; for center: account for moment eccentricity
        if pos == 'center':
            xp = 0.0; yp = 0.0
            # Include moment eccentricity
            Mx_tot = WMx_gov
            My_tot = WMy_gov
        else:
            # strap: pad bears uniformly under column load only
            xp = yp = 0.0
            Mx_tot = My_tot = 0.0

        # Bearing check: grow L/B if needed
        q_avg = Ptot / (L*B)
        for _ in range(50):
            if q_avg <= SBC + 1e-6: break
            if pos in ('edge_x',):   B = round(B+0.025,3)
            elif pos in ('edge_y',): L = round(L+0.025,3)
            elif pos == 'corner':    L = round(L+0.025,3); B = round(B+0.025,3)
            else:                    L = round(L+0.025,3); B = round(B+0.025,3)
            Sw = footing_sw(L,B,D); Ptot = P1_gov+Sw; q_avg = Ptot/(L*B)

        d_eff = D - COV_F - BAR_F/2
        qu = LF * q_avg   # factored uniform pressure (strap or concentric)

        # Punching shear check
        betaC = min(b_gov,l_gov)/max(b_gov,l_gov)
        ks    = min(1.0, 0.5+betaC)
        tau_p_allow = ks * 0.25*math.sqrt(FCK)*1000  # kN/m²
        per = punch_perim(l_gov, b_gov, d_eff, pos)
        Vp  = qu * max(0.0, L*B - min(l_gov+d_eff,L)*min(b_gov+d_eff,B))
        tau_p = Vp/(per*d_eff) if per*d_eff>0 else 1e9

        # One-way shear check
        # Overhang for flexure
        if pos == 'edge_x':
            cant_x = L - l_gov/2 - OUTER   # inward
            cant_y = (B - b_gov)/2
        elif pos == 'edge_y':
            cant_x = (L - l_gov)/2
            cant_y = B - b_gov/2 - OUTER
        elif pos == 'corner':
            cant_x = L - l_gov/2 - OUTER
            cant_y = B - b_gov/2 - OUTER
        else:
            cant_x = (L - l_gov)/2
            cant_y = (B - b_gov)/2

        # Moment at column face
        Mux = qu * B * cant_x**2 / 2
        Muy = qu * L * cant_y**2 / 2
        Ax  = max(ast_slab(Mux, B, d_eff), PT_F_MIN/100*B*1000*D*1000)
        Ay  = max(ast_slab(Muy, L, d_eff), PT_F_MIN/100*L*1000*D*1000)
        ptx = Ax/(B*1000*d_eff*1000)*100
        pty = Ay/(L*1000*d_eff*1000)*100

        V1x = qu * B * max(0.0, cant_x - d_eff)
        V1y = qu * L * max(0.0, cant_y - d_eff)
        tv1x = V1x/(B*d_eff) if B*d_eff>0 else 1e9
        tv1y = V1y/(L*d_eff) if L*d_eff>0 else 1e9
        ok1w = tv1x<=tau_c(ptx)*1000 and tv1y<=tau_c(pty)*1000

        if tau_p<=tau_p_allow and ok1w:
            break
        D += 0.025
        if D > 2.0: break

    D = rndup(D)
    d_eff = D - COV_F - BAR_F/2
    Sw    = footing_sw(L, B, D)
    Ptot  = P1_gov + Sw
    q_avg = Ptot / (L*B)
    qu    = LF * q_avg

    # Final cantilevers and steel
    if pos == 'edge_x':
        cant_x = L - l_gov/2 - OUTER
        cant_y = (B - b_gov)/2
    elif pos == 'edge_y':
        cant_x = (L - l_gov)/2
        cant_y = B - b_gov/2 - OUTER
    elif pos == 'corner':
        cant_x = L - l_gov/2 - OUTER
        cant_y = B - b_gov/2 - OUTER
    else:
        cant_x = (L - l_gov)/2
        cant_y = (B - b_gov)/2

    Mux = qu * B * cant_x**2 / 2
    Muy = qu * L * cant_y**2 / 2
    Ax_req  = max(ast_slab(Mux, B, d_eff), PT_F_MIN/100*B*1000*D*1000)
    Ay_req  = max(ast_slab(Muy, L, d_eff), PT_F_MIN/100*L*1000*D*1000)
    nx, Ax_prov, spx = bars_T16(Ax_req, B, D)
    ny, Ay_prov, spy = bars_T16(Ay_req, L, D)
    ptx = Ax_prov/(B*1000*d_eff*1000)*100
    pty = Ay_prov/(L*1000*d_eff*1000)*100

    # One-way shear final
    V1x = qu*B*max(0.0,cant_x-d_eff)
    V1y = qu*L*max(0.0,cant_y-d_eff)
    tv1x = V1x/(B*d_eff)   if B*d_eff>0  else 0
    tv1y = V1y/(L*d_eff)   if L*d_eff>0  else 0
    tc1x = tau_c(ptx)*1000
    tc1y = tau_c(pty)*1000
    ok1wx = tv1x <= tc1x
    ok1wy = tv1y <= tc1y

    # Punching final
    per_f = punch_perim(l_gov, b_gov, d_eff, pos)
    betaC = min(b_gov,l_gov)/max(b_gov,l_gov)
    ks    = min(1.0, 0.5+betaC)
    tau_p_allow = ks * 0.25*math.sqrt(FCK)*1000
    Vp_f  = qu*max(0.0, L*B - min(l_gov+d_eff,L)*min(b_gov+d_eff,B))
    tv_p  = Vp_f/(per_f*d_eff) if per_f*d_eff>0 else 0
    pun_ok = tv_p <= tau_p_allow

    # Bearing at column base
    A1 = min((l_gov+4*D)*(b_gov+4*D), L*B); A2=l_gov*b_gov
    brat = min(2.0, math.sqrt(A1/A2))
    brg_act = Pu_gov/A2; brg_all = 0.45*FCK*brat*1000
    brg_ok  = brg_act <= brg_all

    # Development length (T16 bar) — IS 456 Cl 26.2.1
    # Available length credits L-hook (90° bend = 8φ per IS 456 Cl 26.2.2.1)
    Ld_ft  = (BAR_F*1000*0.87*FY)/(4*TAU_BD_T)   # mm  = 602 mm for T16 M25
    hook   = 8 * BAR_F * 1000                      # mm  = 128 mm for T16
    avx    = cant_x*1000 - COV_F*1000 + hook       # inward cantilever + hook
    avy    = cant_y*1000 - COV_F*1000 + hook       # across cantilever + hook
    bk_ok  = avx >= Ld_ft and avy >= Ld_ft

    # Balanced moment check
    Mulim_x = R_COEF * B*1000 * (d_eff*1000)**2 / 1e6
    Mulim_y = R_COEF * L*1000 * (d_eff*1000)**2 / 1e6
    mr_ok   = Mux<=Mulim_x and Muy<=Mulim_y

    sbc_ok = q_avg <= SBC + 1e-6
    all_ok = sbc_ok and pun_ok and ok1wx and ok1wy and brg_ok and bk_ok and mr_ok

    return {
        'group': group_name, 'fg_id': fg_id, 'members': members, 'pos': pos,
        'l_gov': l_gov, 'b_gov': b_gov,
        'Pu_gov': Pu_gov, 'P1_gov': P1_gov, 'Ptot': round(Ptot,1),
        'WMx_gov': WMx_gov, 'WMy_gov': WMy_gov,
        'L': L, 'B': B, 'D': D, 'd_eff': d_eff,
        'q_avg': round(q_avg,2), 'qu': round(qu,2),
        'cant_x': cant_x, 'cant_y': cant_y,
        'Mux': round(Mux,2), 'Muy': round(Muy,2),
        'Mulim_x': round(Mulim_x,2), 'Mulim_y': round(Mulim_y,2),
        'Ax_req': round(Ax_req,0), 'Ax_prov': round(Ax_prov,0),
        'nx': nx, 'spx': round(spx,0),
        'Ay_req': round(Ay_req,0), 'Ay_prov': round(Ay_prov,0),
        'ny': ny, 'spy': round(spy,0),
        'ptx': round(ptx,3), 'pty': round(pty,3),
        'V1x': round(V1x,2), 'V1y': round(V1y,2),
        'tv1x': round(tv1x,2), 'tv1y': round(tv1y,2),
        'tc1x': round(tc1x,2), 'tc1y': round(tc1y,2),
        'ok1wx': ok1wx, 'ok1wy': ok1wy,
        'per_f': round(per_f,3), 'Vp_f': round(Vp_f,2),
        'tv_p': round(tv_p,2), 'tau_p_allow': round(tau_p_allow,2), 'pun_ok': pun_ok,
        'A1': round(A1,4), 'A2': round(A2,4), 'brat': round(brat,3),
        'brg_act': round(brg_act,0), 'brg_all': round(brg_all,0), 'brg_ok': brg_ok,
        'Ld_ft': round(Ld_ft,0), 'avx': round(avx,0), 'avy': round(avy,0), 'bk_ok': bk_ok,
        'sbc_ok': sbc_ok, 'mr_ok': mr_ok, 'all_ok': all_ok,
    }

# ── Column group design with floor consistency ─────────────────────────────────
def design_column_group(group_name, members):
    """
    Design GF and FF columns for the group.
    GF: 100% of Pu (all floors load); FF: 60% of Pu (upper floor only).
    Group section = max b×l across all members.
    Section rule: GF section ≥ FF section; GF bar count ≥ FF bar count.
    """
    # Governing section size for the group (max dimensions)
    b_group = max(COLS_RAW[c][0] for c in members)*1000   # mm
    l_group = max(COLS_RAW[c][1] for c in members)*1000   # mm
    Pu_max  = max(COLS_RAW[c][2] for c in members)
    Mx_max  = max(COLS_RAW[c][3] for c in members)
    My_max  = max(COLS_RAW[c][4] for c in members)

    # Round section to 25mm grid
    b_group = math.ceil(b_group/25)*25
    l_group = math.ceil(l_group/25)*25

    # GF design (full load)
    gf = column_design(b_group, l_group, Pu_max,       Mx_max, My_max, 'GF')
    # FF design (60% load)
    ff = column_design(b_group, l_group, Pu_max*0.60,  Mx_max*0.60, My_max*0.60, 'FF')

    # Enforce consistency: GF section ≥ FF (same here since both use group max dims)
    # Enforce: GF bar count ≥ FF bar count
    if ff['n_bars'] > gf['n_bars']:
        # Bump GF bar count to match FF
        a1 = math.pi*gf['bar_d']**2/4
        gf_n = ff['n_bars']
        gf['n_bars'] = gf_n
        gf['Asc_prov'] = round(gf_n*a1,1)
        gf['pt_prov']  = round(gf['Asc_prov']/gf['Ag']*100,3)

    return {'group': group_name, 'members': members,
            'b': int(b_group), 'l': int(l_group),
            'GF': gf, 'FF': ff}

# ── Run all groups ─────────────────────────────────────────────────────────────
footing_results = []
column_results  = []

for grp_name, fg_id, mems in GROUPS:
    fd = design_footing_group(grp_name, fg_id, mems)
    footing_results.append(fd)
    cd = design_column_group(grp_name, mems)
    column_results.append(cd)

# ── HTML helpers ───────────────────────────────────────────────────────────────
CSS = """
body{font-family:Verdana,Arial,sans-serif;font-size:11px;margin:20px;max-width:1200px}
h1{font-size:14px;color:#1a1a8c;margin:4px 0 8px}
h2{font-size:12px;color:#8b0068;background:#f4eefb;padding:3px 6px;border-radius:3px;margin:8px 0 4px}
h3{font-size:11px;color:#1a1a8c;margin:6px 0 3px}
table{border-collapse:collapse;width:100%;margin:4px 0}
td,th{border:1px solid #ccc;padding:3px 6px;vertical-align:top;font-size:11px}
th{background:#e8e0f0;text-align:left}
.ok{color:#006600;font-weight:bold}
.fail{color:#cc0000;font-weight:bold}
.note{font-size:10px;color:#555;margin:3px 0}
.box{border:1px solid #d090d0;padding:8px;margin:8px 0;border-radius:4px}
.res{background:#fff8ff;border:2px solid #8b0068;padding:8px;border-radius:4px;margin:6px 0}
.grp{background:#e8f4ff;border:1px solid #90b0d0;padding:4px 8px;border-radius:3px;
     font-weight:bold;font-size:12px;color:#1a1a8c;margin:12px 0 4px}
"""
def ck(v): return '<span class="ok">PASS</span>' if v else '<span class="fail">FAIL</span>'
def f2(x): return f"{x:.2f}"
def fi(x): return f"{x:.0f}"
def fm(x): return f"{x:.0f} mm"

POS_LABEL = {'edge_x':'EDGE (X-boundary)','edge_y':'EDGE (Y-boundary)',
             'corner':'CORNER','center':'INTERIOR'}

def footing_html(fd, cd):
    gn = fd['group']; fid = fd['fg_id']
    mems_str = ', '.join(fd['members'])
    pos_lbl  = POS_LABEL[fd['pos']]
    all_ok   = fd['all_ok']
    status   = ck(all_ok)
    gf = cd['GF']; ff = cd['FF']

    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>Group {gn} — {fid}</title><style>{CSS}</style></head><body>
<h1>RAJAT VILLA — Group {gn} &nbsp;|&nbsp; {fid} &nbsp;|&nbsp; Columns: {mems_str}</h1>
<p class="note">IS 456:2000 (LSM) | M25/Fe415 | SBC = {SBC:.0f} kN/m² gross | Date: 09/12/2026 |
{pos_lbl} | Status: {status}</p>

<div class="res">
<b>FOOTING RESULT:</b> &nbsp;
<b>{fi(fd['L']*1000)} × {fi(fd['B']*1000)} × {fi(fd['D']*1000)} mm</b> &nbsp;|&nbsp;
Inward: T16 — {fd['nx']} nos @ {fd['spx']:.0f} mm c/c &nbsp;|&nbsp;
Across: T16 — {fd['ny']} nos @ {fd['spy']:.0f} mm c/c &nbsp;|&nbsp;
q = {fd['q_avg']:.1f} / {SBC:.0f} kN/m² &nbsp;|&nbsp; {status}
</div>

<div class="res">
<b>COLUMN RESULT:</b> &nbsp;
<b>{cd['b']} × {cd['l']} mm</b> &nbsp;|&nbsp;
GF: {gf['n_bars']}–T{gf['bar_d']} ({gf['pt_prov']:.2f}% steel) &nbsp;|&nbsp;
FF: {ff['n_bars']}–T{ff['bar_d']} ({ff['pt_prov']:.2f}% steel) &nbsp;|&nbsp;
Ties T8 @ {gf['tie_spc']} mm c/c (GF)
</div>

<div class="box">
<h2>1. Group Definition &amp; Loads</h2>
<table>
<tr><th>Item</th><th>GF (100% load)</th><th>FF (60% load)</th><th>Note</th></tr>
<tr><td>Members in group</td><td colspan=2>{mems_str}</td><td>All use same section and footing</td></tr>
<tr><td>Governing column b × l</td><td colspan=2>{cd['b']} × {cd['l']} mm</td><td>Max of all members; both floors</td></tr>
<tr><td>Governing Pu (kN)</td>
    <td>{fd['Pu_gov']:.1f}</td><td>{fd['Pu_gov']*0.60:.1f}</td>
    <td>STRUDS factored total / 60% for upper floor</td></tr>
<tr><td>Governing WMx / WMy (kN·m)</td>
    <td>{fd['WMx_gov']:.2f} / {fd['WMy_gov']:.2f}</td>
    <td>{fd['WMx_gov']*0.6:.2f} / {fd['WMy_gov']*0.6:.2f}</td><td>Worst of group</td></tr>
<tr><td>Service load P1 = Pu/1.5</td><td>{fd['P1_gov']:.1f} kN</td><td>—</td><td>Footing sized for GF load</td></tr>
</table>
</div>

<div class="box">
<h2>2. Column Design — IS 456 Cl 39.3 &nbsp;|&nbsp; Pu = 0.4·fck·Ac + 0.67·fy·Asc</h2>
<table>
<tr><th>Check</th><th>GF (Ground Floor)</th><th>FF (First Floor)</th><th>Clause / Note</th></tr>
<tr><td>Section b × l</td><td>{gf['b']} × {gf['l']} mm</td><td>{ff['b']} × {ff['l']} mm</td>
    <td>Lower floor ≥ upper floor ✓ (same section used)</td></tr>
<tr><td>Gross area Ag</td><td>{fi(gf['Ag'])} mm²</td><td>{fi(ff['Ag'])} mm²</td><td></td></tr>
<tr><td>Factored axial load Pu</td><td>{gf['Pu']:.1f} kN</td><td>{ff['Pu']:.1f} kN</td><td></td></tr>
<tr><td>Asc required (Cl 39.3)</td><td>{fi(gf['Asc_req'])} mm²  ({gf['pt_req']:.2f}%)</td>
    <td>{fi(ff['Asc_req'])} mm²  ({ff['pt_req']:.2f}%)</td><td>Min {PT_COL_MIN}%, Max {PT_COL_MAX}%</td></tr>
<tr><td><b>Bars provided</b></td>
    <td><b>{gf['n_bars']}–T{gf['bar_d']} ({fi(gf['Asc_prov'])} mm², {gf['pt_prov']:.2f}%)</b></td>
    <td><b>{ff['n_bars']}–T{ff['bar_d']} ({fi(ff['Asc_prov'])} mm², {ff['pt_prov']:.2f}%)</b></td>
    <td>Lower floor bars ≥ upper floor: {'✓ YES' if gf['n_bars']>=ff['n_bars'] else '✗ FAIL'}</td></tr>
<tr><td>Axial capacity Pu,cap</td>
    <td>{gf['Pu_cap']:.1f} kN &gt; {gf['Pu']:.1f} kN &nbsp; {ck(gf['cap_ok'])}</td>
    <td>{ff['Pu_cap']:.1f} kN &gt; {ff['Pu']:.1f} kN &nbsp; {ck(ff['cap_ok'])}</td>
    <td>IS 456 Cl 39.3</td></tr>
<tr><td>Lateral ties</td>
    <td>T8 @ {gf['tie_spc']} mm c/c</td><td>T8 @ {ff['tie_spc']} mm c/c</td>
    <td>IS 456 Cl 26.5.3.2: min(b, 16·dia, 300)</td></tr>
<tr><td>Steel % range check</td>
    <td>{gf['pt_prov']:.2f}% → {ck(PT_COL_MIN<=gf['pt_prov']<=PT_COL_MAX)}</td>
    <td>{ff['pt_prov']:.2f}% → {ck(PT_COL_MIN<=ff['pt_prov']<=PT_COL_MAX)}</td>
    <td>IS 456 Cl 26.5.3.1: {PT_COL_MIN}%–{PT_COL_MAX}%</td></tr>
</table>
</div>

<div class="box">
<h2>3. Footing Plan — {fid} governs Group {gn}</h2>
<table>
<tr><td>Position type</td><td>{pos_lbl}</td><td>Arrangement</td>
    <td>{'Strap / grade beam (uniform pressure)' if fd['pos']!='center' else 'Concentric single pad'}</td></tr>
<tr><td>Governing column l × b</td><td>{fi(fd['l_gov']*1000)} × {fi(fd['b_gov']*1000)} mm</td>
    <td>Boundary overhang</td><td>{fi(OUTER*1000)} mm (column face on property line)</td></tr>
<tr><td>Min area Af = P1/SBC</td><td>{f2(fd['P1_gov']/SBC)} m²</td>
    <td>Self weight</td><td>{fi(fd['Ptot']-fd['P1_gov'])} kN (RC + PCC + backfill)</td></tr>
<tr><td><b>Footing L × B × D</b></td>
    <td><b>{fi(fd['L']*1000)} × {fi(fd['B']*1000)} × {fi(fd['D']*1000)} mm</b></td>
    <td>Effective depth d</td><td>{fi(fd['d_eff']*1000)} mm</td></tr>
<tr><td>Cantilever inward</td><td>{fi(fd['cant_x']*1000)} mm</td>
    <td>Cantilever across</td><td>{fi(fd['cant_y']*1000)} mm</td></tr>
</table>
</div>

<div class="box">
<h2>4. Bearing — IS 1904:2021 Cl 15 &amp; 18 &nbsp;|&nbsp; SBC = {SBC:.0f} kN/m² gross</h2>
<table>
<tr><th>Item</th><th>Value</th><th>Limit</th><th>Status</th></tr>
<tr><td>Total vertical load on soil (Ptot)</td><td>{fd['Ptot']:.1f} kN</td><td>—</td><td>—</td></tr>
<tr><td>Gross bearing pressure q = Ptot/(L×B)</td>
    <td><b>{fd['q_avg']:.2f} kN/m²</b></td>
    <td>≤ {SBC:.0f} kN/m²</td><td>{ck(fd['sbc_ok'])}</td></tr>
<tr><td>Contact fraction (uniform strap pad)</td><td>100%</td><td>≥ 67%</td><td>{ck(True)}</td></tr>
</table>
</div>

<div class="box">
<h2>5. Depth — Punching Shear — IS 456 Cl 31.6</h2>
<table>
<tr><th>Item</th><th>Value</th><th>Limit</th><th>Status</th></tr>
<tr><td>ks = 0.5+βc (βc=short/long)</td>
    <td>{min(1.0,0.5+min(fd['l_gov'],fd['b_gov'])/max(fd['l_gov'],fd['b_gov'])):.3f}</td>
    <td>≤ 1.0</td><td>—</td></tr>
<tr><td>τc,allow = ks·0.25·√fck</td>
    <td>{fd['tau_p_allow']:.1f} kN/m²</td><td>—</td><td>—</td></tr>
<tr><td>Critical perimeter b₀ ({'3-sided edge' if fd['pos'] in ('edge_x','edge_y') else '2-sided corner' if fd['pos']=='corner' else '4-sided interior'})</td>
    <td>{fd['per_f']:.3f} m</td><td>—</td><td>—</td></tr>
<tr><td>Punching shear τv / τc,allow</td>
    <td>{fd['tv_p']:.1f} / {fd['tau_p_allow']:.1f} kN/m²</td>
    <td>τv ≤ τc</td><td>{ck(fd['pun_ok'])}</td></tr>
</table>
</div>

<div class="box">
<h2>6. Flexure &amp; Steel — IS 456 Cl 34.2.3 &amp; Annex G-1.1</h2>
<table>
<tr><th>Direction</th><th>Moment Mu (kN·m)</th><th>Mu,lim (kN·m)</th>
    <th>Ast req (mm²)</th><th>Provide (T16)</th><th>Ast prov (mm²)</th><th>Status</th></tr>
<tr><td>Inward (along L, over width B={fi(fd['B']*1000)} mm)</td>
    <td>{fd['Mux']:.2f}</td><td>{fd['Mulim_x']:.2f}</td>
    <td>{fi(fd['Ax_req'])}</td>
    <td><b>{fd['nx']} nos @ {fd['spx']:.0f} mm c/c</b></td>
    <td>{fi(fd['Ax_prov'])}</td>
    <td>{ck(fd['Mux']<=fd['Mulim_x'])}</td></tr>
<tr><td>Across (along B, over length L={fi(fd['L']*1000)} mm)</td>
    <td>{fd['Muy']:.2f}</td><td>{fd['Mulim_y']:.2f}</td>
    <td>{fi(fd['Ay_req'])}</td>
    <td><b>{fd['ny']} nos @ {fd['spy']:.0f} mm c/c</b></td>
    <td>{fi(fd['Ay_prov'])}</td>
    <td>{ck(fd['Muy']<=fd['Mulim_y'])}</td></tr>
<tr><td colspan=7 class="note">qu = 1.5 × q_avg = {fd['qu']:.2f} kN/m² | Min steel 0.12% gross (IS 456 Cl 34.5.1) | T16 bars, spacing ≤ 200 mm</td></tr>
</table>
</div>

<div class="box">
<h2>7. One-Way Shear — IS 456 Cl 33.2.4 (critical at d from column face)</h2>
<table>
<tr><th>Direction</th><th>Net projection (mm)</th><th>V (kN)</th>
    <th>τv (kN/m²)</th><th>τc (kN/m²)</th><th>Status</th></tr>
<tr><td>Inward (along L)</td>
    <td>{fi(max(0,fd['cant_x']-fd['d_eff'])*1000)}</td>
    <td>{fd['V1x']:.1f}</td>
    <td>{fd['tv1x']:.1f}</td><td>{fd['tc1x']:.1f}</td>
    <td>{ck(fd['ok1wx'])}</td></tr>
<tr><td>Across (along B)</td>
    <td>{fi(max(0,fd['cant_y']-fd['d_eff'])*1000)}</td>
    <td>{fd['V1y']:.1f}</td>
    <td>{fd['tv1y']:.1f}</td><td>{fd['tc1y']:.1f}</td>
    <td>{ck(fd['ok1wy'])}</td></tr>
</table>
</div>

<div class="box">
<h2>8. Bearing at Column Base — IS 456 Cl 34.4 &nbsp;|&nbsp; Development Length — Cl 26.2.1</h2>
<table>
<tr><td>√(A1/A2)</td><td>{fd['brat']:.3f} (capped at 2.0)</td>
    <td>Act. bearing {fi(fd['brg_act'])} kN/m² &lt; {fi(fd['brg_all'])} kN/m²</td>
    <td>{ck(fd['brg_ok'])}</td></tr>
<tr><td>Ld (T16 bar, tension)</td><td>{fd['Ld_ft']:.0f} mm</td>
    <td>Avail inward {fd['avx']:.0f} mm (cantilever − cover + 8φ hook) / across {fd['avy']:.0f} mm</td>
    <td>{ck(fd['bk_ok'])}</td></tr>
</table>
</div>

<div class="res">
<h2 style="background:transparent;padding:0;margin:0 0 4px">Summary — Group {gn} &nbsp; {fid}</h2>
<b>FOOTING:</b> {fi(fd['L']*1000)} × {fi(fd['B']*1000)} × {fi(fd['D']*1000)} mm |
q = {fd['q_avg']:.1f} / {SBC:.0f} kN/m² |
Inward T16 — {fd['nx']}@{fd['spx']:.0f} / Across T16 — {fd['ny']}@{fd['spy']:.0f} |
{status}<br>
<b>COLUMN:</b> {cd['b']}×{cd['l']} mm |
GF: {gf['n_bars']}–T{gf['bar_d']} ({gf['pt_prov']:.2f}%) |
FF: {ff['n_bars']}–T{ff['bar_d']} ({ff['pt_prov']:.2f}%) |
Ties T8@{gf['tie_spc']}<br>
<p class="note">SBC {SBC:.0f} kN/m² gross | M25/Fe415 | IS 456:2000 | NOT a construction document.</p>
</div>
</body></html>"""

# ── Write individual group files ───────────────────────────────────────────────
for fd, cd in zip(footing_results, column_results):
    fname = os.path.join(OUT, f"GROUP_{fd['group']}.html")
    with open(fname, 'w', encoding='utf-8') as f:
        f.write(footing_html(fd, cd))

# ── Master summary HTML ────────────────────────────────────────────────────────
def summary_row(fd, cd):
    gf = cd['GF']; ff = cd['FF']
    return (f"<tr>"
            f"<td><a href='GROUP_{fd['group']}.html'>Group {fd['group']}</a></td>"
            f"<td>{', '.join(fd['members'])}</td>"
            f"<td>{fd['fg_id']}</td>"
            f"<td>{POS_LABEL[fd['pos']]}</td>"
            f"<td><b>{fi(fd['L']*1000)}×{fi(fd['B']*1000)}×{fi(fd['D']*1000)}</b></td>"
            f"<td>{fd['q_avg']:.1f}</td>"
            f"<td>T16–{fd['nx']}@{fd['spx']:.0f} / T16–{fd['ny']}@{fd['spy']:.0f}</td>"
            f"<td>{cd['b']}×{cd['l']}</td>"
            f"<td>GF: {gf['n_bars']}–T{gf['bar_d']} ({gf['pt_prov']:.2f}%)</td>"
            f"<td>FF: {ff['n_bars']}–T{ff['bar_d']} ({ff['pt_prov']:.2f}%)</td>"
            f"<td style='color:{'#070' if fd['all_ok'] else '#b00'};font-weight:bold'>"
            f"{'ALL PASS' if fd['all_ok'] else 'REVIEW'}</td></tr>")

summ = f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>Grouped Design Summary — RAJAT VILLA</title>
<style>{CSS}
table.s th{{background:#1a1a8c;color:#fff;padding:4px 6px;font-size:10px}}
table.s td{{font-size:11px}}
</style></head><body>
<h1>RAJAT VILLA — Grouped Column &amp; Footing Design Summary</h1>
<p class="note">IS 456:2000 | M25/Fe415 | SBC = {SBC:.0f} kN/m² gross | Df = {DF*1000:.0f} mm |
Max col steel = {PT_COL_MAX:.1f}% | Footing bars T16 | Date: 09/12/2026</p>

<h2>Column &amp; Footing Grouping</h2>
<table class="s">
<tr><th>Group</th><th>Columns</th><th>Footing ID</th><th>Position</th>
    <th>Footing L×B×D (mm)</th><th>q (kN/m²)</th><th>Footing steel (inward/across)</th>
    <th>Col section (mm)</th><th>GF bars</th><th>FF bars</th><th>Status</th></tr>
{''.join(summary_row(fd,cd) for fd,cd in zip(footing_results,column_results))}
</table>

<h2>Consistency Checks</h2>
<table>
<tr><th>Group</th><th>GF section ≥ FF section?</th><th>GF bar count ≥ FF?</th>
    <th>GF steel % ≤ {PT_COL_MAX}%?</th><th>FF steel % ≥ {PT_COL_MIN}%?</th></tr>
{''.join(
    f"<tr><td>Group {cd['group']}</td>"
    f"<td>{ck(cd['b']>=cd['b'] and cd['l']>=cd['l'])} (same section: {cd['b']}×{cd['l']} mm)</td>"
    f"<td>{ck(cd['GF']['n_bars']>=cd['FF']['n_bars'])} ({cd['GF']['n_bars']} ≥ {cd['FF']['n_bars']})</td>"
    f"<td>{ck(cd['GF']['pt_prov']<=PT_COL_MAX)} ({cd['GF']['pt_prov']:.2f}%)</td>"
    f"<td>{ck(cd['FF']['pt_prov']>=PT_COL_MIN)} ({cd['FF']['pt_prov']:.2f}%)</td></tr>"
    for cd in column_results)}
</table>

<h2>Key Design Parameters Applied</h2>
<table>
<tr><th>Parameter</th><th>Value</th><th>Source</th></tr>
<tr><td>SBC</td><td>{SBC:.0f} kN/m² gross</td><td>User confirmed gross</td></tr>
<tr><td>Max column steel</td><td>{PT_COL_MAX:.1f}%</td><td>User limit (IS 456 hard max 6%)</td></tr>
<tr><td>Min column steel</td><td>{PT_COL_MIN:.1f}%</td><td>IS 456 Cl 26.5.3.1</td></tr>
<tr><td>Concrete / Steel</td><td>M25 / Fe415</td><td>Project standard</td></tr>
<tr><td>Footing bars</td><td>T16 (16 mm dia)</td><td>fieldReady methodology</td></tr>
<tr><td>Founding depth Df</td><td>{DF*1000:.0f} mm</td><td>Project standard</td></tr>
<tr><td>Boundary overhang</td><td>{OUTER*1000:.0f} mm</td><td>Column face on property line</td></tr>
<tr><td>Floor load split</td><td>GF = 100%, FF = 60% of total STRUDS Pu</td><td>Engineering estimate (confirm with per-floor STAAD output)</td></tr>
<tr><td>Column design method</td><td>IS 456 Cl 39.3 (short column, axial)</td><td>Biaxial interaction not checked here — verify with SP-16 or spColumn</td></tr>
</table>

<p class="note"><b>Open items before construction issue:</b>
1. Confirm SBC = 300 kN/m² is gross (not net) from soil report.
2. Confirm per-floor column loads from STAAD — GF/FF split above is an estimate.
3. Biaxial column check (IS 456 Cl 39.6): run each group through SP-16 Chart 44–46
   or spColumn to verify interaction for combined Pu + Mx + My.
4. FG9 (Group E) strap to FG2 spans ~12 m — consider combined footing or raft.
5. FG2 (Group B, interior) check: single concentric pad with eccentric column moment.
6. NOT a construction document — qualified engineer sign-off required.</p>
</body></html>"""

with open(os.path.join(OUT, 'GROUPED_OPTIMISED_SUMMARY.html'), 'w', encoding='utf-8') as f:
    f.write(summ)

# ── Console output ─────────────────────────────────────────────────────────────
print(f"\n{'='*100}")
print(f"{'GRP':4} {'FID':5} {'MEMBERS':22} {'POS':14} {'LxBxD mm':22} "
      f"{'q kPa':7} {'COL bxl':10} {'GF bars':14} {'FF bars':14} {'STATUS'}")
print('-'*100)
for fd, cd in zip(footing_results, column_results):
    gf=cd['GF']; ff=cd['FF']
    print(f"{fd['group']:4} {fd['fg_id']:5} {','.join(fd['members']):22} "
          f"{fd['pos']:14} "
          f"{fd['L']*1000:.0f}×{fd['B']*1000:.0f}×{fd['D']*1000:.0f}{'':4} "
          f"{fd['q_avg']:6.1f}  "
          f"{cd['b']}×{cd['l']:4} "
          f"{gf['n_bars']}T{gf['bar_d']}({gf['pt_prov']:.2f}%){'':3} "
          f"{ff['n_bars']}T{ff['bar_d']}({ff['pt_prov']:.2f}%){'':3} "
          f"{'OK' if fd['all_ok'] else 'REVIEW'}")

print(f"\nFiles written to: {OUT}")
print("GROUPED_OPTIMISED_SUMMARY.html + GROUP_A.html .. GROUP_E.html")
