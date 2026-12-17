# Jinalaya — enriched submitted-design verdict: **NOT OK**

9 member(s) exceed the IS 456 interaction limit (IR > 1.0); the submitted sections are under-strength.

- FAIL members: [38, 44, 53, 58, 59, 63, 65, 164, 165]
- Columns below 0.8 % steel: 66
- Beams below 30 mm cover: 218

## Required actions

1. Upsize the 9 FAIL column(s) (38, 44, 53, 58, 59, 63, 65, 164, 165) or raise the concrete grade / add compression steel.
2. Review 218x beam: cover 25 mm below 30 mm moderate-exposure minimum
3. Review 66x column: steel 0.37% below min 0.8%
4. Adopt jinly2.std practical sizes for the FAIL columns (25 mm-rounded jinly1 growth) pending STRUDWIN re-analysis; jinly1's raw sizes (0.531x0.974 m etc.) are not buildable as-is.
5. Provide the column minimum-steel deficits in the schedule (66 columns below 0.8 % — see jinly_verdict_enriched.json corrections.columns for the exact bar counts).
6. Revise beam cover 25 -> 30 mm on 218 designed beams (moderate exposure) and re-check moment capacity (5 mm extra cover lowers effective depth ~1.1 % moment capacity if not re-checked).
7. Confirm the geotechnical allowable SBC against the footing screen: the smallest pad still needs ~174 kPa net under the worst service reaction (lower bound, overburden excluded).
8. Reconcile the deck grid with the drawing grid — the deck runs ~0.84 m short overall and three bays drift (see correlation report); confirm with the designer which grid governs.
9. Confirm lateral-load applicability (no seismic/wind case exists in the submitted analysis).
10. Re-import through jinly2.std only: the deck canonicalizes the import blockers seen in jinly0.err (MEMBER INCIDENCE header, FLOOR GROUP syntax, LOAD COMBINATION keyword) in addition to the 'STAAD SPACE' header repair — jinly0's translator run lost every member and section.

## Column minimum-steel corrections

| Member | Section mm | Steel % | Provided mm² | Required mm² | Deficit mm² | Bars to add (options) |
|--------|-----------|---------|--------------|--------------|-------------|--------------------------|
| 1 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 2 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 3 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 4 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 5 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 6 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 7 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 8 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 9 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 10 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 11 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 12 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 19 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 20 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 21 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 22 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 23 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 24 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 25 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 26 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 27 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 28 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 29 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 30 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 37 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 39 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 40 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 41 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 42 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 43 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 44 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 45 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 46 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 47 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 48 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 55 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 60 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 61 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 66 | 825x450 | 0.37 | 1357 | 2970 | 1613 | 15 x 12ø or 9 x 16ø or 6 x 20ø or 4 x 25ø |
| 31 | 600x600 | 0.38 | 1357 | 2880 | 1523 | 14 x 12ø or 8 x 16ø or 5 x 20ø or 4 x 25ø |
| 33 | 600x600 | 0.38 | 1357 | 2880 | 1523 | 14 x 12ø or 8 x 16ø or 5 x 20ø or 4 x 25ø |
| 49 | 600x600 | 0.38 | 1357 | 2880 | 1523 | 14 x 12ø or 8 x 16ø or 5 x 20ø or 4 x 25ø |
| 51 | 600x600 | 0.38 | 1357 | 2880 | 1523 | 14 x 12ø or 8 x 16ø or 5 x 20ø or 4 x 25ø |
| 13 | 600x600 | 0.45 | 1608 | 2880 | 1272 | 7 x 16ø or 5 x 20ø or 3 x 25ø |
| 15 | 600x600 | 0.45 | 1608 | 2880 | 1272 | 7 x 16ø or 5 x 20ø or 3 x 25ø |
| 98 | 450x450 | 0.45 | 905 | 1620 | 715 | 7 x 12ø or 4 x 16ø or 3 x 20ø or 2 x 25ø |
| 102 | 450x450 | 0.45 | 905 | 1620 | 715 | 7 x 12ø or 4 x 16ø or 3 x 20ø or 2 x 25ø |
| 106 | 450x450 | 0.45 | 905 | 1620 | 715 | 7 x 12ø or 4 x 16ø or 3 x 20ø or 2 x 25ø |
| 110 | 450x450 | 0.45 | 905 | 1620 | 715 | 7 x 12ø or 4 x 16ø or 3 x 20ø or 2 x 25ø |
| 165 | 450x450 | 0.45 | 905 | 1620 | 715 | 7 x 12ø or 4 x 16ø or 3 x 20ø or 2 x 25ø |
| 168 | 450x450 | 0.45 | 905 | 1620 | 715 | 7 x 12ø or 4 x 16ø or 3 x 20ø or 2 x 25ø |
| 169 | 450x450 | 0.45 | 905 | 1620 | 715 | 7 x 12ø or 4 x 16ø or 3 x 20ø or 2 x 25ø |
| 38 | 825x450 | 0.61 | 2262 | 2970 | 708 | 7 x 12ø or 4 x 16ø or 3 x 20ø or 2 x 25ø |
| 17 | 350x350 | 0.37 | 452 | 980 | 528 | 5 x 12ø or 3 x 16ø or 2 x 20ø or 2 x 25ø |
| 18 | 350x350 | 0.37 | 452 | 980 | 528 | 5 x 12ø or 3 x 16ø or 2 x 20ø or 2 x 25ø |
| 35 | 350x350 | 0.37 | 452 | 980 | 528 | 5 x 12ø or 3 x 16ø or 2 x 20ø or 2 x 25ø |
| 36 | 350x350 | 0.37 | 452 | 980 | 528 | 5 x 12ø or 3 x 16ø or 2 x 20ø or 2 x 25ø |
| 53 | 350x350 | 0.37 | 452 | 980 | 528 | 5 x 12ø or 3 x 16ø or 2 x 20ø or 2 x 25ø |
| 54 | 350x350 | 0.66 | 804 | 980 | 176 | 1 x 16ø or 1 x 20ø or 1 x 25ø |
| 164 | 450x450 | 0.79 | 1608 | 1620 | 12 | 1 x 16ø or 1 x 20ø or 1 x 25ø |
| 212 | - | 0.71 | - | - | - | - |
| 213 | - | 0.71 | - | - | - | - |
| 214 | - | 0.71 | - | - | - | - |
| 215 | - | 0.71 | - | - | - | - |
| 216 | - | 0.71 | - | - | - | - |
| 217 | - | 0.71 | - | - | - | - |

