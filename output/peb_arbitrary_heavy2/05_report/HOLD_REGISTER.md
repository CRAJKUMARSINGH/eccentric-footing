# ARBITRARY_WORKSHOP_HEAVY2 — PEB Engineering Hold Register

> **ENGINEERING NOTICE — READ BEFORE USE**
>
> All PEB drawings and calculations in this package are **SCREENING-ONLY** outputs.
> They are generated from a simplified portal-frame model and indicative section
> properties. They have **not** been verified in STAAD.Pro or by a qualified
> structural engineer. The following items **must** be completed before these
> documents may be used for construction, procurement, fabrication, or tendering:
>
> - Full STAAD.Pro analysis and member code checks (IS 800:2007)
> - Connection force checks and detailed connection design
> - Anchor bolt layout verification on foundation drawing
> - Soil investigation and foundation design by a geotechnical engineer
> - Fabrication dimensions verified against actual mill / plate sizes
> - Review and sign-off by a qualified structural engineer

---

**Issue status:** `SCREENING-ONLY`  |  **Open holds:** 4  |  **Force source:** `estimated-portal`  |  **Design code:** `IS`  |  **Engineer sign-off:** `YES`

---

## Hold Status

| Hold | Status | Findings |
|---|---|---|
| `staad_verification` | [PEND] OPEN - STAAD ANALYSIS PENDING | No .ANL/.OUT file in 04_staad_results/; run STAAD.Pro batch analysis. |
| `code_checks` | [PEND] OPEN - STAAD ANALYSIS PENDING | Preliminary check on portal estimate: max util 0.93 (confirm with STAAD member forces & LTB restraint). |
| `connection_checks` | [PEND] OPEN - STAAD ANALYSIS PENDING | Connection checks ran on portal estimate; confirm with STAAD forces. |
| `anchor_layout` | [PEND] OPEN - STAAD ANALYSIS PENDING | Anchor layout screened on portal estimate (interaction=0.02); verify on STAAD. |
| `soil_foundation` | [PASS] CLEARED | Pad 1.4x1.4x0.45 m OK on GEOTECH-DEMO-2026-01 SBC 180.0 kN/m² (18.35 t/m²) (q=155.8 kN/m² / 15.88 t/m², FOS_ot=2.87, FOS_sl=1.94). NOTE: pad gravity counterweight FOS for uplift = 0.41 < 1.5; anchor bolts must carry net uplift 109.2 kN service (verify anchor hold). |
| `fabrication_dimensions` | [PASS] CLEARED | CJP butt weld specified at knee flanges (IS 800 Cl 10.5.7); web fillet weld 10 mm — confirm >= 8 mm min.; approximate section table(s): ISWB600 — verify shop plate sizes Certified: Demo Engineer (Fellow IE(I)), Lic. DEMO-000, 2026-12-25. |

---

## Required Actions per Hold

### Staad Verification
**Status:** [PEND] OPEN - STAAD ANALYSIS PENDING

**Findings:** No .ANL/.OUT file in 04_staad_results/; run STAAD.Pro batch analysis.

**Action required:** Run STAAD.Pro batch analysis on `02_model/<name>.std`. Place the `.ANL` output in `04_staad_results/`. Re-run `python -m peb.run` to re-evaluate this hold. Check for any STAAD WARNING/ERROR messages and resolve before proceeding.

### Code Checks
**Status:** [PEND] OPEN - STAAD ANALYSIS PENDING

**Findings:** Preliminary check on portal estimate: max util 0.93 (confirm with STAAD member forces & LTB restraint).

**Action required:** IS 800:2007 member code checks failed. Required actions: (1) Increase rafter section (e.g. ISMB600 or BU600) until N-M utilisation ≤ 1.0. (2) Re-run STAAD analysis with the revised section and confirm updated forces. (3) Check LTB restraint spacing — purlin spacing ≤ 1.5 m at compression flange. (4) If column check also fails, increase column section or add haunches. Verify all 17 load combinations (IS 800 Table 4) in STAAD — the portal estimate used here is indicative only.

### Connection Checks
**Status:** [PEND] OPEN - STAAD ANALYSIS PENDING

**Findings:** Connection checks ran on portal estimate; confirm with STAAD forces.

**Action required:** IS 800:2007 connection checks failed. Required actions: (1) Increase knee bolt rows or bolt diameter until V-T interaction ≤ 1.0. (2) Increase end-plate thickness to at least the required value shown above. (3) Replace fillet weld at column-rafter flange junction with a full-penetration butt weld (CJP) wherever weld utilisation > 1.0. (4) Re-check with STAAD knee-joint moments after any section change. Connection design must be performed by a qualified structural engineer.

### Anchor Layout
**Status:** [PEND] OPEN - STAAD ANALYSIS PENDING

**Findings:** Anchor layout screened on portal estimate (interaction=0.02); verify on STAAD.

**Action required:** Anchor layout cleared on current forces. Verify anchor bolt embedment and edge distances on the structural drawing before concrete pour. Confirm pedestal dimensions with foundation designer.

### Soil Foundation
**Status:** [PASS] CLEARED

**Findings:** Pad 1.4x1.4x0.45 m OK on GEOTECH-DEMO-2026-01 SBC 180.0 kN/m² (18.35 t/m²) (q=155.8 kN/m² / 15.88 t/m², FOS_ot=2.87, FOS_sl=1.94). NOTE: pad gravity counterweight FOS for uplift = 0.41 < 1.5; anchor bolts must carry net uplift 109.2 kN service (verify anchor hold).

**Action required:** Required inputs: `foundation.sbc_kpa` (net allowable bearing capacity from geotechnical report), `foundation.founding_depth_m`, and `foundation.source_ref` (geotechnical report number and date). Do not assume or estimate SBC without a site investigation. Once inputs are added to the input JSON, re-run to size the pad and check bearing, overturning, and sliding. Set `foundation.verified = true` only after a qualified geotechnical / structural engineer has reviewed the foundation design.

### Fabrication Dimensions
**Status:** [PASS] CLEARED

**Findings:** CJP butt weld specified at knee flanges (IS 800 Cl 10.5.7); web fillet weld 10 mm — confirm >= 8 mm min.; approximate section table(s): ISWB600 — verify shop plate sizes Certified: Demo Engineer (Fellow IE(I)), Lic. DEMO-000, 2026-12-25.

**Action required:** Fabrication dimensions require engineer sign-off before shop drawing issue. Required actions: (1) Confirm all section properties against mill certificates or fabricated plate dimensions — `BU` sections in this tool use approximate handbook values. (2) Verify weld sizes against the actual plate thicknesses supplied by the fabricator. (3) Confirm bolt gauge fits inside the flange with adequate edge distance and spanner clearance. Set `signoff.engineer`, `signoff.licence`, and `signoff.date` in the input file once the responsible engineer has reviewed the fabrication data.

---

> **NOT ISSUED** for construction, procurement, fabrication, or tendering.
> All holds must be `CLEARED` and the register signed off by a qualified
> structural engineer before issue.
