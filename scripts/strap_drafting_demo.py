"""Week 1 synthetic strap footing drafting and view checks."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import argparse
import json
from pathlib import Path


COLUMNS = {"C1": (0, 0), "C2": (3000, 0), "C3": (0, 4000), "C4": (3000, 4000)}
PAD_SIZE = 1200
COLUMN_SIZE = 300
STRAPS = {"SB1": ("C1", "C2"), "SB2": ("C3", "C4")}
LEVELS = list(range(0, 30000, 3000))
PAD_TOP, PAD_BOTTOM = -750, -1200
STRAP_WIDTH, STRAP_DEPTH = 350, 400
VIEWS = {
    "plan": "STRAP_PLAN",
    "longitudinal": "STRAP_LONGITUDINAL",
    "transverse": "STRAP_TRANSVERSE",
}


def draft(output):
    import ezdxf
    from ezdxf import units

    document = ezdxf.new()
    document.units = units.MM
    model = document.modelspace()
    for name, color in {
        "PADS": 8, "COLUMNS": 1, "NOTES": 7,
        "STRAP_PLAN": 4, "STRAP_LONGITUDINAL": 5, "STRAP_TRANSVERSE": 6,
    }.items():
        document.layers.new(name, dxfattribs={"color": color})

    def box(layer, x1, y1, x2, y2):
        model.add_lwpolyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)],
                             close=True, dxfattribs={"layer": layer})

    def label(text, x, y, layer="NOTES"):
        model.add_text(text, height=100, dxfattribs={"insert": (x, y), "layer": layer})

    pad_bounds = {}
    half_column = COLUMN_SIZE / 2
    for name, (x, y) in COLUMNS.items():
        x0 = x - (PAD_SIZE - half_column if x else half_column)
        y0 = y - (PAD_SIZE - half_column if y else half_column)
        pad_bounds[name] = x0, x0 + PAD_SIZE
        box("PADS", x0, y0, x0 + PAD_SIZE, y0 + PAD_SIZE)
        box("COLUMNS", x - half_column, y - half_column, x + half_column, y + half_column)
        label(f"P{name[1:]} / {name}", x0 + 110, y0 + 360)
    label("FOUNDATION PLAN | 3000 x 4000 COLUMN GRID", -150, 4550)

    for i, (mark, (left, right)) in enumerate(STRAPS.items()):
        x1, y = COLUMNS[left]
        x2, _ = COLUMNS[right]
        half_width = STRAP_WIDTH / 2
        # Move the wider strap inward while its section line still crosses both columns.
        centre = y + (1 if y == 0 else -1) * (half_width - half_column)
        box(VIEWS["plan"], x1, centre - half_width, x2, centre + half_width)
        label(mark, 1350, y + 235, VIEWS["plan"])

        offset = -2000 - i * 1500
        for column in (left, right):
            lo, hi = pad_bounds[column]
            box("PADS", lo, offset + PAD_BOTTOM, hi, offset + PAD_TOP)
            x, _ = COLUMNS[column]
            box("COLUMNS", x - half_column, offset + PAD_TOP, x + half_column, offset)
        box(VIEWS["longitudinal"], x1, offset + PAD_TOP - STRAP_DEPTH, x2, offset + PAD_TOP)
        label(f"{mark} LONGITUDINAL | {x2 - x1} C/C", 0, offset + 150, VIEWS["longitudinal"])
        box(VIEWS["transverse"], 4200, offset + PAD_TOP - STRAP_DEPTH,
            4200 + STRAP_WIDTH, offset + PAD_TOP)
        label(f"{mark} TRANSVERSE | {STRAP_WIDTH} x {STRAP_DEPTH}", 4000, offset + 150, VIEWS["transverse"])
    label("SYNTHETIC DRAFT ONLY | UNANALYSED | DIMENSIONS IN mm", -150, 4800)

    output.mkdir(parents=True, exist_ok=True)
    drawing_path = output / "hall-strap-draft.dxf"
    document.saveas(drawing_path)
    opened = ezdxf.readfile(drawing_path)
    if opened.units != units.MM or opened.audit().errors:
        raise RuntimeError("Draft DXF failed its CAD audit.")
    evidence = {}
    for name, layer in VIEWS.items():
        entities = [entity for entity in opened.modelspace() if entity.dxf.layer == layer]
        geometry = sum(entity.dxftype() == "LWPOLYLINE" and entity.closed for entity in entities)
        labels = {entity.dxf.text.split()[0] for entity in entities if entity.dxftype() == "TEXT"}
        if geometry != len(STRAPS) or labels != STRAPS.keys():
            raise RuntimeError(f"Incomplete synthetic strap {name} view.")
        evidence[name] = {"closed_outlines": geometry, "marks": sorted(labels)}

    report = {
        "units": "mm", "hall_grid": [3000, 4000], "floor_elevations": LEVELS,
        "column_grid": COLUMNS, "strap_links": STRAPS, "draft_view_checks": evidence,
        "native_struds_evidence": "unverified: no native test export was supplied or produced",
    }
    (output / "hall-strap-evidence.json").write_text(json.dumps(report, indent=2) + "\n",
                                                  encoding="utf-8")
    return drawing_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    print(draft(parser.parse_args().out))
