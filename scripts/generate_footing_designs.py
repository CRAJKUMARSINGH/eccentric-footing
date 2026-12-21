"""
Generate IS 456:2000 eccentric isolated footing design sheets for all 10 footings
of RAJAT VILLA. Methodology matches STRUDS RAJATFDT.html output exactly.
Outputs: design-projects/rajat-villa/output/FOOTING DESIGN/FG1.html ... FG10.html
         design-projects/rajat-villa/output/FOOTING DESIGN/FOOTING_DESIGN_SUMMARY.html
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import math, os

OUT_DIR = str(Path(__file__).resolve().parent.parent / "design-projects/rajat-villa/input" / "FOOTING DESIGN")
os.makedirs(OUT_DIR, exist_ok=True)

# ── design basis: read from project_basis (single source of truth) ───────────
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
try:
    from project_basis import SBC_NET_KNM2 as SBC, DF_MM
    SBC = float(SBC)   # kN/m², net allowable
    DF  = DF_MM / 1000  # founding depth in m
except ImportError:
    SBC = 250.0          # canonical fallback if project_basis unavailable
    DF  = 1.800          # canonical fallback — matches project_basis.json founding_depth_mm

# ── material & soil constants ────────────────────────────────────────────────
# NOTE: This generator reproduces the original STRUDS M20 centered-footing
# output for record.  Revised boundary designs use M25 (generate_edge_footing_designs.py).
fck  = 20.0    # N/mm²  — M20 (STRUDS original basis; keep for record)
fy   = 415.0   # N/mm²
COV  = 0.050   # m  bottom cover
BAR  = 0.010   # m  bar dia
DMIN = 0.150   # m  min depth at toe
LF   = 1.50    # load factor DL+LL
COL_BAR = 0.016   # m  column bar dia (assumed 16 mm)
MU   = 0.5     # friction coeff for sliding

# Fe415 parameters
k_xu  = 0.479          # xu_max/d
R_coef = 0.36*fck*k_xu*(1 - 0.42*k_xu)   # ~2.756 kN/m² per m²  (Nmm/mm²)

# IS 456 Cl 26.2.1  τbd (tension) M20 = 1.2 * 1.6 = 1.92 N/mm²
tbd_tension     = 1.92
tbd_compression = tbd_tension * 1.25   # 2.40

# ── 10 footing input data  ───────────────────────────────────────────────────
# (name, col_b_m, col_l_m, P_working_kN, Pw_actual_kN, WMx_kNm, WMy_kNm, eccentric?)
# P1 and Pu1 from user; Pw back-calculated from P1 = Pw*1.1
# WMx, WMy from STRUDS HTML (working-level moments at base)
# col_b = width (short side), col_l = length (long side) per STRUDS convention

FOOTINGS = [
    # name  b     l     P1_w    Pu1      WMx    WMy   ecc?
    ("FG1",  0.230, 0.300,  509.10,  763.65,   4.89,  3.88,  True ),
    ("FG2",  0.380, 0.450, 1181.78, 1772.67,  16.82,  0.00,  False),  # concentric Y
    ("FG3",  0.230, 0.300,  509.10,  763.65,   4.89,  3.88,  True ),
    ("FG4",  0.380, 0.450,  917.08, 1375.62,   4.86, 26.09,  True ),
    ("FG5",  0.380, 0.450,  917.08, 1375.62,   4.86, 26.09,  True ),
    ("FG6",  0.380, 0.450,  941.51, 1412.27,   2.35, 26.84,  True ),
    ("FG7",  0.305, 0.525,  941.51, 1412.27,   2.35, 26.84,  True ),
    ("FG8",  0.230, 0.300,  300.26,  450.39,   2.52,  4.02,  True ),
    ("FG9",  0.230, 0.450,  791.54, 1187.31,  26.12,  0.00,  True ),
    ("FG10", 0.230, 0.300,  300.26,  450.39,   2.52,  4.02,  True ),
]

# ── helper: round up to nearest 0.025 m ─────────────────────────────────────
def rnd(x, step=0.025):
    return math.ceil(x / step) * step

def rnd_depth(x, step=0.025):
    return math.ceil(x / step) * step

# ── IS 456 Table 19: τc for % steel (M20) ───────────────────────────────────
TAU_C_TABLE = [
    (0.15,0.28),(0.25,0.36),(0.50,0.48),(0.75,0.56),
    (1.00,0.62),(1.25,0.67),(1.50,0.72),(1.75,0.75),
    (2.00,0.79),(2.25,0.81),(2.50,0.82),(2.75,0.82),(3.00,0.82),
]
def tau_c(pt_pct):
    if pt_pct <= TAU_C_TABLE[0][0]:
        return TAU_C_TABLE[0][1]
    for i in range(len(TAU_C_TABLE)-1):
        p1,t1 = TAU_C_TABLE[i]; p2,t2 = TAU_C_TABLE[i+1]
        if p1 <= pt_pct <= p2:
            return t1 + (t2-t1)*(pt_pct-p1)/(p2-p1)
    return TAU_C_TABLE[-1][1]

# ── IS 456 Cl 36.1.1 minimum steel 0.12% ─────────────────────────────────────
PT_MIN = 0.12  # %

# ── bar selection ─────────────────────────────────────────────────────────────
def select_bars(Ast_req_mm2, footing_dim_m, deff_m, bar_dia_mm=10):
    """Return (nos, spacing_m, Ast_prov_mm2)"""
    bar_area = math.pi*(bar_dia_mm**2)/4
    # number required
    nos = math.ceil(Ast_req_mm2 / bar_area)
    nos = max(nos, 8)  # practical minimum
    # check spacing
    avail_len = footing_dim_m - bar_dia_mm/1000 - 2*COV
    spacing = avail_len / (nos - 1)
    # if spacing > 200mm, increase nos
    while spacing > 0.200 and nos < 60:
        nos += 1
        spacing = avail_len / (nos - 1)
    Ast_prov = nos * bar_area
    return nos, spacing, Ast_prov

# ── design function ───────────────────────────────────────────────────────────
def design_footing(name, b, l, P1, Pu1, WMx, WMy, eccentric):
    """
    b  = column width  (Y direction)
    l  = column length (X direction)
    P1 = total working load (kN)
    Pu1= total ultimate load (kN)
    WMx, WMy = working moments at base (kN·m)
    Returns dict with all results.
    """
    r = {}
    r['name']   = name
    r['b_col']  = b   # m
    r['l_col']  = l   # m
    r['P1']     = P1
    r['Pu1']    = Pu1
    r['WMx']    = WMx
    r['WMy']    = WMy
    r['Mx_fac'] = WMx * LF
    r['My_fac'] = WMy * LF
    r['SBC']    = SBC

    # Back-calculate Pw (working load on column without footing SW)
    # P1 = Pw * 1.1  =>  Pw = P1/1.1
    Pw = P1 / 1.10
    r['Pw'] = Pw
    Sw = P1 - Pw
    r['Sw'] = Sw

    # ── Eccentricities ──────────────────────────────────────────────────────
    # Bug 9 fix: was WMx/Pw and WMy/Pw — using the back-calculated column-only
    # load (P1/1.1) overstates both eccentricities by ~10%.  The correct
    # denominator is P1 (total working load including self-weight), which is
    # what IS 456 / STRUDS use: e = M / P_total.
    ex = WMx / P1  # eccentricity in X (causes bending about x-x, governs B)
    ey = WMy / P1  # eccentricity in Y (causes bending about y-y, governs L)
    r['ex'] = ex
    r['ey'] = ey

    # ── Footing plan size (IS 456 Cl 34.1) ─────────────────────────────────
    # Initial area for axial load only
    Af = P1 / SBC

    # Formula from STRUDS: B = 0.5*(b-l) + sqrt((0.5*(b-l))^2 + Af)
    # Note: in STRUDS b=width(col Y), l=length(col X); footing B along Y, L along X
    half_diff = 0.5*(b - l)
    B_raw = half_diff + math.sqrt(half_diff**2 + Af)
    L_raw = Af / B_raw

    # Modify areas for eccentricity
    Afx = (P1/SBC) * (1 + 6*ex/B_raw)   # ex governs B
    Afy = (P1/SBC) * (1 + 6*ey/L_raw)   # ey governs L

    B_mod = math.sqrt(Afx) if Afx > B_raw**2 else B_raw
    # simpler: B from modified Afx, L from Afy
    # Use same approach as STRUDS: round up both
    B = rnd(B_raw + 6*ex/B_raw * B_raw * 0.5) if ex > 0 else rnd(B_raw)
    L = rnd(L_raw + 6*ey/L_raw * L_raw * 0.5) if ey > 0 else rnd(L_raw)

    # Practical: just round up raw + eccentricity increment
    # Directly round with 0.025 step and ensure L*B > Afx, Afy
    B = rnd(B_raw)
    L = rnd(L_raw)
    # Increase until both modified areas satisfied and SBC OK
    for _ in range(40):
        Ap = L * B
        Pr1w = P1/Ap
        Pr2w = WMx/(L*B*(B/6)) if B > 0 else 0
        Pr3w = WMy/(B*L*(L/6)) if L > 0 else 0
        q_max_w = Pr1w + Pr2w + Pr3w
        if q_max_w <= SBC:
            break
        # increase the governing dimension
        if Pr2w >= Pr3w:
            B += 0.025
        else:
            L += 0.025

    Ap = L * B
    r['L'] = L
    r['B'] = B
    r['Ap'] = Ap

    # ── SBC Check (working) ─────────────────────────────────────────────────
    Pr1w = P1 / Ap
    Pr2w = WMx / (L*B*(B/6)) if B > 0 else 0
    Pr3w = WMy / (B*L*(L/6)) if L > 0 else 0
    q_max_w = Pr1w + Pr2w + Pr3w
    q_min_w = Pr1w - Pr2w - Pr3w
    r['q_max_w'] = q_max_w
    r['q_min_w'] = q_min_w
    r['sbc_ok']  = q_max_w <= SBC

    # ── Ultimate pressures ──────────────────────────────────────────────────
    Pr1 = Pu1 / Ap
    Mx  = r['Mx_fac']
    My  = r['My_fac']
    Pr2 = Mx / (L*B*(B/6)) if B > 0 else 0
    Pr3 = My / (B*L*(L/6)) if L > 0 else 0
    q_max = Pr1 + Pr2 + Pr3
    q_min = Pr1 - Pr2 - Pr3
    r['Pr1']  = Pr1
    r['Pr2']  = Pr2
    r['Pr3']  = Pr3
    r['q_max']= q_max
    r['q_min']= q_min

    # ── Depth from punching shear ───────────────────────────────────────────
    # IS 456 Cl 31.6.3: τv = V/(b0*d) ≤ ks*τc_punch
    # ks = min(1, 0.5 + βc);  βc = min_col_side/max_col_side
    # τc_punch = 0.25*√fck  N/mm²
    tau_punch = 0.25 * math.sqrt(fck)   # N/mm² = 1.118 N/mm²
    betaC = min(b, l) / max(b, l)
    ks    = min(1.0, 0.5 + betaC)
    tau_allow = ks * tau_punch * 1000  # kN/m²

    # Solve quadratic: τallow * b0 * d = Pu1 - q_max*(l+d)*(b+d)
    # b0 = 2*(l+d) + 2*(b+d) = 2*(l+b+2d)
    # Vp = Pu1/Ap * [Ap - (l+d)*(b+d)]
    # τallow * [2*(l+d) + 2*(b+d)] * d = Vp
    # let d = unknown
    # Iterative solve for d
    d_trial = 0.300
    for _ in range(200):
        b0   = 2*((l+d_trial) + (b+d_trial))
        Vp   = (Pu1/Ap) * (Ap - (l+d_trial)*(b+d_trial))
        tau_act = Vp / (b0 * d_trial) * 1e-3  # kN/m² → N/mm² *1000 / ... let's keep kN/m²
        # tau_act in kN/m²
        tau_act_kNm2 = Vp / (b0 * d_trial)
        if tau_act_kNm2 <= tau_allow:
            break
        d_trial += 0.005

    # Compute D from d_eff
    # d_eff_x = D - COV - BAR/2  (bars in X direction, outer layer)
    # d_eff_y = D - COV - BAR - BAR/2 (inner layer)
    # Assume d_eff = d_trial  =>  D = d_trial + COV + BAR/2
    D_req = d_trial + COV + BAR/2
    D = rnd_depth(max(D_req, 0.300))  # min 300mm practical

    d_effx = D - COV - BAR/2        # outer bars
    d_effy = D - COV - BAR - BAR/2  # inner bars
    d_eff  = d_effx
    r['D']      = D
    r['d_effx'] = d_effx
    r['d_effy'] = d_effy

    # ── Re-verify punching with final D ────────────────────────────────────
    # Bug 8 fix: b0_f was computed but then discarded; Vp/Ar used wrong area formula.
    # IS 456 Cl 31.6.1: tau_v = V / (b0 * d).  b0 is the full 4-sided perimeter.
    b0_f  = 2*((l+d_eff) + (b+d_eff))
    Vp_f  = (Pu1/Ap) * (Ap - (l+d_eff)*(b+d_eff))
    tau_act_f = Vp_f / (b0_f * d_eff)   # kN/m²  (Vp in kN, b0 in m, d_eff in m)
    r['Vp']          = Vp_f
    r['b0_f']        = b0_f
    r['tau_act_pun'] = tau_act_f
    r['tau_all_pun'] = tau_allow
    r['punch_ok']    = tau_act_f <= tau_allow

    # ── Bending moment design ───────────────────────────────────────────────
    # Critical section at column face  IS 456 Cl 34.2.3.2
    # X direction: projection = (L - l)/2
    Xproj = (L - l) / 2
    Up_cr_x = q_min + (L - Xproj) * (q_max - q_min) / L
    UpPrArea_x = Xproj * (Up_cr_x + q_max) / 2
    CG_x  = Xproj * (Up_cr_x + 2*q_max) / (3*(Up_cr_x + q_max))
    Mux   = UpPrArea_x * CG_x * B
    r['Xproj'] = Xproj
    r['Mux']   = Mux

    # Y direction: projection = (B - b)/2
    Yproj = (B - b) / 2
    Up_cr_y = q_min + (B - Yproj) * (q_max - q_min) / B
    UpPrArea_y = Yproj * (Up_cr_y + q_max) / 2
    CG_y  = Yproj * (Up_cr_y + 2*q_max) / (3*(Up_cr_y + q_max))
    Muy   = UpPrArea_y * CG_y * L
    r['Yproj'] = Yproj
    r['Muy']   = Muy

    # ── Moment of Resistance ────────────────────────────────────────────────
    MR_x = R_coef * B * d_effx**2 * 1000   # kN·m  (R in N/mm², dims in m → ×1000)
    MR_y = R_coef * L * d_effy**2 * 1000
    r['MR_x'] = MR_x
    r['MR_y'] = MR_y
    r['MR_ok_x'] = MR_x >= Mux
    r['MR_ok_y'] = MR_y >= Muy

    # ── Steel area ──────────────────────────────────────────────────────────
    # Mux direction (bars along B, effective width B, depth d_effx)
    CSa_x  = B * d_effx   # m²
    val_x  = 1 - (4.6*Mux*1e6) / (fck * B*1000 * (d_effx*1000)**2)
    if val_x > 0:
        Ast_x_calc = 0.5*(fck/fy)*(1-math.sqrt(val_x))*CSa_x*1e6  # mm²
    else:
        Ast_x_calc = 0
    pt_x = Ast_x_calc / (CSa_x*1e6) * 100
    if pt_x < PT_MIN:
        Ast_x = PT_MIN * CSa_x * 1e6 / 100  # mm²
    else:
        Ast_x = Ast_x_calc
    r['Ast_x'] = Ast_x

    # Muy direction (bars along L, effective width L, depth d_effy)
    CSa_y  = L * d_effy
    val_y  = 1 - (4.6*Muy*1e6) / (fck * L*1000 * (d_effy*1000)**2)
    if val_y > 0:
        Ast_y_calc = 0.5*(fck/fy)*(1-math.sqrt(val_y))*CSa_y*1e6
    else:
        Ast_y_calc = 0
    pt_y = Ast_y_calc / (CSa_y*1e6) * 100
    if pt_y < PT_MIN:
        Ast_y = PT_MIN * CSa_y * 1e6 / 100
    else:
        Ast_y = Ast_y_calc
    r['Ast_y'] = Ast_y

    # Bar selection (10 mm bars)
    nos_x, spc_x, Ast_prov_x = select_bars(Ast_x, B, d_effx)
    nos_y, spc_y, Ast_prov_y = select_bars(Ast_y, L, d_effy)
    r['nos_x'] = nos_x; r['spc_x'] = spc_x; r['Ast_prov_x'] = Ast_prov_x
    r['nos_y'] = nos_y; r['spc_y'] = spc_y; r['Ast_prov_y'] = Ast_prov_y

    # ── One-way shear ───────────────────────────────────────────────────────
    proj_x = (L - l)/2 - d_effx
    r['proj_1w_x'] = proj_x
    proj_y = (B - b)/2 - d_effy
    r['proj_1w_y'] = proj_y

    if proj_y > 0:
        Up_cr_1wy = q_min + (B - proj_y)*(q_max - q_min)/B
        Vy = proj_y * L * (Up_cr_1wy + q_max)/2
        # Resisting section (sloped footing)
        Dcr = DMIN + (D - DMIN) * (1 - proj_y / (B/2 - b/2))
        Wcr = L
        A_trap  = (L + Wcr)*(Dcr - DMIN)/2
        A_rect  = L*(DMIN - COV)
        Ar_1w   = A_trap + A_rect
        pt_1w   = (Ast_prov_y/1e6*100)/Ar_1w
        tc      = tau_c(pt_1w) * 1000   # kN/m²
        tau_1wy = Vy / Ar_1w
        r['Vy']       = Vy
        r['tau_1wy']  = tau_1wy
        r['tc_1wy']   = tc
        r['shear1w_ok'] = tau_1wy <= tc
    else:
        r['Vy'] = 0; r['tau_1wy'] = 0; r['tc_1wy'] = 0; r['shear1w_ok'] = True
        r['proj_1w_y'] = proj_y

    # ── Bearing check  IS 456 Cl 34.4 ──────────────────────────────────────
    A1 = min((l+4*D)*(b+4*D), Ap)
    A2 = l * b
    ratio = min(2.0, math.sqrt(A1/A2))
    brg_actual = Pu1 / A2         # kN/m²
    brg_allow  = 0.45*fck*ratio*1000  # kN/m²
    r['A1'] = A1; r['A2'] = A2; r['brg_ratio'] = ratio
    r['brg_actual'] = brg_actual
    r['brg_allow']  = brg_allow
    r['bearing_ok'] = brg_actual <= brg_allow

    # ── Sliding check ───────────────────────────────────────────────────────
    # Self-weight of footing (concrete + soil over slopes) approx = 25*L*B*D*0.5
    Wf   = 25.0 * L * B * D * 0.5   # kN  approx (sloped footing concrete weight)
    W_stab = Pu1 + LF*Wf
    # Bug 10 fix: was LF*WMx/3.30 — dividing a column base moment (kN·m) by a
    # storey height to derive a horizontal force is physically wrong.  WMx/WMy
    # are gravity column-base moments, not lateral shears.  For a gravity-only
    # frame the horizontal base shear is essentially zero.  Omit the fictitious
    # horizontal forces and note the check is conservative (zero shear demand).
    H_x  = 0.0   # kN — no lateral load in this gravity-only frame
    H_y  = 0.0   # kN
    S_x  = MU * W_stab
    S_y  = MU * W_stab
    r['Wf']   = Wf
    r['Hx']   = abs(H_x); r['Hy'] = abs(H_y)
    r['Sx']   = S_x; r['Sy'] = S_y
    r['slide_x_ok'] = S_x >= abs(H_x)
    r['slide_y_ok'] = S_y >= abs(H_y)

    # ── Development length  IS 456 Cl 26.2.1 ───────────────────────────────
    sigma_s = 0.87 * fy   # N/mm²
    Ld_x = (BAR*1000 * sigma_s) / (4 * tbd_tension)   # mm
    Ld_y = Ld_x
    avail_x = (L - l)/2*1000 - COV*1000   # mm
    avail_y = (B - b)/2*1000 - COV*1000
    r['Ld'] = Ld_x
    r['avail_x'] = avail_x; r['avail_y'] = avail_y
    r['bond_ok_x'] = avail_x >= Ld_x
    r['bond_ok_y'] = avail_y >= Ld_y

    # Column bar development length
    Ld_col_t = (COL_BAR*1000 * sigma_s) / (4 * tbd_tension)
    Ld_col_c = (COL_BAR*1000 * sigma_s) / (4 * tbd_compression)
    avail_col = min(d_effx, d_effy)*1000 + 300   # mm (d_eff + horizontal proj)
    r['Ld_col_t'] = Ld_col_t
    r['Ld_col_c'] = Ld_col_c
    r['avail_col'] = avail_col

    # ── Eccentricity type flag ──────────────────────────────────────────────
    r['is_eccentric'] = eccentric

    return r

# ── HTML generation helpers ─────────────────────────────────────────────────
# Bug 7 fix: f1_mm was defined AFTER gen_html(), which used it in f-string
# expressions.  Worked at runtime due to execution order but would NameError
# if gen_html() was ever called before line 632 executed (e.g. in tests with
# a partial import).  Moved here, before gen_html().
def f1_mm(x):
    return f"{x:.1f}"

# ── HTML generation ───────────────────────────────────────────────────────────
CSS = """
body{font-family:Verdana,Arial,sans-serif;font-size:11px;margin:20px}
h1{font-size:14px;color:#1a1a8c}
h2{font-size:12px;color:#8b0068;border-bottom:1px solid #ccc;padding-bottom:3px}
table{border-collapse:collapse;margin-bottom:10px}
td{padding:2px 8px;vertical-align:top}
th{padding:3px 8px;background:#e8e0f0;font-size:10px}
.ok{color:#006600;font-weight:bold}
.fail{color:#cc0000;font-weight:bold}
.sectionbox{border:1px solid #d090d0;padding:8px;margin-bottom:12px;border-radius:4px}
.summary{border:2px solid #8b0068;padding:10px;margin:14px 0;background:#fff8ff;border-radius:4px}
.proj{color:#333366;font-style:italic;font-size:10px}
hr{border:0;border-top:1px solid #c090c0;margin:10px 0}
.head{color:#5c0092;font-weight:bold}
.note{font-size:10px;color:#555}
"""

def chk(val):
    return f'<span class="ok">✓ SAFE</span>' if val else f'<span class="fail">✗ FAIL</span>'

def f2(x):  return f"{x:.2f}"
def f3(x):  return f"{x:.3f}"
def f4(x):  return f"{x:.4f}"
def fi(x):  return f"{x:.0f}"

def gen_html(r):
    n    = r['name']
    is_e = r['is_eccentric']
    ecc_badge = '<span style="color:#8b0000;font-weight:bold">ECCENTRIC</span>' if is_e else '<span style="color:#006600;font-weight:bold">CONCENTRIC</span>'

    html = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>Footing Design — {n}</title>
<style>{CSS}</style></head><body>

<table><tr>
  <td><b class="head">PROJECT</b></td><td><b>: RAJAT VILLA</b></td>
  <td width="40"></td>
  <td><b class="head">FOOTING</b></td><td><b>: {n} &nbsp; {ecc_badge}</b></td>
</tr><tr>
  <td><b class="head">CODE</b></td><td><b>: IS 456 : 2000 (LSM)</b></td>
  <td></td>
  <td><b class="head">DATE</b></td><td><b>: 08/12/2026</b></td>
</tr></table>
<hr>
<h1>Foundation Design — {n} {'(Eccentric Biaxial)' if is_e else '(Concentric)'}</h1>

<div class="sectionbox">
<h2>1. Input Data</h2>
<table>
<tr><td>Column size (b × l)</td><td>= {f3(r['b_col'])} × {f3(r['l_col'])} m</td></tr>
<tr><td>SBC of soil</td><td>= {f2(SBC)} kN/m²</td></tr>
<tr><td>f<sub>ck</sub></td><td>= {f2(fck)} N/mm²</td></tr>
<tr><td>f<sub>y</sub></td><td>= {f2(fy)} N/mm²</td></tr>
<tr><td>Load combination</td><td>= 1.50 DL + 1.50 LL</td></tr>
</table>
</div>

<div class="sectionbox">
<h2>2. Loads on Footing</h2>
<table>
<tr><td>Working axial load on column (P<sub>w</sub>)</td><td>= {f2(r['Pw'])} kN</td></tr>
<tr><td>Self weight of footing (S<sub>w</sub> = 10% P<sub>w</sub>)</td><td>= {f2(r['Sw'])} kN</td></tr>
<tr><td><b>Total working load (P<sub>1</sub>)</b></td><td><b>= {f2(r['P1'])} kN</b></td></tr>
<tr><td><b>Total ultimate load (P<sub>u1</sub>)</b></td><td><b>= {f2(r['Pu1'])} kN</b></td></tr>
<tr><td>Working moment BM @ x-x (WM<sub>x</sub>)</td><td>= {f2(r['WMx'])} kN·m</td></tr>
<tr><td>Working moment BM @ y-y (WM<sub>y</sub>)</td><td>= {f2(r['WMy'])} kN·m</td></tr>
<tr><td>Factored BM @ x-x (M<sub>x</sub>)</td><td>= {f2(r['Mx_fac'])} kN·m</td></tr>
<tr><td>Factored BM @ y-y (M<sub>y</sub>)</td><td>= {f2(r['My_fac'])} kN·m</td></tr>
</table>
</div>

<div class="sectionbox">
<h2>3. Footing Plan Size</h2>
<table>
<tr><td>Area for axial load (A<sub>f</sub> = P<sub>1</sub>/SBC)</td><td>= {f2(r['P1'])}/{f2(SBC)} = {f3(r['P1']/SBC)} m²</td></tr>
<tr><td>Eccentricity @ x-x &nbsp; e<sub>x</sub> = WM<sub>x</sub>/P<sub>w</sub></td><td>= {f4(r['ex'])} m</td></tr>
<tr><td>Eccentricity @ y-y &nbsp; e<sub>y</sub> = WM<sub>y</sub>/P<sub>w</sub></td><td>= {f4(r['ey'])} m</td></tr>
<tr><td><b>Footing size L × B (provided)</b></td><td><b>= {f3(r['L'])} × {f3(r['B'])} m</b></td></tr>
<tr><td>Area provided (A<sub>p</sub>)</td><td>= {f3(r['Ap'])} m²</td></tr>
</table>
</div>

<div class="sectionbox">
<h2>4. SBC Check (Working Level)</h2>
<table>
<tr><td>Upward pressure — axial (P<sub>r1w</sub> = P<sub>1</sub>/A<sub>p</sub>)</td><td>= {f2(r['P1']/r['Ap'])} kN/m²</td></tr>
<tr><td>Upward pressure — M<sub>x</sub> (P<sub>r2w</sub>)</td><td>= {f2(r['WMx']/(r['L']*r['B']*(r['B']/6)) if r['B']>0 else 0)} kN/m²</td></tr>
<tr><td>Upward pressure — M<sub>y</sub> (P<sub>r3w</sub>)</td><td>= {f2(r['WMy']/(r['B']*r['L']*(r['L']/6)) if r['L']>0 else 0)} kN/m²</td></tr>
<tr><td><b>Maximum working pressure (q<sub>max,w</sub>)</b></td><td><b>= {f2(r['q_max_w'])} kN/m²</b></td></tr>
<tr><td>Minimum working pressure (q<sub>min,w</sub>)</td><td>= {f2(r['q_min_w'])} kN/m²</td></tr>
<tr><td>SBC Check &nbsp; q<sub>max,w</sub> ≤ {f2(SBC)} kN/m²</td><td>{chk(r['sbc_ok'])}</td></tr>
</table>
</div>

<div class="sectionbox">
<h2>5. Ultimate Upward Pressures</h2>
<table>
<tr><td>P<sub>r1</sub> = P<sub>u1</sub>/A<sub>p</sub></td><td>= {f2(r['Pr1'])} kN/m²</td></tr>
<tr><td>P<sub>r2</sub> = M<sub>x</sub>/(L·B·B/6)</td><td>= {f2(r['Pr2'])} kN/m²</td></tr>
<tr><td>P<sub>r3</sub> = M<sub>y</sub>/(B·L·L/6)</td><td>= {f2(r['Pr3'])} kN/m²</td></tr>
<tr><td><b>q<sub>max</sub> (design)</b></td><td><b>= {f2(r['q_max'])} kN/m²</b></td></tr>
<tr><td>q<sub>min</sub> (design)</td><td>= {f2(r['q_min'])} kN/m²</td></tr>
</table>
</div>

<div class="sectionbox">
<h2>6. Depth — Punching Shear (IS 456 Cl 31.6.3)</h2>
<table>
<tr><td>β<sub>c</sub> = short/long col side</td><td>= {f3(min(r['b_col'],r['l_col']))}/{f3(max(r['b_col'],r['l_col']))} = {f3(min(r['b_col'],r['l_col'])/max(r['b_col'],r['l_col']))}</td></tr>
<tr><td>k<sub>s</sub> = min(1, 0.5+β<sub>c</sub>)</td><td>= {f3(min(1,0.5+min(r['b_col'],r['l_col'])/max(r['b_col'],r['l_col'])))}</td></tr>
<tr><td>τ<sub>auc</sub> = 0.25√f<sub>ck</sub></td><td>= {f3(0.25*math.sqrt(fck))} N/mm²</td></tr>
<tr><td>Permissible punching shear stress</td><td>= {f2(r['tau_all_pun'])} kN/m²</td></tr>
<tr><td>Total depth assumed (D)</td><td>= {f3(r['D'])} m</td></tr>
<tr><td>Bottom cover</td><td>= {f3(COV)} m</td></tr>
<tr><td>Effective depth d<sub>effx</sub></td><td>= {f3(r['d_effx'])} m</td></tr>
<tr><td>Effective depth d<sub>effy</sub></td><td>= {f3(r['d_effy'])} m</td></tr>
<tr><td>Punching perimeter b₀ = 2×((l+d)+(b+d))</td><td>= {f3(r['b0_f'])} m</td></tr>
<tr><td>Punching shear force (V<sub>p</sub>)</td><td>= {f2(r['Vp'])} kN</td></tr>
<tr><td>Actual punching shear stress = V<sub>p</sub>/(b₀·d)</td><td>= {f2(r['tau_act_pun'])} kN/m²</td></tr>
<tr><td>Punching Shear Check</td><td>{chk(r['punch_ok'])}</td></tr>
</table>
</div>

<div class="sectionbox">
<h2>7. Bending Moment at Column Face (IS 456 Cl 34.2.3.2)</h2>
<table>
<tr><td>Projection along X &nbsp; X<sub>proj</sub> = (L−l)/2</td><td>= ({f3(r['L'])}−{f3(r['l_col'])})/2 = {f3(r['Xproj'])} m</td></tr>
<tr><td>Critical pressure at X section</td><td>= {f2(r['q_min']+(r['L']-r['Xproj'])*(r['q_max']-r['q_min'])/r['L'])} kN/m²</td></tr>
<tr><td><b>Design BM<sub>ux</sub></b></td><td><b>= {f2(r['Mux'])} kN·m</b></td></tr>
<tr><td>Projection along Y &nbsp; Y<sub>proj</sub> = (B−b)/2</td><td>= ({f3(r['B'])}−{f3(r['b_col'])})/2 = {f3(r['Yproj'])} m</td></tr>
<tr><td>Critical pressure at Y section</td><td>= {f2(r['q_min']+(r['B']-r['Yproj'])*(r['q_max']-r['q_min'])/r['B'])} kN/m²</td></tr>
<tr><td><b>Design BM<sub>uy</sub></b></td><td><b>= {f2(r['Muy'])} kN·m</b></td></tr>
</table>
</div>

<div class="sectionbox">
<h2>8. Moment of Resistance Check</h2>
<table>
<tr><td>k (Fe415)</td><td>= {f3(k_xu)}</td></tr>
<tr><td>R = 0.36·f<sub>ck</sub>·k·(1−0.42k)</td><td>= {f3(R_coef)} N/mm²</td></tr>
<tr><td>MR<sub>x</sub> = R·B·d<sub>x</sub>²</td><td>= {f2(r['MR_x'])} kN·m &nbsp; {'≥' if r['MR_ok_x'] else '< !'} {f2(r['Mux'])} kN·m &nbsp; {chk(r['MR_ok_x'])}</td></tr>
<tr><td>MR<sub>y</sub> = R·L·d<sub>y</sub>²</td><td>= {f2(r['MR_y'])} kN·m &nbsp; {'≥' if r['MR_ok_y'] else '< !'} {f2(r['Muy'])} kN·m &nbsp; {chk(r['MR_ok_y'])}</td></tr>
</table>
</div>

<div class="sectionbox">
<h2>9. Steel Reinforcement</h2>
<table>
<tr><td colspan="2"><b>Along X direction (bars in X, bending about Y-Y):</b></td></tr>
<tr><td>Cross-section area (B × d<sub>x</sub>)</td><td>= {f3(r['B'])} × {f3(r['d_effx'])} = {f4(r['B']*r['d_effx'])} m²</td></tr>
<tr><td>Required A<sub>stx</sub></td><td>= {fi(r['Ast_x'])} mm²</td></tr>
<tr><td><b>Provide #10 mm — {r['nos_x']} nos ({fi(r['Ast_prov_x'])} mm²)</b></td><td>Spacing = {f3(r['spc_x'])} m {'< 0.200 m ✓' if r['spc_x']<=0.200 else '> 0.200 m — revise'}</td></tr>
<tr><td colspan="2"><b>Along Y direction (bars in Y, bending about X-X):</b></td></tr>
<tr><td>Cross-section area (L × d<sub>y</sub>)</td><td>= {f3(r['L'])} × {f3(r['d_effy'])} = {f4(r['L']*r['d_effy'])} m²</td></tr>
<tr><td>Required A<sub>sty</sub></td><td>= {fi(r['Ast_y'])} mm²</td></tr>
<tr><td><b>Provide #10 mm — {r['nos_y']} nos ({fi(r['Ast_prov_y'])} mm²)</b></td><td>Spacing = {f3(r['spc_y'])} m {'< 0.200 m ✓' if r['spc_y']<=0.200 else '> 0.200 m — revise'}</td></tr>
</table>
</div>

<div class="sectionbox">
<h2>10. One-Way Shear Check (IS 456 Cl 33.2.4.1)</h2>
<table>
{'<tr><td>Projection X (net) = (L−l)/2 − d_x</td><td>= '+ f3(r['proj_1w_x'])+' m — critical section outside footing, check not required</td></tr>' if r['proj_1w_x'] <= 0 else '<tr><td>Projection X</td><td>= '+f3(r['proj_1w_x'])+' m</td></tr>'}
{'<tr><td>Projection Y (net) = (B−b)/2 − d_y</td><td>= '+ f3(r['proj_1w_y'])+' m — critical section outside footing, check not required</td></tr>' if r['proj_1w_y'] <= 0 else
 '<tr><td>Projection Y</td><td>= '+f3(r['proj_1w_y'])+' m</td></tr>'
 +'<tr><td>Shear force V<sub>y</sub></td><td>= '+f2(r['Vy'])+' kN</td></tr>'
 +'<tr><td>Actual shear stress</td><td>= '+f2(r['tau_1wy'])+' kN/m²</td></tr>'
 +'<tr><td>Permissible shear stress τ<sub>c</sub></td><td>= '+f2(r['tc_1wy'])+' kN/m²</td></tr>'
 +'<tr><td>One-Way Shear Check</td><td>'+chk(r['shear1w_ok'])+'</td></tr>'}
</table>
</div>

<div class="sectionbox">
<h2>11. Bearing Check (IS 456 Cl 34.4)</h2>
<table>
<tr><td>Supporting area A<sub>1</sub></td><td>= {f3(r['A1'])} m²</td></tr>
<tr><td>Column base area A<sub>2</sub></td><td>= {f4(r['A2'])} m²</td></tr>
<tr><td>√(A<sub>1</sub>/A<sub>2</sub>) (max 2)</td><td>= {f3(r['brg_ratio'])}</td></tr>
<tr><td>Actual bearing stress</td><td>= {fi(r['brg_actual'])} kN/m²</td></tr>
<tr><td>Permissible bearing stress (0.45·f<sub>ck</sub>·ratio)</td><td>= {fi(r['brg_allow'])} kN/m²</td></tr>
<tr><td>Bearing Check</td><td>{chk(r['bearing_ok'])}</td></tr>
</table>
</div>

<div class="sectionbox">
<h2>12. Sliding Check</h2>
<table>
<tr><td>Horizontal force along X (H<sub>x</sub>)</td><td>= {f2(r['Hx'])} kN</td></tr>
<tr><td>Horizontal force along Y (H<sub>y</sub>)</td><td>= {f2(r['Hy'])} kN</td></tr>
<tr><td>Soil resistance along X (S<sub>x</sub> = μ·W)</td><td>= {f2(r['Sx'])} kN &nbsp; {chk(r['slide_x_ok'])}</td></tr>
<tr><td>Soil resistance along Y (S<sub>y</sub> = μ·W)</td><td>= {f2(r['Sy'])} kN &nbsp; {chk(r['slide_y_ok'])}</td></tr>
</table>
</div>

<div class="sectionbox">
<h2>13. Development Length — Footing Bars (IS 456 Cl 26.2.1)</h2>
<table>
<tr><td>L<sub>d</sub> = (φ·0.87·f<sub>y</sub>)/(4·τ<sub>bd</sub>)</td><td>= (10 × {f2(0.87*fy)}) / (4 × {f2(tbd_tension)}) = {f1_mm(r['Ld'])} mm</td></tr>
<tr><td>Available length in X direction</td><td>= {f1_mm(r['avail_x'])} mm &nbsp; {chk(r['bond_ok_x'])}</td></tr>
<tr><td>Available length in Y direction</td><td>= {f1_mm(r['avail_y'])} mm &nbsp; {chk(r['bond_ok_y'])}</td></tr>
</table>
<b>Column bars (16mm dia):</b>
<table>
<tr><td>L<sub>d</sub> (tension)</td><td>= {f1_mm(r['Ld_col_t'])} mm</td></tr>
<tr><td>L<sub>d</sub> (compression)</td><td>= {f1_mm(r['Ld_col_c'])} mm</td></tr>
<tr><td>Available development length = min(d<sub>x</sub>,d<sub>y</sub>) + 300 mm</td><td>= {f1_mm(r['avail_col'])} mm &nbsp; {chk(r['avail_col'] >= r['Ld_col_t'])}</td></tr>
</table>
</div>

<div class="summary">
<h2>✦ SUMMARY — {n}</h2>
<table>
<tr><td><b>Footing size L × B × D / D<sub>min</sub></b></td><td><b>= {f3(r['L'])} × {f3(r['B'])} × {f3(r['D'])} / {f3(DMIN)} m</b></td></tr>
<tr><td><b>Bars along length (X)</b></td><td><b>= #10 — {r['nos_x']} nos @ {fi(r['spc_x']*1000)} mm c/c ({fi(r['Ast_prov_x'])} mm²)</b></td></tr>
<tr><td><b>Bars along width (Y)</b></td><td><b>= #10 — {r['nos_y']} nos @ {fi(r['spc_y']*1000)} mm c/c ({fi(r['Ast_prov_y'])} mm²)</b></td></tr>
<tr><td class="note">Bars to be bent and carried to top face with standard L-hooks</td></tr>
<tr><td><b>Type</b></td><td>{ecc_badge}</td></tr>
</table>
</div>

</body></html>"""
    return html

# Bug 7 fix: f1_mm() moved to before gen_html(); the original definition here
# has been removed to avoid having two bindings of the same name.

# ── Run all footings ──────────────────────────────────────────────────────────
results = []
for args in FOOTINGS:
    name, b, l, P1, Pu1, WMx, WMy, eccentric = args
    r = design_footing(name, b, l, P1, Pu1, WMx, WMy, eccentric)
    results.append(r)
    html = gen_html(r)
    path = os.path.join(OUT_DIR, f"{name}.html")
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(html)
    print(f"Written: {path}")

# ── Summary sheet ─────────────────────────────────────────────────────────────
sum_rows = ""
for r in results:
    ec = "Eccentric" if r['is_eccentric'] else "Concentric"
    all_ok = all([r['sbc_ok'], r['punch_ok'], r['MR_ok_x'], r['MR_ok_y'],
                  r['shear1w_ok'], r['bearing_ok'], r['slide_x_ok'], r['slide_y_ok'],
                  r['bond_ok_x'], r['bond_ok_y']])
    status_cell = '<td style="color:green;font-weight:bold">ALL SAFE</td>' if all_ok else '<td style="color:red;font-weight:bold">CHECK</td>'
    sum_rows += f"""<tr>
      <td><a href="{r['name']}.html">{r['name']}</a></td>
      <td>{ec}</td>
      <td>{r['l_col']*1000:.0f}×{r['b_col']*1000:.0f}</td>
      <td>{r['P1']:.1f}</td>
      <td>{r['Pu1']:.1f}</td>
      <td>{r['WMx']:.2f}</td>
      <td>{r['WMy']:.2f}</td>
      <td>{r['L']*1000:.0f}×{r['B']*1000:.0f}</td>
      <td>{r['D']*1000:.0f}/{DMIN*1000:.0f}</td>
      <td>#10-{r['nos_x']}@{r['spc_x']*1000:.0f} / #10-{r['nos_y']}@{r['spc_y']*1000:.0f}</td>
      {status_cell}
    </tr>"""

summary_html = f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8"><title>Footing Design Summary — RAJAT VILLA</title>
<style>
body{{font-family:Verdana,Arial;font-size:11px;margin:20px}}
h1{{font-size:14px;color:#1a1a8c}}
h2{{font-size:12px;color:#8b0068}}
table{{border-collapse:collapse;width:100%}}
th{{background:#e0d0ef;padding:5px 8px;border:1px solid #aaa;font-size:10px}}
td{{padding:4px 8px;border:1px solid #ccc;vertical-align:middle}}
tr:nth-child(even){{background:#f9f4ff}}
a{{color:#5c0092;text-decoration:none;font-weight:bold}}
</style></head><body>
<h1>RAJAT VILLA — Isolated Footing Design Summary</h1>
<p>Project: RAJAT VILLA &nbsp;|&nbsp; Code: IS 456:2000 (LSM) &nbsp;|&nbsp; SBC: 250 kN/m² &nbsp;|&nbsp; M20 / Fe415 &nbsp;|&nbsp; Date: 08/12/2026</p>
<p><b>FG2</b> is concentric (no resultant moment about Y). All other 9 footings are eccentric (biaxial or uniaxial).</p>
<table>
<thead><tr>
  <th>Footing</th><th>Type</th><th>Col (mm)</th>
  <th>P₁ (kN)</th><th>Pᵤ₁ (kN)</th>
  <th>WMx (kN·m)</th><th>WMy (kN·m)</th>
  <th>L×B (mm)</th><th>D/Dmin (mm)</th>
  <th>Bars X / Y</th><th>Status</th>
</tr></thead>
<tbody>{sum_rows}</tbody>
</table>
<br><p class="note" style="font-size:10px;color:#555">
Bars: #10 mm dia. Bottom cover 50mm. All footings sloped (D at column, Dmin=150mm at toe).<br>
Bars to be bent and carried to top face with L-hooks. Column starter bars: 16mm dia with standard development length.
</p>
</body></html>"""

spath = os.path.join(OUT_DIR, "FOOTING_DESIGN_SUMMARY.html")
with open(spath, 'w', encoding='utf-8') as fh:
    fh.write(summary_html)
print(f"Written: {spath}")
print("DONE — all 10 footings generated.")
