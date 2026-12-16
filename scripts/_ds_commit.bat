@echo off
cd /d E:\Rajkumar\eccentric-footing
git commit -m "feat(ds): 28-sheet openpyxl generator from GENERATE SHEETS 28.txt

Adds ds/ package (applied from CODE-JUNCTION\GENERATE SHEETS 28.txt):
  ds/core/model.py     -- Row, Section, SheetSpec dataclasses + helpers
  ds/core/theme.py     -- Calibri, navy/teal palette, fill/font/box helpers
  ds/core/sketch.py    -- proportional plan+section block on a Sketch sheet
  ds/core/build.py     -- workbook builder (title, header, two passes, verdict,
                          CF, dropdowns, Guide, Revision, Sketch, Tables)
  ds/sheets/footings.py  -- isolated, combined, eccentric, pile, raft (5)
  ds/sheets/elements.py  -- shearwall, column, retaining wall, slab (4)
  ds/sheets/analysis.py  -- drift, stiffness, torsion, deflection,
                            etabsbeam, etabscol (6)
  ds/sheets/loads.py     -- windstatic, floordead, sunken, liftload,
                            stairload, tankcap (6)
  ds/build_all.py        -- CLI runner: python ds/build_all.py
  scripts/run_ds_build.py / scripts/ds_build.bat -- convenience launchers
  requirements_ds.txt    -- openpyxl>=3.1

21/21 sheets build cleanly (output/ds_build_log.txt).

VEN16/VEN17 strap patches already applied (test_strap_gates.py KNOWN_RED
xfails + docs/notes/0.1.2.md both pre-exist on main)." 2>&1
