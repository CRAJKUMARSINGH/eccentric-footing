"""Frozen request/result types for the public footing API.

Single source of truth remains
:mod:`struds.components.eccentric_footing`; this module re-exports the
dataclasses so ``struds.api.types`` is a stable import path, and owns the
``Qty`` boundary: dimensional quantities are accepted here (and only here)
through :func:`from_qty` and converted to the engine's float fields before
anything downstream sees them.
"""
from __future__ import annotations

import dataclasses

from struds.components.eccentric_footing import (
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
)
from struds.units.qty import Qty, UnitError

#: request field name -> canonical Qty unit the engine works in. Fields whose
#: dimension the Qty system cannot express (unit weights, ratios, iteration
#: caps) are deliberately absent: a Qty there is an error, not a conversion.
FIELD_UNITS = {
    # ColumnStub (mm)
    "bx": "mm", "by": "mm", "cover_mm": "mm",
    # Loads (kN / kNm)
    "N": "kN", "Mx": "kNm", "My": "kNm", "Hx": "kN", "Hy": "kN",
    # Soil (kPa)
    "sbc_kpa": "kPa",
    # Material (MPa)
    "fck": "MPa", "fy": "MPa",
    # Constraints (mm)
    "min_depth_mm": "mm", "max_depth_mm": "mm", "max_plan_mm": "mm",
    "growth_step_mm": "mm", "outer_overhang_mm": "mm",
    # explicit starting geometry (mm)
    "start_L": "mm", "start_B": "mm", "start_D": "mm",
}

_NESTED = {
    "column": ColumnStub,
    "loads": Loads,
    "soil": Soil,
    "material": Material,
    "constraints": Constraints,
}


def _coerce(name: str, value):
    """Convert a Qty to the unit its request field declares; pass floats through."""
    if not isinstance(value, Qty):
        return value
    unit = FIELD_UNITS.get(name)
    if unit is None:
        raise UnitError(f"{name}: no unit declaration to convert a Qty against")
    return value.to(unit).value


def _coerce_nested(values):
    if not dataclasses.is_dataclass(values):
        return values
    changes = {
        f.name: _coerce(f.name, getattr(values, f.name))
        for f in dataclasses.fields(values)
    }
    return dataclasses.replace(values, **changes)


def from_qty(**kwargs) -> DesignRequest:
    """Build a :class:`DesignRequest` accepting ``Qty`` anywhere a float fits.

    Any request field listed in ``FIELD_UNITS`` may be given as a ``Qty`` in
    any unit of the same dimension; it is converted to the declared unit here.
    A dimension clash raises :class:`~struds.units.qty.UnitError`, a ``Qty``
    on a field without a unit declaration raises the same, an unknown field
    raises ``TypeError``, and nothing downstream ever sees a ``Qty``.
    """
    known = set(_NESTED) | {"start_L", "start_B", "start_D"}
    unknown = set(kwargs) - known
    if unknown:
        raise TypeError(f"from_qty: unknown field(s) {sorted(unknown)}")
    built = {}
    for section, cls in _NESTED.items():
        value = kwargs.get(section)
        if value is None:
            if section in ("column", "loads", "soil"):
                raise TypeError(f"from_qty: {section} is required")
            value = cls()
        if not isinstance(value, cls):
            raise TypeError(f"from_qty: {section} must be a {cls.__name__}")
        built[section] = _coerce_nested(value)
    for name in ("start_L", "start_B", "start_D"):
        if name in kwargs:
            built[name] = _coerce(name, kwargs[name])
    return DesignRequest(**built)


__all__ = [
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
    "from_qty",
]
