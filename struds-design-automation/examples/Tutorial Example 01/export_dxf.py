"""Export the four existing Tutorial Example 01 drafting views as metric DXFs."""
from pathlib import Path

import ezdxf
from ezdxf import units
from ezdxf.enums import TextEntityAlignment

HERE = Path(__file__).resolve().parent
DEST = HERE / "DXF"
GRID = ((0, 0), (5000, 0), (5000, 5000), (0, 5000))


def label(space, text, x, y, height=130, align=TextEntityAlignment.LEFT):
    space.add_text(text, dxfattribs={"height": height, "layer": "LABELS"}).set_placement(
        (x, y), align=align
    )


def rectangle(space, x, y, width, depth, layer):
    space.add_lwpolyline([(x, y), (x+width, y), (x+width, y+depth), (x, y+depth)],
                        close=True, dxfattribs={"layer": layer})


def new_drawing():
    doc = ezdxf.new("R2018", units=units.MM)
    for name, color, weight in [
        ("CONCRETE", 7, 30), ("GRID", 8, 13), ("LABELS", 7, 18), ("FOOTINGS", 7, 25)
    ]:
        doc.layers.new(name, dxfattribs={"color": color, "lineweight": weight})
    return doc, doc.modelspace()


def plan_labels(space, heading):
    label(space, heading, 0, 6900, 245)
    label(space, "TUTORIAL EXAMPLE 01 | TYPICAL LEVELS 1-7 | STUDY DRAWING", 0, 6460)
    label(space, "A1", -280, -420)
    label(space, "B1", 4790, -420)
    label(space, "B2", 4790, 5410)
    label(space, "A2", -270, 5410)
    label(space, "5000 mm BAY", 2500, -830, align=TextEntityAlignment.CENTER)
    label(space, "5000 mm", -1120, 2500)


def slabs(space):
    plan_labels(space, "S-01  TWO-WAY SLAB PLAN")
    rectangle(space, 0, 0, 5000, 5000, "CONCRETE")
    label(space, "SG-1  |  SLABS S1-S7", 2500, 2850, 180, TextEntityAlignment.CENTER)
    label(space, "5000 x 5000 x 250 mm", 2500, 2500, align=TextEntityAlignment.CENTER)
    label(space, "M25 CONCRETE  /  Fe500 STEEL", 2500, 2180, align=TextEntityAlignment.CENTER)


def beams(space):
    plan_labels(space, "B-01  PERIMETER BEAM PLAN")
    rectangle(space, -150, -150, 5300, 5300, "CONCRETE")
    rectangle(space, 150, 150, 4700, 4700, "CONCRETE")
    label(space, "BG-1  |  FOUR BEAMS PER LEVEL", 2500, 2850, 180, TextEntityAlignment.CENTER)
    label(space, "300 x 600 mm  /  M25  /  Fe500", 2500, 2490, align=TextEntityAlignment.CENTER)
    label(space, "LEVEL 1 MARKS: B1 SOUTH, B2 EAST, B3 NORTH, B4 WEST", 2500, 2140, 110,
          TextEntityAlignment.CENTER)


def columns(space):
    label(space, "C-01  COLUMN ELEVATION", -300, 23200, 530)
    label(space, "TUTORIAL EXAMPLE 01 | M25 / Fe500 | GRID A1-B1 | STUDY DRAWING", -300, 22400, 290)
    for x in (0, 5000):
        rectangle(space, x-225, 0, 450, 9000, "CONCRETE")
        rectangle(space, x-200, 9000, 400, 12000, "CONCRETE")
    for level in range(8):
        z = level * 3000
        space.add_line((-500, z), (5700, z), dxfattribs={"layer": "GRID"})
        label(space, f"+{3*level:.2f} m", 6080, z-125, 260)
    label(space, "CG-1  |  450 x 450 mm", 700, 4150, 300)
    label(space, "CG-2  |  400 x 400 mm", 700, 13300, 300)


def footing(space):
    label(space, "F-01  FOOTING LOCATION PLAN", -1400, 8100, 285)
    label(space, "TUTORIAL EXAMPLE 01 | M25 / Fe500 | STUDY DRAWING", -1400, 7510)
    for index, (x, y) in enumerate(GRID, 1):
        offset = 200 if index == 4 else 0
        rectangle(space, x-offset-1200, y-1200, 2400, 2400, "FOOTINGS")
        rectangle(space, x-225, y-225, 450, 450, "CONCRETE")
        label(space, f"F{index}  {'FG-2' if offset else 'FG-1'}", x-400, y-1530)
    label(space, "2400 x 2400 x 650 mm TRIAL PADS", -1400, -2300)
    label(space, "F4: LOAD OFFSET +200 mm X FROM PAD CENTRE", -1400, -2580)
    label(space, "FOUNDING LEVEL -1.50 m", -1400, -2860)


def main():
    DEST.mkdir(exist_ok=True)
    for filename, draw in [
        ("S-01 Slab Plan.dxf", slabs), ("B-01 Beam Plan.dxf", beams),
        ("C-01 Column Elevation.dxf", columns), ("F-01 Footing Plan.dxf", footing),
    ]:
        doc, model = new_drawing()
        draw(model)
        if doc.audit().errors:
            raise ValueError(f"DXF audit failed: {filename}")
        doc.saveas(DEST / filename)
        print(filename)


if __name__ == "__main__":
    main()
