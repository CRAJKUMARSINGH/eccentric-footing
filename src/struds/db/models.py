"""
SQLite WAL model stubs — Week 1 foundation.
Full alembic migrations to follow in later weeks.
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent.parent.parent / "struds.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS project (
    id TEXT PRIMARY KEY, name TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS txn (
    id TEXT PRIMARY KEY, project_id TEXT, applied_at TEXT,
    lines TEXT, reverse_lines TEXT
);
CREATE TABLE IF NOT EXISTS element (
    mark TEXT NOT NULL, project_id TEXT NOT NULL, kind TEXT,
    rev_created TEXT, rev_deleted TEXT, group_id TEXT, txid TEXT,
    data TEXT,
    PRIMARY KEY(mark, project_id)
);
CREATE TABLE IF NOT EXISTS sheet (
    id TEXT PRIMARY KEY, project_id TEXT, sheet_type TEXT,
    scope TEXT, include_in TEXT, rev TEXT
);
"""

def get_conn(path=None):
    p = path or DB_PATH
    conn = sqlite3.connect(str(p))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    return conn
