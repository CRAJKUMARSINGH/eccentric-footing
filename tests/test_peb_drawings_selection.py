# -*- coding: utf-8 -*-
"""PEB drawing catalogue: core always ships, optional sheets are request-only.

Covers the ``none`` selection still yielding the core set, unknown slugs being
reported (never raised), an inapplicable optional sheet skipped with a reason
rather than failing the run, ``all`` emitting every applicable sheet, removal
beating ``all``, and every catalogue sheet staying inside its canvas.
"""
import pytest

from peb.drawing_catalog import CATALOG, CORE, resolve_selection
from peb.drawings import SHEET_FUNS, _svg_view_box, sheet_records, write_exports
from peb.schema import validate
from peb.svgprobe import all_points


def test_core_always_emitted_even_with_none():
    p = validate({"name": "t", "crane": {"capacity_kn": 10}})
    records, _report = sheet_records(p, "none")
    assert {r["slug"] for r in records} == set(CORE)


def test_unknown_slug_reported_not_raised():
    p = validate({"name": "t"})
    _sel, _skip, unknown = resolve_selection(p, "core,not_a_sheet")
    assert unknown == ["not_a_sheet"]


def test_inapplicable_optional_is_skipped_with_reason():
    p = validate({"name": "t", "crane": {"capacity_kn": 10}})     # no 20 kN crane
    _sel, skipped, _u = resolve_selection(p, "all")
    row = next(s for s in skipped if s["slug"] == "crane_runway")
    assert "20 kN" in row["reason"]


def test_all_emits_every_applicable_sheet(tmp_path):
    p = validate({"name": "t", "position": "edge_x", "crane": {"capacity_kn": 100}})
    index = write_exports(p, str(tmp_path), "all")
    emitted = {s["slug"] for s in index["sheets"]}
    chosen, skipped, _u = resolve_selection(p, "all")
    assert emitted == {d.slug for d in chosen}
    assert not [s for s in skipped if s["slug"] in emitted]


def test_removal_beats_all():
    p = validate({"name": "t"})
    sel, _skip, _u = resolve_selection(p, "all,-bolt_schedule")
    assert "bolt_schedule" not in {d.slug for d in sel}


def test_sheet_funs_match_catalogue():
    assert {slug for slug, _fn in SHEET_FUNS} == {d.slug for d in CATALOG}


@pytest.mark.parametrize("entry", CATALOG, ids=[d.slug for d in CATALOG])
def test_sheet_inside_canvas(entry):
    p = validate({"name": "t", "position": "edge_x", "crane": {"capacity_kn": 100},
                  "span": 40, "n_bays": 12})
    svg = entry.fn([]) if entry.needs_records else entry.fn(p)
    w, h = _svg_view_box(svg)
    for x, y in all_points(svg):
        assert -1 <= x <= w + 1 and -1 <= y <= h + 1, f"{entry.slug}: {x},{y}"
