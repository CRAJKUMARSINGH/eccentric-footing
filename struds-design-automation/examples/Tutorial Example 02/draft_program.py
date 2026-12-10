"""Seven-floor architectural program draft. CAD model-space units are millimetres."""
from pathlib import Path

import ezdxf
from ezdxf import units
from ezdxf.enums import TextEntityAlignment

HERE = Path(__file__).resolve().parent
DEST = HERE / "Concept DXF"
ROOM = 6000
AISLE = 2400
ROWS = 5

CORE = {
    (0, 4): "ENCLOSED STAIR A",
    (4, 0): "ENCLOSED STAIR B",
    (2, 2): "LIFT LOBBY",
    (1, 2): "PASSENGER LIFT",
    (3, 2): "SERVICE LIFT",
    (0, 2): "TOILETS / RISERS",
    (4, 2): "ACCESSIBLE WC / RISER",
    (0, 0): "SERVICE ROOM",
}
GROUND = (
    "ENTRANCE / SECURITY", "RECEPTION", "ADMISSIONS", "WAITING HALL",
    "MULTIPURPOSE HALL A", "PUBLIC MEETING A", "PUBLIC MEETING B", "ADMIN OFFICE",
    "BUILDING SERVICES", "PRINT AND COPY", "STUDENT SERVICES", "ARCHIVE",
    "AUDITORIUM FOYER", "SEMINAR HALL", "MULTIPURPOSE HALL B", "STORE", "CAFETERIA",
)
UPPER = (
    "TRAINING ROOM A", "TRAINING ROOM B", "PROJECT HALL A", "PROJECT HALL B",
    "STAFF OFFICE A", "STAFF OFFICE B", "MEETING ROOM A", "MEETING ROOM B",
    "QUIET STUDY", "RESOURCE ROOM", "COLLABORATION HALL", "TEAM OFFICE",
    "SEMINAR HALL", "BREAKOUT ROOM", "PRACTICAL LAB", "STORE", "STAFF LOUNGE",
)


def box(model, x, y, w, h, layer):
    model.add_lwpolyline([(x,y), (x+w,y), (x+w,y+h), (x,y+h)],
                         close=True, dxfattribs={"layer":layer})


def label(model, value, x, y, height=365):
    model.add_text(value, dxfattribs={"height":height, "layer":"LABELS"}).set_placement(
        (x,y), align=TextEntityAlignment.MIDDLE_CENTER,
    )


def draft_floor(level):
    title = "GROUND FLOOR" if level == 0 else f"LEVEL {level}"
    doc = ezdxf.new("R2018", units=units.MM)
    model = doc.modelspace()
    for name, color, weight in (("ROOM", 7, 35), ("CORE", 5, 50),
                                ("CIRCULATION", 8, 13), ("LABELS", 7, 18)):
        doc.layers.add(name, color=color, lineweight=weight)
    available = iter(GROUND if level == 0 else UPPER)
    total_width = ROWS * ROOM + 2 * AISLE
    total_depth = ROWS * (ROOM + AISLE)
    box(model, 0, 0, AISLE, total_depth, "CIRCULATION")
    box(model, total_width-AISLE, 0, AISLE, total_depth, "CIRCULATION")
    for row in range(ROWS):
        aisle_y = row * (ROOM+AISLE)
        box(model, AISLE, aisle_y, ROOMS_WIDTH, AISLE, "CIRCULATION")
        label(model, "NOMINAL 2400 mm CIRCULATION BAND", total_width/2, aisle_y+AISLE/2, 235)
        for col in range(ROWS):
            fixed = CORE.get((col,row))
            name = fixed if fixed else next(available)
            x = AISLE + col*ROOM
            y = aisle_y + AISLE
            box(model, x, y, ROOM, ROOM, "CORE" if fixed else "ROOM")
            label(model, f"{chr(65+col)}{row+1}  {name}", x+ROOM/2, y+ROOM/2, 280)
    assert next(available, None) is None
    label(model, f"TUTORIAL EXAMPLE 02   |   {title}   |   +{3.3*level:.2f} m",
          total_width/2, total_depth+2600, 650)
    label(model, "25 PROGRAM SPACES  |  ARCHITECTURAL CONCEPT  |  DIMENSIONS IN mm",
          total_width/2, total_depth+1150, 370)
    label(model, f"NOMINAL ENVELOPE {total_width} x {total_depth} mm",
          total_width/2, -900, 320)
    if doc.audit().errors:
        raise RuntimeError(f"DXF audit failed for {title}")
    doc.saveas(DEST / f"A-{level+1:02} {title.title()} Concept.dxf")


ROOMS_WIDTH = ROWS * ROOM

if __name__ == "__main__":
    DEST.mkdir(exist_ok=True)
    for floor in range(7):
        draft_floor(floor)
    print("7 architectural planning DXFs, 25 spaces each")
