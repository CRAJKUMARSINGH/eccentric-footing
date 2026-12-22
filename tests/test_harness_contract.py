"""The harness contract: what a default run includes, and what it must not.

Runs real subprocess collections rather than calling internals, so a change
to conftest that quietly re-skips the desktop lane fails here.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SELF = "tests/test_harness_contract.py"


def collect(*args, exe=None):
    env = dict(os.environ)
    env.pop("STRUDS_EXE", None)
    if exe is not None:
        env["STRUDS_EXE"] = exe
    # No ``-q`` (and clear addopts): under pytest 9 quiet collect prints
    # ``path: count``, not node ids, so the substring assertions never match.
    return subprocess.run([sys.executable, "-m", "pytest", SELF, "-o", "addopts=",
                           "--collect-only", "-p", "no:cacheprovider", *args],
                          cwd=ROOT, capture_output=True, text=True, env=env)


def cfg():
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


@pytest.mark.harness
def test_desktop_and_slow_lanes_are_deselected_by_default():
    proc = collect()
    assert "test_probe_struds" not in proc.stdout
    assert "test_probe_slow" not in proc.stdout
    assert "test_probe_plain" in proc.stdout


@pytest.mark.harness
def test_slow_lane_opts_in():
    assert "test_probe_slow" in collect("--slow").stdout


@pytest.mark.harness
def test_desktop_lane_opts_in_when_the_exe_exists():
    # Pass any existing file as the "exe" so the existence check passes.
    proc = collect("--live-struds", exe=str(ROOT / "pyproject.toml"))
    assert "test_probe_struds" in proc.stdout


@pytest.mark.harness
def test_desktop_lane_fails_loudly_without_the_exe():
    proc = collect("--live-struds", exe=str(ROOT / "does-not-exist.exe"))
    assert proc.returncode == 5
    assert "strudwin.exe not found" in proc.stdout + proc.stderr


@pytest.mark.harness
def test_xfail_strict_is_on():
    assert cfg()["tool"]["pytest"]["ini_options"].get("xfail_strict") is True


@pytest.mark.harness
def test_pyparsing_deprecation_is_filtered_at_source():
    filters = " ".join(cfg()["tool"]["pytest"]["ini_options"]["filterwarnings"])
    assert "pyparsing" in filters


@pytest.mark.harness
def test_known_red_gates_are_strict():
    assert "strict=False" not in (ROOT / "tests/test_strap_gates.py").read_text(encoding="utf-8")


# -- probes: collected only via the subprocess above -------------------------

def test_probe_plain():
    assert True


@pytest.mark.slow
def test_probe_slow():
    assert True


@pytest.mark.struds
def test_probe_struds():
    assert True
