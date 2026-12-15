"""The finding catalogue: every code, its severity, its clause, its wording slot.

Leaf module — imports nothing from ``struds``. ``checks`` builds findings from
it, ``messages`` describes them from it, and neither imports the other. A code
absent here cannot be reported.

Scope note: the catalogue covers the ``[ER]`` code families (resolve and
element-engine findings). The per-check ``F``/``B``/``C``/``S``/``G`` codes in
``rules`` and ``components`` remain call-site literals until they are
catalogued; ``Code.id`` rejects them by design for now.
"""
from __future__ import annotations

import enum
import re
from dataclasses import dataclass


class Sev(enum.IntEnum):
    """Severity. Ordered, because reports escalate to their worst finding."""

    NOTE = 0
    INFO = 1
    WARN = 2
    ERROR = 3

    @property
    def rank(self) -> int:
        return int(self)

    @property
    def label(self) -> str:
        return self.name


@dataclass(frozen=True, slots=True)
class Code:
    """One reportable finding. ``note`` says a formatter must exist for it."""

    id: str
    sev: Sev
    clause: str
    title: str
    note: bool = False

    def __post_init__(self):
        if not re.fullmatch(r"[ER]\d{3}", self.id):
            raise ValueError(f"bad code {self.id!r}")
        if not self.clause:
            raise ValueError(f"{self.id} has no clause")

    @property
    def kind(self) -> str:
        """``"rule"`` for R-codes, ``"check"`` for E-codes."""
        return "rule" if self.id.startswith("R") else "check"


R101 = Code("R101", Sev.ERROR, "34.1", "footing references a missing column")
R102 = Code("R102", Sev.WARN, "34.1", "column carries no axial load")

ALL: tuple[Code, ...] = (R101, R102)

BY_ID: dict[str, Code] = {c.id: c for c in ALL}
