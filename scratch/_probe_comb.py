import sys
sys.path.insert(0, "src")
from struds.components.combined_footing import design
r = design(p1_dead_kn=400, p1_live_kn=200, p2_dead_kn=400, p2_live_kn=200,
           length_mm=5000, width_mm=2400, depth_mm=750,
           col1_x_mm=1000, col1_l_mm=400, col1_b_mm=300,
           col2_x_mm=4000, col2_l_mm=400, col2_b_mm=300,
           sbc_kpa=250, fck=20, fy=415, cover_mm=50, bar_dia=12)
print("feasible:", r["feasible"], "governing:", r.get("governing"))
for k,v in r["checks"].items():
    if isinstance(v, bool) and not v:
        print("FAIL:", k)
print("shear_long_tv:", r["checks"].get("shear_long_tv"),
      "tc:", r["checks"].get("shear_long_tc"))
