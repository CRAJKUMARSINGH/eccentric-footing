"""Publish readable schedules and the calculated bearing case from the tutorial model."""
from collections import defaultdict
from html import escape
import json
from pathlib import Path

from struds import parser

HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "Tutorial 01 HTML"
STYLES = """
body { font: 12px/1.45 Arial, sans-serif; color: #18372e; margin: 18px; }
h1 { font-size: 25px; margin-bottom: 8px; }
h2 { font-size: 15px; margin-bottom: 6px; }
.kicker { font-size: 10px; font-weight: bold; letter-spacing: .1em; }
table { width: 100%; border-collapse: collapse; margin-top: 14px; }
th, td { padding: 3px 8px; text-align: left; border-bottom: 1px solid #d0dfd6; }
th { background: #e2efe7; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
"""


def report(filename, title, note, columns, rows):
    head = "".join(f"<th scope='col'>{escape(value)}</th>" for value in columns)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(value))}</td>" for value in row) + "</tr>"
                   for row in rows)
    (OUTPUT / filename).write_text(
        f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>{escape(title)}</title>
<style>{STYLES}</style></head><body>
<div class="kicker">STRUDS REPOSITORY / TUTORIAL EXAMPLE 01</div>
<h1>{escape(title)}</h1><p>{escape(note)}</p>
<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>
<p>Training model. Preliminary study for the assumed gravity case.</p>
</body></html>''',
        encoding="utf-8",
    )


def main():
    OUTPUT.mkdir(exist_ok=True)
    nodes = parser.parse((HERE / "Instructions.txt").read_text(encoding="utf-8"))
    model = defaultdict(list)
    for node in nodes:
        model[type(node).__name__].append(node)
    analysis = json.loads((HERE / "Analysis.json").read_text(encoding="utf-8"))
    report("01 Column Schedule.html", "Column schedule",
           "Four column lines over seven storeys. Assigned dimensions and materials from the parsed instructions.",
           ["Mark", "Grid", "Group", "Base (m)", "Top (m)", "Section (mm)", "Concrete", "Steel"],
           [(c.mark, c.grid, c.group, f"{c.level_from/1000:.2f}", f"{c.level_to/1000:.2f}",
             f"{c.b} x {c.d}", c.grade, c.steel) for c in model["Column"]])
    report("02 Beam Schedule.html", "Beam schedule",
           "Four perimeter beams per level. The instruction UDL excludes the beam self-weight added by the trial design routine.",
           ["Mark", "Grid span", "Group", "Section (mm)", "UDL (kN/m)", "Concrete", "Steel"],
           [(b.mark, f"{b.grid_from}-{b.grid_to}", b.group, f"{b.b} x {b.d}",
             f"{b.load_udl:.1f}", b.grade, b.steel) for b in model["Beam"]])
    report("03 Slab Schedule.html", "Slab schedule",
           "One two-way panel per level. DL is the superimposed dead load, excluding slab weight.",
           ["Mark", "Group", "Span / depth (mm)", "Supporting beams", "DL / LL (kPa)", "Concrete", "Steel"],
           [(s.mark, s.group, f"{s.span_a} x {s.span_b} / {s.thick}", ", ".join(s.support),
             f"{s.dl:.1f} / {s.ll:.1f}", s.grade, s.steel) for s in model["Slab"]])
    report("04 Footing Schedule.html", "Footing schedule",
           "Pad sizes and gross allowable bearing are assumptions for this example.",
           ["Pad", "Column", "Group", "Pad size (mm)", "Gross allowable (kPa)", "Concrete", "Steel"],
           [(f.mark, f.under, f.group, f"{f.l} x {f.w} x {f.depth}",
             f.sbc, f.grade, f.steel) for f in model["Footing"]])
    report("05 Footing Bearing Details.html", "Footing service bearing details",
           "Full-contact pressure from the tutorial gravity model. F4 has a 200 mm column load offset in X.",
           ["Pad", "Group", "Offset (mm)", "Load (kN)", "Moment (kNm)", "q min (kPa)", "q max (kPa)"],
           [(f["mark"], f["group"], round(f["offset"]*1000), f'{f["force"]:.2f}', f'{f["moment"]:.2f}',
             f'{f["qmin"]:.2f}', f'{f["qmax"]:.2f}') for f in analysis["pads"]])
    report("06 Gravity Analysis.html", "Gravity load take-down",
           "Symmetric slab-to-beam load distribution for one 5.00 m bay. This is an analytical tutorial case.",
           ["Level", "Elevation (m)", "Service floor load (kN)", "Per column share (kN)"],
           [(r["level"], f'{r["level"]*3:.2f}', f'{r["floor_service_kn"]:.2f}',
             f'{r["column_service_kn"]:.2f}') for r in analysis["floor_loads"]])


if __name__ == "__main__":
    main()
