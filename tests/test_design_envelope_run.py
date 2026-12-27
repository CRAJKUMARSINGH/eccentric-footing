"""The seam. Every stage alone has passed; this is where units meet."""
from __future__ import annotations

import json

import pytest

from tools import design_envelope_run as r


@pytest.mark.slow
def test_a_full_run_produces_every_stage_and_a_receipt(tmp_path):
    trail = r.run("s01", tmp_path, dry=False)
    assert set(trail["stages"]) == set(r.STAGES)
    assert (tmp_path / "manifest.json").exists()


def test_the_numbers_are_sane_not_just_present(tmp_path):
    """A green run with a 1000x reaction is still wrong."""
    trail = r.run("s01", tmp_path, dry=True)
    footings = json.loads(json.dumps(trail["stages"]["footings"]))
    assert footings["out"]
    # 30 m span, 8 bays: no pad outside 900-4000 mm plan, none over 1600 deep.
    for row in trail["stages"]["footings"]["rows"]:
        assert 900 <= row["L_mm"] <= 4000, row
        assert 900 <= row["B_mm"] <= 4000, row
        assert row["D_mm"] <= 1600, row


def test_dev_ok_is_counted_but_not_blocking(tmp_path):
    trail = r.run("s01", tmp_path, dry=True)
    assert trail["majors"]["dev_ok"] >= 0        # counted
    assert "stages" in trail                     # and the run completed


def test_a_dry_run_writes_no_artefacts(tmp_path):
    r.run("s01", tmp_path, dry=True)
    assert not (tmp_path / "footings.json").exists()
