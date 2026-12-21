# Tutorial 16 Test Data — RAJAT VILLA Strap Beam Analysis

This folder contains the reference files needed to run and verify Tutorial 16
(Strap / Grade Beam Design: RAJAT VILLA Case Study).

## Files

| File | Source | Description |
|------|--------|-------------|
| `RAJATFDR.html` | `design-projects/rajat-villa/input/RAJATFDR.html` | STRUDS footing schedule table (UTF-8). Lists all 10 footing groups (FG1–FG10) with service loads P1, ultimate loads Pu1, and moments WMx/WMy. Use this as the primary load input for strap design checks. |
| `RAJAT_FIXED.std` | `design-projects/rajat-villa/input/RAJAT_FIXED.std` | STAAD.Pro input file with the corrected column grid. Nodes 1–10 are the support positions. X∈{5.569, 9.379, 13.189} m, Z∈{−9.734, −13.794, −17.854, −21.914} m. This confirms the column layout used in all designs. |
| `STRAP_BEAM_DESIGN.html` | `design-projects/rajat-villa/output/FOOTING DESIGN/STRAP_BEAM_DESIGN.html` | Full strap beam design output from the repo generator. Contains 11 strap entries, section capacities, reinforcement details, and the FG9→FG2 REVIEW flag. |
| `RAJAT_VILLA_FINAL_BINDER_reference.pdf` | `design-projects/rajat-villa/output/FOOTING DESIGN/RAJAT_VILLA_FINAL_BINDER.pdf` | Reference binder PDF showing the footing schedule, column schedule, layout plans, and individual footing details. Use this to verify that Tutorial 16 conclusions match the binder. |

## How to Run Tutorial 16

### Step 1 — Read the tutorial

Open `docs/tutorial_16_strap_analysis.md` in any Markdown viewer. It is structured as:
1. What the strap schedule says (data from `STRAP_BEAM_DESIGN.html`)
2. Single eccentric pad vs strap beam decision rule
3. FG9→FG2 long-span problem and alternatives
4. Verification procedure (Mu, shear, stirrups, Ld)
5. IS 456 clauses
6. 100 mm void rule
7. STRUDS DSL fixture lines for all 11 straps

### Step 2 — Verify loads from RAJATFDR.html

```python
from pathlib import Path
from bs4 import BeautifulSoup

html = Path('docs/tutorial_16_test/RAJATFDR.html').read_text(encoding='utf-8')
soup = BeautifulSoup(html, 'html.parser')
# Parse the footing schedule table for P1, Pu1, WMx, WMy per FG
```

### Step 3 — Verify column grid from RAJAT_FIXED.std

```python
from pathlib import Path

lines = Path('docs/tutorial_16_test/RAJAT_FIXED.std').read_text(encoding='utf-8').splitlines()
support_lines = [l for l in lines if l.strip().startswith('SUPPORT')]
print('\n'.join(support_lines))
```

### Step 4 — Regenerate the binder (includes Task 2 decision table)

```bash
python -B generate_final_binder.py
```

The console output includes a Task 2 table showing single-pad vs strap decision
for each FG, with eccentricity, L/6, contact fraction, and q_max_ecc.

### Step 5 — Cross-check the strap schedule

Compare `STRAP_BEAM_DESIGN.html` entries against the Tutorial 16 table in
`tutorial_16_strap_analysis.md` Section 1. Verify:
- FG1→FG4 and FG3→FG5: Mu = 223 kN·m, 400×500 mm, 6-T20
- FG9→FG2: flagged REVIEW — span 12190 mm, consider combined footing or raft

## Design Basis for Tutorial 16

- Code: IS 456:2000, IS 1904:2021
- Concrete: M25 (fck = 25 N/mm²)
- Steel: Fe415 (fy = 415 N/mm²)
- SBC: 300 kN/m² gross
- Founding depth: 1800 mm
- Load factor: 1.5

## Related Files

- Full tutorial: `docs/tutorial_16_strap_analysis.md`
- Binder generator: `generate_final_binder.py`
- DSL fixture: `fixtures/rajat_villa.txt`
- Grammar: `src/struds/grammar/instruction.lark`
