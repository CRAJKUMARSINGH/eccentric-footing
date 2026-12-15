#!/usr/bin/env python3
"""One check result: a clause, an element, and whether it passed.

``demand``/``limit``/``ok`` carry the numbers so a report can be plotted and a
test can assert direction without parsing prose. ``CodeCheck`` from the element
designers and ``Finding`` from the rule engine are the same record.
"""
from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass, field

from struds import codes
from struds.codes import Sev

__all__ = ["Finding", "Sev"]


@dataclass(frozen=True, slots=True)
class Finding:
    code: str
    sev: Sev
    clause: str
    mark: str
    line: int
    msg: str
    fix: str = ""
    demand: float | None = None
    limit: float | None = None
    ok: bool | None = None
    meta: Mapping[str, object] = field(default_factory=dict, compare=False)

    @classmethod
    def from_check(cls, mark, clause, text, demand, limit, ok, *,
                   code: str = "", line: int = 0, fix: str = "") -> Finding:
        """Build from a designer-style check; severity follows ``ok``."""
        return cls(code=code, sev=Sev.INFO if ok else Sev.ERROR, clause=clause,
                   mark=str(mark), line=line, msg=text, fix=fix,
                   demand=demand, limit=limit, ok=ok)

    @classmethod
    def from_code(cls, code: codes.Code, mark: str, line: int, msg: str,
                  **kw) -> Finding:
        """Build from a catalogue entry, so code, severity and clause agree."""
        return cls(code.id, code.sev, code.clause, mark, line, msg, **kw)

    @property
    def utilisation(self) -> float | None:
        if self.demand is None or not self.limit:
            return None
        return self.demand / self.limit

    def tagged(self, **meta) -> Finding:
        """Copy with ``meta`` merged in. The original is unchanged."""
        return dataclasses.replace(self, meta={**self.meta, **meta})

    def is_(self, key: str) -> bool:
        """True when ``key`` is present and truthy."""
        return bool(self.meta.get(key))

    def __str__(self) -> str:
        return f"{self.sev.label:5} {self.code:14} {self.mark:8} {self.clause:10} {self.msg}"


CodeCheck = Finding  # the element designers' name for the same record
