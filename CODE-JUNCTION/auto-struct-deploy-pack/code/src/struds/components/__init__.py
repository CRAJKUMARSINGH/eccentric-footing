#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Component design extensions for the STRUDS toolchain.

Each component exposes a single pure ``design(**inputs) -> dict`` entry point
returning geometry, reinforcement and a ``checks`` / ``feasible`` verdict. The
:data:`REGISTRY` maps a component name to its design function so callers (CLI,
Flask routes, reports) can dispatch without hard-coding imports.
"""
from __future__ import annotations

from . import eccentric_footing, is456, liftwell, shear_wall, staircase, two_column

# name -> (design function, one-line description)
REGISTRY = {
    "combined_footing_screen": (two_column.combined, "Combined pad service pressure and section actions"),
    "strap_footing_screen": (two_column.strap, "Idealized strap transfer and pad reactions"),
    "staircase": (staircase.design, "Dog-legged RCC staircase (IS 456)"),
    "lift_well": (liftwell.design, "RCC lift shaft walls + pit base (IS 456)"),
    "shear_wall": (shear_wall.design, "Rectangular shear wall (IS 456 Cl 32)"),
    "eccentric_footing": (eccentric_footing.design, "Pad footing, axial + biaxial moment (IS 456/1904)"),
}

__all__ = ["REGISTRY", "staircase", "liftwell", "shear_wall", "eccentric_footing", "is456"]
