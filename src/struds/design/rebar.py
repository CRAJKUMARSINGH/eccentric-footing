#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Rebar selection. Lightest arrangement that satisfies the spacing limits."""
from __future__ import annotations

import math
from dataclasses import dataclass

DIA = (8, 10, 12, 16, 20, 25, 32)
AREA = {d: math.pi * (d / 2) ** 2 for d in DIA}
MIN_SPACING = 75


class NoRebar(Exception):
    pass


@dataclass(slots=True)
class Mesh:
    dia: int
    spacing: int

    @property
    def ast(self) -> float:
        return 1000 / self.spacing * AREA[self.dia]


@dataclass(slots=True)
class Bars:
    count: int
    dia: int

    @property
    def ast(self) -> float:
        return self.count * AREA[self.dia]


def mesh(ast_req: float, thick: int, dia_max: int = 16) -> Mesh:
    """Per metre. Lightest mesh meeting ``ast_req`` inside the spacing envelope."""
    sp_max = min(3 * thick, 300)
    best: tuple[float, Mesh] | None = None
    for d in DIA:
        if d > dia_max:
            continue
        for sp in range(int(sp_max // 25) * 25, MIN_SPACING - 1, -25):
            m = Mesh(d, sp)
            if m.ast >= ast_req:
                weight = 1000 / sp * d * d
                if best is None or weight < best[0]:
                    best = (weight, m)
    if best is None:
        raise NoRebar(f"no mesh satisfies {ast_req:.0f} mm2/m in {thick} mm")
    return best[1]


def column_bars(ast_req: float, b: int, d: int, min_bars: int = 4) -> Bars:
    """Symmetric arrangement. Least steel clearing ``ast_req`` inside the 0.8-4% band."""
    ag = b * d
    lo, hi = 0.008 * ag, 0.04 * ag
    target = max(ast_req, lo)
    if target > hi:
        raise NoRebar(f"required {target:.0f} mm2 exceeds 4% of {ag}")
    best: tuple[float, Bars] | None = None
    for dia in DIA:
        if dia < 12:
            continue
        n = max(min_bars, math.ceil(target / AREA[dia]))
        if n % 2:
            n += 1
        per_face = max(n / 4, 1)
        clear = (b - 2 * 40 - (per_face - 1) * dia) / per_face
        if clear < max(25, dia):
            continue
        bars = Bars(n, dia)
        if bars.ast > hi:
            continue
        weight = n * dia * dia
        if best is None or weight < best[0]:
            best = (weight, bars)
    if best is None:
        raise NoRebar(f"no bar arrangement for {target:.0f} mm2 in {b}x{d}")
    return best[1]


def stirrup(depth: int, dia_main: int) -> tuple[int, int]:
    dia = max(6, math.ceil(dia_main / 4 / 2) * 2)
    sp = min(0.75 * depth, 300, 16 * dia_main)
    return dia, int(sp // 25) * 25


def perimeter_count(perim: float, dia: int, spacing: int) -> int:
    return max(2, math.ceil(perim / spacing) + 1)
