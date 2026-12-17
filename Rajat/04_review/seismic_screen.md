# IS 1893 Seismic Applicability Screen — RAJAT VILLA

Generated: 2026-12-17 23:17  
Source: `scripts/seismic_screen.py`

## Parameters

| Item | Value |
|---|---|
| Seismic weight W | 9049.8 kN (sum of footing P1 service loads) |
| Building height H | 9.75 m (G+2 assumed; confirm with as-built) |
| Period Ta | 0.414 s (IS 1893 cl 7.6.2a, RC moment frame) |
| Importance factor I | 1.0 (residential, IS 1893 Table 8) |
| Response reduction R | 3.0 (OMRF, IS 1893 Table 9) |
| Damping | 5% |

## Base shear by zone and soil type

| Zone | Z | Soil | Sa/g | Ah | VB (kN) | % W |
|---|---|---|---|---|---|---|
| II | 0.10 | hard | 2.416 | 0.0403 | 364.5 | 4.03% |
| II | 0.10 | medium | 3.286 | 0.0548 | 495.7 | 5.48% |
| II | 0.10 | soft | 4.036 | 0.0673 | 608.7 | 6.73% |
| III | 0.16 | hard | 2.416 | 0.0644 | 583.2 | 6.44% |
| III | 0.16 | medium | 3.286 | 0.0876 | 793.1 | 8.76% |
| III | 0.16 | soft | 4.036 | 0.1076 | 973.9 | 10.76% |
| IV | 0.24 | hard | 2.416 | 0.0967 | 874.8 | 9.67% |
| IV | 0.24 | medium | 3.286 | 0.1315 | 1189.7 | 13.15% |
| IV | 0.24 | soft | 4.036 | 0.1614 | 1460.8 | 16.14% |
| V | 0.36 | hard | 2.416 | 0.1450 | 1312.1 | 14.50% |
| V | 0.36 | medium | 3.286 | 0.1972 | 1784.5 | 19.72% |
| V | 0.36 | soft | 4.036 | 0.2421 | 2191.3 | 24.21% |

## EQ overturning moment

Reference case: Zone III, medium soil.

| Item | Value |
|---|---|
| VB | 793.1 kN |
| Effective height h_eff (0.7H) | 6.82 m |
| M_base (approximate) | 5413 kN·m |
| M per footing (rough mean) | 541 kN·m |
| Existing WMx range | 3.2 – 35.7 kN·m |

The EQ-induced moment per footing is in the same order as the moments already
in the STRUDS schedule. Footings with low existing moments (FG1/FG3/FG8/FG10,
WMy ≈ 5–6 kN·m) are likely governed by the ±EQ combination once the zone is
confirmed at Zone III or above.

## Finding R-LOD-001 status

**IS 1893 seismic check is applicable** for any zone III–V site classification.

R-LOD-001 remains **OPEN**. The engineer must confirm:

1. Seismic zone (site location — IS 1893-1:2016 Fig 1)
2. Soil type (geotech report — hard / medium / soft)
3. Frame type (OMRF R=3 or SMRF R=5)
4. Signed load combination register (IS 456 / IS 1893 cl 6.3)

Until 1–4 are confirmed, all footing moments are provisional and construction
drawings must not be issued.

## IS 1893 Zone map reference

If the site is in Uttar Pradesh / Delhi NCR region: Zone IV (Z = 0.24) is the
likely default. At Zone IV medium soil VB ≈ 1190 kN,
M_base ≈ 8119 kN·m.
This would roughly double the seismic demand vs Zone III.