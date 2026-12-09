"""A finding is one code violation, tied to one element and one clause."""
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

    def __str__(self) -> str:
        return f"{self.sev.label:5} {self.code:14} {self.mark:8} {self.clause:10} {self.msg}"