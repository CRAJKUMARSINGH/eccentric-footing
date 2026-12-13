"""
Real eccentric footing sizing — Indian practice.
Column face at footing edge (zero clearance) in boundary direction.
Analytical solution: q = P*(4 - 3*col/D) / (D*F) = SBC
where D = eccentric dimension, F = other dimension, col = column dim in D-direction.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import math

SBC = 250.0

FOOTINGS = [
    ('FG1',  0.300,0.230, 509.10, 763.65,  4.89, 3.88, False,True ),
    ('FG2',  0.450,0.380,1181.78,1772.67, 16.82, 0.00, False,False),
    ('FG3',  0.300,0.230, 509.10, 763.65,  4.89, 3.88, False,True ),
    ('FG4',  0.450,0.380, 917.08,1375.62,  4.86,26.09, True, False),
    ('FG5',  0.450,0.380, 917.08,1375.62,  4.86,26.09, True, False),
    ('FG6',  0.450,0.380, 941.51,1412.27,  2.35,26.84, True, False),
    ('FG7',  0.525,0.305, 941.51,1412.27,  2.35,26.84, True, False),
    ('FG8',  0.300,0.230, 300.26, 450.39,  2.52, 4.02, True, True ),
    ('FG9',  0.450,0.230, 791.54,1187.31, 26.12, 0.00, False,True ),
    ('FG10', 0.300,0.230, 300.26, 450.39,  2.52, 4.02, True, True ),
]

def rnd(x): return math.ceil(x/0.025)*0.025

def sym_size(col_l, col_b, P1):
    """Standard symmetric size (STRUDS method)."""
    half = 0.5*(col_b - col_l)
    B = half + math.sqrt(half**2 + P1/SBC)
    L = (P1/SBC)/B
    return rnd(max(L,col_l+0.3)), rnd(max(B,col_b+0.3))

def eccentric_dim(P1, col_d, F, WM_this):
    """
    Solve for eccentric dimension D where:
      q_max = P*(4-3*col_d/D)/(D*F) + 6*|WM|/(F*D^2) = SBC
    Uses quadratic: SBC*F*D^2 - 4*P*D + 3*P*col_d - 6*|WM| = 0  (approx, WM term small)
    Then verifies and bumps if needed.
    """
    # Quadratic: SBC*F*D^2 - 4*P*D + (3*P*col_d - 6*WM_this) = 0
    a = SBC * F
    b = -4 * P1
    c = 3*P1*col_d - 6*abs(WM_this)
    disc = b**2 - 4*a*c
    if disc < 0:
        D = rnd(math.sqrt(4*P1/(SBC*F)))  # fallback
    else:
        D = (-b + math.sqrt(disc))/(2*a)
    D = rnd(max(D, col_d + 0.300))
    # Fine-tune
    for _ in range(80):
        ep = D/2 - col_d/2  # eccentricity
        q = P1/(D*F) + P1*6*ep/(F*D**2) + 6*abs(WM_this)/(F*D**2)
        if q <= SBC*1.001:
            break
        D += 0.025
    return D

print(f"\n{'FTG':5} {'TYPE':8} {'L mm':7} {'B mm':7} {'ex mm':7} {'ey mm':7} {'q_max':7} {'q_min':7} {'STATUS':10}")
print('-'*72)

results = []
for (name,col_l,col_b,P1,Pu1,WMx,WMy,bx,by) in FOOTINGS:
    if not bx and not by:
        # Concentric
        L,B = sym_size(col_l,col_b,P1)
        # Bump for small moments
        for _ in range(50):
            Ap = L*B
            q = P1/Ap + abs(WMy)/(B*L**2/6) + abs(WMx)/(L*B**2/6)
            if q <= SBC: break
            if abs(WMy)>abs(WMx): L += 0.025
            else: B += 0.025
        ex = WMy/P1; ey = WMx/P1

    elif bx and not by:
        # Edge in X: B symmetric, L eccentric
        _,B = sym_size(col_l,col_b,P1)
        L = eccentric_dim(P1, col_l, B, WMy)
        L = rnd(max(L, col_l+0.300))
        # B fine-tune for WMx (small moment in Y-direction)
        for _ in range(30):
            ep_x = L/2 - col_l/2
            Ap = L*B
            q = P1/Ap + P1*6*ep_x/(B*L**2) + abs(WMx)/(L*B**2/6)
            if q <= SBC: break
            B += 0.025
        ex = L/2 - col_l/2  # column at X-edge
        ey = WMx/P1

    elif not bx and by:
        # Edge in Y: L symmetric, B eccentric
        L,_ = sym_size(col_l,col_b,P1)
        B = eccentric_dim(P1, col_b, L, WMx)
        B = rnd(max(B, col_b+0.300))
        # L fine-tune for WMy
        for _ in range(30):
            ep_y = B/2 - col_b/2
            Ap = L*B
            q = P1/Ap + abs(WMy)/(B*L**2/6) + P1*6*ep_y/(L*B**2)
            if q <= SBC: break
            L += 0.025
        ex = WMy/P1
        ey = B/2 - col_b/2  # column at Y-edge

    else:
        # Corner: both eccentric
        # Start: solve each direction independently with square footing
        side = rnd(math.sqrt(P1/SBC)*1.5)
        L = rnd(max(side, col_l+0.300))
        B = rnd(max(side, col_b+0.300))
        for _ in range(200):
            ep_x = L/2 - col_l/2
            ep_y = B/2 - col_b/2
            Ap = L*B
            q = P1/Ap + P1*6*ep_x/(B*L**2) + P1*6*ep_y/(L*B**2)
            # add small column moments
            q += abs(WMy)/(B*L**2/6)*0.1 + abs(WMx)/(L*B**2/6)*0.1
            if q <= SBC*1.001: break
            if ep_x/L >= ep_y/B: L += 0.025
            else: B += 0.025
        ex = L/2 - col_l/2
        ey = B/2 - col_b/2

    # Final verification
    Ap = L*B
    if bx: Muz_w = WMy + P1*(L/2-col_l/2)
    else: Muz_w = WMy
    if by: Mux_w = WMx + P1*(B/2-col_b/2)
    else: Mux_w = WMx

    q_max = P1/Ap + abs(Muz_w)/(B*L**2/6) + abs(Mux_w)/(L*B**2/6)
    q_min = P1/Ap - abs(Muz_w)/(B*L**2/6) - abs(Mux_w)/(L*B**2/6)
    ftype = 'CORNER' if (bx and by) else ('EDGE' if (bx or by) else 'CENTRIC')
    status = 'SBC-OK' if q_max<=SBC*1.01 else 'FAIL'
    if q_min < 0: status += '+PARTIAL'

    print(f"{name:5} {ftype:8} {L*1000:5.0f}   {B*1000:5.0f}   {ex*1000:5.0f}   {ey*1000:5.0f}   {q_max:6.1f}   {q_min:6.1f}   {status}")
    results.append((name,L,B,ex,ey,q_max,q_min,bx,by,col_l,col_b,P1,Pu1,WMx,WMy,ftype))

print()
print("Note: ex/ey = eccentricity of column centroid from footing centroid")
print("For edge footings the large eccentricity is intentional (column at footing edge)")
print("BM design uses INWARD overhang = L - col/2 (from column face, not footing edge)")
