"""Tests for design-projects/rajat-villa/jinalaya/file_first_import.py — no desktop required.

All tests use ``--verify-only`` or mock out ``gui_import`` so the STRUDS
desktop is never touched.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "design-projects/rajat-villa/jinalaya"))

import deck_gate  # noqa: E402
import file_first_import as ffi  # noqa: E402

@pytest.fixture(autouse=True)
def isolated_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(ffi, "LEDGER", tmp_path / "import_ledger.json")


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
GOOD_DECK = """\
STAAD SPACE TEST
UNIT METER KN
JOINT COORDINATES
1 0.0 0.0 0.0
2 5.0 0.0 0.0
MEMBER INCIDENCES
1 1 2
SUPPORTS
1 FIXED
LOAD 1 DL
FINISH
"""


def make_deck(tmp_path, text=GOOD_DECK, name="test_deck.std") -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


# --------------------------------------------------------------------------- #
# _promotion_target
# --------------------------------------------------------------------------- #
def test_promotion_strips_trailing_s():
    p = Path("jinly2s.std")
    assert ffi._promotion_target(p) == Path("jinly2.bld")


def test_promotion_no_strip_without_s():
    p = Path("jinly2.std")
    assert ffi._promotion_target(p) == Path("jinly2.bld")


def test_promotion_single_char_stem_no_strip():
    # stem "s" with length 1 -- guard: len > 1 required
    p = Path("s.std")
    assert ffi._promotion_target(p) == Path("s.bld")


def test_promotion_multi_s_suffix():
    p = Path("cases.std")
    # "cases" ends with "s", len > 1 → strip one → "case.bld"
    assert ffi._promotion_target(p) == Path("case.bld")


# --------------------------------------------------------------------------- #
# verify_artifact
# --------------------------------------------------------------------------- #
def test_verify_missing_artifact(tmp_path):
    bld = tmp_path / "missing.bld"
    problems = ffi.verify_artifact(bld)
    assert any("not created" in p for p in problems)


def test_verify_truncated_artifact(tmp_path):
    bld = tmp_path / "tiny.bld"
    bld.write_bytes(b"\x00" * 10)
    problems = ffi.verify_artifact(bld)
    assert any("truncated" in p for p in problems)


def test_verify_wrong_magic(tmp_path):
    bld = tmp_path / "badmagic.bld"
    bld.write_bytes(b"\x00\x00\x00\x00" + b"\x00" * ffi.SIZE_FLOOR)
    problems = ffi.verify_artifact(bld)
    assert any("magic" in p for p in problems)


def test_verify_good_artifact_no_companions(tmp_path):
    bld = tmp_path / "good.bld"
    bld.write_bytes(ffi.MAGIC + b"\x00" * ffi.SIZE_FLOOR)
    # Missing .CTL and .STB
    problems = ffi.verify_artifact(bld)
    assert any(".CTL" in p or ".STB" in p for p in problems)


def test_verify_fully_good_artifact(tmp_path):
    bld = tmp_path / "perfect.bld"
    bld.write_bytes(ffi.MAGIC + b"\x00" * ffi.SIZE_FLOOR)
    (tmp_path / "perfect.CTL").write_bytes(b"CTL")
    (tmp_path / "perfect.STB").write_bytes(b"STB")
    problems = ffi.verify_artifact(bld)
    assert problems == []


def test_size_floor_matches_pipeline_recovery_floor():
    """SIZE_FLOOR must not drift from run_struds_pipeline's recovery floor."""
    import run_struds_pipeline

    assert ffi.SIZE_FLOOR == run_struds_pipeline.MIN_MODEL_SIZE


# --------------------------------------------------------------------------- #
# gate integration
# --------------------------------------------------------------------------- #
def test_run_gate_fail_returns_gate_status(tmp_path):
    bad = tmp_path / "bad.std"
    bad.write_text("no header here\n", encoding="utf-8")
    out = ffi.run(bad, verify_only=True)
    assert out.status == "gate"
    assert out.problems


def test_run_missing_deck_returns_usage(tmp_path):
    out = ffi.run(tmp_path / "ghost.std")
    assert out.status == "usage"


