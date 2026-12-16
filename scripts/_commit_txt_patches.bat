@echo off
cd /d E:\Rajkumar\eccentric-footing

git add struds-design-automation/src/struds/design/strap_footing.py
git add struds-design-automation/src/struds/units/
git add struds-design-automation/src/struds/codes/
git add struds-design-automation/src/struds/errors.py
git add struds-design-automation/tests/test_txt_patches.py
git add struds-design-automation/tests/golden/footing/.gitkeep
git add output/.gitkeep
git add scripts/

git commit -m "fix(strap/is456): apply Txt.txt W01-W04 W16 patches

PATCH-W01  struds/units/ — Qty dimensional safety wrapper
           boundary.py helpers for float→Qty conversion at module edge

PATCH-W02  struds/codes/tables.py — grade-aware IS 456 Table 19/20
           old strap_footing._tau_c: single M25 row, tail 0.86 at pt=3.00
           corrected: M20/M25/M30/M40 rows, M25 tail now 0.92 (Table 19)
           _tau_c(pt, fck) in strap_footing updated to accept grade param

PATCH-W03  strap_footing._bars: fixed under-reinforcement bug
           old code recomputed n downward from spacing, could give
           provided < Ast_mm2.  New: n starts from steel demand,
           spacing limits adjust upward only.

PATCH-W04  strap_footing.design_single_pad: fixed KeyError on qmax
           cx/cy guard changed from >0 to >1e-6 (zero-width contact
           no longer produces an unassigned q_max).
           struds/errors.py: typed StrudsError hierarchy
           InputError / CodeViolation / GeometryError / InteropError

PATCH-W16  tests/test_txt_patches.py — partial contact regression set
           Every bearing status returns without KeyError.
           Qty round-trips, tau_c grade correctness, _bars provision
           guarantee, error hierarchy all covered." 2>&1

echo.
echo --- delete applied txt files ---
del /f /q "CODE-JUNCTION\CREAT.txt"
del /f /q "CODE-JUNCTION\due done.txt"
del /f /q "CODE-JUNCTION\due instructions in codex.txt"
del /f /q "CODE-JUNCTION\VEN16.txt"
del /f /q "CODE-JUNCTION\VEN17.txt"
del /f /q "CODE-JUNCTION\Txt.txt"
echo.
echo --- remaining in CODE-JUNCTION ---
dir /b "CODE-JUNCTION\*.txt" 2>nul
echo Done.
