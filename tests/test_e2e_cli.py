"""End-to-end through the console script: parse, then check, on the real fixture.

Deliberately not a binder build. `binder/` and `pipeline.py` are packaged-only,
so a root e2e that built PDFs would be testing the frozen layer by proxy.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "rajat_villa.txt"


def _env():
    """Canonical `struds` first on PYTHONPATH — the packaged install shadows it."""
    env = dict(os.environ)
    src = str(ROOT / "src")
    env["PYTHONPATH"] = src + os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else src
    return env


def _run(*args):
    return subprocess.run([sys.executable, "-m", "struds.cli", *args],
                          cwd=ROOT, capture_output=True, text=True, check=False,
                          env=_env())


@pytest.mark.e2e
@pytest.mark.slow
def test_parse_then_check_the_rajat_fixture():
    parsed = _run("parse", str(FIXTURE))
    assert parsed.returncode == 0, parsed.stderr
    # rajat_villa.txt now validates clean: the slab thick was raised to 140 mm
    # (span/thick 30.0, IS 456 Cl 23.2.1) so the fixture no longer trips
    # E_SPAN_RATIO; check both fixtures directly.
    checked = _run("check", str(FIXTURE))
    assert checked.returncode == 0, checked.stderr
    assert "0 error" in checked.stdout
    checked_valid = _run("check", str(FIXTURE.parent / "sample_valid.txt"))
    assert checked_valid.returncode == 0, checked_valid.stderr
    assert "0 error" in checked_valid.stdout


@pytest.mark.e2e
@pytest.mark.slow
def test_check_passes_the_valid_fixture():
    """`sample_valid.txt` is named for the parser; pin the rule verdict too."""
    result = _run("check", str(FIXTURE.parent / "sample_valid.txt"))
    assert result.returncode == 0, result.stderr
    assert "0 error" in result.stdout


@pytest.mark.e2e
@pytest.mark.slow
def test_check_rejects_a_broken_copy(tmp_path):
    """The other direction: one bad token must exit non-zero."""
    broken = tmp_path / "broken.txt"
    broken.write_text(
        (FIXTURE.parent / "sample_valid.txt").read_text().replace("size=230x300", "size="),
        encoding="utf-8")
    assert _run("check", str(broken)).returncode != 0
