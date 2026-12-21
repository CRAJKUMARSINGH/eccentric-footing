"""Tests for design-projects/rajat-villa/jinalaya/generate_design.py (spec -> jinly<N>.std).

Verifies determinism (byte-identical .std), the lint gate, versioning with a
reserved 0, .bak archival, and the ENABLE_FRESH_DESIGN feature flag.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for p in (str(JIN), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import generate_design as gd  # noqa: E402


def test_build_deck_is_deterministic():
    spec = gd.example_spec()
    assert gd.build_deck(spec) == gd.build_deck(spec)


def test_example_spec_renders_lint_clean_deck():
    import jinly_lint as lint_mod
    deck = gd.build_deck(gd.example_spec())
    assert deck.startswith("STAAD SPACE JINLY")
    assert lint_mod.deck_preflight(deck)["ok"] is True


def test_generate_writes_std_and_build_plan(tmp_path):
    rep = gd.generate(gd.example_spec(), version=7, out_dir=tmp_path)
    assert rep["version"] == 7
    assert rep["backup"] is None
    assert (tmp_path / "jinly7.std").exists()
    assert (tmp_path / "jinly7.bld.build.json").exists()
    assert rep["counts"]["members"] == 4


def test_regenerating_is_byte_identical_and_backs_up(tmp_path):
    gd.generate(gd.example_spec(), version=1, out_dir=tmp_path)
    first = (tmp_path / "jinly1.std").read_bytes()
    rep = gd.generate(gd.example_spec(), version=1, out_dir=tmp_path)
    assert (tmp_path / "jinly1.std").read_bytes() == first
    assert rep["backup"] is not None
    assert Path(rep["backup"]).exists()


def test_version_auto_increments(tmp_path):
    (tmp_path / "jinly0.std").write_text("x", encoding="utf-8")
    (tmp_path / "jinly2.std").write_text("x", encoding="utf-8")
    rep = gd.generate(gd.example_spec(), out_dir=tmp_path)
    assert rep["version"] == 3


def test_reserved_version_zero_is_refused(tmp_path):
    with pytest.raises(ValueError):
        gd.generate(gd.example_spec(), version=0, out_dir=tmp_path)


def test_flag_disables_generation(tmp_path, monkeypatch):
    monkeypatch.setenv(gd.ENABLE_FLAG, "0")
    with pytest.raises(RuntimeError):
        gd.generate(gd.example_spec(), version=5, out_dir=tmp_path)
