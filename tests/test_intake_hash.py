"""Offline tests for intake_hash.py canonical identity."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import intake_hash as ih  # noqa: E402

pytestmark = pytest.mark.offline

BASE = {"project": "demo", "footings": [{"id": "FG1", "P": 694.227, "e": 0.12}]}


def test_hash_stable():
    assert ih.input_hash(BASE) == ih.input_hash(dict(BASE))


def test_hash_ignores_excluded_provenance():
    a = dict(BASE, created_at="2026-01-01", operator="alice")
    assert ih.input_hash(a) == ih.input_hash(BASE)


def test_hash_changes_on_design_change():
    b = json.loads(json.dumps(BASE))
    b["footings"][0]["P"] = 700.0
    assert ih.input_hash(b) != ih.input_hash(BASE)


def test_unit_canonicalization():
    a = {"load": 1.0}
    b = {"load": 1000.0}
    ua = {"load": "kn"}
    ub = {"load": "n"}
    assert ih.input_hash(a, ua) == ih.input_hash(b, ub)


def test_unknown_unit_rejected():
    with pytest.raises(ih.IntakeError):
        ih.input_hash({"x": 1.0}, {"x": "furlong"})


def test_non_finite_rejected():
    with pytest.raises(ih.IntakeError):
        ih.input_hash({"x": "NaN"})
    with pytest.raises(ih.IntakeError):
        ih.input_hash({"x": "inf"})


def test_manifest_roundtrip(tmp_path):
    _, digest = ih.write_manifest(tmp_path, BASE)
    manifest = ih.load_manifest(tmp_path)
    assert manifest["input_hash"] == digest
    assert manifest["normalizer"] == ih.NORMALIZER_VERSION


def test_diff_manifests_reports_change():
    old = {"input_hash": "h", "schema": 1, "normalizer": 1,
           "canonical": {"content": {"a": 1}}}
    new = {"input_hash": "h2", "schema": 1, "normalizer": 1,
           "canonical": {"content": {"a": 2}}}
    diffs = ih.diff_manifests(old, new)
    assert any("a" in d for d in diffs)


def test_diff_manifests_normalizer_bump():
    old = {"schema": 1, "normalizer": 1, "canonical": {}}
    new = {"schema": 1, "normalizer": 2, "canonical": {}}
    assert any("normalizer" in d for d in ih.diff_manifests(old, new))


def test_cli(tmp_path, capsys):
    f = tmp_path / "in.json"
    f.write_text(json.dumps(BASE))
    assert ih.main([str(f)]) == 0
    out = capsys.readouterr().out.strip()
    assert out.startswith("sha256:")
    assert len(out) == 71
