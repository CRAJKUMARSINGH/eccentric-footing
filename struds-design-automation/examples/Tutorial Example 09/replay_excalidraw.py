"""Replay Tutorial 09's native Excalidraw sketch through Drawing intake."""
from io import BytesIO
import json
from math import isclose
from pathlib import Path
import re
import sys

import ezdxf
import pymupdf

from run_tutorial import HERE, build

sys.path.insert(0, str(HERE.parents[2]))
from app_server import app


def export_png(scene):
    """Rasterize the straight lines, rectangles and labels used in this sketch."""
    with pymupdf.open() as document:
        page = document.new_page(width=900, height=650)
        for element in scene["elements"]:
            if element.get("isDeleted"):
                continue
            if element.get("angle", 0):
                raise ValueError("The tutorial sketch requires unrotated elements.")
            x, y = element["x"], element["y"]
            color = tuple(int(element["strokeColor"][i:i+2], 16)/255 for i in (1, 3, 5))
            match element["type"]:
                case "line":
                    points = [(x+dx, y+dy) for dx, dy in element["points"]]
                    page.draw_polyline(points, color=color, width=2)
                case "rectangle":
                    page.draw_rect((x, y, x+element["width"], y+element["height"]),
                                   color=color, width=2)
                case "text":
                    page.insert_text((x, y+element["fontSize"]), element["text"],
                                     color=color, fontsize=element["fontSize"])
                case other:
                    raise ValueError(f"Unsupported tutorial sketch element {other}.")
        return page.get_pixmap(alpha=False).tobytes("png")


def replay():
    scene = json.loads((HERE / "Tutorial 09 - Input.excalidraw").read_text(encoding="utf-8"))
    png = export_png(scene)
    labels = {e["text"] for e in scene["elements"] if e["type"] == "text" and not e.get("isDeleted")}
    level_labels = sorted(int(match[1]) for label in labels
                          if (match := re.fullmatch(r"LEVEL \d+ \+(\d+) mm", label)))
    if len(level_labels) != 4 or level_labels != list(range(level_labels[0], 5*level_labels[0], level_labels[0])):
        raise ValueError("Expected four equally spaced positive levels in the sketch.")
    dimension, = [int(match[1]) for label in labels if (match := re.fullmatch(r"ONE BAY = (\d+) mm", label))]
    with app.test_client() as client:
        def submit(statements, action="preview"):
            response = client.post("/drafting", data={
                "drawing": (BytesIO(png), "Tutorial 09 - Input.png"),
                "instructions": statements, "page": 1, "action": action,
            })
            if response.status_code != 200:
                raise ValueError(response.json)
            return response

        image = submit("").json
        sx = image["width"] / 900
        sy = image["height"] / 650

        def point(x, y):
            return f"{x*sx:.8f},{y*sy:.8f}"

        axes = [e for e in scene["elements"] if e["type"] == "line" and e["id"].startswith("axis-")
                and not e.get("isDeleted")]
        vertical = sorted(e["x"] for e in axes if e["points"][1][0] == 0)
        horizontal = sorted(e["y"] for e in axes if e["points"][1][1] == 0)
        if len(vertical) != 4 or len(horizontal) != 4:
            raise ValueError("Expected four vertical and four horizontal grid axes.")
        spacing = vertical[1]-vertical[0]
        if spacing <= 0 or any(b-a != spacing for values in (vertical, horizontal)
                               for a,b in zip(values, values[1:])):
            raise ValueError("This tutorial requires equal square bays.")
        statements = [f"SCALE {point(vertical[0],horizontal[0])} "
                      f"{point(vertical[1],horizontal[0])} {dimension}"]
        for i, e in enumerate(axes, 1):
            x, y = e["x"], e["y"]
            dx, dy = e["points"][1]
            statements.append(f"AXIS A{i} {point(x,y)} {point(x+dx,y+dy)}")
        for i, e in enumerate((e for e in scene["elements"] if e["type"] == "rectangle"
                                and e["id"].startswith("column-") and not e.get("isDeleted")), 1):
            x, y = e["x"], e["y"]
            statements.append(f"COLUMN C{i} {point(x,y)} {point(x+e['width'],y+e['height'])}")
        for i, (x, y) in enumerate(((x,y) for x in vertical[:-1] for y in horizontal[:-1]), 1):
            points = " ".join(point(a,b) for a,b in ((x,y),(x+spacing,y),(x+spacing,y+spacing),(x,y+spacing)))
            statements.append(f"SLAB S{i} {points}")
        text = "\n".join(statements)+"\n"
        draft = submit(text).json
        if len(draft["columns"]) != 16 or len(draft["outlines"]) != 17:
            raise ValueError("Expected 16 columns, eight traced axes and nine slabs.")
        grid_centres = {(round(x*sx, 5), round(y*sy, 5)) for x in vertical for y in horizontal}
        actual_centres = {(round(c[0], 5), round(c[1], 5)) for c in draft["columns"].values()}
        if grid_centres != actual_centres:
            raise ValueError("Sketch columns must lie on the grid crossings.")
        result = submit(text, "export").data
        import io
        cad = ezdxf.read(io.StringIO(result.decode("ascii")))
        slabs = cad.modelspace().query('LWPOLYLINE[layer=="SLAB"]')
        for slab in slabs:
            x0, y0, *_ = slab[0]
            x1, y1, *_ = slab[2]
            if not (isclose(abs(x1-x0), dimension) and isclose(abs(y1-y0), dimension)):
                raise ValueError("Calibrated slab dimensions differ from the sketch label.")
        if len(slabs) != 9 or cad.units != 4 or cad.audit().errors:
            raise ValueError("Intake did not produce a valid nine-bay DXF in millimetres.")
    build(dimension, level_labels[0], len(level_labels))
    (HERE / "Tutorial 09 - Input.png").write_bytes(png)
    (HERE / "Drawing Intake Statements.txt").write_text(text, encoding="utf-8")
    (HERE / "Tutorial 09 - Intake Draft.dxf").write_bytes(result)
    print(f"Excalidraw replay passed: {len(level_labels)} storeys, {dimension} mm bays, "
          f"{len(slabs)} slab outlines and {len(draft['columns'])} column footprints.")


if __name__ == "__main__":
    replay()
