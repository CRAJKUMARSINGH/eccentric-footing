from collections import Counter
from math import isclose
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, A3, landscape
from reportlab.pdfgen.canvas import Canvas
from struds import parser
from struds.design import moment
from struds.ir import Beam, Column, Footing, Slab
from struds.rules import engine

HERE = Path(__file__).resolve().parent
INK = colors.HexColor("#17342e")
SOFT = colors.HexColor("#e5efe9")
CONCRETE_WEIGHT = 25  # Assumed kN/m3 for this tutorial.
LOAD_FACTOR = 1.5
ECCENTRICITY = 0.200  # F4 resultant offset in X, metres.


def analyse(nodes):
    columns = [n for n in nodes if isinstance(n, Column)]
    slabs = [n for n in nodes if isinstance(n, Slab)]
    beams = [n for n in nodes if isinstance(n, Beam)]
    feet = [n for n in nodes if isinstance(n, Footing)]
    floor_loads = []
    for slab in slabs:
        members = [beam for beam in beams if beam.mark in slab.support]
        assert len(members) == 4 and slab.span_a == slab.span_b
        span = slab.span_a / 1000
        pressure = CONCRETE_WEIGHT * slab.thick / 1000 + slab.dl + slab.ll
        # Four equal edge reactions. Use equivalent UDL per edge by symmetry.
        slab_total = pressure * span ** 2
        for beam in members:
            assert beam.d > slab.thick
            # Repo adds the full beam weight, so deduct the overlapping slab
            # strip from the slab contribution already included in the UDL.
            net_udl = slab_total / (4 * span) - (
                CONCRETE_WEIGHT * beam.b * slab.thick / 1e6
            )
            assert abs(net_udl - beam.load_udl) < 0.051
        beam_dead = sum(CONCRETE_WEIGHT * beam.b * (beam.d - slab.thick) / 1e6
                        for beam in members)
        floor_total = slab_total + beam_dead * span
        floor_loads.append((floor_total, floor_total / 4))
    grids = {c.grid for c in columns}
    base = {}
    for grid in grids:
        column_dead = sum(CONCRETE_WEIGHT * c.b * c.d * (c.level_to - c.level_from) / 1e9
                          for c in columns if c.grid == grid)
        base[grid] = sum(reaction for _, reaction in floor_loads) + column_dead
    total_structure = sum(load for load, _ in floor_loads) + sum(
        CONCRETE_WEIGHT * c.b * c.d * (c.level_to - c.level_from) / 1e9 for c in columns
    )
    assert isclose(sum(base.values()), total_structure)
    column_by_mark = {c.mark: c for c in columns}
    foot_rows = []
    for f in feet:
        length, width, thickness = f.l / 1000, f.w / 1000, f.depth / 1000
        area = length * width
        axial = base[column_by_mark[f.under].grid]
        e_col = ECCENTRICITY if f.group == "FG-2" else 0
        total = axial + CONCRETE_WEIGHT * area * thickness
        overturning = axial * e_col
        average = total / area
        increment = 6 * abs(overturning) / (width * length ** 2)
        qmin, qmax = average - increment, average + increment
        assert 0 <= qmin <= qmax <= f.sbc
        foot_rows.append(dict(mark=f.mark, group=f.group, force=total, moment=overturning,
                              offset=e_col, qmin=qmin, qmax=qmax, sbc=f.sbc))
    return floor_loads, base, total_structure, foot_rows


def text(pdf, x, y, content, size=11, bold=False):
    pdf.setFillColor(INK)
    pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    pdf.drawString(x, y, content)


def heading(pdf, width, height, subtitle):
    pdf.setFillColor(SOFT)
    pdf.rect(0, height - 115, width, 115, fill=1, stroke=0)
    text(pdf, 42, height - 37, "STRUDS DESIGN AUTOMATION  /  TUTORIAL EXAMPLE 01", 10, True)
    text(pdf, 42, height - 74, subtitle, 26, True)
    text(pdf, 42, 24, "TRAINING MODEL  |  PRELIMINARY  |  DO NOT USE FOR CONSTRUCTION", 9, True)


def table(pdf, x, y, headings, rows, widths):
    pdf.setFillColor(SOFT)
    pdf.rect(x, y - 17, sum(widths), 20, fill=1, stroke=0)
    for i, row in enumerate([headings, *rows]):
        cx = x
        for value, width in zip(row, widths):
            text(pdf, cx + 5, y - 10, str(value), 9, i == 0)
            cx += width
        y -= 22
    return y


