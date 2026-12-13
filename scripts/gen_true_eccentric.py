"""
RAJAT VILLA — TRUE ECCENTRIC ISOLATED FOOTING DESIGN
IS 456:2000 (LSM)  |  Methodology from FootingBiaxial2.xls + FOOTINGS*ANALYSIS.xls

EXACT METHODOLOGY (from workbooks):
  q = P/A  ±  Muz/Zz  ±  Mux/Zx
  where:
    P   = total working load on footing base (column + footing SW + soil)
    A   = L × B  (footing plan area)
    Muz = moment about Z-axis at footing base centroid
        = column moment WMy  +  P_col × Xp     (Xp = pier offset from centroid in X)
    Mux = moment about X-axis at footing base centroid
        = column moment WMx  +  P_col × Yp     (Yp = pier offset from centroid in Y)
    Zz  = L²B/6  (section modulus about Z, bending in X direction)
    Zx  = B²L/6  (section modulus about X, bending in Y direction)

  For EDGE column (flush one boundary face):
    Column face sits at footing edge.
    Footing extends inward only: column centroid is at Xp or Yp = ±(half_foot - half_col).
    The large Xp/Yp creates a large resultant eccentricity => trapezoidal / triangular pressure.

  For CORNER column (flush two boundary faces):
    Both Xp AND Yp are at their maximum values.

  FOOTING SIZING:
    q_max = P/A × (1 + 6·|ex|/L + 6·|ey|/B) ≤ SBC  (all bearing, kern check)
    where ex = Muz_total/P,  ey = Mux_total/P
    Partial uplift (outside kern): use Czerniak/Wilson equations.
    For IS 456 boundary column design: size footing so FULL bearing is maintained.

  BM DESIGN (from workbook, IS 456 Cl 34.2.3.2):
    Mu = pe_max × c² / 2    (per unit width, at column face)
    where c = overhang = distance from column face to footing edge (INWARD side governs)

  ONE-WAY SHEAR (IS 456 Cl 33.2.4):
    Critical section at d from column face (inward side).

  TWO-WAY SHEAR (IS 456 Cl 31.6.3):
    Perimeter b0: full 4 sides for interior, 3 sides for edge, 2 sides for corner.

OUTPUT: RAJAT VILLA/FOOTING DESIGN/  FG1.html .. FG10.html + ECCENTRIC_SUMMARY.html
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import math, os

OUT = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\FOOTING DESIGN"
os.makedirs(OUT, exist_ok=True)

# ── Material & design constants ───────────────────────────────────────────────
fck   = 20.0        # N/mm²  M20
fy    = 415.0       # N/mm²  Fe415
SBC   = 250.0       # kN/m²  safe bearing capacity
COV   = 0.050       # m  clear cover (bottom)
BAR   = 0.012       # m  12mm footing bar (matches workbook)
CBAR  = 0.016       # m  16mm column bar
DMIN  = 0.150       # m  minimum depth at footing toe (sloped)
LF    = 1.50        # load factor  (1.5 DL + 1.5 LL)
gc    = 25.0        # kN/m³ concrete unit weight
gs    = 18.0        # kN/m³ soil unit weight
Df    = 1.5         # m  depth of footing below GL (foundation depth)
MU    = 0.40        # friction coefficient for sliding

k_xu  = 0.479                               # xu_max/d  Fe415
R_coef = 0.36*fck*k_xu*(1-0.42*k_xu)       # = 2.756  N/mm²  Mulim factor
tbd_t = 1.92    # N/mm²  M20 tension bond stress
tbd_c = 2.40    # N/mm²  M20 compression bond stress
PT_MIN = 0.12   # %  minimum steel  IS 456 Cl 26.5.2.1

# IS 456 Table 19 — τc for M20
_TC = [(0.15,0.28),(0.25,0.36),(0.50,0.48),(0.75,0.56),(1.00,0.62),
       (1.25,0.67),(1.50,0.72),(1.75,0.75),(2.00,0.79),(2.50,0.82),(3.00,0.82)]
def tau_c_IS456(pt):
    if pt <= _TC[0][0]: return _TC[0][1]
    for i in range(len(_TC)-1):
        p1,t1=_TC[i]; p2,t2=_TC[i+1]
        if p1<=pt<=p2: return t1+(t2-t1)*(pt-p1)/(p2-p1)
    return _TC[-1][1]

def rndup(x, s=0.025):
    return math.ceil(x/s)*s

# ── Footing data ──────────────────────────────────────────────────────────────
# Columns:
#   name, col_l(X-dim m), col_b(Y-dim m), P1(kN), Pu1(kN), WMx(kNm), WMy(kNm),
#   flush_x(bool: left/right boundary), flush_y(bool: front/rear boundary)
#
# flush_x=True  → column RIGHT face is AT footing edge (X-boundary)
#                  Xp = +(L/2 - col_l/2)  [column centroid to right of footing centroid]
# flush_y=True  → column FRONT/REAR face is AT footing edge (Y-boundary)
#                  Yp = +(B/2 - col_b/2)
#
# FG1,FG3  = front edge (flush_y only, front boundary)
# FG4,FG6  = left edge  (flush_x only, left boundary)
# FG5,FG7  = right edge (flush_x only, right boundary)
# FG9      = rear edge  (flush_y only, rear boundary)
# FG8,FG10 = corner     (flush_x AND flush_y)
# FG2      = interior concentric

FOOTINGS = [
 # name    col_l  col_b    P1       Pu1     WMx    WMy   fx     fy
 ("FG1",   0.300, 0.230,  509.10,  763.65,  4.89,  3.88, False, True ),
 ("FG2",   0.450, 0.380, 1181.78, 1772.67, 16.82,  0.00, False, False),
 ("FG3",   0.300, 0.230,  509.10,  763.65,  4.89,  3.88, False, True ),
 ("FG4",   0.450, 0.380,  917.08, 1375.62,  4.86, 26.09, True,  False),
 ("FG5",   0.450, 0.380,  917.08, 1375.62,  4.86, 26.09, True,  False),
 ("FG6",   0.450, 0.380,  941.51, 1412.27,  2.35, 26.84, True,  False),
 ("FG7",   0.525, 0.305,  941.51, 1412.27,  2.35, 26.84, True,  False),
 ("FG8",   0.300, 0.230,  300.26,  450.39,  2.52,  4.02, True,  True ),
 ("FG9",   0.450, 0.230,  791.54, 1187.31, 26.12,  0.00, False, True ),
 ("FG10",  0.300, 0.230,  300.26,  450.39,  2.52,  4.02, True,  True ),
]

# ── Core design ────────────────────────────────────────────────────────────────
def design(name, col_l, col_b, P1, Pu1, WMx, WMy, flush_x, flush_y):
    r = {}
    r.update(name=name, col_l=col_l, col_b=col_b, P1=P1, Pu1=Pu1,
             WMx=WMx, WMy=WMy, flush_x=flush_x, flush_y=flush_y)

    is_corner = flush_x and flush_y
    is_edge   = (flush_x or flush_y) and not is_corner
    is_centric= not flush_x and not flush_y

    if is_corner:   ftype_str = "CORNER — column at corner of footing pad (2 faces flush with plot boundaries)"
    elif is_edge:   ftype_str = ("EDGE — column flush with X-boundary (left/right plot edge)" if flush_x
                                 else "EDGE — column flush with Y-boundary (front/rear plot edge)")
    else:           ftype_str = "CONCENTRIC — interior column, footing spreads symmetrically"
    r['ftype_str'] = ftype_str

    Pw = P1 / 1.10          # working column load
    Sw = P1 - Pw
    r['Pw'] = Pw;  r['Sw'] = Sw

    # ── STEP 1: Size the footing ──────────────────────────────────────────────
    # Required area for axial load:  Af = P1/SBC
    Af = P1 / SBC
    r['Af'] = Af

    # For eccentric footing, the PHYSICAL eccentricity comes from the column offset.
    # The footing must be sized so q_max ≤ SBC.
    # We iterate L and B until the condition is satisfied.
    # Starting point:
    if is_centric:
        # square-ish start
        half = 0.5*(col_b - col_l)
        B_st = half + math.sqrt(half**2 + Af)
        L_st = Af / B_st
    else:
        L_st = rndup(math.sqrt(Af))
        B_st = rndup(math.sqrt(Af))

    # ── Analytical sizing for eccentric footing ───────────────────────────────
    # For flush_x (column at X-edge): Xp = L/2 - col_l/2
    #   q_max = P1/(L*B) + (WMy + P1*Xp)/(B*L²/6)
    #         = P1/(L*B) + (WMy + P1*(L/2-col_l/2)) * 6/(B*L²)
    #         = P1/(L*B) * (1 + 6*Xp/L) + 6*WMy/(B*L²)
    #         = P1*(4 - 3*col_l/L)/(L*B) + 6*WMy/(B*L²)   [since 1+6*Xp/L = 4-3*col_l/L]
    # Setting q_max = SBC and fixing B, solve for L (quadratic in L).
    # Similarly for flush_y.
    # For non-flush direction: standard sizing (q = P1/A, increase if needed).

    def solve_eccentric_dim(fixed_dim, flush_this, col_this, col_other, P, WM_this, other_dim):
        """
        Solve for the dimension in the flush direction analytically.
        flush_this: True if solving for the dimension with the eccentricity.
        col_this:   column dim in the direction we're solving.
        fixed_dim:  the other footing dimension (already set).
        WM_this:    working moment that varies along 'this' direction.
        Returns minimum dimension required (m), rounded up.
        """
        # q_max = P/(D*F) * (4 - 3*col/D) + 6*WM/(F*D²)  ≤ SBC
        # where D = unknown dim, F = fixed_dim
        # P*(4-3*col/D)/(D*F) + 6*WM/(F*D²) = SBC
        # P*4/D/F - 3*P*col/D²/F + 6*WM/F/D² = SBC
        # 4P/F / D - (3*P*col - 6*WM)/F / D² = SBC
        # SBC*D² - 4P/F*D + (3*P*col - 6*WM)/F = 0
        F = fixed_dim
        a_coef = SBC
        b_coef = -4*P/F
        c_coef = (3*P*col_this - 6*WM_this)/F
        disc = b_coef**2 - 4*a_coef*c_coef
        if disc < 0:
            # No real solution — increase fixed_dim
            return None
        D = (-b_coef + math.sqrt(disc)) / (2*a_coef)
        return rndup(max(D, col_this + 0.300))

    if is_centric:
        # Standard: start square, expand for moment eccentricities
        half = 0.5*(col_b - col_l)
        B = rndup(half + math.sqrt(half**2 + Af))
        L = rndup(Af / (B - 0.025) if B > 0.025 else math.sqrt(Af))
        L = rndup(max(L, col_l + 0.300))
        B = rndup(max(B, col_b + 0.300))
    elif flush_x and not flush_y:
        # Solve for L analytically, B from Af/L
        B = rndup(max(math.sqrt(Af), col_b + 0.300))
        for _ in range(40):
            L_sol = solve_eccentric_dim(B, True, col_l, col_b, P1, WMy, B)
            if L_sol is not None:
                L = L_sol; break
            B += 0.025
        B = rndup(max(Af/L, col_b + 0.300))
    elif flush_y and not flush_x:
        # Solve for B analytically, L from Af/B
        L = rndup(max(math.sqrt(Af), col_l + 0.300))
        for _ in range(40):
            B_sol = solve_eccentric_dim(L, True, col_b, col_l, P1, WMx, L)
            if B_sol is not None:
                B = B_sol; break
            L += 0.025
        L = rndup(max(Af/B, col_l + 0.300))
    else:  # corner: both flush
        # Iterate both dimensions together
        L = rndup(max(math.sqrt(Af)*1.2, col_l + 0.300))
        B = rndup(max(math.sqrt(Af)*1.2, col_b + 0.300))
        for _ in range(100):
            Ap = L*B
            Xp = L/2 - col_l/2;  Yp = B/2 - col_b/2
            Muz = WMy + P1*Xp;   Mux = WMx + P1*Yp
            q_x = P1*(4-3*col_l/L)/(L*B) + 6*abs(WMy)/(B*L**2) + abs(Mux)/(L*B**2/6)
            q_y = P1*(4-3*col_b/B)/(L*B) + 6*abs(WMx)/(L*B**2) + abs(Muz)/(B*L**2/6)
            q_tot = Pu1/Ap * 0  # just check combined
            q_all = P1/Ap + abs(Muz)/(B*L**2/6) + abs(Mux)/(L*B**2/6)
            if q_all <= SBC: break
            if abs(Muz)/(B*L**2/6) >= abs(Mux)/(L*B**2/6):
                L += 0.025
            else:
                B += 0.025

    L = rndup(max(L, col_l + 0.300))
    B = rndup(max(B, col_b + 0.300))

    def pier_offset(L, B):
        Xp = (L/2 - col_l/2) if flush_x else 0.0
        Yp = (B/2 - col_b/2) if flush_y else 0.0
        return Xp, Yp

    def bearing_check(L, B):
        Ap = L * B
        Xp, Yp = pier_offset(L, B)
        Muz_tot = WMy + P1 * Xp
        Mux_tot = WMx + P1 * Yp
        Zz = B * L**2 / 6
        Zx = L * B**2 / 6
        q_axial = P1 / Ap
        q_mz    = abs(Muz_tot) / Zz if Zz > 0 else 0
        q_mx    = abs(Mux_tot) / Zx if Zx > 0 else 0
        q_max   = q_axial + q_mz + q_mx
        q_min   = q_axial - q_mz - q_mx
        ex = Muz_tot / P1
        ey = Mux_tot / P1
        return q_max, q_min, ex, ey, Muz_tot, Mux_tot, Xp, Yp

    # Fine-tune: small increments to satisfy SBC exactly
    for _ in range(80):
        q_max_w, q_min_w, ex, ey, Muz_w, Mux_w, Xp, Yp = bearing_check(L, B)
        if q_max_w <= SBC * 1.001:
            break
        # Increase the non-diverging direction first
        if not flush_x: L += 0.025
        elif not flush_y: B += 0.025
        else:
            if abs(Muz_w)/(B*L**2/6) >= abs(Mux_w)/(L*B**2/6): L += 0.025
            else: B += 0.025

    L = rndup(L);  B = rndup(B)
    Ap = L * B
    q_max_w, q_min_w, ex, ey, Muz_w, Mux_w, Xp, Yp = bearing_check(L, B)

    r.update(L=L, B=B, Ap=Ap, Xp=Xp, Yp=Yp,
             ex=ex, ey=ey, Muz_w=Muz_w, Mux_w=Mux_w,
             q_max_w=q_max_w, q_min_w=q_min_w,
             sbc_ok=(q_max_w <= SBC * 1.001))

    # ── STEP 2: Section moduli ────────────────────────────────────────────────
    Zz = B * L**2 / 6
    Zx = L * B**2 / 6
    r['Zz'] = Zz;  r['Zx'] = Zx

    # ── STEP 3: Ultimate pressures ────────────────────────────────────────────
    # Total ultimate moments at footing centroid
    Muz_u = WMy*LF + Pu1*Xp
    Mux_u = WMx*LF + Pu1*Yp
    q_u1  = Pu1 / Ap
    q_u_mz= abs(Muz_u) / Zz if Zz>0 else 0
    q_u_mx= abs(Mux_u) / Zx if Zx>0 else 0
    q_max_u = q_u1 + q_u_mz + q_u_mx
    q_min_u = q_u1 - q_u_mz - q_u_mx
    ex_u = Muz_u / Pu1
    ey_u = Mux_u / Pu1
    r.update(Muz_u=Muz_u, Mux_u=Mux_u, q_max_u=q_max_u, q_min_u=q_min_u,
             ex_u=ex_u, ey_u=ey_u)

    # ── STEP 4: Depth from two-way (punching) shear ───────────────────────────
    betaC = min(col_b,col_l) / max(col_b,col_l)
    ks    = min(1.0, 0.5+betaC)
    tau_p = 0.25*math.sqrt(fck)*1000  # kN/m²  (1118 kN/m²)
    tau_allow_punch = ks * tau_p
    r['tau_allow_punch'] = tau_allow_punch

    # Critical perimeter:
    # Interior: b0 = 2*(col_l + col_b + 2d)
    # Edge (1 face flush): b0 = col_l + 2*col_b + 4d  OR  2*col_l + col_b + 4d
    # Corner (2 faces flush): b0 = col_l + col_b + 2d
    d = 0.200
    for _ in range(400):
        if is_centric:
            b0 = 2*(col_l + col_b + 2*d)
        elif is_corner:
            b0 = col_l + col_b + 2*d
        elif flush_x:
            b0 = 2*col_l + col_b + 4*d
        else:  # flush_y
            b0 = col_l + 2*col_b + 4*d
        # Punching shear force (conservative: uniform pressure)
        Vp = max(0, Pu1 * (1 - (col_l+d)*(col_b+d)/Ap))
        tau_v = Vp / (b0*d) if b0*d>0 else 999
        if tau_v <= tau_allow_punch:
            break
        d += 0.005

    D = rndup(max(d + COV + BAR/2, 0.300))
    d_x = D - COV - BAR/2        # outer layer (X bars)
    d_y = D - COV - BAR - BAR/2  # inner layer (Y bars)
    r.update(D=D, d_x=d_x, d_y=d_y)

    # Recompute punching with final D
    d_eff = d_x
    if is_centric:
        b0_f = 2*(col_l + col_b + 2*d_eff)
    elif is_corner:
        b0_f = col_l + col_b + 2*d_eff
    elif flush_x:
        b0_f = 2*col_l + col_b + 4*d_eff
    else:
        b0_f = col_l + 2*col_b + 4*d_eff
    Vp_f = max(0, Pu1*(1-(col_l+d_eff)*(col_b+d_eff)/Ap))
    tau_v_f = Vp_f/(b0_f*d_eff) if b0_f*d_eff>0 else 0
    r.update(b0=b0_f, Vp=Vp_f, tau_v=tau_v_f, punch_ok=(tau_v_f<=tau_allow_punch))

    # ── STEP 5: BM at column face — WORKBOOK METHOD ───────────────────────────
    # From FootingBiaxial2.xls:
    #   Mu = pe_max × c² / 2    (per unit width, at column face)
    #   where c = overhang from column face to footing edge
    #
    # For edge/corner column:
    #   INWARD overhang  (large): ci_x = L - col_l/2  (from boundary face to far edge)
    #                            ci_y = B - col_b/2
    #   BOUNDARY overhang (tiny): cb_x = col_l/2
    #                            cb_y = col_b/2
    #   BM = pe_max × max(ci, cb)² / 2  × perpendicular_width
    #   The INWARD side governs since ci >> cb.

    pe_max = q_max_u   # maximum ultimate effective soil pressure
    pe_min = q_min_u

    # Overhang along X (from column face to footing edge)
    if flush_x:
        c_x_bnd = col_l / 2           # tiny boundary side
        c_x_in  = L - col_l/2         # large inward side
    else:
        c_x_bnd = (L - col_l)/2
        c_x_in  = (L - col_l)/2       # symmetric

    if flush_y:
        c_y_bnd = col_b / 2
        c_y_in  = B - col_b/2
    else:
        c_y_bnd = (B - col_b)/2
        c_y_in  = (B - col_b)/2

    # Design overhang (inward governs)
    c_x = c_x_in
    c_y = c_y_in

    # BM per unit width (workbook formula: pe_max × c²/2)
    Mux_per_m = pe_max * c_x**2 / 2    # kN·m per m width (spanning in X, bending in Y)
    Muy_per_m = pe_max * c_y**2 / 2    # kN·m per m width (spanning in Y, bending in X)

    # Total design BM over full footing width
    Mux_design = Mux_per_m * B         # kN·m
    Muy_design = Muy_per_m * L         # kN·m

    r.update(c_x=c_x, c_y=c_y, c_x_bnd=c_x_bnd, c_y_bnd=c_y_bnd,
             Mux_per_m=Mux_per_m, Muy_per_m=Muy_per_m,
             Mux_design=Mux_design, Muy_design=Muy_design)

    # ── STEP 6: Mulim check ───────────────────────────────────────────────────
    Mulim_x = R_coef * B * (d_x*1000)**2 / 1e6    # kN·m
    Mulim_y = R_coef * L * (d_y*1000)**2 / 1e6
    r.update(Mulim_x=Mulim_x, Mulim_y=Mulim_y,
             section_ok_x=Mux_design<=Mulim_x, section_ok_y=Muy_design<=Mulim_y)

    # ── STEP 7: Steel design (workbook method) ────────────────────────────────
    def calc_steel(Mu_kNm, width_m, d_m):
        """IS 456 Annex G steel area, 12mm bars."""
        bar_a = math.pi*(BAR*1000)**2/4   # mm²  = 113.1 mm²
        CSa = width_m * d_m               # m²
        val = 1 - (4.6*Mu_kNm*1e6)/(fck * width_m*1000 * (d_m*1000)**2)
        if val >= 0:
            Ast_c = 0.5*(fck/fy)*(1-math.sqrt(val))*CSa*1e6
        else:
            Ast_c = 0.0
        Ast_min = PT_MIN/100 * CSa * 1e6
        Ast_req = max(Ast_c, Ast_min)
        nos = max(8, math.ceil(Ast_req/bar_a))
        avail = width_m - BAR - 2*COV    # m
        spc = avail/(nos-1) if nos>1 else avail
        while spc > 0.200 and nos < 100:
            nos += 1
            spc = avail/(nos-1)
        Ast_prov = nos * bar_a
        pt = Ast_prov / (width_m*1000 * d_m*1000) * 100
        return Ast_req, Ast_prov, nos, spc, pt

    Ax_req, Ax_prov, nos_x, spc_x, pt_x = calc_steel(Mux_design, B, d_x)
    Ay_req, Ay_prov, nos_y, spc_y, pt_y = calc_steel(Muy_design, L, d_y)
    r.update(Ax_req=Ax_req, Ax_prov=Ax_prov, nos_x=nos_x, spc_x=spc_x, pt_x=pt_x)
    r.update(Ay_req=Ay_req, Ay_prov=Ay_prov, nos_y=nos_y, spc_y=spc_y, pt_y=pt_y)

    # ── STEP 8: One-way shear (workbook: at distance d from column face) ──────
    # Inward side governs (larger overhang)
    def oneway(c_proj, dim_perp, Ast_prov_mm2, d_m):
        net = c_proj - d_m
        if net <= 0:
            return True, 0, 0, 0, net
        Vs = pe_max * net * dim_perp      # kN
        Ar = dim_perp * d_m               # m²
        tv = Vs / Ar                      # kN/m²
        pt = (Ast_prov_mm2 / (dim_perp*1000 * d_m*1000)) * 100
        tc = tau_c_IS456(pt) * 1000       # kN/m²
        return tv<=tc, tv, tc, Vs, net

    ok_x, tv_x, tc_x, Vs_x, net_x = oneway(c_x, B, Ax_prov, d_x)
    ok_y, tv_y, tc_y, Vs_y, net_y = oneway(c_y, L, Ay_prov, d_y)
    r.update(ok_1wx=ok_x, tv_x=tv_x, tc_x=tc_x, Vs_x=Vs_x, net_x=net_x)
    r.update(ok_1wy=ok_y, tv_y=tv_y, tc_y=tc_y, Vs_y=Vs_y, net_y=net_y)

    # ── STEP 9: Bearing check ─────────────────────────────────────────────────
    A1 = min((col_l+4*D)*(col_b+4*D), Ap)
    A2 = col_l * col_b
    brg_ratio = min(2.0, math.sqrt(A1/A2))
    brg_act   = Pu1/A2
    brg_allow = 0.45*fck*brg_ratio*1000
    r.update(A1=A1, A2=A2, brg_ratio=brg_ratio,
             brg_act=brg_act, brg_allow=brg_allow, brg_ok=brg_act<=brg_allow)

    # ── STEP 10: Development length ───────────────────────────────────────────
    sigma_s = 0.87*fy
    Ld_bar = (BAR*1000*sigma_s)/(4*tbd_t)       # mm  for 12mm bar
    avail_x = max(c_x, c_x_bnd)*1000 - COV*1000  # mm inward side
    avail_y = max(c_y, c_y_bnd)*1000 - COV*1000
    Ld_col_t = (CBAR*1000*sigma_s)/(4*tbd_t)
    Ld_col_c = (CBAR*1000*sigma_s)/(4*tbd_c)
    avail_col = min(d_x,d_y)*1000 + 300
    r.update(Ld_bar=Ld_bar, avail_x=avail_x, avail_y=avail_y,
             bond_ok_x=avail_x>=Ld_bar, bond_ok_y=avail_y>=Ld_bar,
             Ld_col_t=Ld_col_t, Ld_col_c=Ld_col_c, avail_col=avail_col,
             col_bond_ok=avail_col>=Ld_col_t)

    # ── STEP 11: Sliding ──────────────────────────────────────────────────────
    Wf  = gc * L * B * D * 0.5     # kN  sloped footing self-weight (avg depth)
    W_s = Pu1 + LF*Wf
    Hx  = LF * WMy / 3.3           # base shear X from column moment
    Hy  = LF * WMx / 3.3           # base shear Y
    Sx  = MU * W_s
    Sy  = MU * W_s
    r.update(Wf=Wf, Hx=abs(Hx), Hy=abs(Hy), Sx=Sx, Sy=Sy,
             slide_ok_x=Sx>=abs(Hx), slide_ok_y=Sy>=abs(Hy))

    return r

# ── ASCII plan schematic ───────────────────────────────────────────────────────
def ascii_plan(r):
    L, B = r['L'], r['B']
    cl, cb = r['col_l'], r['col_b']
    fx, fy = r['flush_x'], r['flush_y']
    W, H = 26, 13
    g = [[' ']*W for _ in range(H)]
    for x in range(W): g[0][x]='─'; g[H-1][x]='─'
    for y in range(H): g[y][0]='│'; g[y][W-1]='│'
    g[0][0]='┌'; g[0][W-1]='┐'; g[H-1][0]='└'; g[H-1][W-1]='┘'
    # column position
    if   not fx and not fy: cx,cy = W//2, H//2
    elif fx  and not fy:    cx,cy = 1,    H//2
    elif not fx and fy:     cx,cy = W//2, H-2
    else:                   cx,cy = 1,    H-2
    for dy in range(-1,2):
        for dx in range(-1,2):
            nx,ny = cx+dx, cy+dy
            if 0<nx<W-1 and 0<ny<H-1: g[ny][nx]='█'
    lines = [''.join(row) for row in g]
    info = [
        f"  Footing: L={L*1000:.0f}mm × B={B*1000:.0f}mm",
        f"  Column (l×b): {cl*1000:.0f}×{cb*1000:.0f}mm",
        f"  Offset Xp={r['Xp']*1000:.0f}mm, Yp={r['Yp']*1000:.0f}mm from centroid",
        f"  ex={r['ex']*1000:.1f}mm  ey={r['ey']*1000:.1f}mm (resultant eccentricity)",
        f"  █ = column position",
    ]
    bnd = []
    if fx:  bnd.append("← LEFT FACE FLUSH WITH PLOT BOUNDARY")
    if fy:  bnd.append("↓ BOTTOM FACE FLUSH WITH PLOT BOUNDARY")
    if bnd: info.append("  " + "  |  ".join(bnd))
    return '\n'.join(lines + info)

# ── HTML output ────────────────────────────────────────────────────────────────
CSS = """
body{font-family:Verdana,Arial,sans-serif;font-size:11px;margin:24px;color:#222}
h1{font-size:14px;color:#1a1a8c;margin:4px 0 8px}
h2{font-size:12px;color:#8b0068;border-bottom:1px solid #d0a0d0;padding-bottom:2px;margin:10px 0 4px}
table.hdr{margin-bottom:6px}
table.d{border-collapse:collapse;width:100%;margin-bottom:0}
table.d td{padding:3px 10px;vertical-align:top}
table.d tr:nth-child(even){background:#faf5ff}
.box{border:1px solid #d090d0;padding:8px 10px;margin-bottom:12px;border-radius:4px}
.sum{border:2px solid #8b0068;padding:10px;margin:14px 0;background:#fff8ff;border-radius:4px}
.ok{color:#006600;font-weight:bold}
.fail{color:#cc0000;font-weight:bold}
.note{font-size:10px;color:#555}
.badge{font-weight:bold;padding:2px 7px;border-radius:3px;font-size:10px}
.edge{background:#fff0d0;color:#8b4000;border:1px solid #d0a000}
.corner{background:#ffd0d0;color:#800000;border:1px solid #cc0000}
.centric{background:#d0f0d0;color:#004000;border:1px solid #008000}
pre.asc{background:#111;color:#0f0;padding:10px;font-size:11px;line-height:1.5;border-radius:4px;display:inline-block}
hr{border:0;border-top:1px solid #c090c0;margin:8px 0}
"""

def chk(v): return '<span class="ok">✓ SAFE</span>' if v else '<span class="fail">✗ FAIL</span>'
def f2(x):  return f"{x:.2f}"
def f3(x):  return f"{x:.3f}"
def f4(x):  return f"{x:.4f}"
def fi(x):  return f"{round(x)}"
def fmm(x): return f"{x:.1f}"

def html_page(r):
    n  = r['name']
    fx = r['flush_x'];  fy = r['flush_y']
    is_corner  = fx and fy
    is_centric = not fx and not fy
    if is_corner:  badge_cls,badge_txt = 'corner','CORNER — 2 faces flush'
    elif is_centric: badge_cls,badge_txt = 'centric','CONCENTRIC — Interior'
    else:          badge_cls,badge_txt = 'edge','EDGE — 1 face flush'

    all_ok = all([r['sbc_ok'], r['punch_ok'], r['ok_1wx'], r['ok_1wy'],
                  r['brg_ok'], r['bond_ok_x'], r['bond_ok_y'], r['col_bond_ok'],
                  r['slide_ok_x'], r['slide_ok_y']])

    asc = ascii_plan(r).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')

    return f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>{n} — Eccentric Footing | RAJAT VILLA</title>
<style>{CSS}</style></head><body>

<table class="hdr"><tr>
  <td><b style="color:#5c0092">PROJECT</b> : <b>RAJAT VILLA</b> &nbsp;|&nbsp;
      <b style="color:#5c0092">FOOTING</b> : <b>{n}</b> &nbsp;
      <span class="badge {badge_cls}">{badge_txt}</span></td>
  <td width="40"></td>
  <td><b style="color:#5c0092">CODE</b> : IS 456:2000 (LSM) &nbsp;|&nbsp; <b>DATE</b> : 08/12/2026</td>
</tr></table>
<hr>
<h1>Isolated Footing Design — {n} &nbsp; | &nbsp; {r['ftype_str']}</h1>

<div class="box">
<h2>⬛ Footing Plan — Column Position</h2>
<pre class="asc">{asc}</pre>
<p class="note"><b>Key principle:</b> The column is NOT at the footing centroid.
The physical offset (Xp, Yp) creates a large resultant eccentricity in the soil pressure
diagram — q varies from q_max (inward, heavily loaded) to q_min (at boundary face).
Footing is sized so q_max ≤ SBC despite this eccentricity. BM design uses pe_max × c²/2
(workbook method from FootingBiaxial2.xls, IS 456:2000) with the INWARD overhang governing.</p>
</div>

<div class="box">
<h2>1. Input Data</h2>
<table class="d">
<tr><td>Column size (l × b) = X × Y</td><td>= {fi(r['col_l']*1000)} × {fi(r['col_b']*1000)} mm</td></tr>
<tr><td>SBC of soil</td><td>= {f2(SBC)} kN/m²</td></tr>
<tr><td>Materials</td><td>= M20 (fck={f2(fck)} N/mm²) / Fe415 (fy={f2(fy)} N/mm²)</td></tr>
<tr><td>Footing bar dia</td><td>= {fi(BAR*1000)} mm</td></tr>
<tr><td>Column bar dia</td><td>= {fi(CBAR*1000)} mm</td></tr>
<tr><td>Bottom cover</td><td>= {fi(COV*1000)} mm</td></tr>
<tr><td>Load combination</td><td>= 1.50 DL + 1.50 LL</td></tr>
</table>
</div>

<div class="box">
<h2>2. Loads on Footing</h2>
<table class="d">
<tr><td>Working column load (Pw = P1/1.1)</td><td>= {f2(r['Pw'])} kN</td></tr>
<tr><td>Self weight of footing (Sw = 10% Pw)</td><td>= {f2(r['Sw'])} kN</td></tr>
<tr><td><b>Total working load P1 = Pw + Sw</b></td><td><b>= {f2(r['P1'])} kN</b></td></tr>
<tr><td><b>Total ultimate load Pu1</b></td><td><b>= {f2(r['Pu1'])} kN</b></td></tr>
<tr><td>Working moment WMx (about X-axis, from column analysis)</td><td>= {f2(r['WMx'])} kN·m</td></tr>
<tr><td>Working moment WMy (about Y-axis, from column analysis)</td><td>= {f2(r['WMy'])} kN·m</td></tr>
</table>
</div>

<div class="box">
<h2>3. Footing Plan Size & Physical Eccentricity</h2>
<table class="d">
<tr><td>Required area for axial load (Af = P1/SBC)</td><td>= {f3(r['Af'])} m²</td></tr>
<tr><td style="color:#8b0000"><b>Column offset from footing centroid in X (Xp)</b></td>
    <td style="color:#8b0000"><b>= {fmm(r['Xp']*1000)} mm &nbsp; = {f3(r['Xp'])} m</b></td></tr>
<tr><td style="color:#8b0000"><b>Column offset from footing centroid in Y (Yp)</b></td>
    <td style="color:#8b0000"><b>= {fmm(r['Yp']*1000)} mm &nbsp; = {f3(r['Yp'])} m</b></td></tr>
<tr><td class="note" colspan=2>These are the TRUE physical eccentricities. STRUDS places the column at the centroid (zero offset) — that design is wrong for boundary columns.</td></tr>
<tr><td>Total moment about Z at footing centroid (Muz = WMy + P1·Xp)</td>
    <td>= {f2(r['WMy'])} + {f2(r['P1'])}×{f3(r['Xp'])} = <b>{f2(r['Muz_w'])} kN·m</b></td></tr>
<tr><td>Total moment about X at footing centroid (Mux = WMx + P1·Yp)</td>
    <td>= {f2(r['WMx'])} + {f2(r['P1'])}×{f3(r['Yp'])} = <b>{f2(r['Mux_w'])} kN·m</b></td></tr>
<tr><td>Section modulus Zz = B·L²/6</td><td>= {f3(r['Zz'])} m³</td></tr>
<tr><td>Section modulus Zx = L·B²/6</td><td>= {f3(r['Zx'])} m³</td></tr>
<tr><td><b>Resultant eccentricity ex = Muz/P1</b></td><td><b>= {fmm(r['ex']*1000)} mm</b></td></tr>
<tr><td><b>Resultant eccentricity ey = Mux/P1</b></td><td><b>= {fmm(r['ey']*1000)} mm</b></td></tr>
<tr><td><b>Footing size L × B  PROVIDED</b></td>
    <td><b>= {fi(r['L']*1000)} × {fi(r['B']*1000)} mm</b></td></tr>
<tr><td>Area provided (Ap = L × B)</td><td>= {f3(r['Ap'])} m²</td></tr>
</table>
</div>

<div class="box">
<h2>4. SBC Check — Working Level (IS 456 Cl 34.1)</h2>
<p class="note">q = P1/A ± Muz/Zz ± Mux/Zx &nbsp;(rigid footing, linear soil pressure)</p>
<table class="d">
<tr><td>q_axial = P1/Ap</td><td>= {f2(r['P1']/r['Ap'])} kN/m²</td></tr>
<tr><td>q_mz = |Muz|/Zz &nbsp;(bending in X from column offset + WMy)</td>
    <td>= {f2(abs(r['Muz_w'])/r['Zz'])} kN/m²</td></tr>
<tr><td>q_mx = |Mux|/Zx &nbsp;(bending in Y from column offset + WMx)</td>
    <td>= {f2(abs(r['Mux_w'])/r['Zx'])} kN/m²</td></tr>
<tr><td><b>q_max (working)</b></td><td><b>= {f2(r['q_max_w'])} kN/m² &nbsp; ≤ SBC {f2(SBC)} kN/m² &nbsp; {chk(r['sbc_ok'])}</b></td></tr>
<tr><td>q_min (working)</td><td>= {f2(r['q_min_w'])} kN/m² &nbsp;{'— tension, partial bearing' if r['q_min_w']<0 else '— full bearing ✓'}</td></tr>
</table>
</div>

<div class="box">
<h2>5. Ultimate Upward Pressures</h2>
<table class="d">
<tr><td>Muz_u = 1.5×WMy + Pu1×Xp</td>
    <td>= {f2(r['WMy']*LF)} + {f2(r['Pu1'])}×{f3(r['Xp'])} = {f2(r['Muz_u'])} kN·m</td></tr>
<tr><td>Mux_u = 1.5×WMx + Pu1×Yp</td>
    <td>= {f2(r['WMx']*LF)} + {f2(r['Pu1'])}×{f3(r['Yp'])} = {f2(r['Mux_u'])} kN·m</td></tr>
<tr><td><b>q_max (ultimate) = Pu1/Ap + |Muz_u|/Zz + |Mux_u|/Zx</b></td>
    <td><b>= {f2(r['q_max_u'])} kN/m²</b></td></tr>
<tr><td>q_min (ultimate)</td><td>= {f2(r['q_min_u'])} kN/m²</td></tr>
</table>
</div>

<div class="box">
<h2>6. Depth — Two-Way (Punching) Shear (IS 456 Cl 31.6.3)</h2>
<p class="note">
{'Edge col: critical perimeter on <b>3 sides</b> (1 face at footing boundary edge).' if not r['flush_x']^True and (r['flush_x'] or r['flush_y']) and not (r['flush_x'] and r['flush_y']) else ''}
{'Corner col: critical perimeter on <b>2 sides</b> (2 faces at boundary edges).' if r['flush_x'] and r['flush_y'] else ''}
{'Interior col: full <b>4-sided</b> perimeter.' if not r['flush_x'] and not r['flush_y'] else ''}
</p>
<table class="d">
<tr><td>βc = {fmm(min(r['col_b'],r['col_l'])/max(r['col_b'],r['col_l'])*100)}% &nbsp; ks = {f3(min(1.0,0.5+min(r['col_b'],r['col_l'])/max(r['col_b'],r['col_l'])))}</td>
    <td>Allowable punch stress = {f2(r['tau_allow_punch'])} kN/m²</td></tr>
<tr><td>Critical perimeter b₀</td><td>= {f3(r['b0'])} m</td></tr>
<tr><td><b>Footing depth D</b></td><td><b>= {fi(r['D']*1000)} mm &nbsp; (d_x={fi(r['d_x']*1000)} mm, d_y={fi(r['d_y']*1000)} mm)</b></td></tr>
<tr><td>Punching shear Vp</td><td>= {f2(r['Vp'])} kN</td></tr>
<tr><td>Actual punching shear stress</td><td>= {f2(r['tau_v'])} kN/m² &nbsp; {chk(r['punch_ok'])}</td></tr>
</table>
</div>

<div class="box">
<h2>7. Bending Moment Design (IS 456 Cl 34.2.3.2 | Workbook Method)</h2>
<p class="note">Mu = pe_max × c² / 2 &nbsp;(per unit width at column face, inward overhang governs)</p>
<table class="d">
<tr><td>Inward overhang along X: c_x = {f3(r['c_x'])} m &nbsp;(boundary side: {fmm(r['c_x_bnd']*1000)} mm)</td><td></td></tr>
<tr><td>Inward overhang along Y: c_y = {f3(r['c_y'])} m &nbsp;(boundary side: {fmm(r['c_y_bnd']*1000)} mm)</td><td></td></tr>
<tr><td>pe_max (ultimate) = {f2(r['q_max_u'])} kN/m²</td><td></td></tr>
<tr><td>Mux/m = pe_max × c_x² / 2</td>
    <td>= {f2(r['q_max_u'])} × {f3(r['c_x'])}² / 2 = <b>{f2(r['Mux_per_m'])} kN·m/m</b></td></tr>
<tr><td><b>Design Mux = Mux/m × B</b></td>
    <td><b>= {f2(r['Mux_per_m'])} × {f3(r['B'])} = {f2(r['Mux_design'])} kN·m &nbsp; ≤ Mulim {f2(r['Mulim_x'])} kN·m &nbsp; {chk(r['section_ok_x'])}</b></td></tr>
<tr><td>Muy/m = pe_max × c_y² / 2</td>
    <td>= {f2(r['q_max_u'])} × {f3(r['c_y'])}² / 2 = <b>{f2(r['Muy_per_m'])} kN·m/m</b></td></tr>
<tr><td><b>Design Muy = Muy/m × L</b></td>
    <td><b>= {f2(r['Muy_per_m'])} × {f3(r['L'])} = {f2(r['Muy_design'])} kN·m &nbsp; ≤ Mulim {f2(r['Mulim_y'])} kN·m &nbsp; {chk(r['section_ok_y'])}</b></td></tr>
</table>
</div>

<div class="box">
<h2>8. Steel Reinforcement (IS 456 Annex G)</h2>
<table class="d">
<tr><td colspan=2><b>Bottom bars along X (spanning in X, effective width B = {fi(r['B']*1000)} mm, depth d_x = {fi(r['d_x']*1000)} mm):</b></td></tr>
<tr><td>Required Ast_x</td><td>= {fi(r['Ax_req'])} mm²</td></tr>
<tr><td><b>Provide #12 mm — {r['nos_x']} nos @ {fi(r['spc_x']*1000)} mm c/c ({fi(r['Ax_prov'])} mm²) | pt = {r['pt_x']:.3f}%</b></td>
    <td>{'Spacing ≤ 200 mm ✓' if r['spc_x']<=0.200 else '⚠ Spacing > 200 mm'}</td></tr>
<tr><td colspan=2><b>Bottom bars along Y (spanning in Y, effective width L = {fi(r['L']*1000)} mm, depth d_y = {fi(r['d_y']*1000)} mm):</b></td></tr>
<tr><td>Required Ast_y</td><td>= {fi(r['Ay_req'])} mm²</td></tr>
<tr><td><b>Provide #12 mm — {r['nos_y']} nos @ {fi(r['spc_y']*1000)} mm c/c ({fi(r['Ay_prov'])} mm²) | pt = {r['pt_y']:.3f}%</b></td>
    <td>{'Spacing ≤ 200 mm ✓' if r['spc_y']<=0.200 else '⚠ Spacing > 200 mm'}</td></tr>
</table>
</div>

<div class="box">
<h2>9. One-Way Shear (IS 456 Cl 33.2.4.1)</h2>
<table class="d">
<tr><td>Net projection along X (c_x − d_x)</td>
    <td>= {f3(r['c_x'])} − {f3(r['d_x'])} = {f3(r['net_x'])} m
    {'— critical section outside footing ✓' if r['net_x']<=0 else ''}</td></tr>
{'<tr><td>Shear Vs_x</td><td>= '+f2(r["Vs_x"])+' kN</td></tr><tr><td>tv_x / tc_x</td><td>= '+f2(r["tv_x"])+' / '+f2(r["tc_x"])+' kN/m² &nbsp; '+chk(r["ok_1wx"])+'</td></tr>' if r['net_x']>0 else ''}
<tr><td>Net projection along Y (c_y − d_y)</td>
    <td>= {f3(r['c_y'])} − {f3(r['d_y'])} = {f3(r['net_y'])} m
    {'— critical section outside footing ✓' if r['net_y']<=0 else ''}</td></tr>
{'<tr><td>Shear Vs_y</td><td>= '+f2(r["Vs_y"])+' kN</td></tr><tr><td>tv_y / tc_y</td><td>= '+f2(r["tv_y"])+' / '+f2(r["tc_y"])+' kN/m² &nbsp; '+chk(r["ok_1wy"])+'</td></tr>' if r['net_y']>0 else ''}
</table>
</div>

<div class="box">
<h2>10. Bearing Check (IS 456 Cl 34.4)</h2>
<table class="d">
<tr><td>A1 = min[(col_l+4D)(col_b+4D), Ap]</td><td>= {f3(r['A1'])} m²</td></tr>
<tr><td>A2 = col_l × col_b</td><td>= {f4(r['A2'])} m²</td></tr>
<tr><td>√(A1/A2) ≤ 2</td><td>= {f3(r['brg_ratio'])}</td></tr>
<tr><td>Actual bearing stress (Pu1/A2)</td><td>= {fi(r['brg_act'])} kN/m²</td></tr>
<tr><td>Permissible (0.45 fck × ratio × 1000)</td><td>= {fi(r['brg_allow'])} kN/m²</td></tr>
<tr><td>Bearing</td><td>{chk(r['brg_ok'])}</td></tr>
</table>
</div>

<div class="box">
<h2>11. Development Length (IS 456 Cl 26.2.1)</h2>
<table class="d">
<tr><td>Ld (12mm bar, tension)</td><td>= {fmm(r['Ld_bar'])} mm</td></tr>
<tr><td>Available in X (inward overhang − cover)</td><td>= {fmm(r['avail_x'])} mm &nbsp; {chk(r['bond_ok_x'])}</td></tr>
<tr><td>Available in Y (inward overhang − cover)</td><td>= {fmm(r['avail_y'])} mm &nbsp; {chk(r['bond_ok_y'])}</td></tr>
<tr><td>Ld_col (16mm, tension / compression)</td><td>= {fmm(r['Ld_col_t'])} / {fmm(r['Ld_col_c'])} mm</td></tr>
<tr><td>Available for col bars = d_eff + 300</td><td>= {fmm(r['avail_col'])} mm &nbsp; {chk(r['col_bond_ok'])}</td></tr>
</table>
</div>

<div class="box">
<h2>12. Sliding Check</h2>
<table class="d">
<tr><td>Footing self-weight (Wf ≈ gc·L·B·D/2)</td><td>= {f2(r['Wf'])} kN</td></tr>
<tr><td>Hx = 1.5×WMy/3.3 (base shear X)</td><td>= {f2(r['Hx'])} kN</td></tr>
<tr><td>Hy = 1.5×WMx/3.3 (base shear Y)</td><td>= {f2(r['Hy'])} kN</td></tr>
<tr><td>Friction Sx = μ·(Pu1+1.5Wf) &nbsp; {chk(r['slide_ok_x'])}</td><td>= {f2(r['Sx'])} kN</td></tr>
<tr><td>Friction Sy {chk(r['slide_ok_y'])}</td><td>= {f2(r['Sy'])} kN</td></tr>
</table>
</div>

<div class="sum">
<h2>✦ SUMMARY — {n} &nbsp; <span class="badge {badge_cls}">{badge_txt}</span></h2>
<table class="d">
<tr><td><b>Column position</b></td><td>{r['ftype_str']}</td></tr>
<tr><td><b>Physical offset (Xp, Yp)</b></td>
    <td><b>Xp = {fmm(r['Xp']*1000)} mm &nbsp;|&nbsp; Yp = {fmm(r['Yp']*1000)} mm</b></td></tr>
<tr><td><b>Resultant eccentricity (ex, ey)</b></td>
    <td><b>ex = {fmm(r['ex']*1000)} mm &nbsp;|&nbsp; ey = {fmm(r['ey']*1000)} mm</b></td></tr>
<tr><td><b>Footing size L × B</b></td><td><b>= {fi(r['L']*1000)} × {fi(r['B']*1000)} mm</b></td></tr>
<tr><td><b>Footing depth D / D_min</b></td><td><b>= {fi(r['D']*1000)} / {fi(DMIN*1000)} mm (sloped)</b></td></tr>
<tr><td><b>Bottom bars along X (#12 mm)</b></td>
    <td><b>{r['nos_x']} nos @ {fi(r['spc_x']*1000)} mm c/c ({fi(r['Ax_prov'])} mm²)</b></td></tr>
<tr><td><b>Bottom bars along Y (#12 mm)</b></td>
    <td><b>{r['nos_y']} nos @ {fi(r['spc_y']*1000)} mm c/c ({fi(r['Ay_prov'])} mm²)</b></td></tr>
<tr><td><b>Overall status</b></td><td>{chk(all_ok)}</td></tr>
</table>
<p class="note">Bars bent and carried to top face with standard L-hooks.
Column starter bars 16mm dia, minimum 300mm horizontal projection into footing.</p>
</div>

</body></html>"""

# ── Run & write ────────────────────────────────────────────────────────────────
print(f"\n{'='*80}")
print(f"{'FOOTING':6} {'TYPE':8} {'L×B mm':14} {'Xp mm':7} {'Yp mm':7} "
      f"{'ex mm':7} {'ey mm':7} {'q_max':7} {'D mm':6} {'STATUS':8}")
print(f"{'─'*80}")

results = []
for row in FOOTINGS:
    name, cl, cb, P1, Pu1, WMx, WMy, fx, fy = row
    r = design(name, cl, cb, P1, Pu1, WMx, WMy, fx, fy)
    results.append(r)
    with open(os.path.join(OUT, f"{name}.html"), 'w', encoding='utf-8') as f:
        f.write(html_page(r))
    status = 'OK' if r['sbc_ok'] else 'FAIL-SBC'
    ftype = 'CORNER' if (fx and fy) else ('EDGE' if (fx or fy) else 'CENTRIC')
    print(f"{name:6} {ftype:8} {r['L']*1000:.0f}×{r['B']*1000:.0f}{'':4} "
          f"{r['Xp']*1000:6.0f}  {r['Yp']*1000:6.0f}  "
          f"{r['ex']*1000:6.0f}  {r['ey']*1000:6.0f}  "
          f"{r['q_max_w']:6.1f}  {r['D']*1000:4.0f}  {status}")

# ── Summary sheet ──────────────────────────────────────────────────────────────
rows = ""
for r in results:
    fx,fy = r['flush_x'],r['flush_y']
    cls  = 'corner' if (fx and fy) else ('edge' if (fx or fy) else 'centric')
    lbl  = 'Corner' if (fx and fy) else ('Edge' if (fx or fy) else 'Interior')
    ok   = all([r['sbc_ok'],r['punch_ok'],r['ok_1wx'],r['ok_1wy'],
                r['brg_ok'],r['bond_ok_x'],r['bond_ok_y']])
    rows += f"""<tr>
  <td><a href="{r['name']}.html">{r['name']}</a></td>
  <td><span class="badge {cls}">{lbl}</span></td>
  <td>{r['col_l']*1000:.0f}×{r['col_b']*1000:.0f}</td>
  <td>{r['Xp']*1000:.0f}</td><td>{r['Yp']*1000:.0f}</td>
  <td>{r['ex']*1000:.0f}</td><td>{r['ey']*1000:.0f}</td>
  <td>{r['P1']:.0f}</td><td>{r['Pu1']:.0f}</td>
  <td>{r['L']*1000:.0f}×{r['B']*1000:.0f}</td>
  <td>{r['D']*1000:.0f}/{DMIN*1000:.0f}</td>
  <td>{r['q_max_w']:.1f}</td>
  <td>#12-{r['nos_x']}@{r['spc_x']*1000:.0f} / #12-{r['nos_y']}@{r['spc_y']*1000:.0f}</td>
  <td style="color:{'green' if ok else 'red'};font-weight:bold">{'ALL SAFE' if ok else 'CHECK'}</td>
</tr>"""

summary = f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>Eccentric Footing Summary — RAJAT VILLA</title>
<style>
body{{font-family:Verdana,Arial;font-size:11px;margin:20px}}
h1{{font-size:14px;color:#1a1a8c}} p{{font-size:11px}}
table{{border-collapse:collapse;width:100%}}
th{{background:#e0d0ef;padding:5px 8px;border:1px solid #aaa;font-size:10px}}
td{{padding:4px 8px;border:1px solid #ccc}} tr:nth-child(even){{background:#f9f4ff}}
a{{color:#5c0092;font-weight:bold;text-decoration:none}}
.badge{{font-weight:bold;padding:1px 6px;border-radius:3px;font-size:10px}}
.edge{{background:#fff0d0;color:#8b4000;border:1px solid #d0a000}}
.corner{{background:#ffd0d0;color:#800000;border:1px solid #cc0000}}
.centric{{background:#d0f0d0;color:#004000;border:1px solid #008000}}
</style></head><body>
<h1>RAJAT VILLA — Eccentric Isolated Footing Design Summary</h1>
<p>Code: IS 456:2000 (LSM) | SBC = 250 kN/m² | M20/Fe415 | 12mm footing bars | 16mm column bars</p>
<p><b style="color:#8b0000">METHODOLOGY: q = P/A ± Muz/Zz ± Mux/Zx where Muz, Mux include the PHYSICAL ECCENTRICITY
(column offset from footing centroid). Column face is FLUSH with plot boundary — footing extends inward only.
This is the correct eccentric footing method from FootingBiaxial2.xls (IS 456:2000).</b></p>
<table>
<thead><tr>
  <th>Footing</th><th>Type</th><th>Col l×b (mm)</th>
  <th>Xp (mm)</th><th>Yp (mm)</th><th>ex (mm)</th><th>ey (mm)</th>
  <th>P1 (kN)</th><th>Pu1 (kN)</th>
  <th>L×B (mm)</th><th>D/Dmin (mm)</th>
  <th>q_max (kPa)</th><th>Bars X / Y</th><th>Status</th>
</tr></thead>
<tbody>{rows}</tbody>
</table>
<p style="font-size:10px;color:#555;margin-top:12px">
Xp,Yp = column centroid offset from footing centroid (physical eccentricity due to boundary constraint).<br>
ex,ey = resultant eccentricity = (column offset moment + column analysis moment) / total load.<br>
Bars along X: span across footing width B; Bars along Y: span across length L.<br>
All bars bent and carried to top face with L-hooks. Minimum Dmin=150mm at footing toe.
</p></body></html>"""

with open(os.path.join(OUT, "ECCENTRIC_SUMMARY.html"), 'w', encoding='utf-8') as f:
    f.write(summary)
print(f"\nDONE. Output folder: {OUT}")
