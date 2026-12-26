"""Smoke test for the PEB + footing Design Envelope runner."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "scripts" / "run_peb_footing_envelope.py"
SAMPLE = ROOT / "peb" / "samples" / "s01_warehouse.json"


def test_envelope_runner_smoke(tmp_path):
    out = tmp_path / "envelope"
    proc = subprocess.run(
        [
            sys.executable,
            str(RUNNER),
            "--input",
            str(SAMPLE),
            "--out",
            str(out),
            "--html",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, proc.stderr
    md = out / "DESIGN_ENVELOPE.md"
    html = out / "DESIGN_ENVELOPE.html"
    assert md.exists()
    assert html.exists()
    text = md.read_text(encoding="utf-8")
    assert "Design Envelope" in text
    assert "s01_warehouse" in text
    assert "SCREENING-ONLY" in text
    assert "Pad schedule" in text
    assert "Open Engineering Holds" in text
    assert "NOT FOR CONSTRUCTION" in text
