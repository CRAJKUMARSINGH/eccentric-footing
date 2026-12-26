"""Shared plumbing for the structural gates. No gate logic lives here.

Every ``tools/gate_*.py`` module imports ``ROOT``, ``ok`` / ``fail`` /
``report`` and ``write_json`` from here so exit codes and output shape stay
identical across gates.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def fail(msg: str) -> int:
    print(f"FAIL  {msg}", file=sys.stderr)
    return 1


def ok(msg: str) -> int:
    print(f"ok    {msg}")
    return 0


def report(problems: list[str], label: str) -> int:
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    return fail(f"{label}: {len(problems)} problem(s)") if problems else ok(label)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")
