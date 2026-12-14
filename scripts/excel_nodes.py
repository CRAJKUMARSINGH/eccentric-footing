#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Excel / CSV node + rectangular-slab sheet ingestion (starter).

Reads STAAD / Bentley style tables pasted from a spreadsheet (tab), a CSV
(comma / semicolon) or whitespace. Coordinates are metres.

Node sheet::

    node,x,y[,z]
    1,0,0
    2,5,0

Rectangular-slab sheet::

    id,n1,n2,n3,n4,thick,finish,live,fck
    S1,1,2,3,4,125,1.5,2.0,25

The header row is optional. A non-numeric first row is treated as a header.

Usage::

    python scripts/excel_nodes.py                  # self-test with the demo
    python scripts/excel_nodes.py nodes.csv        # parse a node file
    python scripts/excel_nodes.py slabs.csv --slab # parse a slab file
"""
from __future__ import annotations

import sys
from pathlib import Path

# repo-root path shim
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import re
from dataclasses import dataclass, field

_DELIMS = ("\t", ",", ";")
_NUM = re.compile(r"^[+-]?\d+(\.\d+)?$")


@dataclass
class Node:
    id: int
    x: float
    y: float
    z: float = 0.0


@dataclass
class RectSlab:
    id: str
    nodes: tuple[int, int, int, int]
    thick: int
    finish: float
    live: float
    fck: float


@dataclass
class Sheet:
    rows: list[list[str]] = field(default_factory=list)
    delimiter: str = ","


def _split(line: str, delimiter: str | None = None) -> list[str]:
    if delimiter is None:
        for cand in _DELIMS:
            if cand in line:
                delimiter = cand
                break
        else:
            delimiter = None
    cells = line.split(delimiter) if delimiter else line.split()
    return [c.strip() for c in cells if c.strip() != ""]


def _is_number(token: str) -> bool:
    return bool(_NUM.match(token))


def _read_rows(text: str) -> Sheet:
    """Split text into cells, detecting the delimiter from the first data line."""
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        lines.append(line)
    if not lines:
        return Sheet(rows=[], delimiter=",")
    delimiter = next((d for d in _DELIMS if d in lines[0]), None)
    rows = [_split(line, delimiter) for line in lines]
    return Sheet(rows=rows, delimiter=delimiter or " ")


def _drop_header(rows: list[list[str]]) -> list[list[str]]:
    if rows and any(not _is_number(c) for c in rows[0]):
        return rows[1:]
    return rows


def parse_node_sheet(text: str) -> tuple[list[Node], list[str]]:
    """Parse a node table into :class:`Node` objects plus warnings."""
    sheet = _read_rows(text)
    rows = _drop_header(sheet.rows)
    nodes: list[Node] = []
    warnings: list[str] = []
    for i, cells in enumerate(rows, 1):
        if len(cells) < 3:
            warnings.append(f"row {i}: expected node,x,y[,z], got {len(cells)} cell(s)")
            continue
        try:
            nid = int(float(cells[0]))
            x, y = float(cells[1]), float(cells[2])
            z = float(cells[3]) if len(cells) > 3 else 0.0
        except ValueError:
            warnings.append(f"row {i}: non-numeric value in {cells}")
            continue
        nodes.append(Node(nid, x, y, z))
    if len(nodes) < 3:
        warnings.append("fewer than 3 nodes — not a usable plate grid")
    return nodes, warnings


def parse_rect_slab_sheet(text: str) -> tuple[list[RectSlab], list[str]]:
    """Parse a rectangular-slab table into :class:`RectSlab` objects plus warnings."""
    sheet = _read_rows(text)
    rows = _drop_header(sheet.rows)
    slabs: list[RectSlab] = []
    warnings: list[str] = []
    for i, cells in enumerate(rows, 1):
        if len(cells) < 9:
            warnings.append(f"row {i}: expected id,n1,n2,n3,n4,thick,finish,live,fck, "
                            f"got {len(cells)} cell(s)")
            continue
        try:
            mark = cells[0]
            corners = tuple(int(float(c)) for c in cells[1:5])
            thick = int(float(cells[5]))
            finish, live, fck = (float(cells[6]), float(cells[7]), float(cells[8]))
        except ValueError:
            warnings.append(f"row {i}: non-numeric value in {cells}")
            continue
        slabs.append(RectSlab(mark, corners, thick, finish, live, fck))  # type: ignore[arg-type]
    return slabs, warnings


def node_grid(nodes: list[Node]) -> tuple[list[float], list[float]]:
    """Return the sorted unique X and Y ordinates that form the plate grid."""
    xs = sorted({round(n.x, 4) for n in nodes})
    ys = sorted({round(n.y, 4) for n in nodes})
    return xs, ys


if __name__ == "__main__":  # pragma: no cover - manual demo
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        text = path.read_text(encoding="utf-8")
        if "--slab" in sys.argv:
            slabs, warn = parse_rect_slab_sheet(text)
            print(f"{len(slabs)} slab(s)", warn or "")
        else:
            nodes, warn = parse_node_sheet(text)
            print(f"{len(nodes)} node(s)", warn or "")
            print("grid:", node_grid(nodes))
    else:
        nodes, warn = parse_node_sheet("node,x,y\n1,0,0\n2,5,0\n3,5,4\n4,0,4\n")
        print(f"{len(nodes)} node(s)", warn or "")
        print("grid:", node_grid(nodes))
