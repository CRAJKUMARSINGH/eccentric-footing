"""
RAJAT VILLA — ECCENTRIC ISOLATED FOOTING DESIGN
IS 456 : 2000  |  Indian Standard Practice for Boundary Columns

PRACTICE APPLIED (standard Indian practice):
  - On the BOUNDARY side, the footing has a MINIMUM 75mm overhang (clear cover only).
  - The column is NOT flush with the edge — there is 75mm concrete beyond column face.
  - Column centroid offset from footing centroid:
        e_boundary = L/2 - col_dim/2 - COV_SIDE   (COV_SIDE = 75mm)
  - This keeps footing within plot while creating a manageable eccentricity.
  - The inward side gets the balance of the footing: large overhang for moment design.

SIZING APPROACH (IS 456 Cl 34 + Czerniak):
  q = P1/A  +  |Muz_total| / Zz  +  |Mux_total| / Zx   ≤ SBC
  where total moments include PHYSICAL offset contribution:
    Muz_total = WMy + P1 * Xp    (Xp = column offset from centroid in X)
    Mux_total = WMx + P1 * Yp    (Yp = column offset from centroid in Y)
  For boundary direction with 75mm overhang:
    dim = col_dim + 2*COV_SIDE + inward_projection
    offset_from_centroid = dim/2 - col_dim/2 - COV_SIDE = inward_projection/2 - COV_SIDE/2 ... 
    simplified: Xp = dim/2 - col_dim/2 - COV_SIDE

BM DESIGN (from FootingBiaxial2.xls, IS 456 Cl 34.2.3.2):
  Mu = pe_max × c² / 2  per unit width, at column face
  c = inward overhang = L - col_dim/2 - COV_SIDE  (governs, large)

FOOTING TYPES:
  FG2  = interior (concentric, symmetric)
  FG1,FG3,FG9       = boundary on Y-face (front/rear)
  FG4,FG5,FG6,FG7   = boundary on X-face (left/right)
  FG8,FG10          = boundary on BOTH X and Y (corner)
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import math, os

OUT = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\FOOTING DESIGN"
os.makedirs(OUT, exist_ok=True)

# ── Constants ──────────────────────────────────────────────────────────────────
fck      = 20.0        # N/mm²
fy       = 415.0       # N/mm²
SBC      = 250.0       # kN/m²
COV_BOT  = 0.050       # m  bottom cover of footing
COV_SIDE = 0.075       # m  side cover on boundary face (75mm minimum overhang)
BAR      = 0.012       # m  12mm footing bars
CBAR     = 0.016       # m  16mm column starter bars
DMIN     = 0.150       # m  minimum depth at footing toe (sloped)
LF       = 1.50        # load factor  1.5(DL+LL)
gc       = 25.0        # kN/m³ concrete
MU       = 0.40        # friction coefficient

k_xu  = 0.479
R_coef = 0.36*fck*k_xu*(1-0.42*k_xu)   # 2.756 N/mm²
tbd_t = 1.92;  tbd_c = 2.40            # M20 bond stress N/mm²
PT_MIN = 0.12                           # % minimum steel

_TC = [(0.15,0.28),(0.25,0.36),(0.50,0.48),(0.75,0.56),(1.00,0.62),
       (1.25,0.67),(1.50,0.72),(1.75,0.75),(2.00,0.79),(2.50,0.82),(3.00,0.82)]
def tc(pt):
    if pt<=_TC[0][0]: return _TC[0][1]
    for i in range(len(_TC)-1):
        p1,t1=_TC[i]; p2,t2=_TC[i+1]
        if p1<=pt<=p2: return t1+(t2-t1)*(pt-p1)/(p2-p1)
    return _TC[-1][1]

def rndup(x, s=0.025):
    return math.ceil(x/s)*s

# ── Footing table ──────────────────────────────────────────────────────────────
# col_l = column dim in X direction (m)
# col_b = column dim in Y direction (m)
# bnd_x = True → boundary face is on X-side → 75mm overhang on that X-face
# bnd_y = True → boundary face is on Y-side → 75mm overhang on that Y-face

FOOTINGS = [
 # name    col_l  col_b    P1       Pu1      WMx    WMy   bnd_x  bnd_y
 ("FG1",   0.300, 0.230,  509.10,  763.65,   4.89,  3.88, False, True ),
 ("FG2",   0.450, 0.380, 1181.78, 1772.67,  16.82,  0.00, False, False),
 ("FG3",   0.300, 0.230,  509.10,  763.65,   4.89,  3.88, False, True ),
 ("FG4",   0.450, 0.380,  917.08, 1375.62,   4.86, 26.09, True,  False),
 ("FG5",   0.450, 0.380,  917.08, 1375.62,   4.86, 26.09, True,  False),
 ("FG6",   0.450, 0.380,  941.51, 1412.27,   2.35, 26.84, True,  False),
 ("FG7",   0.525, 0.305,  941.51, 1412.27,   2.35, 26.84, True,  False),
 ("FG8",   0.300, 0.230,  300.26,  450.39,   2.52,  4.02, True,  True ),
 ("FG9",   0.450, 0.230,  791.54, 1187.31,  26.12,  0.00, False, True ),
 ("FG10",  0.300, 0.230,  300.26,  450.39,   2.52,  4.02, True,  True ),
]

# ── Design function ────────────────────────────────────────────────────────────
def design(name, col_l, col_b, P1, Pu1, WMx, WMy, bnd_x, bnd_y):
    r = dict(name=name, col_l=col_l, col_b=col_b, P1=P1, Pu1=Pu1,
             WMx=WMx, WMy=WMy, bnd_x=bnd_x, bnd_y=bnd_y)

    is_corner  = bnd_x and bnd_y
    is_centric = not bnd_x and not bnd_y
    if is_corner:   r['ftype'] = "CORNER — 75mm overhang on X & Y boundary faces"
    elif bnd_x:     r['ftype'] = "EDGE (X-boundary) — 75mm overhang on X-boundary face"
    elif bnd_y:     r['ftype'] = "EDGE (Y-boundary) — 75mm overhang on Y-boundary face"
    else:           r['ftype'] = "CONCENTRIC — interior column, symmetric footing"

    Pw = P1 / 1.10;  Sw = P1 - Pw
    r['Pw'] = Pw;  r['Sw'] = Sw
    Af = P1 / SBC
    r['Af'] = Af

    # ── Footing plan size ──────────────────────────────────────────────────────
    # KEY: for boundary direction, the footing dimension is:
    #   dim = COV_SIDE + col_dim + inward_projection
    # The column centroid is at:
    #   Xp = dim/2 - col_dim/2 - COV_SIDE  from footing centroid  (toward inward side)
    #      = (inward_projection - COV_SIDE) / 2
    # The total moment about footing centroid:
    #   Muz = WMy + P1 * Xp   (variation along L, boundary on X-face)
    #   Mux = WMx + P1 * Yp   (variation along B, boundary on Y-face)
    # q_max = P1/(L*B) + |Muz|/(B*L²/6) + |Mux|/(L*B²/6)  ≤ SBC
    #
    # For non-boundary direction: standard symmetric sizing (small moment from column).
    # For boundary direction: Xp is FIXED once L is chosen: Xp = L/2 - col_l/2 - COV_SIDE
    #   => q_max along L: P1/(L*B) * (1 + 6*Xp/L) + 6*|WMy|/(B*L²)
    #                   = P1/(L*B) * (1 + 6*(L/2-col_l/2-COV_SIDE)/L) + ...
    #                   = P1*(3 - 3*col_l/L - 6*COV_SIDE/L)/(L*B) + ...  [manageable!]
    # Note: the coefficient is now (3-3c/L-6s/L) instead of (4-3c/L) — COV_SIDE reduces it.
    # This converges properly because increasing L DECREASES the offset ratio.

    def Xp_from_L(L): return L/2 - col_l/2 - COV_SIDE if bnd_x else 0.0
    def Yp_from_B(B): return B/2 - col_b/2 - COV_SIDE if bnd_y else 0.0

    def qmax_check(L, B):
        Ap  = L * B
        Xp  = Xp_from_L(L)
        Yp  = Yp_from_B(B)
        # Safety: offsets must be non-negative
        Xp  = max(Xp, 0.0)
        Yp  = max(Yp, 0.0)
        Muz = WMy + P1 * Xp    # moment about Z (bending in X)
        Mux = WMx + P1 * Yp    # moment about X (bending in Y)
        Zz  = B * L**2 / 6
        Zx  = L * B**2 / 6
        q_a = P1 / Ap
        q_z = abs(Muz) / Zz if Zz > 0 else 0
        q_x = abs(Mux) / Zx if Zx > 0 else 0
        return q_a + q_z + q_x, q_a - q_z - q_x, Xp, Yp, Muz, Mux

    # Starting dimensions: minimum to fit column + cover on boundary side + some inward extent
    # Non-boundary direction: start from sqrt(Af); boundary direction: start just above col+2*cov
    if is_centric:
        half = 0.5*(col_b - col_l)
        B = rndup(half + math.sqrt(half**2 + Af))
        L = rndup(Af/B)
        L = rndup(max(L, col_l+0.400))
        B = rndup(max(B, col_b+0.400))
    elif bnd_x and not bnd_y:
        # Boundary on X → L is the eccentric direction
        # Start: B symmetric ~ sqrt(Af), L analytical from q_max=SBC
        B = rndup(max(math.sqrt(Af*0.9), col_b+0.400))
        # Analytical L from q_max = SBC (ignoring small WMy term first):
        # P1*(3 - 3*col_l/L - 6*COV_SIDE/L) / (L*B) = SBC
        # P1*(3*L - 3*col_l - 6*COV_SIDE) / (L²*B) = SBC
        # 3*P1*L - 3*P1*col_l - 6*P1*COV_SIDE = SBC*B*L²
        # SBC*B*L² - 3*P1*L + (3*P1*col_l + 6*P1*COV_SIDE) = 0
        a = SBC*B;  bq = -3*P1;  cq = 3*P1*col_l + 6*P1*COV_SIDE
        disc = bq**2 - 4*a*cq
        if disc >= 0:
            L = rndup((-bq + math.sqrt(disc))/(2*a))
        else:
            L = rndup(math.sqrt(Af*1.5))
        L = rndup(max(L, col_l + 2*COV_SIDE + 0.300))
    elif bnd_y and not bnd_x:
        # Boundary on Y → B is the eccentric direction
        L = rndup(max(math.sqrt(Af*0.9), col_l+0.400))
        a = SBC*L;  bq = -3*P1;  cq = 3*P1*col_b + 6*P1*COV_SIDE
        disc = bq**2 - 4*a*cq
        if disc >= 0:
            B = rndup((-bq + math.sqrt(disc))/(2*a))
        else:
            B = rndup(math.sqrt(Af*1.5))
        B = rndup(max(B, col_b + 2*COV_SIDE + 0.300))
    else:  # corner
        # Both directions eccentric — start square, slightly larger than symmetric
        side = rndup(math.sqrt(Af) * 1.3)
        L = rndup(max(side, col_l + 2*COV_SIDE + 0.400))
        B = rndup(max(side, col_b + 2*COV_SIDE + 0.400))

    # Fine-tune: increment until q_max ≤ SBC
    for _ in range(200):
        q_m, q_n, Xp, Yp, Muz_w, Mux_w = qmax_check(L, B)
        if q_m <= SBC * 1.001:
            break
        # Increase the dimension that most effectively reduces q_max:
        # Non-boundary direction is cheaper (no offset growth)
        if bnd_x and not bnd_y:
            # Both L and B reduce q_max; L is eccentric (but COV_SIDE bounds offset)
            # B reduces linearly without offset penalty
            B += 0.025
        elif bnd_y and not bnd_x:
            L += 0.025
        elif is_centric:
            if abs(Muz_w)>abs(Mux_w): L += 0.025
            else: B += 0.025
        else:  # corner
            if abs(Muz_w)>abs(Mux_w): L += 0.025
            else: B += 0.025

    L = rndup(L);  B = rndup(B)
    q_max_w, q_min_w, Xp, Yp, Muz_w, Mux_w = qmax_check(L, B)
    Ap = L * B
    Zz = B*L**2/6;  Zx = L*B**2/6

    r.update(L=L, B=B, Ap=Ap, Xp=Xp, Yp=Yp,
             Muz_w=Muz_w, Mux_w=Mux_w, Zz=Zz, Zx=Zx,
             q_max_w=q_max_w, q_min_w=q_min_w,
             sbc_ok=(q_max_w <= SBC*1.001))

    # Eccentricities (resultant from footing centroid)
    ex = Muz_w / P1;  ey = Mux_w / P1
    r['ex'] = ex;  r['ey'] = ey

    # Overhang dimensions
    # Boundary side: COV_SIDE = 75mm
    # Inward side:   dim - col_dim/2 - COV_SIDE  (from column face to far edge)
    # Note: overhang measured FROM COLUMN FACE
    bnd_ovh_x = COV_SIDE                          # 75mm on boundary side (X)
    in_ovh_x  = L - col_l/2 - COV_SIDE if bnd_x else (L-col_l)/2   # inward
    sym_ovh_x = (L-col_l)/2                       # symmetric (non-boundary)
    bnd_ovh_y = COV_SIDE
    in_ovh_y  = B - col_b/2 - COV_SIDE if bnd_y else (B-col_b)/2
    sym_ovh_y = (B-col_b)/2

    # Design overhangs for BM: inward side governs
    c_x = in_ovh_x if bnd_x else sym_ovh_x
    c_y = in_ovh_y if bnd_y else sym_ovh_y
    r.update(bnd_ovh_x=bnd_ovh_x, in_ovh_x=in_ovh_x,
             bnd_ovh_y=bnd_ovh_y, in_ovh_y=in_ovh_y,
             c_x=c_x, c_y=c_y)

    # ── Ultimate pressures ─────────────────────────────────────────────────────
    Muz_u = WMy*LF + Pu1*Xp
    Mux_u = WMx*LF + Pu1*Yp
    q_u1  = Pu1/Ap
    q_max_u = q_u1 + abs(Muz_u)/Zz + abs(Mux_u)/Zx
    q_min_u = q_u1 - abs(Muz_u)/Zz - abs(Mux_u)/Zx
    r.update(Muz_u=Muz_u, Mux_u=Mux_u, q_max_u=q_max_u, q_min_u=q_min_u)

    # ── Depth from punching shear ──────────────────────────────────────────────
    betaC = min(col_b,col_l)/max(col_b,col_l)
    ks    = min(1.0, 0.5+betaC)
    tau_p_allow = ks * 0.25*math.sqrt(fck)*1000   # kN/m²

    # For 75mm overhang: boundary face has 75mm cover, so for punching perimeter:
    # Edge footing (1 bnd face): perimeter = 3 sides + reduced 4th side
    #   b0 = (col_l + 2*d) + (col_b+d)*2  if bnd_x
    #   b0 = (col_l+d)*2 + (col_b + 2*d)  if bnd_y
    # Corner (2 bnd faces): 2 sides only
    #   b0 = (col_l + d) + (col_b + d)
    # Interior: full 4-sided
    d = 0.200
    for _ in range(400):
        if is_centric:
            b0 = 2*(col_l + col_b + 2*d)
        elif is_corner:
            b0 = (col_l+d) + (col_b+d)
        elif bnd_x:
            b0 = (col_l + 2*d) + 2*(col_b + d)
        else:  # bnd_y
            b0 = 2*(col_l + d) + (col_b + 2*d)
        Vp = max(0, Pu1*(1-(col_l+d)*(col_b+d)/Ap))
        if b0*d > 0 and Vp/(b0*d) <= tau_p_allow:
            break
        d += 0.005

    D = rndup(max(d + COV_BOT + BAR/2, 0.300))
    dx = D - COV_BOT - BAR/2        # outer layer
    dy = D - COV_BOT - BAR - BAR/2  # inner layer

    # Recheck with final D
    deff = dx
    if is_centric:    b0f = 2*(col_l+col_b+2*deff)
    elif is_corner:   b0f = (col_l+deff)+(col_b+deff)
    elif bnd_x:       b0f = (col_l+2*deff)+2*(col_b+deff)
    else:             b0f = 2*(col_l+deff)+(col_b+2*deff)
    Vp_f = max(0, Pu1*(1-(col_l+deff)*(col_b+deff)/Ap))
    tv_f = Vp_f/(b0f*deff) if b0f*deff>0 else 0
    r.update(D=D, dx=dx, dy=dy, b0=b0f, Vp=Vp_f,
             tau_p_allow=tau_p_allow, tv_punch=tv_f,
             punch_ok=(tv_f<=tau_p_allow))

    # ── BM at column face (IS 456 Cl 34.2.3.2 | workbook method) ──────────────
    # Mu/m = pe_max × c² / 2  where c = design overhang (inward side)
    pe = q_max_u
    Mux_pm = pe * c_x**2 / 2    # kN·m per m (spanning in X, design width B)
    Muy_pm = pe * c_y**2 / 2    # kN·m per m (spanning in Y, design width L)
    Mux_tot = Mux_pm * B        # kN·m total
    Muy_tot = Muy_pm * L
    Mulim_x = R_coef * B * (dx*1000)**2 / 1e6
    Mulim_y = R_coef * L * (dy*1000)**2 / 1e6
    r.update(c_x=c_x, c_y=c_y, pe=pe,
             Mux_pm=Mux_pm, Muy_pm=Muy_pm,
             Mux_tot=Mux_tot, Muy_tot=Muy_tot,
             Mulim_x=Mulim_x, Mulim_y=Mulim_y,
             MR_ok_x=(Mux_tot<=Mulim_x), MR_ok_y=(Muy_tot<=Mulim_y))

    # ── Steel ──────────────────────────────────────────────────────────────────
    def steel(Mu, w, d_eff):
        bar_a = math.pi*(BAR*1000)**2/4   # 113.1 mm²
        CSa = w * d_eff
        val = 1 - (4.6*Mu*1e6)/(fck * w*1000 * (d_eff*1000)**2) if w>0 and d_eff>0 else 1
        val = max(0.0, val)
        Ast_c = 0.5*(fck/fy)*(1-math.sqrt(val))*CSa*1e6 if val <= 1 else 0
        Ast_min = PT_MIN/100 * CSa * 1e6
        Ast = max(Ast_c, Ast_min)
        nos = max(8, math.ceil(Ast/bar_a))
        avail = w - BAR - 2*COV_BOT
        spc = avail/(nos-1) if nos>1 else avail
        while spc > 0.200 and nos < 120:
            nos += 1
            spc = avail/(nos-1)
        prov = nos * bar_a
        pt_prov = prov/(w*1000*d_eff*1000)*100
        return Ast, prov, nos, spc, pt_prov

    Ax_r,Ax_p,nos_x,spc_x,ptx = steel(Mux_tot, B, dx)
    Ay_r,Ay_p,nos_y,spc_y,pty = steel(Muy_tot, L, dy)
    r.update(Ax_r=Ax_r,Ax_p=Ax_p,nos_x=nos_x,spc_x=spc_x,ptx=ptx)
    r.update(Ay_r=Ay_r,Ay_p=Ay_p,nos_y=nos_y,spc_y=spc_y,pty=pty)

    # ── One-way shear ──────────────────────────────────────────────────────────
    def ows(c_proj, w, Ast_prov, d_eff):
        net = c_proj - d_eff
        if net <= 0: return True, 0, 0, 0, net
        Vs = pe * net * w
        tv = Vs / (w * d_eff)
        pt = Ast_prov / (w*1000*d_eff*1000)*100
        tca = tc(pt)*1000
        return tv<=tca, tv, tca, Vs, net

    ok_x,tv_x,tc_x,Vs_x,nx = ows(c_x, B, Ax_p, dx)
    ok_y,tv_y,tc_y,Vs_y,ny = ows(c_y, L, Ay_p, dy)
    r.update(ok_1wx=ok_x,tv_x=tv_x,tc_x=tc_x,Vs_x=Vs_x,nx=nx)
    r.update(ok_1wy=ok_y,tv_y=tv_y,tc_y=tc_y,Vs_y=Vs_y,ny=ny)

    # ── Bearing ────────────────────────────────────────────────────────────────
    A1 = min((col_l+4*D)*(col_b+4*D), Ap)
    A2 = col_l*col_b
    brat = min(2.0, math.sqrt(A1/A2))
    r.update(A1=A1, A2=A2, brat=brat,
             brg_act=Pu1/A2, brg_all=0.45*fck*brat*1000,
             brg_ok=(Pu1/A2 <= 0.45*fck*brat*1000))

    # ── Development length ─────────────────────────────────────────────────────
    sig = 0.87*fy
    Ld  = (BAR*1000*sig)/(4*tbd_t)
    Ldc_t = (CBAR*1000*sig)/(4*tbd_t)
    Ldc_c = (CBAR*1000*sig)/(4*tbd_c)
    avx = c_x*1000 - COV_BOT*1000       # mm available inward side
    avy = c_y*1000 - COV_BOT*1000
    avc = min(dx,dy)*1000 + 300
    r.update(Ld=Ld, avx=avx, avy=avy, Ldc_t=Ldc_t, Ldc_c=Ldc_c, avc=avc,
             bk_x=avx>=Ld, bk_y=avy>=Ld, bk_c=avc>=Ldc_t)

    # ── Sliding ────────────────────────────────────────────────────────────────
    Wf = gc*L*B*D*0.5
    Ws = Pu1 + LF*Wf
    Hx = LF*abs(WMy)/3.3;  Hy = LF*abs(WMx)/3.3
    Sx = MU*Ws;  Sy = MU*Ws
    r.update(Wf=Wf, Hx=Hx, Hy=Hy, Sx=Sx, Sy=Sy,
             sl_x=(Sx>=Hx), sl_y=(Sy>=Hy))

    return r

# ── ASCII plan ─────────────────────────────────────────────────────────────────
def asc_plan(r):
    L,B = r['L'],r['B'];  cl,cb = r['col_l'],r['col_b']
    bx,by = r['bnd_x'],r['bnd_y']
    W,H = 28,13
    g = [[' ']*W for _ in range(H)]
    for x in range(W): g[0][x]='─'; g[H-1][x]='─'
    for y in range(H): g[y][0]='│'; g[y][W-1]='│'
    g[0][0]='┌';g[0][W-1]='┐';g[H-1][0]='└';g[H-1][W-1]='┘'
    # col position
    if   not bx and not by: cx,cy = W//2, H//2
    elif bx  and not by:    cx,cy = 2,    H//2
    elif not bx and by:     cx,cy = W//2, H-2
    else:                   cx,cy = 2,    H-2
    for dy2 in range(-1,2):
        for dx2 in range(-1,2):
            nx,ny = cx+dx2, cy+dy2
            if 0<nx<W-1 and 0<ny<H-1: g[ny][nx]='█'
    # 75mm overhang markers
    if bx:  # mark left column
        for y in range(1,H-1): g[y][1]='·'
    if by:  # mark bottom row
        for x in range(1,W-1): g[H-2][x]='·'
    lines = [''.join(row) for row in g]
    info = [
        f"  L(X)={L*1000:.0f}mm × B(Y)={B*1000:.0f}mm",
        f"  Col: {cl*1000:.0f}×{cb*1000:.0f}mm",
        f"  Offset Xp={r['Xp']*1000:.0f}mm, Yp={r['Yp']*1000:.0f}mm",
        f"  ex={r['ex']*1000:.0f}mm  ey={r['ey']*1000:.0f}mm",
        f"  Boundary overhang: 75mm (·) | Inward overhang: c_x={r['c_x']*1000:.0f}mm c_y={r['c_y']*1000:.0f}mm",
        f"  █=column  ·=75mm cover on boundary face",
    ]
    if bx: info.append("  ← 75mm overhang on X-boundary (plot edge)")
    if by: info.append("  ↓ 75mm overhang on Y-boundary (plot edge)")
    return '\n'.join(lines+info)

# ── HTML ───────────────────────────────────────────────────────────────────────
CSS = """
body{font-family:Verdana,Arial,sans-serif;font-size:11px;margin:24px}
h1{font-size:14px;color:#1a1a8c;margin:4px 0 8px}
h2{font-size:12px;color:#8b0068;border-bottom:1px solid #d0a0d0;padding-bottom:2px;margin:10px 0 4px}
table.d{border-collapse:collapse;width:100%;margin-bottom:0}
table.d td{padding:3px 10px;vertical-align:top}
table.d tr:nth-child(even){background:#faf5ff}
.box{border:1px solid #d090d0;padding:8px 10px;margin-bottom:12px;border-radius:4px}
.sum{border:2px solid #8b0068;padding:10px;margin:14px 0;background:#fff8ff;border-radius:4px}
.ok{color:#006600;font-weight:bold} .fail{color:#cc0000;font-weight:bold}
.note{font-size:10px;color:#555}
.badge{font-weight:bold;padding:2px 7px;border-radius:3px;font-size:10px}
.edge{background:#fff0d0;color:#8b4000;border:1px solid #d0a000}
.corner{background:#ffd0d0;color:#800000;border:1px solid #cc0000}
.centric{background:#d0f0d0;color:#004000;border:1px solid #008000}
pre.asc{background:#111;color:#0f0;padding:10px;font-size:11px;line-height:1.5;
        border-radius:4px;display:inline-block;min-width:400px}
hr{border:0;border-top:1px solid #c090c0;margin:8px 0}
"""
def chk(v): return '<span class="ok">✓ SAFE</span>' if v else '<span class="fail">✗ FAIL</span>'
f2=lambda x:f"{x:.2f}"; f3=lambda x:f"{x:.3f}"; f4=lambda x:f"{x:.4f}"
fi=lambda x:f"{round(x)}"; fmm=lambda x:f"{x:.1f}"

def html(r):
    n=r['name']; bx=r['bnd_x']; by=r['bnd_y']
    is_corner=bx and by; is_centric=not bx and not by
    if is_corner: bc,bt='corner','CORNER'
    elif is_centric: bc,bt='centric','CONCENTRIC'
    else: bc,bt='edge','EDGE'
    all_ok=all([r['sbc_ok'],r['punch_ok'],r['ok_1wx'],r['ok_1wy'],
                r['brg_ok'],r['bk_x'],r['bk_y'],r['bk_c'],r['sl_x'],r['sl_y']])
    asc=asc_plan(r).replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
    bnd_dim_note = []
    if bx: bnd_dim_note.append(f"X-boundary side: {fi(COV_SIDE*1000)}mm overhang (cover only)")
    if by: bnd_dim_note.append(f"Y-boundary side: {fi(COV_SIDE*1000)}mm overhang (cover only)")
    if not bnd_dim_note: bnd_dim_note.append("Symmetric on all sides")

    return f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8">
<title>{n} — Eccentric Footing | RAJAT VILLA</title>
<style>{CSS}</style></head><body>

<table><tr>
  <td><b style="color:#5c0092">PROJECT</b>: <b>RAJAT VILLA</b> &nbsp;|&nbsp;
      <b style="color:#5c0092">FOOTING</b>: <b>{n}</b> &nbsp;
      <span class="badge {bc}">{bt}</span></td>
  <td width="30"></td>
  <td><b>IS 456:2000 (LSM)</b> &nbsp;|&nbsp; DATE: 08/12/2026</td>
</tr></table><hr>
<h1>{n} — {r['ftype']}</h1>

<div class="box">
<h2>⬛ Footing Plan Schematic</h2>
<pre class="asc">{asc}</pre>
<p class="note">
<b>Indian practice applied:</b> {'; '.join(bnd_dim_note)}.
Column is offset from footing centroid by Xp={fmm(r['Xp']*1000)}mm, Yp={fmm(r['Yp']*1000)}mm.
The <b>inward side</b> carries the full eccentric load — large overhang governs BM design.
The 75mm boundary overhang keeps the footing WITHIN the plot while creating a manageable
eccentricity (much less than the flush-edge case).</p>
</div>

<div class="box">
<h2>1. Input Data</h2>
<table class="d">
<tr><td>Column (l×b = X×Y)</td><td>= {fi(r['col_l']*1000)} × {fi(r['col_b']*1000)} mm</td>
    <td>SBC</td><td>= {f2(SBC)} kN/m²</td></tr>
<tr><td>Concrete / Steel</td><td>= M20 / Fe415</td>
    <td>Bottom cover</td><td>= {fi(COV_BOT*1000)} mm</td></tr>
<tr><td>Footing bar dia</td><td>= {fi(BAR*1000)} mm</td>
    <td>Boundary overhang</td><td>= {fi(COV_SIDE*1000)} mm</td></tr>
<tr><td>Column bar dia</td><td>= {fi(CBAR*1000)} mm</td>
    <td>Load factor</td><td>= {LF}</td></tr>
</table>
</div>

<div class="box">
<h2>2. Loads</h2>
<table class="d">
<tr><td>Working column load Pw</td><td>= {f2(r['Pw'])} kN</td>
    <td>Footing SW (Sw=10%Pw)</td><td>= {f2(r['Sw'])} kN</td></tr>
<tr><td><b>Total working load P1</b></td><td><b>= {f2(r['P1'])} kN</b></td>
    <td><b>Total ultimate load Pu1</b></td><td><b>= {f2(r['Pu1'])} kN</b></td></tr>
<tr><td>Working moment WMx (about X)</td><td>= {f2(r['WMx'])} kN·m</td>
    <td>Working moment WMy (about Y)</td><td>= {f2(r['WMy'])} kN·m</td></tr>
</table>
</div>

<div class="box">
<h2>3. Footing Plan Size & Eccentricity</h2>
<table class="d">
<tr><td>Required axial area Af = P1/SBC</td><td>= {f3(r['Af'])} m²</td></tr>
<tr><td style="color:#8b4000"><b>Boundary overhang on plot-side face</b></td>
    <td style="color:#8b4000"><b>= {fi(COV_SIDE*1000)} mm (cover only — footing stays within plot)</b></td></tr>
<tr><td>Column offset from centroid Xp = L/2 − col_l/2 − 75mm</td>
    <td>= {fmm(r['Xp']*1000)} mm → toward inward side</td></tr>
<tr><td>Column offset from centroid Yp = B/2 − col_b/2 − 75mm</td>
    <td>= {fmm(r['Yp']*1000)} mm → toward inward side</td></tr>
<tr><td>Total moment about Z: Muz = WMy + P1×Xp</td>
    <td>= {f2(r['WMy'])}+{f2(r['P1'])}×{f3(r['Xp'])} = <b>{f2(r['Muz_w'])} kN·m</b></td></tr>
<tr><td>Total moment about X: Mux = WMx + P1×Yp</td>
    <td>= {f2(r['WMx'])}+{f2(r['P1'])}×{f3(r['Yp'])} = <b>{f2(r['Mux_w'])} kN·m</b></td></tr>
<tr><td>Section moduli Zz = B·L²/6 &nbsp; / &nbsp; Zx = L·B²/6</td>
    <td>= {f3(r['Zz'])} / {f3(r['Zx'])} m³</td></tr>
<tr><td>Resultant eccentricity ex = Muz/P1</td><td>= {fmm(r['ex']*1000)} mm</td></tr>
<tr><td>Resultant eccentricity ey = Mux/P1</td><td>= {fmm(r['ey']*1000)} mm</td></tr>
<tr><td><b>Footing size L × B</b></td><td><b>= {fi(r['L']*1000)} × {fi(r['B']*1000)} mm</b></td></tr>
<tr><td>Area provided Ap</td><td>= {f3(r['Ap'])} m²</td></tr>
<tr><td>Boundary overhang (X): {fi(COV_SIDE*1000)}mm &nbsp;|&nbsp; Inward overhang (X): {fmm(r['in_ovh_x']*1000)}mm</td>
    <td>Boundary overhang (Y): {fi(COV_SIDE*1000) if by else '—'}mm &nbsp;|&nbsp; Inward overhang (Y): {fmm(r['in_ovh_y']*1000)}mm</td></tr>
</table>
</div>

<div class="box">
<h2>4. SBC Check — Working Level (IS 456 Cl 34.1)</h2>
<table class="d">
<tr><td>q = P1/Ap ± |Muz|/Zz ± |Mux|/Zx</td><td></td></tr>
<tr><td>q_axial</td><td>= {f2(r['P1']/r['Ap'])} kN/m²</td></tr>
<tr><td>q_mz = |Muz|/Zz</td><td>= {f2(abs(r['Muz_w'])/r['Zz'])} kN/m²</td></tr>
<tr><td>q_mx = |Mux|/Zx</td><td>= {f2(abs(r['Mux_w'])/r['Zx'])} kN/m²</td></tr>
<tr><td><b>q_max (working)</b></td>
    <td><b>= {f2(r['q_max_w'])} kN/m² &nbsp; ≤ SBC {f2(SBC)} &nbsp; {chk(r['sbc_ok'])}</b></td></tr>
<tr><td>q_min (working)</td>
    <td>= {f2(r['q_min_w'])} kN/m² &nbsp;
    {'⚠ Tension — partial bearing' if r['q_min_w']<0 else '≥ 0 — Full bearing ✓'}</td></tr>
</table>
</div>

<div class="box">
<h2>5. Ultimate Upward Pressures</h2>
<table class="d">
<tr><td>Muz_u = 1.5×WMy + Pu1×Xp</td><td>= {f2(r['Muz_u'])} kN·m</td></tr>
<tr><td>Mux_u = 1.5×WMx + Pu1×Yp</td><td>= {f2(r['Mux_u'])} kN·m</td></tr>
<tr><td><b>q_max (ultimate)</b></td><td><b>= {f2(r['q_max_u'])} kN/m²</b></td></tr>
<tr><td>q_min (ultimate)</td><td>= {f2(r['q_min_u'])} kN/m²</td></tr>
</table>
</div>

<div class="box">
<h2>6. Depth — Punching Shear (IS 456 Cl 31.6)</h2>
<p class="note">{'3-sided perimeter (1 face = 75mm cover, reduced)' if (bx or by) and not is_corner else '2-sided perimeter (corner column)' if is_corner else 'Full 4-sided perimeter'}</p>
<table class="d">
<tr><td>ks = {f3(min(1.0,0.5+min(r['col_b'],r['col_l'])/max(r['col_b'],r['col_l'])))}</td>
    <td>Allowable punch stress = {f2(r['tau_p_allow'])} kN/m²</td></tr>
<tr><td>Critical perimeter b₀</td><td>= {f3(r['b0'])} m</td></tr>
<tr><td><b>Footing depth D</b></td>
    <td><b>= {fi(r['D']*1000)} mm &nbsp; (dx={fi(r['dx']*1000)}mm, dy={fi(r['dy']*1000)}mm)</b></td></tr>
<tr><td>Vp = {f2(r['Vp'])} kN &nbsp; | &nbsp; τv = {f2(r['tv_punch'])} kN/m²</td>
    <td>{chk(r['punch_ok'])}</td></tr>
</table>
</div>

<div class="box">
<h2>7. BM Design (IS 456 Cl 34.2.3.2 | Workbook: Mu = pe_max × c² / 2)</h2>
<p class="note">c = inward overhang from column face. Boundary side overhang = 75mm (column face is 75mm from footing edge — this tiny overhang is ignored for BM as it is negligible).</p>
<table class="d">
<tr><td>pe_max (ultimate) = {f2(r['pe'])} kN/m²</td><td></td></tr>
<tr><td>c_x (inward overhang in X) = {fmm(r['c_x']*1000)} mm</td>
    <td>Mux/m = {f2(r['pe'])}×{f3(r['c_x'])}²/2 = <b>{f2(r['Mux_pm'])} kN·m/m</b></td></tr>
<tr><td>Design Mux = {f2(r['Mux_pm'])}×B({f3(r['B'])}m)</td>
    <td><b>= {f2(r['Mux_tot'])} kN·m &nbsp; Mulim={f2(r['Mulim_x'])} {chk(r['MR_ok_x'])}</b></td></tr>
<tr><td>c_y (inward overhang in Y) = {fmm(r['c_y']*1000)} mm</td>
    <td>Muy/m = {f2(r['pe'])}×{f3(r['c_y'])}²/2 = <b>{f2(r['Muy_pm'])} kN·m/m</b></td></tr>
<tr><td>Design Muy = {f2(r['Muy_pm'])}×L({f3(r['L'])}m)</td>
    <td><b>= {f2(r['Muy_tot'])} kN·m &nbsp; Mulim={f2(r['Mulim_y'])} {chk(r['MR_ok_y'])}</b></td></tr>
</table>
</div>

<div class="box">
<h2>8. Steel Reinforcement (IS 456 Annex G, min pt = 0.12%)</h2>
<table class="d">
<tr><td colspan=2><b>Bottom bars along X — eff. width B={fi(r['B']*1000)}mm, depth dx={fi(r['dx']*1000)}mm</b></td></tr>
<tr><td>Ast_x required</td><td>= {fi(r['Ax_r'])} mm²</td></tr>
<tr><td><b>#12 — {r['nos_x']} nos @ {fi(r['spc_x']*1000)} mm c/c ({fi(r['Ax_p'])} mm²) &nbsp; pt={r['ptx']:.3f}%</b></td>
    <td>{'Spacing ✓' if r['spc_x']<=0.200 else '⚠ >200mm'}</td></tr>
<tr><td colspan=2><b>Bottom bars along Y — eff. width L={fi(r['L']*1000)}mm, depth dy={fi(r['dy']*1000)}mm</b></td></tr>
<tr><td>Ast_y required</td><td>= {fi(r['Ay_r'])} mm²</td></tr>
<tr><td><b>#12 — {r['nos_y']} nos @ {fi(r['spc_y']*1000)} mm c/c ({fi(r['Ay_p'])} mm²) &nbsp; pt={r['pty']:.3f}%</b></td>
    <td>{'Spacing ✓' if r['spc_y']<=0.200 else '⚠ >200mm'}</td></tr>
</table>
</div>

<div class="box">
<h2>9. One-Way Shear (IS 456 Cl 33.2.4.1 — critical section at d from column face)</h2>
<table class="d">
<tr><td>Net proj X = c_x − dx = {fmm(r['c_x']*1000)} − {fi(r['dx']*1000)} = {fmm(r['nx']*1000)} mm</td>
    <td>{'— outside footing ✓' if r['nx']<=0 else f"Vs_x={f2(r['Vs_x'])} kN | τv={f2(r['tv_x'])} / τc={f2(r['tc_x'])} kN/m² {chk(r['ok_1wx'])}"}</td></tr>
<tr><td>Net proj Y = c_y − dy = {fmm(r['c_y']*1000)} − {fi(r['dy']*1000)} = {fmm(r['ny']*1000)} mm</td>
    <td>{'— outside footing ✓' if r['ny']<=0 else f"Vs_y={f2(r['Vs_y'])} kN | τv={f2(r['tv_y'])} / τc={f2(r['tc_y'])} kN/m² {chk(r['ok_1wy'])}"}</td></tr>
</table>
</div>

<div class="box">
<h2>10. Bearing (IS 456 Cl 34.4) &nbsp; | &nbsp; 11. Development Length (IS 456 Cl 26.2.1)</h2>
<table class="d">
<tr><td>Bearing: √(A1/A2)={f3(r['brat'])} | Act={fi(r['brg_act'])} kN/m² | Allow={fi(r['brg_all'])} kN/m²</td>
    <td>{chk(r['brg_ok'])}</td></tr>
<tr><td>Ld (12mm bar) = {fmm(r['Ld'])} mm | Avail X={fmm(r['avx'])} mm | Y={fmm(r['avy'])} mm</td>
    <td>{chk(r['bk_x'])} / {chk(r['bk_y'])}</td></tr>
<tr><td>Col bars 16mm: Ld_t={fmm(r['Ldc_t'])} mm | Ld_c={fmm(r['Ldc_c'])} mm | Avail={fmm(r['avc'])} mm</td>
    <td>{chk(r['bk_c'])}</td></tr>
</table>
</div>

<div class="box">
<h2>12. Sliding Check</h2>
<table class="d">
<tr><td>Hx={f2(r['Hx'])} kN | Sx={f2(r['Sx'])} kN {chk(r['sl_x'])}</td>
    <td>Hy={f2(r['Hy'])} kN | Sy={f2(r['Sy'])} kN {chk(r['sl_y'])}</td></tr>
</table>
</div>

<div class="sum">
<h2>✦ SUMMARY — {n} &nbsp; <span class="badge {bc}">{bt}</span></h2>
<table class="d">
<tr><td><b>Type</b></td><td>{r['ftype']}</td></tr>
<tr><td><b>Boundary overhang</b></td>
    <td>{'; '.join([f'{d}: 75mm' for d,f in [('X-side',bx),('Y-side',by)] if f] or ['—'])}</td></tr>
<tr><td><b>Column offset (Xp, Yp)</b></td>
    <td><b>{fmm(r['Xp']*1000)} mm, {fmm(r['Yp']*1000)} mm from centroid</b></td></tr>
<tr><td><b>Resultant eccentricity (ex, ey)</b></td>
    <td><b>{fmm(r['ex']*1000)} mm, {fmm(r['ey']*1000)} mm</b></td></tr>
<tr><td><b>Footing L × B</b></td><td><b>= {fi(r['L']*1000)} × {fi(r['B']*1000)} mm</b></td></tr>
<tr><td><b>Depth D / Dmin</b></td><td><b>= {fi(r['D']*1000)} / {fi(DMIN*1000)} mm (sloped)</b></td></tr>
<tr><td><b>Bars along X (#12)</b></td>
    <td><b>{r['nos_x']} nos @ {fi(r['spc_x']*1000)} mm c/c ({fi(r['Ax_p'])} mm²)</b></td></tr>
<tr><td><b>Bars along Y (#12)</b></td>
    <td><b>{r['nos_y']} nos @ {fi(r['spc_y']*1000)} mm c/c ({fi(r['Ay_p'])} mm²)</b></td></tr>
<tr><td><b>Overall status</b></td><td>{chk(all_ok)}</td></tr>
</table>
<p class="note">Bars bent to top face with L-hooks. Column starter bars 16mm, 300mm horizontal projection.</p>
</div>
</body></html>"""

# ── Run ────────────────────────────────────────────────────────────────────────
print(f"\n{'='*88}")
print(f"{'FTG':5} {'TYPE':8} {'L×B mm':14} {'Xp':6} {'Yp':6} {'ex':6} {'ey':6} "
      f"{'q_max':7} {'D mm':6} {'STATUS'}")
print('─'*88)

results = []
for row in FOOTINGS:
    name,cl,cb,P1,Pu1,WMx,WMy,bx,by = row
    r = design(name,cl,cb,P1,Pu1,WMx,WMy,bx,by)
    results.append(r)
    with open(os.path.join(OUT,f"{name}.html"),'w',encoding='utf-8') as f:
        f.write(html(r))
    ft = 'CORNER' if (bx and by) else ('EDGE' if (bx or by) else 'CENTRIC')
    print(f"{name:5} {ft:8} {r['L']*1000:.0f}×{r['B']*1000:.0f}{'':4} "
          f"{r['Xp']*1000:5.0f} {r['Yp']*1000:5.0f} "
          f"{r['ex']*1000:5.0f} {r['ey']*1000:5.0f} "
          f"{r['q_max_w']:7.1f} {r['D']*1000:4.0f}  "
          f"{'SBC-OK' if r['sbc_ok'] else 'FAIL'}")

# ── Summary sheet ──────────────────────────────────────────────────────────────
rows_html = ""
for r in results:
    bx,by = r['bnd_x'],r['bnd_y']
    cls = 'corner' if (bx and by) else ('centric' if not bx and not by else 'edge')
    lbl = 'Corner' if (bx and by) else ('Interior' if not bx and not by else 'Edge')
    ok  = all([r['sbc_ok'],r['punch_ok'],r['ok_1wx'],r['ok_1wy'],r['brg_ok'],r['bk_x'],r['bk_y']])
    bnd_note = '/'.join([d for d,f in [('X',bx),('Y',by)] if f]) or '—'
    rows_html += f"""<tr>
  <td><a href="{r['name']}.html">{r['name']}</a></td>
  <td><span class="badge {cls}">{lbl}</span></td>
  <td>{bnd_note}</td>
  <td>{r['col_l']*1000:.0f}×{r['col_b']*1000:.0f}</td>
  <td style="color:#8b4000">{r['Xp']*1000:.0f} / {r['Yp']*1000:.0f}</td>
  <td>{r['ex']*1000:.0f} / {r['ey']*1000:.0f}</td>
  <td>{r['P1']:.0f} / {r['Pu1']:.0f}</td>
  <td><b>{r['L']*1000:.0f}×{r['B']*1000:.0f}</b></td>
  <td>{r['D']*1000:.0f}/{DMIN*1000:.0f}</td>
  <td>{r['q_max_w']:.1f}</td>
  <td>#12-{r['nos_x']}@{r['spc_x']*1000:.0f} / #12-{r['nos_y']}@{r['spc_y']*1000:.0f}</td>
  <td style="color:{'green' if ok else 'red'};font-weight:bold">{'ALL SAFE' if ok else 'CHECK'}</td>
</tr>"""

summ = f"""<!DOCTYPE html><html><head><meta charset="UTF-8">
<title>Eccentric Footing Summary — RAJAT VILLA</title>
<style>
body{{font-family:Verdana,Arial;font-size:11px;margin:20px}}
h1{{font-size:14px;color:#1a1a8c}} p.i{{font-size:11px;color:#333}}
table{{border-collapse:collapse;width:100%}}
th{{background:#e0d0ef;padding:5px 8px;border:1px solid #aaa;font-size:10px}}
td{{padding:4px 8px;border:1px solid #ccc}} tr:nth-child(even){{background:#f9f4ff}}
a{{color:#5c0092;font-weight:bold;text-decoration:none}}
.badge{{font-weight:bold;padding:1px 6px;border-radius:3px;font-size:10px}}
.edge{{background:#fff0d0;color:#8b4000;border:1px solid #d0a000}}
.corner{{background:#ffd0d0;color:#800000;border:1px solid #cc0000}}
.centric{{background:#d0f0d0;color:#004000;border:1px solid #008000}}
</style></head><body>
<h1>RAJAT VILLA — Eccentric Footing Design Summary (IS 456:2000)</h1>
<p class="i">SBC=250 kN/m² | M20/Fe415 | #12mm footing bars | #16mm column bars | Date: 08/12/2026</p>
<p class="i" style="color:#8b0000"><b>Practice applied: 75mm boundary overhang on plot-side.
Column offset from footing centroid = L/2 − col/2 − 75mm.
q = P/A ± Muz/Zz ± Mux/Zx where Muz, Mux include physical offset contribution.
BM = pe_max × c²/2 at column face, inward overhang governs.</b></p>
<table>
<thead><tr>
  <th>Footing</th><th>Type</th><th>Bnd</th><th>Col l×b (mm)</th>
  <th>Xp/Yp (mm)</th><th>ex/ey (mm)</th>
  <th>P1/Pu1 (kN)</th><th>L×B (mm)</th><th>D/Dmin (mm)</th>
  <th>q_max (kPa)</th><th>Bars X/Y</th><th>Status</th>
</tr></thead>
<tbody>{rows_html}</tbody>
</table>
<p style="font-size:10px;color:#555;margin-top:10px">
Xp,Yp = column offset from footing centroid. ex,ey = resultant eccentricity (offset + column moment)/P1.<br>
Bars along X span across width B; bars along Y span across length L. All bars bent to top with L-hooks.
</p></body></html>"""

with open(os.path.join(OUT,"ECCENTRIC_SUMMARY.html"),'w',encoding='utf-8') as f:
    f.write(summ)
print(f"\nDONE — {len(results)} footings | Output: {OUT}")
