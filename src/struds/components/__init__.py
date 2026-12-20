#!/usr/bin/env python3
"""Component design extensions for the STRUDS toolchain.

Each component exposes a single pure ``design(**inputs) -> dict`` entry point
returning geometry, reinforcement and a ``checks`` / ``feasible`` verdict. The
:data:`REGISTRY` maps a component name to its design function so callers (CLI,
Flask routes, reports) can dispatch without hard-coding imports.
"""
from __future__ import annotations

from . import (  # noqa: F401
    combined_footing,
    contact,
    eccentric_footing,
    is456,
    liftwell,
    lintel,
    plinth_beam,
    shear_wall,
    staircase,
    strap_detect,
    strap_footing,
    sunshade,
    two_column,
)

# name -> (design function, one-line description)
REGISTRY = {
    "combined_footing": (combined_footing.design, "Combined footing design checks"),
    "strap_footing": (strap_footing.design, "Strap footing design checks"),
    "combined_footing_screen": (two_column.combined,
                                "Combined pad service pressure and section actions"),
    "strap_footing_screen": (two_column.strap,
                             "Idealized strap transfer and pad reactions"),
    "staircase": (staircase.design, "Dog-legged RCC staircase (IS 456)"),
    "lift_well": (liftwell.design, "RCC lift shaft walls + pit base (IS 456)"),
    "shear_wall": (shear_wall.design, "Rectangular shear wall (IS 456 Cl 32)"),
    "eccentric_footing": (eccentric_footing.design,
                          "Pad footing, axial + biaxial moment, field-integrated ULS "
                          "demands (IS 456/1904)"),
    "lintel": (lintel.design, "RCC lintel over an opening (IS 456)"),
    "sunshade": (sunshade.design, "Cantilever sunshade / chhajja (IS 456)"),
    "plinth_beam": (plinth_beam.design, "Plinth tie beam between footings (IS 456)"),
}


def describe() -> dict[str, str]:
    """name -> description, for the designer's component picker."""
    return {name: desc for name, (_, desc) in REGISTRY.items()}


__all__ = [
    "REGISTRY", "describe",
    "combined_footing", "contact",
    "eccentric_footing", "is456",
    "liftwell", "lintel", "plinth_beam",
    "shear_wall", "staircase", "strap_detect",
    "strap_footing", "sunshade", "two_column",
]
