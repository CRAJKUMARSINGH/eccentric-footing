"""
IS 1893-1:2016 seismic applicability screen for RAJAT VILLA.
Runs standalone; prints results to stdout and writes
Rajat/04_review/seismic_screen.md
"""
import sys, math, pathlib, json, textwrap
from datetime import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Building data (from AGENTS.md / project_basis)
# ---------------------------------------------------------------------------
# Service loads from AGENTS.md footing schedule (P1 includes footing SW)
FOOTING_P1 = {
    "FG1": 694.227, "FG3": 694.227,
    "FG4": 1250.567, "FG5": 1250.567,
    "FG6": 1283.881, "FG7": 1283.881,
    "FG8": 409.442,  "FG10": 409.442,
    "FG9": 1079.369,
    "FG2": 694.227,  # interior concentric; symmetry proxy = FG1
}
W = sum(FOOTING_P1.values())   # kN approximate seismic weight

# Geometry
H = 9.75   # m  G+2 villa, floor-to-floor 3.0 m + parapet 0.75 m
I = 1.0    # Importance factor (residential, IS 1893 Table 8)
R = 3.0    # Response reduction (OMRF, IS 1893 Table 9)

# ---------------------------------------------------------------------------
# Period
# ---------------------------------------------------------------------------
Ta = 0.075 * (H ** 0.75)   # IS 1893 cl 7.6.2(a) RC moment frame

# ---------------------------------------------------------------------------
# Spectral acceleration Sa/g (IS 1893-1:2016, cl 6.4.2, Fig 2, 5% damping)
# ---------------------------------------------------------------------------
def Sa_g(T, soil='medium'):
    if T <= 0.10:
        return 2.5
    elif T <= 0.40:
        return 2.5
    elif T <= 4.0:
        if soil == 'soft':   return 1.67 / T
        elif soil == 'hard': return 1.00 / T
        else:                return 1.36 / T   # medium
    else:
        if soil == 'soft':   return 1.67 / 4.0
        elif soil == 'hard': return 1.00 / 4.0
        else:                return 1.36 / 4.0

# ---------------------------------------------------------------------------
# Screen all zones x soils
# ---------------------------------------------------------------------------
ZONES = {"II": 0.10, "III": 0.16, "IV": 0.24, "V": 0.36}
SOILS = ["hard", "medium", "soft"]

rows = []
for zone, Z in ZONES.items():
    for soil in SOILS:
        Sa  = Sa_g(Ta, soil)
        Ah  = (Z / 2.0) * (I / R) * Sa
        VB  = Ah * W
        pct = 100.0 * VB / W
        rows.append(dict(zone=zone, Z=Z, soil=soil, Sa=Sa, Ah=Ah, VB=VB, pct=pct))

# EQ moment at base, Zone III medium soil
row_ref = next(r for r in rows if r["zone"] == "III" and r["soil"] == "medium")
h_eff   = 0.7 * H
M_base  = row_ref["VB"] * h_eff
M_per_ft = M_base / 10.0

# ---------------------------------------------------------------------------
# Print
# ---------------------------------------------------------------------------
print(f"RAJAT VILLA — IS 1893-1:2016 seismic applicability screen")
print(f"  Run: {datetime.now():%Y-%m-%d %H:%M}")
print(f"  Seismic weight W  = {W:.1f} kN  (sum of footing P1 service loads)")
print(f"  Building height H = {H} m  (G+2 assumed)")
print(f"  Period Ta         = {Ta:.3f} s  (IS 1893 cl 7.6.2a)")
print(f"  I = {I}, R = {R} (OMRF residential)")
print()
print(f"  {'Zone':4}  {'Z':5}  {'Soil':6}  {'Sa/g':6}  {'Ah':6}  {'VB (kN)':8}  {'%W':5}")
print(f"  {'-'*4}  {'-'*5}  {'-'*6}  {'-'*6}  {'-'*6}  {'-'*8}  {'-'*5}")
for r in rows:
    print(f"  {r['zone']:4}  {r['Z']:.2f}   {r['soil']:6}  {r['Sa']:.3f}  {r['Ah']:.4f}  {r['VB']:8.1f}  {r['pct']:5.2f}")

