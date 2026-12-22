"""G3 migration: canonical twin of struds-design-automation/tests/unit/test_per_floor.py.

Per-floor loads module — smoke tests.
"""
from __future__ import annotations

import warnings
from pathlib import Path

import pytest

from struds.design.per_floor_loads import (
    floor_loads_for_rajat, fallback_estimate, extract_support_reactions
)


def test_floor_loads_for_rajat_has_all_groups():
    data = floor_loads_for_rajat()
    assert set(data["groups"].keys()) >= {"A", "B", "C", "D", "E"}
    for gid, g in data["groups"].items():
        assert g["Pu_kN"] > 0, f"group {gid} has zero Pu"
        assert g["col_b_mm"] in (230, 300)
        assert g["col_l_mm"] in (300, 450, 525, 600)


def test_floor_loads_not_percentage_estimate():
    data = floor_loads_for_rajat()
    assert "STRUDS-verified" in data["load_basis"]
    assert data["gf_ff_split"] is None


def test_fallback_estimate_returns_all_nodes():
    rows = fallback_estimate()
    expected_nodes = {"C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10"}
    assert expected_nodes <= set(rows.keys()), \
        f"missing nodes: {expected_nodes - set(rows.keys())}"


def test_extract_reactions_nonexistent_falls_back(tmp_path):
    """When no .ANL exists, returns fallback with a RuntimeWarning."""
    fake_std = tmp_path / "fake.std"
    fake_std.write_text("STAAD SPACE FAKE\nFINISH\n")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        rows = extract_support_reactions(fake_std)
    assert any("fallback" in str(w.message).lower() or
               "no support-reaction" in str(w.message).lower()
               for w in caught)
    assert "_source" in rows
    assert "fallback" in rows["_source"]


def test_extract_reactions_from_embedded_text(tmp_path):
    """Embedded SUPPORT REACTIONS block is parsed correctly."""
    anl = tmp_path / "sample.ANL"
    anl.write_text(
        "LOAD COMBINATION 3 1.5DL+1.5LL\n"
        "SUPPORT REACTIONS\n"
        "JOINT  FX     FY      FZ     MX     MY     MZ\n"
        "1      0.00  -694.23  0.00   7.33   5.81   0.00\n"
        "2      0.00 -1611.52  0.00  25.24   0.00   0.00\n"
        "\n",
        encoding="utf-8"
    )
    std = tmp_path / "sample.std"
    std.write_text("STAAD SPACE\nFINISH\n")
    rows = extract_support_reactions(std)
    assert "1" in rows
    assert abs(rows["1"]["Pu"]) > 600
