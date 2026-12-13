"""Dump both Excel footing workbooks to readable text."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import xlrd, os, sys

ROOT = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING"

files = [
    ("FootingBiaxial2.xls",          "dump_biaxial.txt"),
    ("FOOTINGS%20---%20RECTANGULAR%20SPREAD%20FOOTING%20ANALYSIS.xls", "dump_spread.txt"),
]

for fname, outname in files:
    fpath   = os.path.join(ROOT, fname)
    outpath = os.path.join(ROOT, outname)
    out     = []
    out.append("=" * 72)
    out.append(f"FILE : {fname}")
    out.append(f"SIZE : {os.path.getsize(fpath):,} bytes")
    out.append("=" * 72)

    wb = xlrd.open_workbook(fpath, formatting_info=False)
    out.append(f"Sheets ({len(wb.sheet_names())}): {wb.sheet_names()}")

    for sname in wb.sheet_names():
        ws = wb.sheet_by_name(sname)
        out.append(f"\n{'─'*60}")
        out.append(f"SHEET: {sname!r}   {ws.nrows} rows × {ws.ncols} cols")
        out.append(f"{'─'*60}")
        for r in range(ws.nrows):
            parts = []
            for c in range(ws.ncols):
                cell = ws.cell(r, c)
                if cell.ctype == 0:        # empty
                    continue
                elif cell.ctype == 1:      # text
                    v = str(cell.value).strip()
                elif cell.ctype == 2:      # number
                    # show as int if whole number
                    v = f"{cell.value:.6g}"
                elif cell.ctype == 3:      # date
                    v = f"DATE({cell.value})"
                elif cell.ctype == 4:      # bool
                    v = "TRUE" if cell.value else "FALSE"
                elif cell.ctype == 5:      # error
                    v = f"ERR({cell.value})"
                else:
                    v = repr(cell.value)
                if v:
                    parts.append(f"[r{r}c{c}] {v}")
            if parts:
                out.append("  |  ".join(parts))

    text = "\n".join(out)
    with open(outpath, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"Written: {outpath}  ({len(out)} lines, {len(text):,} chars)")
    # also print first 200 lines to stdout
    for line in out[:200]:
        print(line)
    print("... (see file for full content)")