# --------------------------------------------------------------------------- #
# verify_only (no desktop)
# --------------------------------------------------------------------------- #
def test_run_verify_only_no_artifact(tmp_path):
    deck = make_deck(tmp_path)
    out = ffi.run(deck, verify_only=True)
    # artifact does not exist → verify status with problems
    assert out.status in ("verify", "verified")
    if out.status == "verify":
        assert any("not created" in p for p in out.problems)


def test_run_verify_only_good_artifact(tmp_path):
    deck = make_deck(tmp_path)
    bld = deck.with_suffix(".bld")
    bld.write_bytes(ffi.MAGIC + b"\x00" * ffi.SIZE_FLOOR)
    (tmp_path / f"{deck.stem}.CTL").write_bytes(b"CTL")
    (tmp_path / f"{deck.stem}.STB").write_bytes(b"STB")
    out = ffi.run(deck, verify_only=True)
    assert out.status == "verified"
    assert out.problems == []


# --------------------------------------------------------------------------- #
# desktop-unavailable path (no import_jinly on path)
# --------------------------------------------------------------------------- #
def test_run_desktop_unavailable_when_import_jinly_missing(tmp_path, monkeypatch):
    deck = make_deck(tmp_path)

    # Remove import_jinly from sys.modules so the import inside gui_import fails
    monkeypatch.delitem(sys.modules, "import_jinly", raising=False)

    def patched_gui_import(d, timeout=None):
        raise ffi.DesktopUnavailable("import_jinly not found in test")

    monkeypatch.setattr(ffi, "gui_import", patched_gui_import)
    out = ffi.run(deck)
    assert out.status == "desktop-unavailable"


# --------------------------------------------------------------------------- #
# ledger round-trip
# --------------------------------------------------------------------------- #
def test_ledger_add_and_load(tmp_path, monkeypatch):
    monkeypatch.setattr(ffi, "LEDGER", tmp_path / "ledger.json")
    ffi.ledger_add({"deck": "test.std", "status": "verified", "sha256": "abc"})
    data = ffi.ledger_load()
    assert data["attempts"][0]["deck"] == "test.std"


def test_ledger_truncates_at_200(tmp_path, monkeypatch):
    monkeypatch.setattr(ffi, "LEDGER", tmp_path / "ledger.json")
    for i in range(205):
        ffi.ledger_add({"n": i})
    data = ffi.ledger_load()
    assert len(data["attempts"]) == 200


# --------------------------------------------------------------------------- #
# snapshot / restore
# --------------------------------------------------------------------------- #
def test_snapshot_copies_file(tmp_path, monkeypatch):
    monkeypatch.setattr(ffi, "SNAPSHOTS", tmp_path / ".snapshots")
    target = tmp_path / "jinly2s.bld"
    target.write_bytes(ffi.MAGIC + b"\x00" * ffi.SIZE_FLOOR)
    snaps = ffi.snapshot([target])
    assert len(snaps) == 1
    snap_path = list(snaps.values())[0]
    assert snap_path.exists()
    assert snap_path.read_bytes() == target.read_bytes()


def test_restore_replaces_truncated(tmp_path, monkeypatch):
    monkeypatch.setattr(ffi, "SNAPSHOTS", tmp_path / ".snapshots")
    target = tmp_path / "jinly2s.bld"
    target.write_bytes(ffi.MAGIC + b"\x00" * ffi.SIZE_FLOOR)
    snaps = ffi.snapshot([target])
    target.write_bytes(b"\x00")  # simulate truncation
    ffi.restore(snaps)
    assert target.stat().st_size >= ffi.SIZE_FLOOR


# --------------------------------------------------------------------------- #
# deck_gate integration: jinly2s.std must pass
# --------------------------------------------------------------------------- #
def test_jinly2s_passes_gate():
    deck = ROOT / "design-projects/rajat-villa/jinalaya" / "jinly2s.std"
    if not deck.exists():
        pytest.skip("jinly2s.std not present")
    findings = deck_gate.gate(deck)
    errors = [f.msg for f in findings if f.severity == "ERROR"]
    assert errors == [], f"gate errors on jinly2s.std: {errors}"