_Plus 6 column(s) whose section the report parser could not read (members [212, 213, 214, 215, 216, 217]); re-check those against the drawing schedule._

## Footing pressure screen (drawing schedule F1-F8)

Worst service reaction: 1336.5 kN

| Type | Size mm | Area m² | Required net SBC kPa |
|------|---------|--------|-----------------------|
| F7 | 2743x3124x711 | 8.57 | 174 |
| F5 | 2896x2896x711 | 8.39 | 177 |
| F8 | 2438x2819x610 | 6.87 | 210 |
| F6 | 1981x2362x508 | 4.68 | 298 |
| F4 | 2083x2083x508 | 4.34 | 321 |
| F2 | 1753x1981x508 | 3.47 | 398 |
| F3 | 1473x1473x406 | 2.17 | 626 |
| F1 | 762x762x203 | 0.58 | 2307 |

Assumptions:
- service reaction = parsed load-case-3 (1.1 DL+LL) reaction / 1.1
- pad self-weight 25 kN/m³ x depth; soil overburden above the pad NOT included (founding depth unconfirmed) — required SBC is a lower bound
- support -> footing-type mapping unknown: every type is screened against the worst reaction, so per-type values are bounds, not assignments
- soil report / allowable SBC for THIS project unconfirmed — compare the required values with the geotechnical report

## Drawing-vs-deck grid drift

- drawing bay 4-5: drawing 3.023 m vs deck 3.2 m (delta 0.177 m)
- drawing bay 5-6: drawing 4.267 m vs deck 3.65 m (delta -0.617 m)
- drawing bay 6-7: drawing 3.709 m vs deck 3.3 m (delta -0.409 m)

## STRUDS import status (workstream 2)

- 25 statements ignored, 59 beam ids unresolved, 113 members lose their sections; .cod codes used 0.

The STRUDS STAAD translator could not resolve any beam id in the MEMBER PROPERTY statements — every statement was IGNORED, so the imported building would carry zero sections; .cod reports codes used=0, analysis used=0 (nothing transferred). The first E=> line names MEMBER INCIDENCES as an invalid command: without the mandatory 'STAAD SPACE <name>' analysis-type header the importer never enters the structural context, so it creates no members and every subsequent group/section statement collapses to 'Beam # N is not found'. Fix the header (jinalaya.ensure_staad_header) and reimport.
