"""Hold severity, by id. The only place a band is decided (ADR 0007).

`P09` reads this with `ast` and compares it against docs/HOLDS.md in both
directions: a name here that the table does not carry, a band that disagrees, and
a CRITICAL with no clause all fail. Add a hold here and you are forced into the
table in the same commit.

Do not import this to make a decision at a call site — import the Hold.
"""
from __future__ import annotations

CRITICAL = "CRITICAL"
MAJOR = "MAJOR"
MINOR = "MINOR"

SEVERITY: dict[str, str] = {
    # --- connection: the joint comes apart -------------------------------
    "bolt_shear": CRITICAL,
    "bolt_bearing": CRITICAL,
    "block_shear": CRITICAL,
    "edge_distance": CRITICAL,
    "weld": MAJOR,
    "plate_bending": MAJOR,
    "stiffener": MAJOR,
    "haunch_depth": MAJOR,
    "apex_plate_t": MAJOR,
    # --- footing: the ground or the section comes apart -------------------
    "base_bearing": CRITICAL,
    "anchor_interaction": CRITICAL,
    "anchor_edge": CRITICAL,
    "one_way_shear": CRITICAL,
    "punch_ok": CRITICAL,
    "flexure_x": CRITICAL,
    "flexure_y": CRITICAL,
    "dev_ok": MAJOR,                     # ADR 0001
    # --- section library --------------------------------------------------
    "section-unverified": CRITICAL,      # a *new* designation, no source row
    "section-unverified-legacy": MAJOR,  # legacy row, number still exists
    # --- construction -----------------------------------------------------
    "grout_pocket": MINOR,
}

#: Ids whose severity depends on nothing but the id. Asserted at import time so a
#: typo in a band is a traceback, not a silently-accepted string.
BANDS = frozenset({CRITICAL, MAJOR, MINOR})
assert set(SEVERITY.values()) <= BANDS, sorted(set(SEVERITY.values()) - BANDS)