def draft():
    width, height = landscape(A3)
    pdf = Canvas(str(HERE / "Tutorial Example 01 - Draft.pdf"), pagesize=(width, height))
    heading(pdf, width, height, "Seven-storey framing and footing draft")
    pdf.setStrokeColor(INK)
    text(pdf, 60, 666, "TYPICAL FLOOR PLAN  |  LEVELS 1-7", 13, True)
    x, y, span = 107, 362, 220
    pdf.setFillColor(SOFT)
    pdf.rect(x, y, span, span, fill=1)
    for dx, dy, grid in [(0, 0, "A1"), (span, 0, "B1"), (span, span, "B2"), (0, span, "A2")]:
        pdf.setFillColor(INK)
        pdf.rect(x + dx - 6, y + dy - 6, 12, 12, fill=1)
        text(pdf, x + dx + 9, y + dy + 8, grid, 10, True)
    text(pdf, x + 60, y + 112, "SG-1: two-way slab", 12, True)
    text(pdf, x + 53, y + 94, "250 mm, M25 / Fe500", 10)
    text(pdf, x + 75, y - 24, "5.00 m grid", 10)
    text(pdf, x + 28, y - 44, "Four BG-1 perimeter beams", 10)
    text(pdf, 433, 666, "TYPICAL ELEVATION  |  3.00 m PER STOREY", 13, True)
    for level in range(8):
        z = 350 + 36 * level
        pdf.line(464, z, 663, z)
        text(pdf, 672, z - 3, f"+{3*level:.2f} m", 9)
    for col_x in (464, 663):
        pdf.line(col_x, 350, col_x, 602)
    text(pdf, 502, 462, "CG-2 above +9.00 m", 10)
    text(pdf, 505, 393, "CG-1 below +9.00 m", 10)
    text(pdf, 805, 666, "FOUNDATION PLAN  |  SCHEMATIC", 13, True)
    for dx, dy, mark in [(0, 0, "F1"), (180, 0, "F2"), (180, 170, "F3"), (0, 170, "F4")]:
        x, y = 853 + dx, 392 + dy
        pdf.setFillColor(SOFT)
        pdf.rect(x - 33, y - 33, 66, 66, fill=1)
        pdf.setFillColor(INK)
        offset = 6 if mark == "F4" else 0
        pdf.rect(x + offset - 4, y - 4, 8, 8, fill=1)
        text(pdf, x - 9, y - 50, mark, 10, True)
    text(pdf, 804, 327, "F4: column offset +0.200 m in X", 10)
    text(pdf, 804, 311, "F1-F3: centred  |  base level -1.50 m", 10)
    table(pdf, 60, 255, ["GROUP", "ELEMENT", "COUNT", "ASSIGNED SIZE (mm)", "CONCRETE", "STEEL"],
          [("CG-1", "Column segments, levels 1-3", 12, "450 x 450", "M25", "Fe500"),
           ("CG-2", "Column segments, levels 4-7", 16, "400 x 400", "M25", "Fe500"),
           ("BG-1", "Perimeter beams", 28, "300 x 600", "M25", "Fe500"),
           ("SG-1", "Two-way slab panels", 7, "5000 x 5000 x 250", "M25", "Fe500"),
           ("FG-1", "Centred pads F1-F3", 3, "2400 x 2400 x 650", "M25", "Fe500"),
           ("FG-2", "Eccentric pad F4", 1, "2400 x 2400 x 650", "M25", "Fe500")],
          [90, 250, 90, 220, 100, 100])
    pdf.save()


