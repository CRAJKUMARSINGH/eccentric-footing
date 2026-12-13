"""Read both Excel workbooks and dump all sheet content."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import xlrd, os

files = [
    r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\FootingBiaxial2.xls",
    r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\FOOTINGS%20---%20RECTANGULAR%20SPREAD%20FOOTING%20ANALYSIS.xls",
]

for fpath in files:
    print(f"\n{'='*70}")
    print(f"FILE: {os.path.basename(fpath)}")
    print(f"{'='*70}")
    try:
        wb = xlrd.open_workbook(fpath)
        for sname in wb.sheet_names():
            ws = wb.sheet_by_name(sname)
            print(f"\n  --- Sheet: {sname!r}  ({ws.nrows} rows x {ws.ncols} cols) ---")
            for r in range(min(ws.nrows, 120)):
                row_vals = []
                for c in range(ws.ncols):
                    cell = ws.cell(r, c)
                    if cell.ctype != 0:  # skip empty
                        row_vals.append(f"[{c}]={cell.value!r}")
                if row_vals:
                    print(f"    row{r:3d}: " + "  ".join(row_vals))
    except Exception as e:
        print(f"  ERROR: {e}")
