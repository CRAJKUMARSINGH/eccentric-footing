"""struds.units — dimensional safety wrapper.

Txt.txt PATCH-W01: ports Qty + registry from the bd-automate document
to the live repo path.  The float API on eccentric_footing / strap_footing
is unchanged; Qty is used at the boundary (design_si helpers).
"""
from .qty import Qty, mm, kN, kNm, kPa, m, MPa   # noqa: F401
from .boundary import from_mm, from_kN, from_kPa, from_kNm  # noqa: F401
