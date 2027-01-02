"""Proof for Patch 002 P7: a FailSafeException becomes a typed INTERNAL abort."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pipeline as pl
import pipeline_state as ps
import pytest

# PyAutoGUI is a Windows-desktop dependency (the "desktop" extra). Where it is
# not installed, or cannot import for lack of a display, this proof cannot run.
pyautogui = pytest.importorskip(
    "pyautogui", reason="PyAutoGUI (desktop extra) is not available here",
    exc_type=ImportError)

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from fakes.fake_solver import FakeDriver, FakeSession  # noqa: E402


def test_failsafe_is_typed(tmp_path, monkeypatch):
    run_dir = tmp_path
    state = ps.State(run_id=pl.new_run_id(), input_hash="x" * 16, solver={},
                     phase_index=ps.PHASES.index("MODEL_BUILD"))

    def explode(*a, **k):
        raise pyautogui.FailSafeException()

    monkeypatch.setattr(pl, "RUNNERS", {"MODEL_BUILD": explode})
    # Avoid driver.launch doing real work; FakeDriver.launch returns a session.
    driver = FakeDriver()
    exe = Path("strudwin.exe")

    code = pl.run(run_dir, state, driver, exe)
    assert code == int(pl.Code.INTERNAL)

    receipt = json.loads((run_dir / "receipt.json").read_text(encoding="utf-8"))
    assert receipt["code"] == int(pl.Code.INTERNAL)
    assert "failsafe" in receipt["message"].lower()
