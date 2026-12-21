"""Phase E (TASK-01) — preliminary member schedules (IS 456:2000).

Checks ``design-projects/rajat-villa/jinalaya/schedules.py``: the beam / column / slab schedules are
non-empty, carry the frozen result keys, satisfy the steel and capacity
relationships, and are deterministic; the Markdown renderer emits a pipe
table.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for p in (str(JIN), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import building  # noqa: E402
import schedules  # noqa: E402

BEAM_KEYS = {"mark", "section", "span_m", "Mu_kNm", "Vu_kN", "Ast_req_mm2",
             "Ast_prov_mm2", "bars", "d_mm", "section_ok", "shear_ok"}
COL_KEYS = {"mark", "section", "Ag_mm2", "Pu_kN", "Asc_req_mm2",
            "Asc_prov_mm2", "bars", "ratio", "ok"}
SLAB_KEYS = {"mark", "thickness_mm", "short_span_m", "Mu_kNm", "Ast_req_mm2",
             "bars", "spacing_mm", "ok"}


def test_beam_schedule_rows_and_steel():
    rows = schedules.beam_schedule(building.default_brief())
    assert rows
    for r in rows:
        assert BEAM_KEYS <= set(r)
        if r["section_ok"]:
            assert r["Ast_prov_mm2"] >= r["Ast_req_mm2"]


def test_column_ratios_bounded():
    rows = schedules.column_schedule(building.default_brief())
    assert rows
    for r in rows:
        assert COL_KEYS <= set(r)
        assert 0.008 <= r["ratio"] <= 0.04


def test_slab_schedule_spacing():
    rows = schedules.slab_schedule(building.default_brief())
    assert rows
    for r in rows:
        assert SLAB_KEYS <= set(r)
        assert r["spacing_mm"] <= 200


def test_schedules_are_deterministic():
    brief = building.default_brief()
    assert schedules.beam_schedule(brief) == schedules.beam_schedule(brief)
    assert schedules.column_schedule(brief) == schedules.column_schedule(brief)
    assert schedules.slab_schedule(brief) == schedules.slab_schedule(brief)


def test_markdown_has_pipe_table():
    rows = schedules.beam_schedule(building.default_brief())
    md = schedules.to_markdown(rows, "Beams")
    assert "| mark |" in md
    assert "| --- |" in md
    assert rows[0]["mark"] in md
