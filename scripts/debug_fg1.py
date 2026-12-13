"""Debug FG1 sizing: flush_y footing."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import math

SBC = 250.0
col_l, col_b = 0.300, 0.230   # X-dim, Y-dim
P1 = 509.10
WMx, WMy = 4.89, 3.88         # WMx causes variation along B (Y-direction)
flush_x, flush_y = False, True

Af = P1/SBC
print(f"Af = {Af:.3f} m²")

# flush_y: column offset in Y = Yp = B/2 - col_b/2
# Total Mux at footing centroid = WMx + P1*Yp = WMx + P1*(B/2 - col_b/2)
# q_max = P1/(L*B) + |Mux|/(L*B²/6)
#       = P1/(L*B) + (WMx + P1*(B/2-col_b/2)) * 6 / (L*B²)
#       = P1/(L*B) + 6*WMx/(L*B²) + P1*(B/2-col_b/2)*6/(L*B²)
#       = P1/(L*B) + 6*WMx/(L*B²) + P1*6*(1/2 - col_b/(2B))/(L*B)
#       = P1/(L*B) * [1 + 6*(B/2-col_b/2)/B] + 6*WMx/(L*B²)
#       = P1/(L*B) * [4 - 3*col_b/B]  + 6*WMx/(L*B²)   ← correct!
# No Muz contribution since flush_x=False and WMy is small (symmetric in X)

# Fix L from axial area first (non-eccentric direction):
# P1/(L*B) + 6*WMy/(B*L²) ≤ SBC  (WMy causes variation in X, but no Xp since not flush_x)
# For small WMy this means L ≈ sqrt(Af/B_initial)

# Analytical: fix L, solve quadratic for B:
# P1*(4-3*col_b/B)/(L*B) + 6*WMx/(L*B²) = SBC
# [4P1/L]/B - [3*P1*col_b/L]/B² + [6*WMx/L]/B² = SBC
# 4P1/(L*B) - (3*P1*col_b - 6*WMx)/(L*B²) = SBC
# Multiply by L*B²:
# 4P1*B - (3*P1*col_b - 6*WMx) = SBC*L*B²
# SBC*L*B² - 4*P1*B + (3*P1*col_b - 6*WMx) = 0
# This is quadratic in B:  a*B² + b*B + c = 0

# Try L = 1.5m (symmetric direction, based on Af)
for L in [1.400, 1.500, 1.600, 1.700, 1.800, 2.000]:
    a = SBC * L
    b = -4 * P1
    c = 3*P1*col_b - 6*WMx
    disc = b**2 - 4*a*c
    if disc >= 0:
        B = (-b + math.sqrt(disc)) / (2*a)
        # verify
        Yp = B/2 - col_b/2
        Mux = WMx + P1*Yp
        Muz = WMy   # no Xp
        Ap = L*B
        q = P1/Ap + abs(Muz)/(B*L**2/6) + abs(Mux)/(L*B**2/6)
        print(f"L={L:.3f}  B={B:.3f}  Yp={Yp:.3f}  Mux={Mux:.1f}  q_max={q:.1f} {'OK' if q<=SBC else 'FAIL'}")
    else:
        print(f"L={L:.3f}  no solution (disc={disc:.1f})")

print()
# The correct B from STRUDS data was ~1.525m for symmetric footing.
# For eccentric (flush_y), B should be LARGER to bring q_max down.
# Key insight: For flush_y, increasing B increases Yp AND the moment — divergent!
# The correct approach: use B = Af/L (axial only) but bump L until q_max <= SBC.
# Because L is the NON-eccentric direction — increasing L DOES reduce q_max.

print("Strategy: fix B ≈ col_b + small, increase L to satisfy SBC:")
B = 0.230 + 0.300  # min practical
for _ in range(100):
    Yp = B/2 - col_b/2
    Mux = WMx + P1*Yp
    Muz = WMy
    Ap_min = P1*(4-3*col_b/B)/SBC  # Minimum L*B from flush formula (Muz≈0)
    L = max(Ap_min/B, col_l+0.300)
    L = math.ceil(L/0.025)*0.025
    q = P1/Ap + abs(Muz)/(B*L**2/6) + abs(Mux)/(L*B**2/6) if (Ap:=L*B) > 0 else 999
    if q <= SBC:
        print(f"B={B:.3f}  L={L:.3f}  Ap={L*B:.3f}  Yp={Yp:.3f}  Mux={Mux:.1f}  q={q:.1f} OK")
        break
    B += 0.025
