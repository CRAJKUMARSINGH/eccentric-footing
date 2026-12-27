# ARBITRARY_WORKSHOP_HEAVY2 — PEB detailed drawing set

> SCREENING DRAWINGS — dimensions, member sizes, connection geometry and quantities are INDICATIVE. VERIFY IN STAAD / engineering design before construction; not issued for construction.

**Issue status:** `SCREENING-ONLY`  |  **Open holds:** 4  |  **Force source:** `estimated-portal`

See `../05_report/HOLD_REGISTER.md` for per-hold findings and the required actions before any construction, procurement, or tendering use.

| Sheet | Title | SVG | DXF |
|---:|---|---|---|
| 1 | Sheet 01 — General Arrangement | `ARBITRARY_WORKSHOP_HEAVY2_sheet_01_sheet_01.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_01_sheet_01.dxf` |
| 2 | Sheet 02 — Portal Frame Elevation | `ARBITRARY_WORKSHOP_HEAVY2_sheet_02_sheet_02.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_02_sheet_02.dxf` |
| 3 | Sheet 03 — Column Detail | `ARBITRARY_WORKSHOP_HEAVY2_sheet_03_sheet_03.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_03_sheet_03.dxf` |
| 4 | Sheet 04 — Rafter Detail | `ARBITRARY_WORKSHOP_HEAVY2_sheet_04_sheet_04.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_04_sheet_04.dxf` |
| 5 | Sheet 05 — Knee Connection | `ARBITRARY_WORKSHOP_HEAVY2_sheet_05_sheet_05.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_05_sheet_05.dxf` |
| 6 | Sheet 06 — Ridge Connection | `ARBITRARY_WORKSHOP_HEAVY2_sheet_06_sheet_06.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_06_sheet_06.dxf` |
| 7 | Sheet 07 — Base Plate & Anchor Bolts | `ARBITRARY_WORKSHOP_HEAVY2_sheet_07_sheet_07.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_07_sheet_07.dxf` |
| 8 | Sheet 08 — Purlin Layout | `ARBITRARY_WORKSHOP_HEAVY2_sheet_08_sheet_08.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_08_sheet_08.dxf` |
| 9 | Sheet 09 — Girt Layout | `ARBITRARY_WORKSHOP_HEAVY2_sheet_09_sheet_09.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_09_sheet_09.dxf` |
| 10 | Sheet 10 — Roof Bracing | `ARBITRARY_WORKSHOP_HEAVY2_sheet_10_sheet_10.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_10_sheet_10.dxf` |
| 11 | Sheet 11 — Wall Bracing | `ARBITRARY_WORKSHOP_HEAVY2_sheet_11_sheet_11.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_11_sheet_11.dxf` |
| 12 | Sheet 12 — Crane Runway | `ARBITRARY_WORKSHOP_HEAVY2_sheet_12_sheet_12.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_12_sheet_12.dxf` |
| 13 | Sheet 13 — Foundation & Pedestal | `ARBITRARY_WORKSHOP_HEAVY2_sheet_13_sheet_13.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_13_sheet_13.dxf` |
| 14 | Sheet 14 — Bolt, Weld & Anchor Schedule | `ARBITRARY_WORKSHOP_HEAVY2_sheet_14_sheet_14.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_14_sheet_14.dxf` |
| 15 | Sheet 15 — Material Schedule | `ARBITRARY_WORKSHOP_HEAVY2_sheet_15_sheet_15.svg` | `ARBITRARY_WORKSHOP_HEAVY2_sheet_15_sheet_15.dxf` |

## Engineering holds

- staad_verification: OPEN_STAAD_PENDING — No .ANL/.OUT file in 04_staad_results/; run STAAD.Pro batch analysis.
- code_checks: OPEN_STAAD_PENDING — Preliminary check on portal estimate: max util 0.93 (confirm with STAAD member forces & LTB restraint).
- connection_checks: OPEN_STAAD_PENDING — Connection checks ran on portal estimate; confirm with STAAD forces.
- anchor_layout: OPEN_STAAD_PENDING — Anchor layout screened on portal estimate (interaction=0.02); verify on STAAD.
- soil_foundation: CLEARED — Pad 1.4x1.4x0.45 m OK on GEOTECH-DEMO-2026-01 SBC 180.0 kN/m² (18.35 t/m²) (q=155.8 kN/m² / 15.88 t/m², FOS_ot=2.87, FOS_sl=1.94). NOTE: pad gravity counterweight FOS for uplift = 0.41 < 1.5; anchor bolts must carry net uplift 109.2 kN service (verify anchor hold).
- fabrication_dimensions: CLEARED — CJP butt weld specified at knee flanges (IS 800 Cl 10.5.7); web fillet weld 10 mm — confirm >= 8 mm min.; approximate section table(s): ISWB600 — verify shop plate sizes Certified: Demo Engineer (Fellow IE(I)), Lic. DEMO-000, 2026-12-25.

PDF: `ARBITRARY_WORKSHOP_HEAVY2_DRAWINGS.pdf`
