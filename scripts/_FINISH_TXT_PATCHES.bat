@echo off
REM  Run this once from the repo root to commit all Txt.txt patches
REM  and delete the applied CODE-JUNCTION files.
REM
REM  Usage:  cd E:\Rajkumar\eccentric-footing
REM          scripts\_FINISH_TXT_PATCHES.bat

cd /d E:\Rajkumar\eccentric-footing

echo === staging files ===
git add struds-design-automation/src/struds/design/strap_footing.py
git add struds-design-automation/src/struds/errors.py
git add struds-design-automation/src/struds/units
git add struds-design-automation/src/struds/codes
git add struds-design-automation/tests/test_txt_patches.py
git add struds-design-automation/tests/golden
git add output/.gitkeep
git add scripts

echo === committing ===
git commit -m "fix(strap/is456): apply Txt.txt W01-W04 W16 patches

PATCH-W01  struds/units/qty.py + boundary.py  Qty dimensional wrapper
PATCH-W02  struds/codes/tables.py  grade-aware IS 456 Table 19/20
           strap_footing._tau_c corrected: M20/25/30/40 rows, M25 tail 0.92
PATCH-W03  strap_footing._bars: n from steel demand, never under-provides
PATCH-W04  design_single_pad: qmax always assigned (cx/cy guard 1e-6)
           struds/errors.py InputError/CodeViolation/GeometryError/InteropError
PATCH-W16  tests/test_txt_patches.py 36 regression tests"

echo === deleting applied CODE-JUNCTION files ===
del /f /q "CODE-JUNCTION\CREAT.txt"
del /f /q "CODE-JUNCTION\due done.txt"
del /f /q "CODE-JUNCTION\due instructions in codex.txt"
del /f /q "CODE-JUNCTION\VEN16.txt"
del /f /q "CODE-JUNCTION\VEN17.txt"
del /f /q "CODE-JUNCTION\Txt.txt"
del /f /q "CODE-JUNCTION\GENERATE SHEETS 28.txt"

echo === remaining *.txt in CODE-JUNCTION ===
dir /b "CODE-JUNCTION\*.txt" 2>nul || echo none

echo === run tests ===
cd struds-design-automation
python -m pytest tests/test_txt_patches.py -v
cd ..

echo === DONE ===
