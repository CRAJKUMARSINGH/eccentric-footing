"""Project, revision, issue records and derived status."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import IntEnum


class Status(IntEnum):
    DRAFT = 0
    FAILED = 1
    CHECKED = 2
    IN_REVIEW = 3
    CLEARED = 4
    ISSUED = 5
    ARCHIVED = 6

    @property
    def label(self) -> str:
        return self.name

    @property
    def tone(self) -> str:
        return {
            "DRAFT": "slate", "FAILED": "red", "CHECKED": "amber",
            "IN_REVIEW": "blue", "CLEARED": "emerald", "ISSUED": "violet",
            "ARCHIVED": "grey",
        }[self.name]


@dataclass(slots=True)
class Revision:
    project: str
    rev: str
    created: str = ""
    sheets: int = 0


@dataclass(slots=True)
class Issue:
    project: str
    rev: str
    binder: str
    pages: int
    sha: str
    ts: str
    actor: str


@dataclass(slots=True)
class Project:
    id: str
    name: str
    client: str
    created: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    archived: bool = False
    revisions: list[Revision] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)

    @property
    def latest(self) -> str:
        return self.revisions[-1].rev if self.revisions else ""

    def status(self, check: str | None, blocking: list[str]) -> Status:
        if self.archived:
            return Status.ARCHIVED
        if self.issues:
            return Status.ISSUED
        if blocking:
            if any("CLEARED" not in b and "stale" not in b for b in blocking):
                return Status.IN_REVIEW
            return Status.IN_REVIEW
        if check == "PASS":
            return Status.CLEARED
        if check == "FAIL":
            return Status.FAILED
        if check == "WARN":
            return Status.CHECKED
        return Status.DRAFT

    def row(self, check: str | None, blocking: list[str], steel_kg: float) -> dict:
        return {
            "id": self.id, "name": self.name, "client": self.client,
            "latest": self.latest, "revs": len(self.revisions),
            "sheets": self.revisions[-1].sheets if self.revisions else 0,
            "steel_kg": round(steel_kg, 1),
            "status": self.status(check, blocking).label,
            "tone": self.status(check, blocking).tone,
            "issues": len(self.issues),
            "last_issue": self.issues[-1].ts if self.issues else "",
        }


@dataclass(slots=True)
class Portfolio:
    rows: list[dict] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for r in self.rows:
            out[r["status"]] = out.get(r["status"], 0) + 1
        return out

    def steel_total(self) -> float:
        return sum(r["steel_kg"] for r in self.rows if r["status"] != "ARCHIVED")