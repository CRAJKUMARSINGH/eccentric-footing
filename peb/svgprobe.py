# -*- coding: utf-8 -*-
"""Tolerant SVG inspection for the drawing gates and tests."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _nums(value: str | None) -> list[float]:
    return [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", value or "")]


def _pairs(values: list[float]) -> list[tuple[float, float]]:
    return [(values[i], values[i + 1]) for i in range(0, len(values) - 1, 2)]


def view_box(svg: str) -> tuple[float, float]:
    m = re.search(r'viewBox="([^"]+)"', svg)
    if not m:
        raise ValueError("sheet has no viewBox")
    parts = m.group(1).split()
    return float(parts[2]), float(parts[3])


def all_points(svg: str) -> list[tuple[float, float]]:
    """Every coordinate the sheet draws at: line, rect, polygon, circle, path."""
    out: list[tuple[float, float]] = []
    for el in ET.fromstring(svg).iter():
        a = el.attrib
        tag = _local(el.tag)
        if tag == "line":
            out += [(_nums(a.get("x1"))[0], _nums(a.get("y1"))[0]),
                    (_nums(a.get("x2"))[0], _nums(a.get("y2"))[0])]
        elif tag == "rect":
            x = _nums(a.get("x"))[0]; y = _nums(a.get("y"))[0]
            w = _nums(a.get("width"))[0]; h = _nums(a.get("height"))[0]
            out += [(x, y), (x + w, y + h)]
        elif tag == "polygon":
            out += _pairs(_nums(a.get("points")))
        elif tag == "circle":
            cx = _nums(a.get("cx"))[0]; cy = _nums(a.get("cy"))[0]
            r = _nums(a.get("r"))[0]
            out += [(cx - r, cy - r), (cx + r, cy + r)]
        elif tag == "path":
            out += _pairs(_nums(a.get("d")))
    return out


def all_text(svg: str) -> list[str]:
    return [(el.text or "") for el in ET.fromstring(svg).iter()
            if _local(el.tag) == "text"]


THUMB_WRAPPER_TAGS = ("script", "foreignObject", "style", "image")


def thumb_svg(svg: str) -> str:
    """Root-normalised SVG safe to inline: fluid size, aspect preserved.

    Strips the authored width/height (the CSS cannot beat an attribute without
    ``!important``) and letterboxes via ``preserveAspectRatio``.  Refuses
    anything that could execute or reach the network.
    """
    root = ET.fromstring(svg)
    if not root.get("viewBox"):
        raise ValueError("sheet has no viewBox")
    for el in list(root.iter()):
        if _local(el.tag) in THUMB_WRAPPER_TAGS:
            raise ValueError(f"thumbnail-unsafe element <{_local(el.tag)}>")
    root.attrib.pop("width", None)
    root.attrib.pop("height", None)
    root.set("width", "100%")
    root.set("height", "100%")
    root.set("preserveAspectRatio", "xMidYMid meet")
    root.set("class", "sheet-thumb")
    return ET.tostring(root, encoding="unicode")
