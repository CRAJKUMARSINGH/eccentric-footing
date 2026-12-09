"""Derive a sheet grid frame from the element set, fitted to the sheet."""
from __future__ import annotations

from struds.draw.grid import GridFrame


def frame_for(letters: str, numbers: str, sheet_w: float, sheet_h: float,
              margin: float = 90.0) -> GridFrame:
    ls = sorted(set(letters))
    ns = sorted(set(numbers))
    avail_w = sheet_w - 2 * margin - 40
    avail_h = sheet_h - 2 * margin - 90
    px = avail_w / max(len(ls) - 1, 1)
    py = avail_h / max(len(ns) - 1, 1)
    pitch = max(20.0, min(px, py))
    return GridFrame(ls, [pitch] * (len(ls) - 1), ns, [pitch] * (len(ns) - 1),
                     origin=(margin + 20, margin + 20))


def split_grid(ref: str) -> tuple[str, int]:
    return ref[0], int(ref[1:])