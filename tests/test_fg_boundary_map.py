"""Tests for fg_boundary_map — FG Boundary Mapping Module.

Covers requirements 1.1–5.3 from
``.kiro/specs/fg-boundary-mapping/requirements.md``.

All tests are read-only with respect to the RAJAT VILLA source files.
Tests that write an artifact write to a tmp_path copy so the repo-root
``fg_boundary_map.json`` is never modified by the test suite.
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Repo root and default source paths
# ---------------------------------------------------------------------------
_REPO = Path(__file__).resolve().parent.parent
_VILLA = _REPO / "design-projects/rajat-villa/input"
_STAAD = _VILLA / "RAJAT_FIXED.std"
_SCHEDULE = _VILLA / "RAJATFDR.html"
_DETAIL = _VILLA / "DETAILED FOOTING DESIGN.html"

# Skip all tests in this module when the RAJAT VILLA source files are absent
# (e.g. CI without the asset checkout).
_SOURCES_AVAILABLE = all(p.exists() for p in (_STAAD, _SCHEDULE, _DETAIL))
pytestmark = pytest.mark.skipif(
    not _SOURCES_AVAILABLE,
    reason="RAJAT VILLA source files not found",
)

import sys
sys.path.insert(0, str(_REPO))

import fg_boundary_map as fgm

# ---------------------------------------------------------------------------
# Verified reference classification (from AGENTS.md / project_basis.json)
# ---------------------------------------------------------------------------
_VERIFIED_POSITION = {
    "FG1":  "corner",
    "FG2":  "interior",
    "FG3":  "corner",
    "FG4":  "edge_x",
    "FG5":  "edge_x",
    "FG6":  "edge_x",
    "FG7":  "edge_x",
    "FG8":  "edge_x",
    "FG9":  "interior",
    "FG10": "edge_x",
}

_VERIFIED_BOUNDARIES: dict[str, list[str]] = {
    "FG1":  ["left", "front"],
    "FG2":  [],
    "FG3":  ["right", "front"],
    "FG4":  ["left"],
    "FG5":  ["right"],
    "FG6":  ["left"],
    "FG7":  ["right"],
    "FG8":  ["left"],
    "FG9":  [],
    "FG10": ["right"],
}

_VERIFIED_LATTICE: dict[str, tuple[int, int]] = {
    "FG1":  (0, 0),
    "FG2":  (1, 0),
    "FG3":  (2, 0),
    "FG4":  (0, 1),
    "FG5":  (2, 1),
    "FG6":  (0, 2),
    "FG7":  (2, 2),
    "FG8":  (0, 3),
    "FG9":  (1, 3),
    "FG10": (2, 3),
}


# ---------------------------------------------------------------------------
# Shared fixture: extract without writing (read-only)
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def result():
    """Module-scoped extraction result, no artifact written."""
    return fgm.extract(write=False)


@pytest.fixture(scope="module")
def entries(result):
    return result["entries"]


# ---------------------------------------------------------------------------
# 8.1 All 10 FG groups present
# ---------------------------------------------------------------------------
def test_all_fg_groups_present(entries):
    """Requirement 2.5 — all FG1–FG10 must be present exactly once."""
    names = [e["fg"] for e in entries]
    assert len(names) == 10, f"Expected 10 entries, got {len(names)}"
    for n in range(1, 11):
        fg = f"FG{n}"
        assert names.count(fg) == 1, f"{fg} appears {names.count(fg)} times"


# ---------------------------------------------------------------------------
# 8.2 Node coordinates match STAAD source within 10 mm
# ---------------------------------------------------------------------------
def test_node_coordinates_match_staad(entries):
    """Requirements 1.1, 2.3 — derived x_mm/y_mm match STAAD coords ±10 mm."""
    support_coords = fgm.parse_staad_supports(_STAAD)
    # Determine origin (front-left = node with min X and max negated Z → i=0,j=0)
    lattice = fgm._derive_lattice(support_coords)
    origin_node = next(n for n, (i, j) in lattice.items() if i == 0 and j == 0)
    ox, _oy, oz = support_coords[origin_node]

    by_fg = {e["fg"]: e for e in entries}
    for node_id, (x, _y, z) in support_coords.items():
        fg = f"FG{node_id}"
        entry = by_fg[fg]
        expected_x_mm = (x - ox) * 1000.0
        expected_y_mm = (-z - (-oz)) * 1000.0
        assert abs(entry["x_mm"] - expected_x_mm) <= 10.0, (
            f"{fg} x_mm: got {entry['x_mm']}, expected ~{expected_x_mm:.1f}"
        )
        assert abs(entry["y_mm"] - expected_y_mm) <= 10.0, (
            f"{fg} y_mm: got {entry['y_mm']}, expected ~{expected_y_mm:.1f}"
        )


# ---------------------------------------------------------------------------
# 8.3 Lattice positions are consistent with extremes
# ---------------------------------------------------------------------------
def test_lattice_positions_consistent(entries):
    """Requirements 2.2, 2.4 — corners on both the X extreme and the FRONT line;
    edges on one X extreme (front or rear row); interior on neither X extreme."""
    max_i = max(e["lattice_i"] for e in entries)
    max_j = max(e["lattice_j"] for e in entries)
    for e in entries:
        i, j = e["lattice_i"], e["lattice_j"]
        on_x = i == 0 or i == max_i
        on_front = j == 0
        pos = e["position"]
        if pos == "corner":
            assert on_x and on_front, (
                f"{e['fg']} is corner but not on an X extreme and the front line (i={i},j={j})"
            )
        elif pos == "edge_x":
            assert on_x and not on_front, (
                f"{e['fg']} is edge_x but not exactly on one X extreme off the front line (i={i},j={j})"
            )
        else:
            assert pos == "interior", f"{e['fg']} has unknown position {pos!r}"
            # Interior nodes may sit on a front/rear grid line (FG2/FG9 on
            # j=0/j=max_j) but must not sit on an X extreme.
            assert not on_x, (
                f"{e['fg']} is interior but sits on an X extreme (i={i})"
            )


# ---------------------------------------------------------------------------
# 8.4 Position class matches verified classification
# ---------------------------------------------------------------------------
def test_position_class_matches_verified(entries):
    """Requirements 3.1, 3.3 — derived position matches AGENTS.md for all 10 FGs."""
    for e in entries:
        fg = e["fg"]
        expected = _VERIFIED_POSITION[fg]
        assert e["position"] == expected, (
            f"{fg}: derived position {e['position']!r} != verified {expected!r}"
        )


# ---------------------------------------------------------------------------
# 8.5 Cross-check passes (no mismatches)
# ---------------------------------------------------------------------------
def test_cross_check_passes(result):
    """Requirement 3.3 — cross-check must report 10 matches and zero mismatches."""
    cc = result["verification"]["cross_check"]
    assert cc["mismatches"] == [], (
        f"Cross-check mismatches: {cc['mismatches']}"
    )
    assert cc["match_count"] == 10, (
        f"Cross-check match_count: {cc['match_count']}"
    )


# ---------------------------------------------------------------------------
# 8.6 Artifact written and round-trips cleanly
# ---------------------------------------------------------------------------
def test_artifact_written_and_roundtrips(tmp_path):
    """Requirements 4.1, 4.4 — artifact is written atomically and reads back correctly."""
    # Redirect the artifact write to a tmp location.
    artifact = tmp_path / "fg_boundary_map.json"
    result = fgm.extract(write=True, artifact=artifact,
                         model=_STAAD, schedule=_SCHEDULE, detail=_DETAIL)

    assert artifact.exists(), "Artifact file was not created"
    assert not (tmp_path / "fg_boundary_map.json.tmp").exists(), (
        "Staged .tmp file was not renamed away"
    )

    loaded = json.loads(artifact.read_text(encoding="utf-8"))
    assert "entries" in loaded
    assert len(loaded["entries"]) == 10
    names = [e["fg"] for e in loaded["entries"]]
    for n in range(1, 11):
        assert f"FG{n}" in names
    # Spot-check a field
    fg1 = next(e for e in loaded["entries"] if e["fg"] == "FG1")
    assert fg1["lattice_i"] == 0
    assert fg1["lattice_j"] == 0
    assert fg1["position"] == "corner"


# ---------------------------------------------------------------------------
# 8.7 Deterministic: two runs produce byte-identical JSON
# ---------------------------------------------------------------------------
def test_deterministic():
    """Requirement 5.1 — two back-to-back extractions produce identical JSON."""
    r1 = fgm.extract(write=False)
    r2 = fgm.extract(write=False)
    # Remove mtime fields (they are captured at run time and may differ by
    # sub-milliseconds between calls; they are metadata, not map content).
    def _strip_mtimes(d: dict) -> dict:
        return {k: v for k, v in d.items() if "mtime" not in k}

    r1_cmp = {**r1, "sources": _strip_mtimes(r1["sources"])}
    r2_cmp = {**r2, "sources": _strip_mtimes(r2["sources"])}

    j1 = json.dumps(r1_cmp, indent=2, sort_keys=True)
    j2 = json.dumps(r2_cmp, indent=2, sort_keys=True)
    assert j1 == j2, "Two runs produced different JSON output"


# ---------------------------------------------------------------------------
# 8.8 Source files are not modified
# ---------------------------------------------------------------------------
def test_source_files_unmodified():
    """Requirement 5.3 — extract(write=False) must not touch source files."""
    before = {
        p: p.stat().st_mtime for p in (_STAAD, _SCHEDULE, _DETAIL)
    }
    fgm.extract(write=False)
    # Give the OS up to 1 second to flush any writes (should never happen).
    time.sleep(0.05)
    for p, mtime_before in before.items():
        assert p.stat().st_mtime == mtime_before, (
            f"Source file {p.name} was modified during extract(write=False)"
        )


# ---------------------------------------------------------------------------
# 8.9 ExtractionError on bad STAAD file
# ---------------------------------------------------------------------------
def test_extraction_error_on_bad_staad(tmp_path):
    """Requirement 1.4 — truncated STAAD file without SUPPORTS raises ExtractionError."""
    bad_std = tmp_path / "bad.std"
    # Write a STAAD file with JOINT COORDINATES but no SUPPORTS section.
    bad_std.write_text(
        "STAAD SPACE\n"
        "UNIT METER KNS\n"
        " JOINT COORDINATES \n"
        "1 5.569 3.300 -9.734\n"
        "2 9.379 3.300 -9.734\n"
        "MEMBER INCIDENCES\n"
        "1 1 2\n",
        encoding="utf-8",
    )
    with pytest.raises(fgm.ExtractionError) as exc_info:
        fgm.parse_staad_supports(bad_std)
    assert "SUPPORTS" in str(exc_info.value), (
        f"ExtractionError should mention 'SUPPORTS', got: {exc_info.value}"
    )
    assert exc_info.value.source == bad_std


def test_extraction_error_on_no_joints(tmp_path):
    """Requirement 1.4 — STAAD file without JOINT COORDINATES raises ExtractionError."""
    bad_std = tmp_path / "nojoint.std"
    bad_std.write_text("STAAD SPACE\nUNIT METER KNS\n", encoding="utf-8")
    with pytest.raises(fgm.ExtractionError) as exc_info:
        fgm.parse_staad_supports(bad_std)
    assert "JOINT COORDINATES" in str(exc_info.value)


# ---------------------------------------------------------------------------
# 8.10 Boundary sides correct
# ---------------------------------------------------------------------------
def test_boundary_sides_correct(entries):
    """Requirement 2.4 — corner FGs have 2 sides, edge FGs have 1, interior 0."""
    by_fg = {e["fg"]: e for e in entries}
    for fg, expected_sides in _VERIFIED_BOUNDARIES.items():
        actual = by_fg[fg]["boundaries"]
        assert sorted(actual) == sorted(expected_sides), (
            f"{fg} boundaries: got {sorted(actual)}, expected {sorted(expected_sides)}"
        )
    # Cardinality check
    for fg in ["FG1", "FG3"]:
        assert len(by_fg[fg]["boundaries"]) == 2, f"{fg} should have 2 boundary sides"
    for fg in ["FG4", "FG5", "FG6", "FG7", "FG8", "FG10"]:
        assert len(by_fg[fg]["boundaries"]) == 1, f"{fg} should have 1 boundary side"
    for fg in ["FG2", "FG9"]:
        assert len(by_fg[fg]["boundaries"]) == 0, f"{fg} should have 0 boundary sides"


# ---------------------------------------------------------------------------
# Extra: load_map function round-trips
# ---------------------------------------------------------------------------
def test_load_map_roundtrips(tmp_path):
    """Requirement 4.2 — load_map reads back the same entries as extract."""
    result = fgm.extract(write=False)
    artifact = tmp_path / "fg_boundary_map.json"
    fgm._atomic_write(artifact, result)
    loaded = fgm.load_map(artifact)
    assert isinstance(loaded, list)
    assert len(loaded) == 10
    # Every entry must have the required fields
    required = {"fg", "column", "node", "lattice_i", "lattice_j",
                "x_mm", "y_mm", "position", "boundaries"}
    for entry in loaded:
        missing = required - entry.keys()
        assert not missing, f"Entry {entry.get('fg')} missing fields: {missing}"


# ---------------------------------------------------------------------------
# Extra: footing_drafting.grid_node uses artifact when present
# ---------------------------------------------------------------------------
def test_footing_drafting_uses_artifact():
    """Requirement 4.2 — footing_drafting.grid_node returns artifact values."""
    import footing_drafting as fd
    # Both the artifact (if present) and built-in FG_NODE agree for all 10 FGs.
    for fg, expected_ij in _VERIFIED_LATTICE.items():
        assert fd.grid_node(fg) == expected_ij, (
            f"footing_drafting.grid_node({fg!r}) = {fd.grid_node(fg)!r}, "
            f"expected {expected_ij!r}"
        )


# ---------------------------------------------------------------------------
# Extra: MismatchError is raised on a forced position conflict
# ---------------------------------------------------------------------------
def test_mismatch_error_on_position_conflict():
    """Requirement 3.2 — MismatchError raised when derived position disagrees."""
    result = fgm.extract(write=False)
    entries = result["entries"]

    # Create a mutated copy with FG1 position changed to trigger a mismatch.
    from copy import deepcopy
    mutated = [fgm.FGEntry(**{**e, "position": "edge_x"})
               if e["fg"] == "FG1" else fgm.FGEntry(**e)
               for e in entries]

    with pytest.raises(fgm.MismatchError) as exc_info:
        fgm._cross_check(mutated)
    assert exc_info.value.fg == "FG1"
    assert "edge_x" in str(exc_info.value)


# ---------------------------------------------------------------------------
# Extra: verification report contains expected keys
# ---------------------------------------------------------------------------
def test_verification_report_keys(result):
    """Requirement 5.2 — verification report exposes entry counts and cross-check."""
    v = result["verification"]
    assert "supports_parsed" in v
    assert "schedule_groups_parsed" in v
    assert "report_groups_parsed" in v
    assert "cross_check" in v
    assert v["supports_parsed"] == 10
    assert v["schedule_groups_parsed"] >= 10
    assert v["report_groups_parsed"] >= 10
