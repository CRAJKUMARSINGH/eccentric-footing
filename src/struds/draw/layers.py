"""Fixed layer table. No ad-hoc layers, ever."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Layer:
    name: str
    aci: int
    lw: float
    color: str
    dash: tuple[int, int] | None = None


GRID = Layer("S-GRID", 1, 0.13, "#000000", (6, 3))
OUTLINE = Layer("S-OUTLINE", 7, 0.35, "#000000")
REBAR = Layer("S-REBAR", 3, 0.25, "#000000")
DIM = Layer("S-DIM", 2, 0.13, "#000000")
TEXT = Layer("S-TEXT", 7, 0.18, "#000000")
HATCH = Layer("S-HATCH", 8, 0.09, "#000000")
BUBBLE = Layer("S-BUBBLE", 5, 0.25, "#000000")
CENTER = Layer("S-CENTER", 4, 0.13, "#000000", (12, 2, 2, 2))
HIDDEN = Layer("S-HIDDEN", 6, 0.13, "#000000", (3, 2))
TITLE = Layer("S-TITLE", 7, 0.50, "#000000")

ALL: tuple[Layer, ...] = (GRID, OUTLINE, REBAR, DIM, TEXT, HATCH, BUBBLE, CENTER, HIDDEN, TITLE)
BY_NAME = {lay.name: lay for lay in ALL}