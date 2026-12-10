"""Sheet registry — the single source of truth both binders read from."""
from __future__ import annotations

from dataclasses import dataclass

CALC_TYPES = frozenset({"DESIGN_BASIS", "BBS_SUMMARY"})
DISCIPLINE = "S"
ORIGINATOR = "ST"
ABBREV = {
    "GEN_NOTES": "GN", "DESIGN_BASIS": "DB", "COL_SCHEDULE": "COL-SCH",
    "BEAM_SCHEDULE": "BEA-SCH", "SLAB_SCHEDULE": "SLB-SCH", "FOOTING_SCHEDULE": "FTG-SCH",
    "BBS_SUMMARY": "BBS", "COL_PLAN": "COL-PLN", "BEAM_PLAN": "BEA-PLN",
    "SLAB_PLAN": "SLB-PLN", "FOOTING_PLAN": "FTG-PLN", "COL_SECTION": "COL-SEC",
    "BEAM_SECTION": "BEA-SEC", "SLAB_SECTION": "SLB-SEC", "FOOTING_SECTION": "FTG-SEC",
    "COL_DETAIL": "COL-DET", "BEAM_DETAIL": "BEA-DET", "SLAB_DETAIL": "SLB-DET",
    "FOOTING_DETAIL": "FTG-DET",
}


@dataclass(slots=True)
class SheetRecord:
    type: str
    scope: str
    project: str
    include_in: tuple[str, ...]
    scale: str
    order: int
    rev: str
    file: str
    number: str = ""

    def assign(self, seq: int) -> None:
        ab = ABBREV.get(self.type, self.type)
        self.number = f"{self.project}-{DISCIPLINE}-{ORIGINATOR}-{ab}-{seq:03d}-{self.rev}"


class Registry:
    def __init__(self) -> None:
        self._rows: list[SheetRecord] = []

    def add(self, rec: SheetRecord) -> None:
        # Unknown types are allowed through: the dispatcher is the single
        # authority and raises DispatchError for types it cannot render.
        if not set(rec.include_in) <= {"A", "B"}:
            raise ValueError(f"bad include_in {rec.include_in}")
        self._rows.append(rec)

    def records(self) -> list[SheetRecord]:
        return list(self._rows)

    def for_binder(self, code: str) -> list[SheetRecord]:
        rows = [r for r in self._rows if code in r.include_in]
        if code == "B":
            leaked = [r for r in rows if r.type in CALC_TYPES]
            if leaked:
                raise AssertionError(f"BINDER-B contains calc sheets: {[r.type for r in leaked]}")
        return rows

    def number(self, rows: list[SheetRecord]) -> None:
        for i, r in enumerate(rows, start=1):
            r.assign(i)