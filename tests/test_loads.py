"""Tests for design-projects/rajat-villa/jinalaya/loads.py (automatic IS 875 load derivation).

Verifies the generated STAAD/STRUDS DEAD + LIVE block: correct case headers,
self-weight, self-contained member ids, INPUT WIDTH compliance, and
determinism of the derived per-beam loads.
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
import loads as ld  # noqa: E402


def _spec_member_ids() -> set[int]:
    spec = bd.build_spec(bd.default_brief())
    return {int(m["id"]) for m in spec["members"]}


def test_block_starts_with_dead_case():
    block = ld.load_block(bd.default_brief())
    assert block.startswith("LOAD 1 LOADTYPE DEAD")


def test_block_has_selfweight_and_live_case():
    block = ld.load_block(bd.default_brief())
    assert "SELFWEIGHT Y -1" in block
    assert "LOAD 2" in block


def test_member_load_ids_exist_in_spec():
    block = ld.load_block(bd.default_brief())
    known = _spec_member_ids()
    inside = False
    for ln in block.splitlines():
        u = ln.strip()
        if u == "MEMBER LOAD":
            inside = True
            continue
        if u.startswith("LOAD "):
            inside = False
        if inside:
            for tok in u.split():
                if tok.isdigit():
                    assert int(tok) in known


def test_no_line_exceeds_input_width():
    block = ld.load_block(bd.default_brief())
    assert all(len(ln) <= 79 for ln in block.splitlines())


def test_beam_loads_is_deterministic():
    assert ld.beam_loads(bd.default_brief()) == ld.beam_loads(bd.default_brief())
