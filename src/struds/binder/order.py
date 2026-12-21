"""Ordering rules. Cover, revision register, then discipline groups."""
from __future__ import annotations

RANK = {
    "GEN_NOTES": 10, "DESIGN_BASIS": 20,
    "COL_SCHEDULE": 30, "BEAM_SCHEDULE": 31, "SLAB_SCHEDULE": 32, "FOOTING_SCHEDULE": 33,
    "BBS_SUMMARY": 40,
    "COL_PLAN": 50, "BEAM_PLAN": 51, "SLAB_PLAN": 52, "FOOTING_PLAN": 53,
    "COL_SECTION": 60, "BEAM_SECTION": 61, "SLAB_SECTION": 62, "FOOTING_SECTION": 63,
    "COL_DETAIL": 70, "BEAM_DETAIL": 71, "SLAB_DETAIL": 72, "FOOTING_DETAIL": 73,
}


def sort_key(rec) -> tuple[int, int, str]:
    return RANK[rec.type], rec.order, rec.scope


def ordered(rows: list) -> list:
    return sorted(rows, key=sort_key)


def apply_pins(rows: list, pins: dict[str, str]) -> list:
    """pins: {type: after_type} — honour explicit @SHEET ORDER."""
    for t, after in pins.items():
        moving = [r for r in rows if r.type == t]
        anchor = next((i for i, r in enumerate(rows) if r.type == after), None)
        if anchor is None or not moving:
            continue
        rows = [r for r in rows if r.type != t]
        anchor = next(i for i, r in enumerate(rows) if r.type == after)
        rows[anchor + 1:anchor + 1] = moving
    return rows