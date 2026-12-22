# RAJT0 — RAJAT VILLA footing verdict: **REJECT**

Score 0.0 · confidence floor 0.9 · gates ['R-FND-001', 'R-GEO-002']

| Severity | Rule | Clause | Location | Observed | Required | Remedy |
|---|---|---|---|---|---|---|
| CRITICAL | R-FND-001 | IS 1904:2021 Cl 18 | FG1 | q = 279.3 kN/m² | <= 263.5 kN/m² gross | grow the pad or revisit the founding depth |
| CRITICAL | R-FND-001 | IS 1904:2021 Cl 18 | FG3 | q = 279.3 kN/m² | <= 263.5 kN/m² gross | grow the pad or revisit the founding depth |
| CRITICAL | R-FND-001 | IS 1904:2021 Cl 18 | FG4 | q = 280.1 kN/m² | <= 263.5 kN/m² gross | grow the pad or revisit the founding depth |
| CRITICAL | R-FND-001 | IS 1904:2021 Cl 18 | FG5 | q = 280.1 kN/m² | <= 263.5 kN/m² gross | grow the pad or revisit the founding depth |
| CRITICAL | R-FND-001 | IS 1904:2021 Cl 18 | FG6 | q = 279.8 kN/m² | <= 263.5 kN/m² gross | grow the pad or revisit the founding depth |
| CRITICAL | R-FND-001 | IS 1904:2021 Cl 18 | FG7 | q = 279.8 kN/m² | <= 263.5 kN/m² gross | grow the pad or revisit the founding depth |
| CRITICAL | R-FND-001 | IS 1904:2021 Cl 18 | FG8 | q = 268.8 kN/m² | <= 263.5 kN/m² gross | grow the pad or revisit the founding depth |
| CRITICAL | R-FND-001 | IS 1904:2021 Cl 18 | FG10 | q = 268.8 kN/m² | <= 263.5 kN/m² gross | grow the pad or revisit the founding depth |
| CRITICAL | R-FND-001 | IS 1904:2021 Cl 18 | FG2 | q = 280.5 kN/m² | <= 263.5 kN/m² gross | grow the pad or revisit the founding depth |
| CRITICAL | R-GEO-002 | IS 456:2000 Cl 22.2 / standard strap-footing practice | strap FG4->FG2 | axis x but columns are 5568 mm apart centre-to-centre (dx 3810, dy 4060) | strap axis collinear with both column centres, span = c/c distance | redesign the tie as an aligned strap, a combined footing or a two-span strap; the designed axial span is not the beam length |
| CRITICAL | R-GEO-002 | IS 456:2000 Cl 22.2 / standard strap-footing practice | strap FG5->FG2 | axis x but columns are 5568 mm apart centre-to-centre (dx 3810, dy 4060) | strap axis collinear with both column centres, span = c/c distance | redesign the tie as an aligned strap, a combined footing or a two-span strap; the designed axial span is not the beam length |
| CRITICAL | R-GEO-002 | IS 456:2000 Cl 22.2 / standard strap-footing practice | strap FG6->FG2 | axis x but columns are 8969 mm apart centre-to-centre (dx 3810, dy 8120) | strap axis collinear with both column centres, span = c/c distance | redesign the tie as an aligned strap, a combined footing or a two-span strap; the designed axial span is not the beam length |
| CRITICAL | R-GEO-002 | IS 456:2000 Cl 22.2 / standard strap-footing practice | strap FG7->FG2 | axis x but columns are 8969 mm apart centre-to-centre (dx 3810, dy 8120) | strap axis collinear with both column centres, span = c/c distance | redesign the tie as an aligned strap, a combined footing or a two-span strap; the designed axial span is not the beam length |
| MAJOR | R-COL-001 | column-to-footing interface | FG4–FG7 columns | biaxial column check outstanding under the reported WMx/WMy pairs | strain-compatibility biaxial check on record | run the dedicated P≈0/py_UmomBiax validation before issue |
| MAJOR | R-FND-003 | IS 1904:2021 Cl 15 | reference pad depths | ['FG1', 'FG2', 'FG3', 'FG4', 'FG5', 'FG6', 'FG7', 'FG9'] deeper than 750 mm | <= 750 mm founding depth | reconcile the reference schedule or deepen founding |
| MAJOR | R-LOD-001 | IS 456:2000 Cl 36.4 / IS 875 | design basis | controlling load combinations unconfirmed | signed combination set (DL+LL, ±EQ where applicable) | obtain the engineer's combination register |
| MINOR | R-FND-004 | plot boundary | FG2 | projects 1260 mm; limit 1300 mm on an assumed front/rear split | front/rear set-back split confirmed on site | survey the front/rear split before issue |
| MINOR | R-FND-004 | plot boundary | FG9 | projects 1135 mm; limit 1520 mm on an assumed front/rear split | front/rear set-back split confirmed on site | survey the front/rear split before issue |
| INFO | R-RCC-002 | IS 456:2000 Cl 31.6.2 | edge/corner pads | boxed perimeter per side overhang | reduced perimeter at d/2, sides on the pad edge excluded | none — recorded as satisfied by the generator |
| MINOR | R-RCC-003 | strap detailing | 10 straps | 100 mm compressible void below soffit unconfirmed | void formed and inspected | site confirmation before concreting |
| INFO | R-SRC-001 | STRUDS schedule | loads | RAJATFDR.html / DETAILED FOOTING DESIGN.html (STRUDS schedule) | service loads with the 1.5 factor stated | keep the working/factored reconciliation in the binder |
| MINOR | R-SRC-002 | audit trail | RAJATD.fds / RAJATD.cds | 26364 / 85504 bytes vendor TLV (partially_decoded); 30 schedule fields decoded (P1/WMx/WMy, SBC, Df, load combination) | vendor binary dispositioned and cited (04_review/fds_cds_decode.md) | cite DETAILED FOOTING DESIGN.html as the design record; keep .fds/.cds read-only as vendor artefacts |
