"""Gate-level tests for the API snapshot tooling."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "docs" / "audit" / "api_snapshot.json"

EXPECTED_SYMBOLS = {
    "DesignRequest", "DesignResult", "ColumnStub", "Loads",
    "Soil", "Material", "Constraints", "PressureResult", "ShearResult",
    "Reinforcement", "ContactStatus", "design", "check", "bearing_pressure",
    "eccentricity", "kern_ok", "from_qty",
}


def test_snapshot_file_exists_and_lists_the_surface():
    assert SNAPSHOT.is_file(), "run python -m tools.gate_api --update"
    data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    assert data["version"] == [1, 0]
    assert EXPECTED_SYMBOLS <= set(data["symbols"])


def test_gate_api_check_exits_zero():
    proc = subprocess.run([sys.executable, "-m", "tools.gate_api", "--check"],
                          cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_gate_units_check_exits_zero():
    proc = subprocess.run([sys.executable, "-m", "tools.gate_units", "--check"],
                          cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_gen_api_doc_is_current():
    proc = subprocess.run([sys.executable, "-m", "tools.gen_api_doc", "--check"],
                          cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
