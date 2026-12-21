# Jinalaya — submitted design verdict: **NOT OK**

Source: `F:\PADAMPRABHU JINALAY\DESIGN REPORT 01.pdf`  
Verdict: **NOT OK** — 9 member(s) exceed the IS 456 interaction limit (IR > 1.0); the submitted sections are under-strength.

- Model: 308 members, 90 columns + 218 beams designed
- Findings: FAIL=9 WARN=284
- Blocking members: [38, 44, 53, 58, 59, 63, 65, 164, 165]

## Required actions

1. Upsize the 9 FAIL column(s) (38, 44, 53, 58, 59, 63, 65, 164, 165) or raise the concrete grade / add compression steel.
2. Review 218x beam: cover 25 mm below 30 mm moderate-exposure minimum
3. Review 66x column: steel 0.37% below min 0.8%

## Warning clusters

| Count | Kind | Issue |
|-------|------|-------|
| 218 | beam | cover 25 mm below 30 mm moderate-exposure minimum |
| 66 | column | steel 0.37% below min 0.8% |

## Corrections already drafted

- `jinly1_revision.json`: 9 member(s) upsized
- `jinly2_revision.json`: 9 member(s) upsized
- `jinly3_revision.json`: 0 member(s) upsized
- `jinly4_revision.json`: 0 member(s) upsized
