"""Persistence and audit trail for reviews. Every transition is logged."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from struds.review.model import Engineer, Request, ReviewError, State


class Store:
    def __init__(self, db: Path) -> None:
        self.db = db
        db.parent.mkdir(parents=True, exist_ok=True)
        with self._c() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS engineer(
                id TEXT PRIMARY KEY, name TEXT, licence TEXT, discipline TEXT, token_hash TEXT)""")
            c.execute("""CREATE TABLE IF NOT EXISTS request(
                project TEXT, rev TEXT, discipline TEXT, input_hash TEXT, state TEXT,
                engineer TEXT, note TEXT, opened TEXT, closed TEXT,
                PRIMARY KEY(project, rev, discipline))""")
            c.execute("""CREATE TABLE IF NOT EXISTS audit(
                ts TEXT, project TEXT, rev TEXT, discipline TEXT,
                from_state TEXT, to_state TEXT, actor TEXT, note TEXT)""")

    def _c(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db)

    # ---------- engineers ----------
    def add_engineer(self, e: Engineer) -> None:
        with self._c() as c:
            c.execute("INSERT OR REPLACE INTO engineer VALUES (?,?,?,?,?)",
                      (e.id, e.name, e.licence, e.discipline, e.token_hash))

    def engineer(self, eid: str) -> Engineer | None:
        with self._c() as c:
            r = c.execute("SELECT * FROM engineer WHERE id=?", (eid,)).fetchone()
        return Engineer(*r) if r else None

    # ---------- requests ----------
    def open(self, req: Request) -> None:
        with self._c() as c:
            c.execute("INSERT OR REPLACE INTO request VALUES (?,?,?,?,?,?,?,?,?)",
                      (req.project, req.rev, req.discipline, req.input_hash,
                       req.state.value, req.engineer, req.note, req.opened, req.closed))

    def get(self, project: str, rev: str, discipline: str) -> Request | None:
        with self._c() as c:
            r = c.execute("SELECT * FROM request WHERE project=? AND rev=? AND discipline=?",
                          (project, rev, discipline)).fetchone()
        if not r:
            return None
        return Request(r[0], r[1], r[2], r[3], State(r[4]), r[5], r[6], r[7], r[8])

    def act(self, project: str, rev: str, discipline: str, to: State,
            eng: Engineer | None, token: str = "", note: str = "") -> Request:
        req = self.get(project, rev, discipline)
        if req is None:
            raise ReviewError("no review request")
        before = req.state
        req.transition(to, eng, token)
        req.note = note or req.note
        with self._c() as c:
            c.execute("UPDATE request SET state=?, engineer=?, note=?, opened=?, closed=? "
                      "WHERE project=? AND rev=? AND discipline=?",
                      (req.state.value, req.engineer, req.note, req.opened, req.closed,
                       project, rev, discipline))
            c.execute("INSERT INTO audit VALUES (?,?,?,?,?,?,?,?)",
                      (datetime.now(timezone.utc).isoformat(), project, rev, discipline,
                       before.value, to.value, eng.id if eng else "", note))
        return req

    def blocking(self, project: str, rev: str, input_hash: str) -> list[str]:
        with self._c() as c:
            rows = c.execute(
                "SELECT discipline, state, input_hash FROM request WHERE project=? AND rev=?",
                (project, rev)).fetchall()
        out = []
        for disc, state, h in rows:
            if state != State.CLEARED.value:
                out.append(f"{disc}: {state}")
            elif h != input_hash:
                out.append(f"{disc}: cleared on stale hash")
        return out

    def audit(self, project: str, rev: str) -> list[tuple]:
        with self._c() as c:
            return c.execute(
                "SELECT ts, discipline, from_state, to_state, actor, note FROM audit "
                "WHERE project=? AND rev=? ORDER BY ts", (project, rev)).fetchall()