# RAJT1 — correction brief (parent RAJT0, verdict REJECT)

Order of work; each block gates the next.

- **R-COL-001 (MAJOR)** — FG4–FG7 columns: biaxial column check outstanding under the reported WMx/WMy pairs → strain-compatibility biaxial check on record. Action: run the dedicated P≈0/py_UmomBiax validation before issue.
- **R-FND-004 (MINOR)** — FG2: projects 1260 mm; limit 1300 mm on an assumed front/rear split → front/rear set-back split confirmed on site. Action: survey the front/rear split before issue.
- **R-GEO-002 (CRITICAL)** — strap FG4->FG2: axis x but columns are 5568 mm apart centre-to-centre (dx 3810, dy 4060) → strap axis collinear with both column centres, span = c/c distance. Action: redesign the tie as an aligned strap, a combined footing or a two-span strap; the designed axial span is not the beam length.
- **R-LOD-001 (MAJOR)** — design basis: controlling load combinations unconfirmed → signed combination set (DL+LL, ±EQ where applicable). Action: obtain the engineer's combination register.
- **R-RCC-002 (INFO)** — edge/corner pads: boxed perimeter per side overhang → reduced perimeter at d/2, sides on the pad edge excluded. Action: none — recorded as satisfied by the generator.
- **R-RCC-003 (MINOR)** — 10 straps: 100 mm compressible void below soffit unconfirmed → void formed and inspected. Action: site confirmation before concreting.
- **R-SRC-001 (INFO)** — loads: RAJATFDR.html / DETAILED FOOTING DESIGN.html (STRUDS schedule) → service loads with the 1.5 factor stated. Action: keep the working/factored reconciliation in the binder.
- **R-SRC-002 (MAJOR)** — RAJATD.fds / RAJATD.cds: 26364 / 85504 bytes of vendor design data with zero decoded fields → either decode the design cache or cite the HTML report as the sole design record. Action: fingerprint-only today; decode before sign-off.

Open inputs before RAJT1 can close: front/rear set-back split, controlling load combinations, biaxial column check, strap void confirmation, and decoding or formally de-scoping RAJATD.fds/.cds.
