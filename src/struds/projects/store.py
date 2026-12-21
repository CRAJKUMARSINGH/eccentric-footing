"""Project persistence and portfolio assembly."""
from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from struds.gate import Gate
from struds.projects.model import Issue, Portfolio, Project, Revision
from struds.review.store import Store


class ProjectError(Exception):
    pass


class Projects:
    def __init__(self, db: Path) -> None:
        self.db = db
        self.gate = Gate(db)
        self.reviews = Store(db)
        with self._c() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS project(
                id TEXT PRIMARY KEY, name TEXT, client TEXT, created TEXT, archived INT)""")
            c.execute("""CREATE TABLE IF NOT EXISTS revision(
                project TEXT, rev TEXT, created TEXT, sheets INT, PRIMARY KEY(project, rev))""")
            c.execute("""CREATE TABLE IF NOT EXISTS issue(
                project TEXT, rev TEXT, binder TEXT, pages INT, sha TEXT, ts TEXT, actor TEXT,
                PRIMARY KEY(project, rev, binder))""")

    def _c(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db)

    def add(self, p: Project) -> None:
        if not p.id.startswith("P-"):
            raise ProjectError("project id must start with P-")
        with self._c() as c:
            c.execute("INSERT OR REPLACE INTO project VALUES (?,?,?,?,?)",
                      (p.id, p.name, p.client, p.created, int(p.archived)))

    def add_revision(self, project: str, rev: str, sheets: int) -> None:
        with self._c() as c:
            c.execute("INSERT OR REPLACE INTO revision VALUES (?,?,?,?)",
                      (project, rev, __import__("datetime").datetime.now().isoformat(), sheets))

    def record_issue(self, i: Issue) -> None:
        with self._c() as c:
            c.execute("INSERT OR REPLACE INTO issue VALUES (?,?,?,?,?,?,?)",
                      (i.project, i.rev, i.binder, i.pages, i.sha, i.ts, i.actor))

    def archive(self, project: str) -> None:
        with self._c() as c:
            c.execute("UPDATE project SET archived=1 WHERE id=?", (project,))

    def load(self, project: str) -> Project | None:
        with self._c() as c:
            r = c.execute("SELECT * FROM project WHERE id=?", (project,)).fetchone()
            if not r:
                return None
            p = Project(r[0], r[1], r[2], r[3], bool(r[4]))
            p.revisions = [Revision(*x) for x in c.execute(
                "SELECT project, rev, created, sheets FROM revision WHERE project=? ORDER BY rev",
                (project,))]
            p.issues = [Issue(*x) for x in c.execute(
                "SELECT project, rev, binder, pages, sha, ts, actor FROM issue "
                "WHERE project=? ORDER BY ts", (project,))]
        return p

    def portfolio(self, steel_of=None) -> Portfolio:
        with self._c() as c:
            ids = [r[0] for r in c.execute("SELECT id FROM project ORDER BY created DESC")]
        rows = []
        for pid in ids:
            p = self.load(pid)
            if p is None:
                continue
            st = self.gate.status(pid, p.latest) if p.latest else {}
            blocking = self.reviews.blocking(pid, p.latest, "") if p.latest else []
            rows.append(p.row(st.get("check"), blocking, steel_of(pid) if steel_of else 0.0))
        return Portfolio(rows=rows)

    def sha(self, path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()