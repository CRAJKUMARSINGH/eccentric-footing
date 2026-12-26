"""Pure bearing-pressure helpers for the public footing API."""
from __future__ import annotations

from struds.components.eccentric_footing import (
    bearing_pressure_typed,
    eccentricity,
    kern_ok,
)

# Public name returns the typed PressureResult (legacy dict form stays
# available inside the engine module only).
bearing_pressure = bearing_pressure_typed

__all__ = [
    "bearing_pressure",
    "bearing_pressure_typed",
    "eccentricity",
    "kern_ok",
]
