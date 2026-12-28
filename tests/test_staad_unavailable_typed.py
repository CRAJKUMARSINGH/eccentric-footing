"""Proof for Patch 002 P8: a missing STAAD report is a typed exit, not a traceback."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


def test_assess_missing_report_is_typed(tmp_path):
    src = tmp_path / "no_report_here"
    src.mkdir()
    out = tmp_path / "out"
    r = subprocess.run(
        [sys.executable, "staad_assess.py", str(src), "-o", str(out)],
        capture_output=True, text=True, cwd=str(Path(__file__).resolve().parents[1]))
    assert r.returncode == 10, r.stderr
    receipt_path = out / "staad_unavailable.receipt.json"
    assert receipt_path.is_file(), "SOLVER_UNAVAILABLE receipt was not written"
    payload = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert payload["code"] == 10
    assert payload["code_name"] == "SOLVER_UNAVAILABLE"
