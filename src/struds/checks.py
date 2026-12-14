#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One check result: a clause, an element, and whether it passed.

``demand``/``limit``/``ok`` carry the numbers so a report can be plotted and a
test can assert direction without parsing prose. ``CodeCheck`` from the element
designers and ``Finding`` from the rule engine are the same record.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class Sev(IntEnum):
    INFO = 0
    WARN = 1
    ERROR = 2

    @property
    def label(self) -> str:
        return self.name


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

    @classmethod
    def from_check(cls, mark, clause, text, demand, limit, ok, *,
                   code: str = "", line: int = 0, fix: str = "") -> Finding:
        """Build from a designer-style check; severity follows ``ok``."""
        return cls(code=code, sev=Sev.INFO if ok else Sev.ERROR, clause=clause,
                   mark=str(mark), line=line, msg=text, fix=fix,
                   demand=demand, limit=limit, ok=ok)

    @property
    def utilisation(self) -> float | None:
        if self.demand is None or not self.limit:
            return None
        return self.demand / self.limit

    def __str__(self) -> str:
        return f"{self.sev.label:5} {self.code:14} {self.mark:8} {self.clause:10} {self.msg}"


CodeCheck = Finding  # the element designers' name for the same record
