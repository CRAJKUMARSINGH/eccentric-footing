"""Proof for Patch 002 P2: abort() bridges evidence into the receipt.

Drives abort() with a FakeDriver and asserts the receipt carries a
diagnostics_bundle path and (when a screenshot is capturable) a non-empty
screenshot file.  On headless sessions the screenshot correctly fails to
capture — the test skips that assertion rather than lying about it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pipeline as pl
import pipeline_state as ps
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from fakes.fake_solver import FakeDriver, FakeSession  # noqa: E402


# The diagnostics bundle is built from the live window tree (win32gui), so the
# bridge can only be proven on Windows; it runs on the Windows CI leg.
@pytest.mark.skipif(sys.platform != "win32",
                    reason="diagnostics bundle needs the Windows window tree")
def test_abort_captures_evidence(tmp_path, monkeypatch):
    run_dir = tmp_path
    state = ps.State(run_id=pl.new_run_id(), input_hash="x" * 16, solver={})
    driver = FakeDriver()
    session = FakeSession()
    code = pl.abort(run_dir, state, "MODEL_BUILD", pl.Code.DIALOG_HANG,
                    "test abort", driver=driver, session=session)
    assert code == int(pl.Code.DIALOG_HANG)

    receipt = json.loads((run_dir / "receipt.json").read_text(encoding="utf-8"))
    ev = receipt["evidence"]
    assert ev.get("diagnostics_bundle"), "diagnostics_bundle missing from evidence"
    shots = ev.get("screenshots") or []
    if shots:
        shot = Path(shots[0])
        assert shot.is_file() and shot.stat().st_size > 0
    else:
        pytest.skip("headless session — pyautogui could not capture a screenshot; "
                    "run on the STRUDS desktop for the screenshot assertion")
