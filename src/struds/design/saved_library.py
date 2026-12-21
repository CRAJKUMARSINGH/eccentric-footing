"""
Saved-design library — stores completed element designs keyed by
(project, mark, rev) so they can be retrieved, compared, and re-used
across runs without re-computing.

Storage: SQLite WAL, same DB as the txn log.
Schema:  saved_design  — columns below.

Usage:
    lib = Library(db_path)
    lib.save(project, rev, mark, kind, payload)   # payload = dict
    rec = lib.fetch(project, rev, mark)
    lib.list_project(project)
    lib.diff(project, mark, rev_a, rev_b)         # returns changed keys
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS saved_design (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    project     TEXT    NOT NULL,
    rev         TEXT    NOT NULL,
    mark        TEXT    NOT NULL,
    kind        TEXT    NOT NULL,
    payload     TEXT    NOT NULL,  -- JSON
    saved_at    TEXT    NOT NULL,
    UNIQUE(project, rev, mark)
);
CREATE INDEX IF NOT EXISTS idx_sd_project ON saved_design(project);
CREATE INDEX IF NOT EXISTS idx_sd_mark    ON saved_design(project, mark);
"""


@dataclass(slots=True)
class DesignRecord:
    project: str
    rev: str
    mark: str
    kind: str
    payload: dict[str, Any]
    saved_at: str


class Library:
    """Thread-safe (WAL mode) saved-design library backed by SQLite."""

    def __init__(self, db_path: str | Path = "struds.db") -> None:
        self._path = str(db_path)
        self._init()

    # ── internal ─────────────────────────────────────────────────────────────
    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self) -> None:
        with self._connect() as conn:
            conn.executescript(_SCHEMA)

    # ── public API ────────────────────────────────────────────────────────────
    def save(self, project: str, rev: str, mark: str,
             kind: str, payload: dict[str, Any]) -> int:
        """Insert or replace a design record. Returns row id."""
        ts = datetime.utcnow().isoformat(timespec="seconds")
        with self._connect() as conn:
            cur = conn.execute(
                """INSERT INTO saved_design(project,rev,mark,kind,payload,saved_at)
                   VALUES(?,?,?,?,?,?)
                   ON CONFLICT(project,rev,mark) DO UPDATE SET
                       kind=excluded.kind, payload=excluded.payload,
                       saved_at=excluded.saved_at""",
                (project, rev, mark, kind, json.dumps(payload), ts),
            )
            return cur.lastrowid  # type: ignore[return-value]

    def fetch(self, project: str, rev: str, mark: str) -> DesignRecord | None:
        """Return one record or None."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM saved_design WHERE project=? AND rev=? AND mark=?",
                (project, rev, mark),
            ).fetchone()
        if row is None:
            return None
        return DesignRecord(row["project"], row["rev"], row["mark"],
                            row["kind"], json.loads(row["payload"]), row["saved_at"])

    def list_project(self, project: str) -> list[DesignRecord]:
        """All records for a project (all revisions)."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM saved_design WHERE project=? ORDER BY rev,mark",
                (project,),
            ).fetchall()
        return [DesignRecord(r["project"], r["rev"], r["mark"],
                             r["kind"], json.loads(r["payload"]), r["saved_at"])
                for r in rows]

    def diff(self, project: str, mark: str, rev_a: str, rev_b: str
             ) -> dict[str, tuple[Any, Any]]:
        """
        Return keys where payload differs between rev_a and rev_b.
        Result: {key: (value_in_a, value_in_b)}.  Missing key in one rev
        appears as (value, None) or (None, value).
        """
        a = self.fetch(project, rev_a, mark)
        b = self.fetch(project, rev_b, mark)
        pa: dict = a.payload if a else {}
        pb: dict = b.payload if b else {}
        all_keys = set(pa) | set(pb)
        return {k: (pa.get(k), pb.get(k))
                for k in all_keys if pa.get(k) != pb.get(k)}

    def delete(self, project: str, rev: str, mark: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM saved_design WHERE project=? AND rev=? AND mark=?",
                (project, rev, mark),
            )
            return cur.rowcount > 0