print()
print(f"  EQ overturning moment (Zone III, medium soil):")
print(f"    VB = {row_ref['VB']:.1f} kN,  h_eff = {h_eff:.2f} m")
print(f"    M_base ~ {M_base:.0f} kN·m distributed over ~10 footings")
print(f"    M_per_footing ~ {M_per_ft:.0f} kN·m")
print(f"    Existing WMx range in schedule: 3.2 – 35.7 kN·m")
print(f"    EQ moment is comparable to or exceeds existing moments.")
print()
print(f"  CONCLUSION: IS 1893 seismic check IS APPLICABLE for Zones III-V.")
print(f"  R-LOD-001 CANNOT be closed without the structural engineer confirming:")
print(f"    1. Seismic zone (site location)")
print(f"    2. Soil type (geotech report)")
print(f"    3. Whether OMRF or SMRF is used (R factor)")
print(f"    4. Signed combination register (DL+LL, DL+LL±EQ, etc.)")

# ---------------------------------------------------------------------------
# Write Rajat/04_review/seismic_screen.md
# ---------------------------------------------------------------------------
out_dir = ROOT / "Rajat" / "04_review"
out_dir.mkdir(parents=True, exist_ok=True)
out_path = out_dir / "seismic_screen.md"

lines = ["# IS 1893 Seismic Applicability Screen — RAJAT VILLA",
         f"",
         f"Generated: {datetime.now():%Y-%m-%d %H:%M}  ",
         f"Source: `scripts/seismic_screen.py`",
         f"",
         f"## Parameters",
         f"",
         f"| Item | Value |",
         f"|---|---|",
         f"| Seismic weight W | {W:.1f} kN (sum of footing P1 service loads) |",
         f"| Building height H | {H} m (G+2 assumed; confirm with as-built) |",
         f"| Period Ta | {Ta:.3f} s (IS 1893 cl 7.6.2a, RC moment frame) |",
         f"| Importance factor I | {I} (residential, IS 1893 Table 8) |",
         f"| Response reduction R | {R} (OMRF, IS 1893 Table 9) |",
         f"| Damping | 5% |",
         f"",
         f"## Base shear by zone and soil type",
         f"",
         f"| Zone | Z | Soil | Sa/g | Ah | VB (kN) | % W |",
         f"|---|---|---|---|---|---|---|",
]
for r in rows:
    lines.append(f"| {r['zone']} | {r['Z']:.2f} | {r['soil']} | {r['Sa']:.3f} | {r['Ah']:.4f} | {r['VB']:.1f} | {r['pct']:.2f}% |")

lines += [
    f"",
    f"## EQ overturning moment",
    f"",
    f"Reference case: Zone III, medium soil.",
    f"",
    f"| Item | Value |",
    f"|---|---|",
    f"| VB | {row_ref['VB']:.1f} kN |",
    f"| Effective height h_eff (0.7H) | {h_eff:.2f} m |",
    f"| M_base (approximate) | {M_base:.0f} kN·m |",
    f"| M per footing (rough mean) | {M_per_ft:.0f} kN·m |",
    f"| Existing WMx range | 3.2 – 35.7 kN·m |",
    f"",
    f"The EQ-induced moment per footing is in the same order as the moments already",
    f"in the STRUDS schedule. Footings with low existing moments (FG1/FG3/FG8/FG10,",
    f"WMy ≈ 5–6 kN·m) are likely governed by the ±EQ combination once the zone is",
    f"confirmed at Zone III or above.",
    f"",
    f"## Finding R-LOD-001 status",
    f"",
    f"**IS 1893 seismic check is applicable** for any zone III–V site classification.",
    f"",
    f"R-LOD-001 remains **OPEN**. The engineer must confirm:",
    f"",
    f"1. Seismic zone (site location — IS 1893-1:2016 Fig 1)",
    f"2. Soil type (geotech report — hard / medium / soft)",
    f"3. Frame type (OMRF R=3 or SMRF R=5)",
    f"4. Signed load combination register (IS 456 / IS 1893 cl 6.3)",
    f"",
    f"Until 1–4 are confirmed, all footing moments are provisional and construction",
    f"drawings must not be issued.",
    f"",
    f"## IS 1893 Zone map reference",
    f"",
    f"If the site is in Uttar Pradesh / Delhi NCR region: Zone IV (Z = 0.24) is the",
    f"likely default. At Zone IV medium soil VB ≈ {next(r['VB'] for r in rows if r['zone']=='IV' and r['soil']=='medium'):.0f} kN,",
    f"M_base ≈ {next(r['VB'] for r in rows if r['zone']=='IV' and r['soil']=='medium') * h_eff:.0f} kN·m.",
    f"This would roughly double the seismic demand vs Zone III.",
]

out_path.write_text("\n".join(lines), encoding="utf-8")
print(f"\n  Written: {out_path}")
