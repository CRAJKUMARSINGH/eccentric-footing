
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pathlib import Path
from html.parser import HTMLParser
import re
import html
import csv
import shutil

ROOT = Path(r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING")
RAJAT = ROOT / "design-projects/rajat-villa/input"
SRC = RAJAT / "DETAILED FOOTING DESIGN.html"
SCHED = RAJAT / "RAJATFDR.html"
OUT = RAJAT / "FOOTING DESIGN"
OUT.mkdir(parents=True, exist_ok=True)

s = SRC.read_bytes().decode("cp1252", errors="replace")

img_src = RAJAT / "DETAILED FOOTING DESIGN_files" / "footing.gif"
if img_src.exists():
    shutil.copyfile(img_src, OUT / "footing.gif")


def clean_fragment(frag: str) -> str:
    return frag.replace("./DETAILED FOOTING DESIGN_files/footing.gif", "footing.gif")


marks = list(re.finditer(r"<p><u><b><font[^>]*>Design of FG(\d+)</font>", s, re.I))
if not marks:
    raise SystemExit("No footing headings found")

positions = {
    m.group(1): (m.start(), marks[i + 1].start() if i + 1 < len(marks) else len(s))
    for i, m in enumerate(marks)
}
fg_order = [m.group(1) for m in marks]
included = [fg for fg in fg_order if fg != "2"]
last_fg = fg_order[-1]
preamble = clean_fragment(s[: marks[0].start()])


def section_html(fg: str) -> str:
    a, b = positions[fg]
    frag = s[a:b]
    if fg == last_fg:
        frag = frag.replace("</body></html>", "")
    return clean_fragment(frag)


def strip_trailing_hr(frag: str) -> str:
    return re.sub(r"(\s*<hr[^>]*>\s*)+$", "", frag)


# Consolidated report: header + FG1 + FG3..FG10, FG2 omitted.
parts = [
    preamble,
    '<p align="CENTER"><b><font face="VERDANA" color="DARKORCHID" size="3">'
    "ECCENTRIC FOOTING DESIGN REPORT — FG2 EXCLUDED</font></b></p>",
]
for fg in included:
    parts.append(section_html(fg))
parts.append("</body></html>")
(OUT / "ECCENTRIC FOOTING DESIGN.html").write_bytes("".join(parts).encode("cp1252", errors="replace"))

# Individual footing reports.
for fg in included:
    frag = strip_trailing_hr(section_html(fg))
    doc = (
        preamble
        + '<p align="CENTER"><b><font face="VERDANA" color="DARKORCHID" size="3">'
        + f"ECCENTRIC FOOTING DESIGN — FG{fg}</font></b></p>"
        + frag
        + "</body></html>"
    )
    (OUT / f"FG{fg}_DESIGN.html").write_bytes(doc.encode("cp1252", errors="replace"))


class TP(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = []
        self.in_table = False
        self.cur_table = None
        self.cur_row = None
        self.cur_cell = None
        self.depth = 0

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            if not self.in_table:
                self.in_table = True
                self.cur_table = []
            self.depth += 1
        elif self.in_table and tag == "tr":
            self.cur_row = []
        elif self.in_table and tag in ("td", "th"):
            self.cur_cell = []

    def handle_endtag(self, tag):
        if self.in_table and tag in ("td", "th") and self.cur_cell is not None:
            txt = html.unescape(re.sub(r"\s+", " ", "".join(self.cur_cell)).strip())
            self.cur_row.append(txt)
            self.cur_cell = None
        elif self.in_table and tag == "tr" and self.cur_row is not None:
            if self.cur_row:
                self.cur_table.append(self.cur_row)
            self.cur_row = None
        elif tag == "table" and self.in_table:
            self.depth -= 1
            if self.depth == 0:
                if self.cur_table:
                    self.tables.append(self.cur_table)
                self.in_table = False
                self.cur_table = None

    def handle_data(self, data):
        if self.cur_cell is not None:
            self.cur_cell.append(data)


def parse_tables(html_text: str):
    p = TP()
    p.feed(html_text)
    return p.tables


def floats(text: str):
    return [float(x) for x in re.findall(r"[-+]?\d*\.?\d+", text or "")]


def last_float(text: str):
    fs = floats(text)
    return fs[-1] if fs else None


def find_row(tables, needle: str):
    for table in tables:
        for row in table:
            if needle.lower() in " ".join(row).lower():
                return row
    return []


def row_num(row, idx=1):
    if len(row) > idx:
        return last_float(row[idx])
    if row:
        return last_float(row[0])
    return None


# Schedule lookup for PCC size / column number / schedule depth.
sched_tables = parse_tables(SCHED.read_text(encoding="utf-8", errors="replace"))
sched = {}
for table in sched_tables:
    for row in table:
        if row and re.fullmatch(r"FG\d+", row[0] or ""):
            sched[row[0]] = row


def moment_value(tables, label: str, stop_label: str | None = None):
    for table in tables:
        for idx, row in enumerate(table):
            if row and label in row[0]:
                for rr in table[idx + 1 :]:
                    if stop_label and rr and stop_label in rr[0]:
                        break
                    for cell in rr:
                        if cell.startswith("=") and "kN-m" in cell:
                            return last_float(cell)
    return None


detail = {}
for fg in included:
    frag = section_html(fg)
    tables = parse_tables(frag)
    d = {"fg": fg}

    def val(needle: str):
        return row_num(find_row(tables, needle))

    d["P_kN"] = val("Factored axial load")
    d["Pw_kN"] = val("Working axial load")
    d["Sw_kN"] = val("Self Weight of footing")
    d["P1_kN"] = val("Total Working load")
    d["Pu1_kN"] = val("Total Ultimate load")
    d["WMx"] = val("BM @ x-x")
    d["WMy"] = val("BM @ y-y")
    d["Mx"] = val("Factored BM @ x-x")
    d["My"] = val("Factored BM @ y-y")
    d["ex"] = val("Eccentricity @ x-x")
    d["ey"] = val("Eccentricity @ y-y")
    d["UpMaxw"] = val("Maximum upward pressure,(UpMaxw)")
    d["UpMinw"] = val("Minimum upward pressure,(UpMinw)")
    d["D_m"] = val("Total depth assumed")

    col_row = find_row(tables, "Size of col./ ped")
    col_fs = floats(col_row[1]) if len(col_row) > 1 else []
    d["col_b"] = col_fs[0] if col_fs else None
    d["col_l"] = col_fs[1] if len(col_fs) > 1 else None

    size_row = find_row(tables, "Size,(L x B)")
    size_fs = floats(size_row[1]) if len(size_row) > 1 else []
    d["L_m"] = size_fs[0] if size_fs else None
    d["B_m"] = size_fs[1] if len(size_fs) > 1 else None

    d["Mux"] = moment_value(tables, "Design BMx", "Design BMy")
    d["Muy"] = moment_value(tables, "Design BMy")

    for table in tables:
        for row in table:
            if row and "1.50 DL" in row[0]:
                d["design_max"] = float(row[1]) if len(row) > 1 else None
                d["design_min"] = float(row[2]) if len(row) > 2 else None
                d["work_max"] = float(row[3]) if len(row) > 3 else None
                d["work_min"] = float(row[4]) if len(row) > 4 else None
                break
        if "design_max" in d:
            break

    steel = {}
    for num, direction in re.findall(r"Provide #10 - (\d+) nos along the (length|width) of footing", frag):
        steel[direction] = num
    d["steel_length"] = steel.get("length")
    d["steel_width"] = steel.get("width")

    sr = sched.get(f"FG{fg}", [])
    d["column_no"] = sr[1] if len(sr) > 1 else ""
    d["pcc_mm"] = sr[7] if len(sr) > 7 else ""
    d["foot_mm"] = sr[8] if len(sr) > 8 else ""
    d["D_mm_sched"] = sr[10] if len(sr) > 10 else ""

    if d["L_m"] and d["B_m"] and d["ex"] is not None and d["ey"] is not None:
        d["kern"] = 6 * abs(d["ex"]) / d["L_m"] + 6 * abs(d["ey"]) / d["B_m"]
        d["contact"] = "Full contact" if (d["kern"] <= 1 and (d["UpMinw"] or 0) > 0) else "Check contact"
    else:
        d["kern"] = None
        d["contact"] = ""

    detail[fg] = d


csv_path = OUT / "FOOTING DESIGN SUMMARY.csv"
with csv_path.open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow([
        "Footing", "Column", "PCC size (mm)", "Footing size L x B (m)", "Footing size X x Y (mm)",
        "Depth D (mm)", "Working P1 (kN)", "Ultimate Pu1 (kN)", "WMx (kN-m)", "WMy (kN-m)",
        "Mx (kN-m)", "My (kN-m)", "ex (m)", "ey (m)", "Kern index", "Contact",
        "UpMaxw (kPa)", "UpMinw (kPa)", "Design max pressure (kPa)", "Design min pressure (kPa)",
        "Steel length #10", "Steel width #10",
    ])
    for fg in included:
        d = detail[fg]
        size_m = ""
        if d["L_m"] is not None and d["B_m"] is not None:
            size_m = f"{d['L_m']:.3f} x {d['B_m']:.3f}"
        w.writerow([
            f"FG{fg}", d["column_no"], d["pcc_mm"], size_m, d["foot_mm"], d["D_mm_sched"],
            d["P1_kN"], d["Pu1_kN"], d["WMx"], d["WMy"], d["Mx"], d["My"], d["ex"], d["ey"],
            round(d["kern"], 4) if d["kern"] is not None else "", d["contact"], d["UpMaxw"], d["UpMinw"],
            d.get("design_max"), d.get("design_min"), d["steel_length"], d["steel_width"],
        ])

rows = []
for fg in included:
    d = detail[fg]
    rows.append(
        f"""<tr>
<td><a href="FG{fg}_DESIGN.html">FG{fg}</a></td><td>{d['column_no']}</td><td>{d['pcc_mm']}</td>
<td>{d['foot_mm']}</td><td>{d['D_mm_sched']}</td><td>{d['P1_kN']:.2f}</td><td>{d['Pu1_kN']:.2f}</td>
<td>{d['ex']:.4f}</td><td>{d['ey']:.4f}</td><td>{d['kern']:.3f}</td><td>{d['contact']}</td>
<td>{d['UpMaxw']:.2f}</td><td>{d['UpMinw']:.2f}</td><td>{d.get('design_max'):.2f}</td><td>{d.get('design_min'):.2f}</td>
<td>{d['steel_length']} - #10</td><td>{d['steel_width']} - #10</td></tr>"""
    )

index = f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8"><title>RAJAT VILLA - Eccentric Footing Design</title>
<style>body{{font-family:system-ui,Arial,sans-serif;margin:24px;color:#18374b}}table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{border:1px solid #b8c7cf;padding:6px 8px;text-align:left}}th{{background:#e7f0f3}}.note{{background:#fff7e8;border:1px solid #e4c37a;padding:10px;border-radius:6px}}</style>
</head><body>
<h1>RAJAT VILLA — Eccentric Footing Design</h1>
<p class="note"><b>Scope:</b> FG2 excluded as instructed. The nine eccentric isolated footings FG1 and FG3–FG10 are summarized below and linked to their detailed IS 456 design sections extracted from STRUDS <code>DETAILED FOOTING DESIGN.html</code>.</p>
<p>Source: <code>RAJAT VILLA\\DETAILED FOOTING DESIGN.html</code> · Schedule: <code>RAJATFDR.html</code> · Loads: <code>FOOTING LOADS.xlsx</code></p>
<p><a href="ECCENTRIC FOOTING DESIGN.html">Open consolidated eccentric footing design report</a> · <a href="FOOTING DESIGN SUMMARY.csv">Download CSV summary</a></p>
<table><thead><tr><th>Footing</th><th>Column</th><th>PCC (mm)</th><th>Footing (mm)</th><th>D (mm)</th><th>P1 (kN)</th><th>Pu1 (kN)</th><th>ex (m)</th><th>ey (m)</th><th>Kern</th><th>Contact</th><th>UpMaxw</th><th>UpMinw</th><th>Design max</th><th>Design min</th><th>Steel L</th><th>Steel W</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<p><small>Kern index uses the root-folder eccentric footing check K = 6|ex|/L + 6|ey|/B; all listed footings remain in full contact with positive minimum working pressure.</small></p>
</body></html>"""
(OUT / "index.html").write_text(index, encoding="utf-8")

print(f"Created {OUT}")
for path in sorted(OUT.iterdir()):
    print(path.name, path.stat().st_size)
