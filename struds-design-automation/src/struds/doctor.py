"""Preflight. Every check states what it needs and how to fix it."""
from __future__ import annotations

import importlib
import os
import shutil
import sqlite3
import sys
from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path

from struds import parser


class Level(IntEnum):
    OK = 0
    WARN = 1
    FAIL = 2


@dataclass(slots=True)
class Check:
    id: str
    level: Level
    title: str
    detail: str = ""
    fix: str = ""


REQUIRED = ["lark", "ezdxf", "matplotlib", "numpy", "scipy", "pymupdf", "fastapi"]


def _python() -> Check:
    v = sys.version_info
    if v < (3, 11):
        return Check("PY", Level.FAIL, f"Python {v.major}.{v.minor}",
                     "3.11 or newer required", "install python.org 3.11+")
    return Check("PY", Level.OK, f"Python {v.major}.{v.minor}.{v.micro}")


def _deps() -> list[Check]:
    out = []
    for mod in REQUIRED:
        try:
            importlib.import_module(mod)
            out.append(Check(f"DEP:{mod}", Level.OK, mod))
        except ImportError as e:
            out.append(Check(f"DEP:{mod}", Level.FAIL, mod, str(e), "pip install -e ."))
    return out


def _ghostscript() -> Check:
    p = shutil.which("gswin64c") or shutil.which("gs")
    if not p:
        return Check("GS", Level.WARN, "ghostscript", "PDF/A disabled",
                     "install ghostscript, or build with --pdfa off")
    return Check("GS", Level.OK, "ghostscript", p)


def _fonts() -> Check:
    from matplotlib import font_manager
    try:
        path = font_manager.findfont("DejaVu Sans", fallback_to_default=False)
    except Exception:
        return Check("FONT", Level.FAIL, "DejaVu Sans", "not found", "reinstall matplotlib")
    return Check("FONT", Level.OK, "DejaVu Sans", path)


def _grammar() -> Check:
    try:
        parser.parse("SLAB S1 type=2WAY span=4200x3600 thick=125 grade=M25 "
                     "steel=Fe500 support=B1 load=DL1.5,LL3.0\n")
    except Exception as e:  # noqa: BLE001
        return Check("GRAMMAR", Level.FAIL, "grammar", str(e), "restore instruction.lark")
    return Check("GRAMMAR", Level.OK, "grammar parses")


def _writable() -> list[Check]:
    out = []
    for d in (Path("out"), Path(".struds")):
        try:
            d.mkdir(parents=True, exist_ok=True)
            probe = d / ".probe"
            probe.write_text("x")
            probe.unlink()
            out.append(Check(f"WRITE:{d}", Level.OK, f"writable {d}"))
        except OSError as e:
            out.append(Check(f"WRITE:{d}", Level.FAIL, f"writable {d}", str(e),
                             "check permissions / OneDrive lock"))
    return out


def _db() -> Check:
    db = Path("struds.db")
    if not db.exists():
        return Check("DB", Level.OK, "database", "will be created")
    try:
        con = sqlite3.connect(db)
        r = con.execute("PRAGMA integrity_check").fetchone()[0]
        con.close()
        if r != "ok":
            return Check("DB", Level.FAIL, "database", r, "restore from backup")
    except sqlite3.Error as e:
        return Check("DB", Level.FAIL, "database", str(e), "restore from backup")
    return Check("DB", Level.OK, "database integrity ok")


def _disk() -> Check:
    free = shutil.disk_usage(Path(".")).free / 1e9
    if free < 1.0:
        return Check("DISK", Level.WARN, "disk", f"{free:.1f} GB free", "free space")
    return Check("DISK", Level.OK, "disk", f"{free:.0f} GB free")


def _platform() -> Check:
    if os.name != "nt":
        return Check("OS", Level.WARN, "platform", os.name, "Windows is the supported target")
    return Check("OS", Level.OK, "platform", "windows")


def run() -> list[Check]:
    checks = [_platform(), _python(), *_deps(), _ghostscript(), _fonts(),
              _grammar(), *_writable(), _db(), _disk()]
    return sorted(checks, key=lambda c: (-c.level, c.id))


def report(checks: list[Check]) -> str:
    lines = []
    for c in checks:
        mark = {Level.OK: "ok  ", Level.WARN: "warn", Level.FAIL: "FAIL"}[c.level]
        line = f"{mark} {c.id:14} {c.title}"
        if c.detail:
            line += f"  — {c.detail}"
        if c.fix:
            line += f"\n{'':19}fix: {c.fix}"
        lines.append(line)
    return "\n".join(lines)


def worst(checks: list[Check]) -> Level:
    return max((c.level for c in checks), default=Level.OK)