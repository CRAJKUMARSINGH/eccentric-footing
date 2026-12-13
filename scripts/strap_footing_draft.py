"""Audit mapped strap drawing evidence and emit a geometry-only review DXF."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import argparse
import json
from math import isfinite
from pathlib import Path
import re

import ezdxf
from ezdxf import units

VIEWS = ("PLAN", "LONG", "CROSS")


def load_geometry(path):
    model = json.loads(path.read_text(encoding="utf-8-sig"))
    if not model["straps"]:
        raise ValueError("At least one explicitly assigned strap is required.")
    for key in ("column_mm", "pad_depth_mm"):
        positive(model[key])
    for pad in model["pads"].values():
        for size, c, p in zip(pad["size"], pad["column"], pad["centre"], strict=True):
            positive(size)
            if abs(c-p) + model["column_mm"]/2 > size/2:
                raise ValueError("Column footprint extends outside its assigned pad.")
    for mark, strap in model["straps"].items():
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{0,19}", mark):
            raise ValueError(f"Invalid strap mark {mark!r}.")
        a, b = (model["pads"][name] for name in strap["pads"])
        ax, ay = a["column"]
        bx, by = b["column"]
        if ax >= bx or ay != by:
            raise ValueError(f"{mark}: this draft supports left-to-right horizontal straps.")
        for key in ("width_mm", "depth_mm"):
            positive(strap[key])
        for pad in (a, b):
            if abs(ay-pad["centre"][1]) + strap["width_mm"]/2 > pad["size"][1]/2:
                raise ValueError(f"{mark}: the beam width extends past an assigned pad.")
        a_right = a["centre"][0] + a["size"][0]/2
        b_left = b["centre"][0] - b["size"][0]/2
        if a_right >= b_left:
            raise ValueError(f"{mark}: isolated pads must have a clear gap.")
        if min(strap["top_mm"], model["pad_top_mm"]) <= max(
            strap["top_mm"]-strap["depth_mm"], model["pad_top_mm"]-model["pad_depth_mm"]
        ):
            raise ValueError(f"{mark}: strap and pads do not intersect in elevation.")
    return model


def positive(value):
    if not (isfinite(value) and value > 0):
        raise ValueError("Widths and depths must be positive and finite.")


def audit(doc, model, mapping):
    """Report evidence only for declared view layers in model space."""
    modelspace = doc.modelspace()
    existing = {entity.dxf.layer.casefold() for entity in modelspace
                if entity.dxftype() in {"LINE", "LWPOLYLINE", "POLYLINE", "HATCH", "INSERT"}}
    coverage = {}
    for mark in model["straps"]:
        coverage[mark] = {}
        for view in VIEWS:
            layers = mapping.get(mark, {}).get(view)
            if not layers:
                status = "unverified"
            elif any(layer.casefold() in existing for layer in layers):
                status = "drawing evidence present"
            else:
                status = "no geometry on mapped layers"
            coverage[mark][view] = status
    return coverage


def draft(model, output):
    doc = ezdxf.new()
    doc.units = units.MM
    msp = doc.modelspace()
    for name, color in (("PADS", 8), ("COLUMNS", 1), ("NOTES", 7), ("CUTS", 2)):
        doc.layers.new(name, dxfattribs={"color": color})
    mapping = {}

    def label(text, x, y, height=115):
        msp.add_text(text, height=height, dxfattribs={"insert": (x,y), "layer": "NOTES"})

    def box(layer, x, y, w, h):
        msp.add_lwpolyline([(x,y),(x+w,y),(x+w,y+h),(x,y+h)], close=True,
                           dxfattribs={"layer": layer})

    def cut(a,b):
        msp.add_line(a,b,dxfattribs={"layer": "CUTS"})

    col = model["column_mm"]
    for name, pad in model["pads"].items():
        x, y = pad["centre"]
        w, h = pad["size"]
        cx, cy = pad["column"]
        box("PADS", x-w/2,y-h/2,w,h)
        box("COLUMNS",cx-col/2,cy-col/2,col,col)
        label(f"{name} | {w} x {h}", x-w/2+45, y+h/2-180)
    label("FOUNDATION PLAN | mm | TRAINING GEOMETRY", -650, 4750, 170)

    for index, (mark, strap) in enumerate(model["straps"].items()):
        layers = {view: f"STRAP_{mark}_{view}" for view in VIEWS}
        mapping[mark] = {view: [layer] for view, layer in layers.items()}
        for layer in layers.values():
            doc.layers.new(layer, dxfattribs={"color": 4})
        a,b = (model["pads"][name] for name in strap["pads"])
        ax, cy = a["column"]
        bx, _ = b["column"]
        w, d, top = (strap[key] for key in ("width_mm","depth_mm","top_mm"))
        box(layers["PLAN"],ax,cy-w/2,bx-ax,w)
        label(f"{mark} | {w} wide | A{index+1}-A{index+1}", (ax+bx)/2-520, cy+180)
        mid = (ax+bx)/2
        cut((mid,cy-w/2-210),(mid,cy+w/2+210))
        label(f"B{index+1}",mid+55,cy-w/2-200)
        label(f"B{index+1}",mid+55,cy+w/2+100)
        datum = -1800 - index*2050
        pad_top = model["pad_top_mm"]
        pad_depth = model["pad_depth_mm"]
        label(f"A{index+1}-A{index+1} LONGITUDINAL | {mark} | {bx-ax} c/c",ax-200,datum+350,150)
        cut((ax-700,datum),(bx+700,datum))
        label("LEVEL 0",bx+425,datum+45,90)
        for name, p in zip(strap["pads"],(a,b)):
            px = p["centre"][0]
            cx = p["column"][0]
            size = p["size"][0]
            box("PADS",px-size/2,datum+pad_top-pad_depth,size,pad_depth)
            box("COLUMNS",cx-col/2,datum+pad_top,col,-pad_top)
            label(f"{name} | {size} x {pad_depth}",px-size/2+30,datum+pad_top-pad_depth-155)
        box(layers["LONG"],ax,datum+top-d,bx-ax,d)
        label(f"{mark} | top {top} | soffit {top-d}",ax+580,datum+top+120)
        label(f"B{index+1}-B{index+1} MIDSPAN",4700,datum+350,150)
        box(layers["CROSS"],4800,datum+top-d,w,d)
        label(f"{w} x {d}",4800,datum+top-d-170)
    label("GEOMETRY ONLY | NO REINFORCEMENT OR DESIGN APPROVAL", -650,-5700,155)
    if doc.audit().errors:
        raise ValueError("Generated DXF failed its integrity audit.")
    doc.saveas(output)
    return mapping


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geometry", type=Path)
    sub = parser.add_subparsers(dest="action", required=True)
    create = sub.add_parser("draft")
    create.add_argument("output", type=Path)
    check = sub.add_parser("audit")
    check.add_argument("source", type=Path)
    check.add_argument("--mapping", type=Path, help="Reviewed strap/view to model-space layer mapping")
    args = parser.parse_args()
    model = load_geometry(args.geometry)
    if args.action == "draft":
        mapping = draft(model, args.output)
        doc = ezdxf.readfile(args.output)
    else:
        doc = ezdxf.readfile(args.source)
        mapping = json.loads(args.mapping.read_text(encoding="utf-8-sig")) if args.mapping else {}
    print(json.dumps(audit(doc, model, mapping), indent=2))


if __name__ == "__main__":
    main()
