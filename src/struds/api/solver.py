"""Solver entry points for the public footing API.

``design`` / ``check`` are the typed façades over the engine in
:mod:`struds.components.eccentric_footing`.
"""
from __future__ import annotations

from struds.components.eccentric_footing import (
    check_typed,
    design_typed,
)

# Friendly aliases matching the docs.
design = design_typed
check = check_typed

__all__ = [
    "check",
    "check_typed",
    "design",
    "design_typed",
]
