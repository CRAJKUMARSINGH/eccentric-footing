# Tutorial Example 16 · RAJAT VILLA strap audit

The [RAJAT VILLA snapshot](RAJAT%20VILLA/) contains the copied native model and companion records, the STAAD files, the footing loads and design reports, and the historical strap schedule and final binder.

## STRUDS rerun

Read-only preflight passed on the copy. RAJAT.std still has no geometry. RAJAT_FIXED.std supplied the ten checked support locations. The live design command stopped at the existing construction hold before execution. [Command output](STRUDS%20preflight.txt)

## Plot containment

The column centre-line grid is 7,620 × 12,180 mm and the stated plot is 7,620 × 15,000 mm. The differences are 0 mm across and 2,820 mm along the grid. With parallel plot and grid axes, the stated width leaves zero room outside the outer column centre lines. The survey offsets and alignment need verification before concluding that any pad fits. A pad that fits still requires a verified eccentric load path.

## Prototype strap schedule

The copied HTML reports 11 links, derived from the prototype map. The diagram below uses actual support coordinates for their endpoints.

| Link | Prototype axis and span (mm) | Grid axis and span (mm) | Check |
| --- | --- | --- | --- |
| FG1–FG4 | y, 4,063 | y, 4,060 | Matches within 5 mm |
| FG3–FG5 | y, 4,063 | y, 4,060 | Matches within 5 mm |
| FG4–FG2 | x, 3,810 | diagonal, 5,568 | Direction and span disagree |
| FG5–FG2 | x, 3,810 | diagonal, 5,568 | Direction and span disagree |
| FG6–FG2 | x, 3,810 | diagonal, 8,969 | Direction and span disagree |
| FG7–FG2 | x, 3,810 | diagonal, 8,969 | Direction and span disagree |
| FG8–FG6 | y, 4,063 | y, 4,060 | Matches within 5 mm |
| FG8–FG9 | x, 3,810 | x, 3,810 | Matches within 5 mm |
| FG9–FG2 | y, 12,190 | y, 12,180 | Span differs |
| FG10–FG7 | y, 4,063 | y, 4,060 | Matches within 5 mm |
| FG10–FG9 | x, 3,810 | x, 3,810 | Matches within 5 mm |

## Final binder note

The historical final binder generator lists eight links in its notes, with a different topology. The directions and lengths below come from the checked grid.

| Link | Grid axis | Grid span (mm) |
| --- | --- | ---: |
| FG2–FG4 | diagonal | 5,568 |
| FG2–FG5 | diagonal | 5,568 |
| FG9–FG8 | x | 3,810 |
| FG9–FG10 | x | 3,810 |
| FG1–FG4 | y | 4,060 |
| FG3–FG5 | y | 4,060 |
| FG8–FG6 | y | 4,060 |
| FG10–FG7 | y | 4,060 |

[Editable comparison DXF](Strap%20Link%20Comparison.dxf) shows both sets side by side on separate layers. It records centre-line links only. Pad and plot outlines, strap sections and reinforcement need confirmed inputs. The native STRUDS plan and sections remain unverified.
