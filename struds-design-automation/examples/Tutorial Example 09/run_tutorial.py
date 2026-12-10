"""Rebuild Tutorial 09 framing, STRUDS inputs and gravity benchmark."""
from collections import Counter
from itertools import product
from math import isclose
from pathlib import Path

import ezdxf
from ezdxf import units

HERE = Path(__file__).resolve().parent
BAY = 4000
HEIGHT = 3000
STOREYS = 4
COLUMN = 350
BEAM = (250, 450)
SLAB = 175
DENSITY = 25
FINISHES = 1.5
LIVE = 2.0
GRIDS = list(product(range(4), repeat=2))
ROOMS = list(product(range(3), repeat=2))
EDGES = [(a, b) for a in GRIDS for b in GRIDS
         if (b[0] - a[0], b[1] - a[1]) in ((1, 0), (0, 1))]


def grid(point):
    x, y = point
    return f"{'ABCD'[x]}{y + 1}"


def room_edges(cell):
    x, y = cell
    a, b, c, d = (x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)
    return (a, b), (b, d), (c, d), (a, c)


def build(bay=BAY, height=HEIGHT, storeys=STOREYS):
    bays_per_edge = Counter(edge for cell in ROOMS for edge in room_edges(cell))
    slab_dead = DENSITY * SLAB / 1000 + FINISHES
    slab_live = LIVE
    span = bay / 1000
    beam_downstand = DENSITY * BEAM[0] * (BEAM[1] - SLAB) / 1e6
    beam_full = DENSITY * BEAM[0] * BEAM[1] / 1e6
    column_dead = DENSITY * (COLUMN / 1000) ** 2 * height / 1000
    lines = ["# Tutorial 09 | four storeys, nine square bays per floor",
             "# Equivalent service beam UDL excludes full self-weight added by the repo."]
    dead = Counter({node: column_dead for node in GRIDS})
    live = Counter()

    for (a, b), panels in bays_per_edge.items():
        # Each square panel shares load equally across its four edges.
        # Each simple beam transfers half its symmetric load to each end.
        for node in (a, b):
            dead[node] += (panels * slab_dead * span / 4 + beam_downstand) * span / 2
            live[node] += panels * slab_live * span ** 2 / 8

    floor_dead = len(ROOMS) * slab_dead * span ** 2 + len(EDGES) * beam_downstand * span
    floor_live = len(ROOMS) * slab_live * span ** 2
    assert isclose(sum(dead.values()), floor_dead + len(GRIDS) * column_dead)
    assert isclose(sum(live.values()), floor_live)

    doc = ezdxf.new()
    doc.units = units.MM
    cad = doc.modelspace()
    for name, color in (("GRID", 8), ("BEAMS", 4), ("COLUMNS", 1), ("SLABS", 3), ("LABELS", 7)):
        doc.layers.new(name, dxfattribs={"color": color})

    def label(text, point, height=220):
        cad.add_text(text, height=height, dxfattribs={"insert": point, "layer": "LABELS"})

    def line(layer, a, b):
        cad.add_line(a, b, dxfattribs={"layer": layer})

    def box(layer, x, y, w, h):
        cad.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)],
                           close=True, dxfattribs={"layer": layer})

    for level in range(1, storeys + 1):
        column_marks = {node: f"C{(level-1)*len(GRIDS)+i}" for i, node in enumerate(GRIDS, 1)}
        beam_marks = {edge: f"B{(level-1)*len(EDGES)+i}" for i, edge in enumerate(EDGES, 1)}
        elevation = level * height / 1000
        lines.append(f"# Level {level} at +{elevation:.3f} m")
        ox = (level - 1) % 2 * 15500
        oy = (level - 1) // 2 * 16500

        def xy(point):
            return ox + point[0] * bay, oy + point[1] * bay

        label(f"T09 | LEVEL {level} +{elevation:.2f} m | 3 x {bay:,} mm each way",
              (ox, oy + 13800), 320)
        for i in range(4):
            x, y = xy((i, i))
            line("GRID", (x, oy - 550), (x, oy + 12600))
            line("GRID", (ox - 550, y), (ox + 12600, y))
            label("ABCD"[i], (x - 60, oy + 12800))
            label(str(i + 1), (ox - 900, y - 60))
        for node, mark in column_marks.items():
            lines.append(f"COLUMN {mark} size={COLUMN}x{COLUMN} grade=M25 steel=Fe500 "
                         f"from=+{elevation - height / 1000:.3f} to=+{elevation:.3f} "
                         f"grid={grid(node)} group=CG-1")
            x, y = xy(node)
            box("COLUMNS", x-COLUMN/2, y-COLUMN/2, COLUMN, COLUMN)
            label(mark, (x+190, y+190), 150)
        for edge, mark in beam_marks.items():
            a, b = edge
            load = bays_per_edge[edge] * (slab_dead + slab_live) * span / 4 + beam_downstand - beam_full
            lines.append(f"BEAM {mark} size={BEAM[0]}x{BEAM[1]} grade=M25 steel=Fe500 "
                         f"from={grid(a)} to={grid(b)} load=UDL{load:.1f} "
                         f"support={column_marks[a]},{column_marks[b]} group=BG-1")
            start, end = xy(a), xy(b)
            line("BEAMS", start, end)
            label(mark, ((start[0]+end[0])/2+90, (start[1]+end[1])/2+90), 150)
        for i, cell in enumerate(ROOMS, 1):
            mark = f"S{(level-1)*len(ROOMS)+i}"
            supports = ",".join(beam_marks[edge] for edge in room_edges(cell))
            lines.append(f"SLAB {mark} type=2WAY span={bay}x{bay} thick={SLAB} "
                         f"grade=M25 steel=Fe500 support={supports} load=DL{FINISHES},LL{LIVE} group=SG-1")
            x, y = xy(cell)
            box("SLABS", x+BEAM[0]/2, y+BEAM[0]/2, bay-BEAM[0], bay-BEAM[0])
            label(f"Room {i} / {mark}", (x+1300, y+1900))

    elevation_y = -16500
    label(f"ELEVATION ALONG GRID 1 | {storeys} x {height:,} mm | TRAINING DRAFT", (0, -3700), 320)
    for x in range(4):
        line("COLUMNS", (x*bay, elevation_y), (x*bay, elevation_y+storeys*height))
    for level in range(storeys + 1):
        y = elevation_y + height * level
        line("BEAMS" if level else "GRID", (0, y), (3*bay, y))
        label(f"+{level*height/1000:.2f} m", (3*bay+300, y))
    assert not doc.audit().errors

    total_dead = storeys * sum(dead.values())
    total_live = storeys * sum(live.values())
    report = [
        "# Tutorial 09 gravity benchmark", "",
        f"{storeys} storeys at {height/1000:.2f} m with a {3*span:.2f} × {3*span:.2f} m framing footprint. "
        f"Each level has nine {span:.2f} × {span:.2f} m room bays.", "",
        f"Trial sections in mm are {COLUMN} × {COLUMN} columns, {BEAM[0]} × {BEAM[1]} beams and {SLAB} slabs. "
        "Material labels are M25 and Fe500.", "",
        "The initial 150 mm slab trial triggered repository span-to-depth rule S103 on all 36 panels. "
        "The revised trial uses 175 mm.", "",
        "The benchmark uses 25 kN/m³ concrete, 1.50 kPa finishes and 2.00 kPa imposed "
        "load at all four levels. Each square panel shares its load over four simply "
        "supported edges. Beam weight includes only the downstand below the slab.", "",
        f"Per level, slab plus beam dead load is {floor_dead:.2f} kN, imposed load "
        f"is {floor_live:.2f} kN and column self-weight is {len(GRIDS)*column_dead:.2f} kN.", "",
        f"Total base reactions balance applied gravity loads at **{total_dead+total_live:,.2f} kN** "
        f"({total_dead:,.2f} kN dead and {total_live:,.2f} kN imposed).", "",
        "| Grid | Dead (kN) | Imposed (kN) | Service (kN) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for node in GRIDS:
        d, l = storeys * dead[node], storeys * live[node]
        report.append(f"| {grid(node)} | {d:.2f} | {l:.2f} | {d+l:.2f} |")
    report.extend([
        "", "This training benchmark is a gravity load take-down with trial sections. "
        "Partition and wall loads, stair and lift openings, lateral actions, frame stiffness, "
        "member adequacy, reinforcement and foundations are outside this model.", "",
        "Run `python run_tutorial.py` from this folder with ezdxf installed to regenerate "
        "the instruction model, editable DXF and analysis.", "",
    ])
    (HERE / "Instructions.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (HERE / "Analysis.md").write_text("\n".join(report), encoding="utf-8")
    doc.saveas(HERE / "Tutorial 09 - Framing Draft.dxf")


if __name__ == "__main__":
    build()
