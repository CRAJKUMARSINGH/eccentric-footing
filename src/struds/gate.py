"""Issue gate. A binder will not build without a fresh passing check and a cleared review."""
from __future__ import annotations

import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


class GateError(Exception):
    pass


@dataclass(slots=True)
class GateRow:
    project: str
    rev: str
    input_hash: str
    verdict: str
    report: str
    ts: str


class Gate:
    def __init__(self, db: Path) -> None:
        self.db = db
        self.db.parent.mkdir(parents=True, exist_ok=True)
        with self._c() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS check_run(
                project TEXT, rev TEXT, input_hash TEXT, verdict TEXT, report TEXT, ts TEXT,
                PRIMARY KEY(project, rev, input_hash))""")
            c.execute("""CREATE TABLE IF NOT EXISTS review(
                project TEXT, rev TEXT, required TEXT, status TEXT, ts TEXT,
                PRIMARY KEY(project, rev, required))""")

    @contextmanager
    def _c(self):
        with closing(sqlite3.connect(self.db)) as connection, connection:
            yield connection

    def record_check(self, project: str, rev: str, rep) -> str:
        v = rep.verdict()
        with self._c() as c:
            c.execute("INSERT OR REPLACE INTO check_run VALUES (?,?,?,?,?,?)",
                      (project, rev, rep.input_hash, v, "", datetime.now(timezone.utc).isoformat()))
        return v

    def set_review(self, project: str, rev: str, required: str, status: str) -> None:
        with self._c() as c:
            c.execute("INSERT OR REPLACE INTO review VALUES (?,?,?,?,?)",
                      (project, rev, required, status, datetime.now(timezone.utc).isoformat()))

    def require(self, project: str, rev: str, current_hash: str) -> None:
        with self._c() as c:
            row = c.execute(
                "SELECT verdict, input_hash FROM check_run WHERE project=? AND rev=? "
                "ORDER BY ts DESC LIMIT 1", (project, rev)).fetchone()
        if not row:
            raise GateError(f"no check run for {project} {rev} — run @CHECK RUN first")
        verdict, h = row
        if h != current_hash:
            raise GateError(f"check is stale for {project} {rev} — design changed since check")
        if verdict == "FAIL":
            raise GateError(f"check FAILED for {project} {rev} — clear errors first")
        with self._c() as c:
            held = c.execute(
                "SELECT required FROM review WHERE project=? AND rev=? AND status='HOLD'",
                (project, rev)).fetchall()
        if held:
            raise GateError(f"review gate HOLD by {[r[0] for r in held]}")

    def status(self, project: str, rev: str) -> dict:
        with self._c() as c:
            check = c.execute(
                "SELECT verdict, ts FROM check_run WHERE project=? AND rev=? "
                "ORDER BY ts DESC LIMIT 1", (project, rev)).fetchone()
            reviews = c.execute(
                "SELECT required, status FROM review WHERE project=? AND rev=?",
                (project, rev)).fetchall()
        return {"check": check[0] if check else None,
                "checked_at": check[1] if check else None,
                "reviews": dict(reviews)}