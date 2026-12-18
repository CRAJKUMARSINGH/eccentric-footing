# RAJT1 — correction brief (parent RAJT0, verdict REJECT)
Last updated: 2026-12-18

Order of work; each block gates the next.

- **R-GEO-002 (CRITICAL)** — strap FG4→FG2, FG5→FG2, FG6→FG2, FG7→FG2:
  columns are 5 568–8 969 mm apart centre-to-centre while straps were designed
  as 3.81 m axial beams. **This is a topology error, not a sizing error.**
  Action: structural engineer to choose one of:
  (a) aligned strap beam collinear with both column centres (span = c/c distance);
  (b) combined footing spanning both columns;
  (c) two-span strap using an intermediate support.
  No downstream strap or pad number is reliable until this decision is made and
  the geometry is re-frozen in `agents/freeze/ws2_geometry`.

- **R-LOD-001 (MAJOR) ↑ elevated** — STRUDS design cache (RAJATD.cds) confirms
  only `1.50 DL + 1.50 LL` was used; no wind or seismic combinations.
  IS 1893 seismic screen shows:
  - Zone II medium soil: VB ≈ 496 kN, M_per_footing ≈ 337 kN·m
  - Zone III medium soil: VB ≈ 793 kN, M_per_footing ≈ 541 kN·m
  - Zone IV medium soil: VB ≈ 1 190 kN, M_per_footing ≈ 812 kN·m
  Existing WMy max = 36 kN·m (FG6/FG7). EQ governs by ~10–22× for zones III–IV.
  Action: engineer to supply (i) seismic zone, (ii) geotech soil classification,
  (iii) OMRF/SMRF choice; rerun STRUDS with IS 1893 DL+LL±EQ combinations.
  The controlling combination register is now on record (parametric in Z):
  `05_design/RAJT1.COMB.md` + `RAJT1.COMB.json`.
  Reference: `04_review/seismic_screen.md`

- **R-COL-001 (MAJOR)** — FG4–FG7 columns: biaxial column check outstanding
  under the reported WMx/WMy pairs → strain-compatibility biaxial check on record.
  Action: run the dedicated P≈0/py_UmomBiax validation before issue.
  Note: once R-LOD-001 is closed the moments will change; run this check on the
  final load combination set.
  Progress: the P≈0 footing-slab biaxial model is implemented
  (`src/rjly/review/biaxial.py`, benchmark within 0.3 % of the IS 456 Mu
  formula) and the FG4–FG7 footing sections PASS at ≈7–8 % utilisation
  (`04_review/biaxial_fg4_fg7.md`). The P≠0 *column-section* biaxial check
  remains outstanding.

- **R-SRC-002 (MINOR) ↓ downgraded from MAJOR** — RAJATD.fds/.cds decoded:
  STRUDWIN TLV object graph; all P1/WMx/WMy/SBC/Df schedule values confirmed
  as LE floats; CDS confirms gravity-only design. HTML report is consistent.
  Action: cite DETAILED FOOTING DESIGN.html as the sole design record.
  Preserve .fds/.cds read-only as vendor artefacts.
  The rule engine now agrees: `parsed_vendor_binary_fields = 30` and
  `vendor_binary_status = "partially_decoded"` in the IR provenance drive
  R-SRC-002 to emit MINOR (it is no longer a blocking rule).
  Reference: `04_review/fds_cds_decode.md`

- **R-FND-004 (MINOR)** — FG2 projects 1 260 mm; limit 1 300 mm (40 mm headroom
  on assumed front/rear split). FG9 projects 1 135 mm; limit 1 520 mm.
  Action: survey front/rear set-back split before issue.

- **R-RCC-003 (MINOR)** — 10 straps: 100 mm compressible void below soffit
  unconfirmed. Action: site confirmation before concreting.

## Open inputs before RAJT1 can close

| Input | Blocking rule | Status |
|---|---|---|
| Strap topology decision | R-GEO-002 CRITICAL | **Awaiting engineer** |
| Seismic zone + soil classification | R-LOD-001 MAJOR | **Awaiting engineer + geotech** |
| OMRF / SMRF frame classification | R-LOD-001 MAJOR | **Awaiting engineer** |
| Biaxial column check FG4–FG7 | R-COL-001 MAJOR | Awaiting R-LOD-001 close first |
| Front/rear set-back split | R-FND-004 MINOR | **Awaiting site survey** |
| Strap soffit void confirmation | R-RCC-003 MINOR | **Awaiting site** |

## Items closed or de-scoped in this brief

| Item | Disposition |
|---|---|
| R-SRC-002 full binary decode | De-scoped — format confirmed, HTML is authoritative |
| FDS/CDS "zero decoded fields" status | Closed — all schedule values confirmed readable |
