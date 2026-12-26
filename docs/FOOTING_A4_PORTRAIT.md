# Footing sheets: A4 portrait, plan + section

`python -m footing_sheet_a4p --out out/footing_a4p` (or `make footing-a4p`) writes, from the repo's own
FG1..FG10 design records (`scripts/generate_edge_footing_designs.py`, same recipe as `tests/test_footing_drafting.py`):

- `FOOTINGS_A4P.pdf`: one footing per page, A4 portrait 210 x 297 mm, border exactly 20 mm from every edge.
- `DXF/<FG>_A4P.dxf`: one editable DXF per footing, plus `DXF/FOOTINGS_A4P_COMBINED.dxf` (sheets side by side, 1 unit = 1 mm).
- DXF layers: `BORDER PLAN SECTION DIMS REBAR TEXT TITLE`.

Each page: PLAN and SECTION X-X at one shared scale, the largest of 1:10, 20, 25, 30, 40, 50, 75, 100, 150, 200 that fits.
Shows pad, column outline, boundary-side projections (BDY), pad and column centrelines with eccentricity, rebar, strap stubs,
levels (GL, top of pad, founding level at -Df, under PCC), dimensions and notes. The title block (inside the border) gives project,
mark, size, SBC, concrete/steel grade, date, scale and sheet n of N. Any primitive outside the border aborts the write.

Relation to existing code: this sits beside `footing_sheet.py` (A4 landscape, 15 mm, four panels, used by `generate_all`).
It imports that module's helpers and `footing_drafting`'s record adapter; neither is modified.

Limits: DWG is not written (no converter available here; open the DXF in CAD and save as DWG). Levels are relative to GL with
founding at -Df; the project's reference level is still pending. Bars are schematic (pitch drawn from count, not to scale).
Sheets are indicative and marked not for construction.
