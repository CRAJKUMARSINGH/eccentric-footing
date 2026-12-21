"""Tests for design-projects/rajat-villa/jinalaya/building.py (building brief -> frame spec -> deck).

Verifies the default brief expands to a deterministic, lint-clean frame:
60 joints / 115 members / 10 supports, with every member and support node
resolving to a real joint.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for p in (str(JIN), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import building as bd  # noqa: E402


def test_default_brief_counts():
    spec = bd.build_spec(bd.default_brief())
    assert len(spec["joints"]) == 60
    assert len(spec["members"]) == 115
    assert sum(len(s["joints"]) for s in spec["supports"]) == 10


def test_members_and_supports_reference_real_joints():
    spec = bd.build_spec(bd.default_brief())
    ids = {j["id"] for j in spec["joints"]}
    for m in spec["members"]:
        assert m["start"] in ids
        assert m["end"] in ids
    for s in spec["supports"]:
        for j in s["joints"]:
            assert j in ids


def test_deck_passes_preflight():
    import jinly_lint as lint_mod
    deck = bd.spec_to_deck(bd.build_spec(bd.default_brief()))
    assert deck.startswith("STAAD SPACE")
    pf = lint_mod.deck_preflight(deck)
    assert pf["ok"] is True
    assert pf["counts"] == {"joints": 60, "members": 115, "supports": 10}


def test_build_spec_is_deterministic():
    assert bd.build_spec(bd.default_brief()) == bd.build_spec(bd.default_brief())
