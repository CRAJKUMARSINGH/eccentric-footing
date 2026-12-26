"""Public design API for the eccentric footing engine.

Stable entry point for callers that need typed
:class:`DesignRequest` / :class:`DesignResult` objects.  The
implementation still lives in
:mod:`struds.components.eccentric_footing`; this package re-exports the
frozen surface through ``types`` / ``pressure`` / ``solver`` and pins the
API version.
"""
from __future__ import annotations

from struds.api.pressure import (  # noqa: F401
    bearing_pressure,
    bearing_pressure_typed,
    eccentricity,
    kern_ok,
)
from struds.api.solver import (  # noqa: F401
    check,
    check_typed,
    design,
    design_typed,
)
from struds.api.types import (  # noqa: F401
    ColumnStub,
    Constraints,
    ContactStatus,
    DesignRequest,
    DesignResult,
    Loads,
    Material,
    PressureResult,
    Reinforcement,
    ShearResult,
    Soil,
    from_qty,
)

API_VERSION = (1, 0)

__all__ = [
    "API_VERSION",
    "ColumnStub",
    "Constraints",
    "ContactStatus",
    "DesignRequest",
    "DesignResult",
    "Loads",
    "Material",
    "PressureResult",
    "Reinforcement",
    "ShearResult",
    "Soil",
    "bearing_pressure",
    "bearing_pressure_typed",
    "check",
    "check_typed",
    "design",
    "design_typed",
    "eccentricity",
    "from_qty",
    "kern_ok",
]
