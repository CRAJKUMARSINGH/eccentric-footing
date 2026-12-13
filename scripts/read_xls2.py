"""Read both Excel workbooks and dump content to text files."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import xlrd, os

files = [
    (r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\FootingBiaxial2.xls", "out_biaxial.txt"),
    (r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\FOOTINGS%20---%20RECTANGULAR%20SPREAD%20FOOTING%20ANALYSIS.xls", "out_spread.txt"),
]

for fpath, outname in files:
    outpath = os.path.join(r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING", outname)
    lines = []
    lines.append(f"FILE: {os.path.basename(fpath)}\n{'='*70}")
    try:
        wb = xlrd.open_workbook(fpath)
        for sname in wb.sheet_names():
            ws = wb.sheet_by_name(sname)
            lines.append(f"\n--- Sheet: {sname!r}  ({ws.nrows} rows x {ws.ncols} cols) ---")
            for r in range(min(ws.nrows, 200)):
                row_vals = []
                for c in range(ws.ncols):
                    cell = ws.cell(r, c)
                    if cell.ctype != 0:
                        v = cell.value
                        # format numbers nicely
                        if cell.ctype == 2:
                            v = f"{v:.4g}"
                        row_vals.append(f"C{c}:{v!r}")
                if row_vals:
                    lines.append(f"  R{r:3d}: " + "  |  ".join(row_vals))
    except Exception as e:
        lines.append(f"ERROR: {e}")
    
    with open(outpath, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f"Written: {outpath}  ({len(lines)} lines)")
