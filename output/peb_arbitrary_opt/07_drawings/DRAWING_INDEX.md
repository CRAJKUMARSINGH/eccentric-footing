# ARBITRARY_WORKSHOP — PEB detailed drawing set

> SCREENING DRAWINGS — dimensions, member sizes, connection geometry and quantities are INDICATIVE. VERIFY IN STAAD / engineering design before construction; not issued for construction.

**Issue status:** `SCREENING-ONLY`  |  **Open holds:** 4  |  **Force source:** `estimated-portal`

See `../05_report/HOLD_REGISTER.md` for per-hold findings and the required actions before any construction, procurement, or tendering use.

| Sheet | Title | SVG | DXF |
|---:|---|---|---|
| 1 | Sheet 01 — General Arrangement | `ARBITRARY_WORKSHOP_sheet_01_sheet_01.svg` | `ARBITRARY_WORKSHOP_sheet_01_sheet_01.dxf` |
| 2 | Sheet 02 — Portal Frame Elevation | `ARBITRARY_WORKSHOP_sheet_02_sheet_02.svg` | `ARBITRARY_WORKSHOP_sheet_02_sheet_02.dxf` |
| 3 | Sheet 03 — Column Detail | `ARBITRARY_WORKSHOP_sheet_03_sheet_03.svg` | `ARBITRARY_WORKSHOP_sheet_03_sheet_03.dxf` |
| 4 | Sheet 04 — Rafter Detail | `ARBITRARY_WORKSHOP_sheet_04_sheet_04.svg` | `ARBITRARY_WORKSHOP_sheet_04_sheet_04.dxf` |
| 5 | Sheet 05 — Knee Connection | `ARBITRARY_WORKSHOP_sheet_05_sheet_05.svg` | `ARBITRARY_WORKSHOP_sheet_05_sheet_05.dxf` |
| 6 | Sheet 06 — Ridge Connection | `ARBITRARY_WORKSHOP_sheet_06_sheet_06.svg` | `ARBITRARY_WORKSHOP_sheet_06_sheet_06.dxf` |
| 7 | Sheet 07 — Base Plate & Anchor Bolts | `ARBITRARY_WORKSHOP_sheet_07_sheet_07.svg` | `ARBITRARY_WORKSHOP_sheet_07_sheet_07.dxf` |
| 8 | Sheet 08 — Purlin Layout | `ARBITRARY_WORKSHOP_sheet_08_sheet_08.svg` | `ARBITRARY_WORKSHOP_sheet_08_sheet_08.dxf` |
| 9 | Sheet 09 — Girt Layout | `ARBITRARY_WORKSHOP_sheet_09_sheet_09.svg` | `ARBITRARY_WORKSHOP_sheet_09_sheet_09.dxf` |
| 10 | Sheet 10 — Roof Bracing | `ARBITRARY_WORKSHOP_sheet_10_sheet_10.svg` | `ARBITRARY_WORKSHOP_sheet_10_sheet_10.dxf` |
| 11 | Sheet 11 — Wall Bracing | `ARBITRARY_WORKSHOP_sheet_11_sheet_11.svg` | `ARBITRARY_WORKSHOP_sheet_11_sheet_11.dxf` |
| 12 | Sheet 12 — Crane Runway | `ARBITRARY_WORKSHOP_sheet_12_sheet_12.svg` | `ARBITRARY_WORKSHOP_sheet_12_sheet_12.dxf` |
| 13 | Sheet 13 — Foundation & Pedestal | `ARBITRARY_WORKSHOP_sheet_13_sheet_13.svg` | `ARBITRARY_WORKSHOP_sheet_13_sheet_13.dxf` |
| 14 | Sheet 14 — Bolt, Weld & Anchor Schedule | `ARBITRARY_WORKSHOP_sheet_14_sheet_14.svg` | `ARBITRARY_WORKSHOP_sheet_14_sheet_14.dxf` |
| 15 | Sheet 15 — Material Schedule | `ARBITRARY_WORKSHOP_sheet_15_sheet_15.svg` | `ARBITRARY_WORKSHOP_sheet_15_sheet_15.dxf` |

## Engineering holds

- staad_verification: OPEN_STAAD_PENDING — No .ANL/.OUT file in 04_staad_results/; run STAAD.Pro batch analysis.
- code_checks: OPEN_FAIL — column N-M util 1.23 > 1.0; rafter N-M util 1.80 > 1.0
- connection_checks: OPEN_FAIL — end plate 25 mm < req 51.3 mm; knee flange weld util 1.68 > 1.0 [CJP butt weld (IS 800 Cl 10.5.7)] — use full-pen butt weld (set weld_type=butt); ridge bolt interaction 2.12 > 1.0
- anchor_layout: OPEN_STAAD_PENDING — Anchor layout screened on portal estimate (interaction=0.04); verify on STAAD.
- soil_foundation: CLEARED — Pad 1.4x1.4x0.45 m OK on GEOTECH-DEMO-2026-01 SBC 180.0 kN/m² (18.35 t/m²) (q=136.6 kN/m² / 13.93 t/m², FOS_ot=2.95, FOS_sl=1.99). NOTE: pad gravity counterweight FOS for uplift = 0.44 < 1.5; anchor bolts must carry net uplift 100.2 kN service (verify anchor hold).
- fabrication_dimensions: CLEARED — CJP butt weld specified at knee flanges (IS 800 Cl 10.5.7); web fillet weld 8 mm — confirm >= 6 mm min. Certified: Demo Engineer (Fellow IE(I)), Lic. DEMO-000, 2026-12-25.

PDF: `ARBITRARY_WORKSHOP_DRAWINGS.pdf`
