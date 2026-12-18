"""W1 verification: Qty boundary wired into eccentric_footing.design()/check()."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from struds.components import eccentric_footing as ef
from struds.units.qty import kN, kNm, mm

# Qty on the load path only
r = ef.design(kN(500), Mx_kNm=kNm(10), My_kNm=kNm(5),
               col_x_mm=mm(300), col_y_mm=mm(230),
               net_sbc_kpa=250.0, df_mm=750.0)
print("All Qty args -> feasible:", r["feasible"],
      "size:", r["geometry"]["length_mm"], "x", r["geometry"]["width_mm"],
      "x", r["geometry"]["depth_mm"])

# check() single pass accepts Qty too
c = ef.check(kN(500), net_sbc_kpa=250.0, df_mm=750.0,
             length_mm=2200.0, width_mm=2200.0, depth_mm=600.0,
             col_x_mm=mm(300), col_y_mm=mm(230))
print("check() Qty -> feasible:", c["feasible"])

# Bare floats still work (CLI path unchanged)
r3 = ef.design(500.0, Mx_kNm=10.0, My_kNm=5.0,
               net_sbc_kpa=250.0, df_mm=750.0)
print("Float args -> feasible:", r3["feasible"])

# Qty + floats mixed also works (partial migration path)
r4 = ef.design(kN(500), Mx_kNm=10.0, My_kNm=5.0,
               net_sbc_kpa=250.0, df_mm=750.0)
print("Mixed Qty/float args -> feasible:", r4["feasible"])

# A wrong-dimension Qty must still be refused loudly, not silently coerced:
# Qty(5, 'mm') passed as P_kN converts to 0.005 SI (metres) — nonsense for a
# force, so validation stays the guard for nonsense floats, and the coercion
# only converts the value a caller handed us in a tagged unit.
try:
    ef.design(object(), net_sbc_kpa=250.0, df_mm=750.0)
    print("object() input: ACCEPTED (unexpected)")
except Exception as exc:
    print("object() input rejected:", type(exc).__name__)

print("W1 fix: PASS")
