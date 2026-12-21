"""Tests for ``jinly_pipeline --redo`` (VEN 1912 §1).

No STRUDS desktop required. The committed ``import_deck`` raises
``ImportFailed`` and returns a ``Path`` (it does not return a result object),
so these tests exercise that contract — including the ``.bld.bak.<ts>`` backup
that keeps a failed re-import from losing the previous build.
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT / "design-projects/rajat-villa/jinalaya") not in sys.path:
    sys.path.insert(0, str(_ROOT / "design-projects/rajat-villa/jinalaya"))

jp = importlib.import_module("jinly_pipeline")
import_deck = importlib.import_module("import_deck")

MAGIC_AND_PAD = bytes([0x85, 0xEB, 0xD1, 0x3F]) + b"\x00" * 6000


def test_redo_needs_explicit_stem():
    with pytest.raises(FileNotFoundError, match="explicit stem"):
        jp._resolve_target(None, redo=True)


def test_redo_requires_the_std_even_without_bld(tmp_path, monkeypatch):
    monkeypatch.setattr(jp, "JINALAYA", tmp_path)
    (tmp_path / "jinly9s.std").write_text("STAAD SPACE\n")
    stem, bld, std = jp._resolve_target("9s", redo=True)
    assert stem == "jinly9s" and std.exists() and not bld.exists()


def test_no_redo_still_requires_the_bld(tmp_path, monkeypatch):
    monkeypatch.setattr(jp, "JINALAYA", tmp_path)
    (tmp_path / "jinly9s.std").write_text("STAAD SPACE\n")
    with pytest.raises(FileNotFoundError, match=r"\.bld not found"):
        jp._resolve_target("9s", redo=False)


def test_redo_failure_writes_evidence_and_exits_1(tmp_path, monkeypatch):
    monkeypatch.setattr(jp, "JINALAYA", tmp_path)
    (tmp_path / "jinly9s.std").write_text("STAAD SPACE\n")

    def boom(*_a, **_k):
        raise import_deck.ImportFailed("no backend")

    monkeypatch.setattr(import_deck, "import_deck", boom)
    assert jp.main(["9s", "--redo"]) == 1

    doc = json.loads((tmp_path / "jinly_pipeline_jinly9s.json").read_text(encoding="utf-8"))
    assert doc["redo"]["ok"] is False
    assert "no backend" in doc["redo"]["reason"]


def test_redo_import_only_success_writes_evidence_and_exits_0(tmp_path, monkeypatch):
    monkeypatch.setattr(jp, "JINALAYA", tmp_path)
    (tmp_path / "jinly9s.std").write_text("STAAD SPACE\n")

    def fake_import(deck, **_k):
        out = Path(deck).with_suffix(".bld")
        out.write_bytes(MAGIC_AND_PAD)
        return out

    monkeypatch.setattr(import_deck, "import_deck", fake_import)
    assert jp.main(["9s", "--redo"]) == 0

    doc = json.loads((tmp_path / "jinly_pipeline_jinly9s.json").read_text(encoding="utf-8"))
    assert doc["redo"]["ok"] is True
    assert doc["redo"]["bld_size"] > 5000


def test_redo_moves_existing_bld_aside(tmp_path, monkeypatch):
    monkeypatch.setattr(jp, "JINALAYA", tmp_path)
    (tmp_path / "jinly9s.std").write_text("STAAD SPACE\n")
    stale = tmp_path / "jinly9s.bld"
    stale.write_bytes(b"STALE")

    def boom(*_a, **_k):
        raise import_deck.ImportFailed("no backend")

    monkeypatch.setattr(import_deck, "import_deck", boom)
    assert jp.main(["9s", "--redo"]) == 1

    assert not stale.exists()
    backups = list(tmp_path.glob("jinly9s.bld.bak.*"))
    assert backups and backups[0].read_bytes() == b"STALE"