def design(nodes, report, analysis):
    floors, base, total, feet = analysis
    width, height = A4
    pdf = Canvas(str(HERE / "Tutorial Example 01 - Design.pdf"), pagesize=A4)
    heading(pdf, width, height, "Gravity analysis and trial design")
    x = 42
    text(pdf, x, 692, "Assumptions", 15, True)
    assumptions = [
        "Seven 3.00 m storeys. One 5.00 m square bay with four columns.",
        "Concrete unit weight 25 kN/m3. Superimposed dead load 1.50 kPa.",
        "Imposed load 2.00 kPa at all levels. No live-load reduction.",
        "Four slab-to-beam shares by symmetry. Beams simply supported.",
        "Beam self-weight uses the downstand only in the gravity load take-down.",
    ]
    for i, line in enumerate(assumptions):
        text(pdf, x, 670 - 17 * i, line, 10)
    y = table(pdf, x, 566, ["LEVEL", "ELEVATION (m)", "FLOOR SERVICE (kN)", "PER COLUMN (kN)"],
              [(i, f"{i*3:.2f}", f"{floor:.2f}", f"{reaction:.2f}")
               for i, (floor, reaction) in enumerate(floors, 1)], [60, 105, 150, 140])
    text(pdf, x, y - 26, f"Total service gravity load above pad bases: {total:.2f} kN", 11, True)
    text(pdf, x, y - 46, f"Base reaction per column before pad weight: {base['A1']:.2f} kN", 10)
    text(pdf, x, y - 63, f"Factored axial demand per column at 1.50: {LOAD_FACTOR * base['A1']:.2f} kN", 10)
    slab = next(n for n in nodes if isinstance(n, Slab))
    beam = next(n for n in nodes if isinstance(n, Beam))
    slab_mu = moment.mu_udl(moment.slab_load(slab.thick, slab.dl, slab.ll), slab.span_a)
    beam_mu = moment.mu_udl(moment.beam_load(beam.b, beam.d, beam.load_udl), slab.span_a)
    text(pdf, x, y - 100, "Repo flexural trial outputs", 15, True)
    table(pdf, x, y - 125, ["ELEMENT", "MODEL", "Mu", "STEEL DEMAND"],
          [("BG-1", "5 m simple span", f"{beam_mu/1e6:.2f} kNm",
            f"{moment.ast_required(beam_mu, beam.b, beam.d-38, beam.grade):.0f} mm2"),
           ("SG-1", "1 m strip at 5 m span", f"{slab_mu/1e6:.2f} kNm/m",
            f"{moment.ast_required(slab_mu, 1000, slab.thick-36, slab.grade):.0f} mm2/m")],
          [65, 140, 105, 150])
    text(pdf, x, y - 216, "Slab strip is a screening model. It does not distribute design moments two ways.", 9)
    pdf.showPage()
    heading(pdf, width, height, "Footing bearing and check results")
    text(pdf, x, 692, "Service pressure under 2.40 m square trial pads", 15, True)
    for i, line in enumerate([
        "Assumed gross allowable bearing 200 kPa. Include pad self-weight.",
        "Exclude below-grade pedestals, soil cover, groundwater and surcharge.",
        "F4 offsets the column load 0.200 m along X. Pad self-weight acts centrally.",
        "q = P/A +/- 6M/(B L^2), with M = column force x column offset.",
    ]):
        text(pdf, x, 669 - 17*i, line, 10)
    table(pdf, x, 577, ["PAD", "GROUP", "TOTAL (kN)", "M (kNm)", "q MIN (kPa)", "q MAX (kPa)"],
          [(f['mark'], f['group'], f"{f['force']:.2f}", f"{f['moment']:.2f}",
            f"{f['qmin']:.2f}", f"{f['qmax']:.2f}") for f in feet],
          [50, 63, 84, 75, 89, 89])
    text(pdf, x, 438, "All four pads remain in compression in this service load case.", 10, True)
    text(pdf, x, 391, "Scope of the test run", 15, True)
    for i, line in enumerate([
        f"Repo rule run: {report.verdict()}, {report.rules_run} checks, {len(report.errors)} errors, {len(report.warns)} warnings.",
        "The gravity load take-down and the bearing check are independent of the",
        "repo's placeholder footing loads. The DSL does not carry the F4 offset.",
        "Frame stiffness, sway, lateral actions and load combinations were excluded.",
        "Column interaction, two-way slab detailing, punching, one-way shear,",
        "anchorage and settlement still require full project-specific design.",
        "No live STRUDWIN model or analysis result is represented by this example.",
    ]):
        text(pdf, x, 365 - 17*i, line, 10)
    pdf.save()


def main():
    nodes = parser.parse((HERE / "Instructions.txt").read_text(encoding="utf-8"))
    diagnostics = parser.validate(nodes)
    if any(d.sev.value == "ERROR" for d in diagnostics):
        raise SystemExit("\n".join(map(str, diagnostics)))
    counts = Counter(type(node).__name__ for node in nodes)
    assert counts == {"Column": 28, "Beam": 28, "Slab": 7, "Footing": 4}, counts
    report = engine.run(nodes, "P-701", "R1")
    (HERE / "Rule check.txt").write_text(report.to_text(), encoding="utf-8")
    if report.errors:
        raise SystemExit(report.to_text())
    results = analyse(nodes)
    draft()
    design(nodes, report, results)
    floors, base, total, feet = results
    (HERE / "Analysis.json").write_text(json.dumps(dict(
        floor_loads=[dict(level=i, floor_service_kn=f, column_service_kn=c)
                     for i, (f, c) in enumerate(floors, 1)],
        base_reactions_kn=base, above_pad_total_kn=total, pads=feet,
    ), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(nodes)} instructions | {report.verdict()} | {report.rules_run} repo checks")
    print(f"Service gravity equilibrium: {total:.2f} kN")
    for foot in feet:
        print(f"{foot['mark']}: {foot['qmin']:.2f} to {foot['qmax']:.2f} kPa")


if __name__ == "__main__":
    main()

