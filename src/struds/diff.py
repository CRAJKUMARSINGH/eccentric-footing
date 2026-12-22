"""Semantic diff. Field-level, revision-aware, never touches the live table."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from enum import StrEnum

from struds.draw.dispatch import RENDER
from struds.ir import Beam, Column, Footing, Slab

SHAPE_FIELDS = {
    Column: ("b", "d", "grade", "steel", "level_from", "level_to", "grid"),
    Beam: ("b", "d", "grade", "steel", "grid_from", "grid_to", "load_udl", "support"),
    Slab: ("way", "span_a", "span_b", "thick", "grade", "steel", "support", "dl", "ll"),
    Footing: ("l", "w", "depth", "grade", "steel", "under", "sbc"),
}
BREAKING = {"b", "d", "grade", "thick", "size", "l", "w", "depth", "level_to"}


class Status(StrEnum):
    ADD = "ADD"
    REMOVE = "REMOVE"
    CHANGE = "CHANGE"
    SAME = "SAME"


@dataclass(slots=True)
class FieldDelta:
    name: str
    before: str
    after: str

    @property
    def breaking(self) -> bool:
        return self.name in BREAKING


@dataclass(slots=True)
class Delta:
    mark: str
    kind: str
    status: Status
    fields: list[FieldDelta] = field(default_factory=list)

    @property
    def breaking(self) -> bool:
        return self.status is Status.REMOVE or (
            self.status is Status.CHANGE and any(f.breaking for f in self.fields))


@dataclass(slots=True)
class Report:
    project: str
    from_rev: str
    to_rev: str
    deltas: list[Delta] = field(default_factory=list)

    @property
    def added(self) -> list[Delta]:
        return [d for d in self.deltas if d.status is Status.ADD]

    @property
    def removed(self) -> list[Delta]:
        return [d for d in self.deltas if d.status is Status.REMOVE]

    @property
    def changed(self) -> list[Delta]:
        return [d for d in self.deltas if d.status is Status.CHANGE]

    @property
    def breaking(self) -> list[Delta]:
        return [d for d in self.deltas if d.breaking]

    @property
    def empty(self) -> bool:
        return not self.deltas

    def sheets_affected(self) -> dict[str, int]:
        kinds = {d.kind for d in self.deltas}
        out: dict[str, int] = {}
        for stype in RENDER:
            stem = ("COL" if "COL" in stype else "BEAM" if "BEA" in stype
                    else "SLAB" if "SLB" in stype else "FOOT" if "FTG" in stype else "")
            if not stem:
                continue
            if stem in kinds:
                out[stype] = len([d for d in self.deltas if d.kind == stem])
        return out

    def render(self) -> str:
        if self.empty:
            return f"no change between {self.from_rev} and {self.to_rev}"
        lines = [f"DIFF {self.project} {self.from_rev} -> {self.to_rev}",
                 f"+{len(self.added)} -{len(self.removed)} ~{len(self.changed)} "
                 f"(!{len(self.breaking)} breaking)", "-" * 74]
        for d in sorted(self.deltas, key=lambda x: (x.status.value, x.mark)):
            sign = {"ADD": "+", "REMOVE": "-", "CHANGE": "~", "SAME": " "}[d.status.value]
            head = f"{sign} {d.kind:7} {d.mark}"
            if d.breaking:
                head += "  BREAKING"
            lines.append(head)
            for f in d.fields:
                lines.append(f"    {f.name:12} {f.before}  ->  {f.after}")
        aff = self.sheets_affected()
        if aff:
            lines.append("-" * 74)
            lines.append("sheets affected: "
                         + ", ".join(f"{k} x{v}" for k, v in sorted(aff.items())))
        return "\n".join(lines)


def _fmt(v) -> str:
    if isinstance(v, list):
        return ",".join(str(x) for x in v)
    if isinstance(v, int) and abs(v) >= 1000:
        return str(v)
    return str(v)


def _level(v: int) -> str:
    return f"{'+' if v >= 0 else '-'}{abs(v) // 1000}.{abs(v) % 1000:03d}"


def load(con: sqlite3.Connection, project: str, rev: str) -> dict[str, tuple[str, dict]]:
    """Latest state per mark at or before `rev`."""
    rows = con.execute(
        "SELECT mark, kind, data FROM element_history WHERE project=? AND rev<=? "
        "ORDER BY seq", (project, rev)).fetchall()
    out: dict[str, tuple[str, dict]] = {}
    for mark, kind, data in rows:
        out[mark] = (kind, json.loads(data))
    return out


def _shape(kind: str) -> tuple[str, ...]:
    return next((v for k, v in SHAPE_FIELDS.items() if k.__name__ == kind), ())


def compute(current: dict[str, tuple[str, dict]],
            proposed: list) -> Report:
    rep = Report(project="", from_rev="", to_rev="")
    seen: set[str] = set()

    for node in proposed:
        kind = type(node).__name__
        if kind not in ("Column", "Beam", "Slab", "Footing"):
            continue
        seen.add(node.mark)
        before = current.get(node.mark)
        after = {k: getattr(node, k, None) for k in _shape(kind)}

        if before is None:
            rep.deltas.append(Delta(node.mark, _short(kind), Status.ADD,
                                    [FieldDelta(k, "-", _fmt(v)) for k, v in after.items()]))
            continue
        if before[0] != kind:
            rep.deltas.append(Delta(node.mark, _short(kind), Status.CHANGE,
                                    [FieldDelta("kind", before[0], kind)]))
            continue

        fields = []
        for k in _shape(kind):
            b, a = before[1].get(k), after[k]
            if b != a:
                fields.append(FieldDelta(k, _fmt(b), _fmt(a)))
        if fields:
            rep.deltas.append(Delta(node.mark, _short(kind), Status.CHANGE, fields))

    for mark, (kind, data) in current.items():
        if mark not in seen:
            rep.deltas.append(Delta(mark, _short(kind), Status.REMOVE,
                                    [FieldDelta(k, _fmt(v), "-") for k, v in data.items()]))
    return rep


def _short(kind: str) -> str:
    return {"Column": "COL", "Beam": "BEAM", "Slab": "SLAB", "Footing": "FOOT"}[kind]


def against_file(con: sqlite3.Connection, project: str, rev: str, nodes: list) -> Report:
    rep = compute(load(con, project, rev), nodes)
    rep.project, rep.from_rev, rep.to_rev = project, rev, f"{rev}+"
    return rep


def between_revs(con: sqlite3.Connection, project: str, a: str, b: str) -> Report:
    rep = compute(load(con, project, a), [])
    base = load(con, project, a)
    target = load(con, project, b)
    rep = Report(project=project, from_rev=a, to_rev=b)
    for mark in sorted(set(base) | set(target)):
        kb, db = base.get(mark, (None, {}))
        kt, dt = target.get(mark, (None, {}))
        if kb and not kt:
            rep.deltas.append(Delta(mark, _short(kb), Status.REMOVE,
                                    [FieldDelta(k, _fmt(v), "-") for k, v in db.items()]))
        elif kt and not kb:
            rep.deltas.append(Delta(mark, _short(kt), Status.ADD,
                                    [FieldDelta(k, "-", _fmt(v)) for k, v in dt.items()]))
        elif kb != kt:
            rep.deltas.append(Delta(mark, _short(kt), Status.CHANGE,
                                    [FieldDelta("kind", kb, kt)]))
        else:
            fields = [FieldDelta(k, _fmt(db[k]), _fmt(dt[k]))
                      for k in _shape(kt) if db.get(k) != dt.get(k)]
            if fields:
                rep.deltas.append(Delta(mark, _short(kt), Status.CHANGE, fields))
    return rep