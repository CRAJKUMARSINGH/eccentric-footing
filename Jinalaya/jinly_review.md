# Jinalaya — design review: **NOT OK**

Building `jinly` · deck version 2  
Engineering verdict: **NOT OK** · deck lint: **PASS**

- Blocking members: [38, 44, 53, 58, 59, 63, 65, 164, 165]
- FAIL findings: 9, WARN findings: 284
- Section changes vs submitted: 9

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

## STRUDS import status

25 statements ignored, 59 beam ids unresolved.

## Artefacts

| Role | File |
|------|------|
| verdict | `jinly_verdict.json` |
| deck_lint | `jinly2.lint.json` |
| compare | `jinly2_compare.json` |
| import_errors | `jinly0.err.report.json` |
| enriched | `jinly_verdict_enriched.json` |
