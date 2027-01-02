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


_PATH_TOK = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|-?\d*\.?\d+(?:[eE][-+]?\d+)?")


def _path_points(d: str | None) -> list[tuple[float, float]]:
    """Absolute points a path `d` visits, resolving relative commands.

    Line commands (M/L/H/V/Z) contribute their endpoints; curves (C/S/Q/T/A)
    contribute only their endpoint so a control point outside the canvas does
    not raise a false positive.
    """
    tokens = _PATH_TOK.findall(d or "")
    out: list[tuple[float, float]] = []
    cx = cy = sx = sy = 0.0
    cmd = None
    i = 0
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd in "Zz":
                cx, cy = sx, sy
                out.append((cx, cy))
                continue
        elif cmd is None:
            i += 1
            continue
        else:
            # implicit repeat of the previous command (M repeats as L)
            cmd = "L" if cmd == "M" else "l" if cmd == "m" else cmd
        nums: list[float] = []
        while i < len(tokens) and not tokens[i].isalpha():
            nums.append(float(tokens[i]))
            i += 1
        rel = cmd.islower()
        c = cmd.upper()
        if c in ("M", "L", "T"):
            step = 2
        elif c in ("H", "V"):
            step = 1
        elif c in ("C", "S", "Q"):
            step = {"C": 6, "S": 4, "Q": 4}[c]
        elif c == "A":
            step = 7
        else:
            step = 2
        for j in range(0, len(nums) - step + 1, step):
            chunk = nums[j:j + step]
            if c == "H":
                cx = chunk[0] + cx if rel else chunk[0]
            elif c == "V":
                cy = chunk[0] + cy if rel else chunk[0]
            else:
                ex, ey = chunk[-2], chunk[-1]
                if rel:
                    ex, ey = cx + ex, cy + ey
                cx, cy = ex, ey
            if c == "M" and j == 0:
                sx, sy = cx, cy
            out.append((cx, cy))
    return out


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
            out += _path_points(a.get("d"))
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
