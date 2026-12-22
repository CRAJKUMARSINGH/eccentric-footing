"""Round-trip: drawing-intake geometry_handoff → STRUDS DXF/JSON importer.

Tests the three JSON shapes the Flask app can produce and verifies that
struds.draw.dxf_import.load() accepts all of them without raising.

No STRUDS desktop, no PDF, no network — pure in-process.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from struds.draw.dxf_import import load


def test_real_geometry_export_preserves_plan_axes_and_sections(tmp_path):
    from types import SimpleNamespace

    from pdf_drafting import geometry_handoff

    exported = geometry_handoff(
        crop=SimpleNamespace(x0=10, y1=250),
        columns={"C1": (30, 210, 38, 45), "C2": (180, 100, 23, 60)},
        axes=[], outlines={}, scale=10, page=1, instructions="",
        origin=(-1, 2), elevation=3.2,
    )
    assert exported["column_candidates"] == {"C1": [-0.8, 2.4], "C2": [0.7, 3.5]}
    rows = load(_write(tmp_path, exported, "drawing.json"))
    assert len(rows) == 2
    assert {
        row["mark"]: (row["x_mm"], row["y_mm"], row["b_mm"], row["l_mm"])
        for row in rows
    } == {"C1": (-800, 2400, 380, 450), "C2": (700, 3500, 230, 600)}


# ── fixtures ─────────────────────────────────────────────────────────────────

HANDOFF_JSON = {
    "status": "draft geometry for review and native model entry",
    "review_state": "HOLD",
    "applied": False,
    "units": "m",
    "coordinate_order": ["X", "Z"],
    "elevation_y": 0.75,
    "origin_xz": [0.0, 0.0],
    "source_page": 1,
    "scale_mm_per_point": 2.5,
    # Shape 1: list of dicts with x_mm/y_mm/b_mm/l_mm — the canonical shape
    "columns": [
        {"mark": "C1", "x_mm": 5569, "y_mm": 9734,  "b_mm": 230, "l_mm": 300},
        {"mark": "C2", "x_mm": 9379, "y_mm": 9734,  "b_mm": 230, "l_mm": 300},
        {"mark": "C3", "x_mm": 13189, "y_mm": 9734, "b_mm": 380, "l_mm": 450},
        {"mark": "C4", "x_mm": 5569, "y_mm": 13794, "b_mm": 380, "l_mm": 450},
        {"mark": "C5", "x_mm": 9379, "y_mm": 13794, "b_mm": 380, "l_mm": 450},
    ],
    "column_candidates": {
        "C1": [5.569, 9.734],
        "C2": [9.379, 9.734],
        "C3": [13.189, 9.734],
        "C4": [5.569, 13.794],
        "C5": [9.379, 13.794],
    },
    "provenance": {"source": "pdf_drafting.geometry_handoff"},
}

PREVIEW_JSON = {
    # Shape 2: columns is a dict of mark → (cx, cy, w_pts, h_pts)
    # This is what the /drafting preview endpoint returns before the user
    # clicks "Export" or "Handoff".
    "columns": {
        "C1": [100.0, 200.0, 230.0, 300.0],
        "C2": [300.0, 200.0, 230.0, 300.0],
        "C3": [500.0, 200.0, 380.0, 450.0],
    },
    "axes": [],
    "outlines": {},
    "scale": None,
}

CANDIDATES_ONLY_JSON = {
    # Shape 3: only column_candidates present (no "columns" key).
    # Occurs when the handoff was partially written or stripped by an older
    # version of pdf_drafting before the "columns" list was added.
    "column_candidates": {
        "C1": [5.569, 9.734],
        "C2": [9.379, 9.734],
        "C3": [13.189, 17.854],
    },
    "provenance": {"source": "pdf_drafting.geometry_handoff"},
}


# ── helpers ───────────────────────────────────────────────────────────────────

def _write(tmp_path: Path, data: dict, name: str = "test.json") -> Path:
    p = tmp_path / name
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


# ── Shape 1: canonical handoff list ──────────────────────────────────────────

class TestHandoffList:
    def test_returns_correct_count(self, tmp_path):
        cols = load(_write(tmp_path, HANDOFF_JSON))
        assert len(cols) == 5

    def test_marks_preserved(self, tmp_path):
        cols = load(_write(tmp_path, HANDOFF_JSON))
        marks = [c["mark"] for c in cols]
        assert marks == ["C1", "C2", "C3", "C4", "C5"]

    def test_coordinates_in_mm(self, tmp_path):
        cols = load(_write(tmp_path, HANDOFF_JSON))
        c1 = next(c for c in cols if c["mark"] == "C1")
        assert c1["x_mm"] == 5569
        assert c1["y_mm"] == 9734

    def test_dimensions_preserved(self, tmp_path):
        cols = load(_write(tmp_path, HANDOFF_JSON))
        c3 = next(c for c in cols if c["mark"] == "C3")
        assert c3["b_mm"] == 380
        assert c3["l_mm"] == 450

    def test_source_tag_is_json(self, tmp_path):
        cols = load(_write(tmp_path, HANDOFF_JSON))
        assert all(c["source"] == "json" for c in cols)

    def test_no_duplicates(self, tmp_path):
        # Even if the handoff has a duplicate mark, dedup must keep only first
        data = dict(HANDOFF_JSON)
        data["columns"] = HANDOFF_JSON["columns"] + [
            {"mark": "C1", "x_mm": 0, "y_mm": 0, "b_mm": 230, "l_mm": 300}
        ]
        cols = load(_write(tmp_path, data))
        assert len([c for c in cols if c["mark"] == "C1"]) == 1

    def test_x_y_short_keys_accepted(self, tmp_path):
        """Importer accepts the short x/y/b/l key aliases too."""
        data = {
            "columns": [
                {"mark": "C1", "x": 5569, "y": 9734, "b": 230, "l": 300},
            ]
        }
        cols = load(_write(tmp_path, data))
        assert cols[0]["x_mm"] == 5569
        assert cols[0]["b_mm"] == 230

    def test_dsl_generation_round_trips(self, tmp_path):
        """to_dsl() must produce one COLUMN line per imported column."""
        from struds.draw.dxf_import import to_dsl
        cols = load(_write(tmp_path, HANDOFF_JSON))
        dsl = to_dsl(cols)
        column_lines = [ln for ln in dsl.splitlines() if ln.startswith("COLUMN ")]
        assert len(column_lines) == 5
        # Each line must include the section size in size=LxB format
        for ln in column_lines:
            assert "size=" in ln


# ── Shape 2: preview map ──────────────────────────────────────────────────────

class TestPreviewMap:
    def test_returns_correct_count(self, tmp_path):
        cols = load(_write(tmp_path, PREVIEW_JSON))
        assert len(cols) == 3

    def test_marks_present(self, tmp_path):
        cols = load(_write(tmp_path, PREVIEW_JSON))
        marks = {c["mark"] for c in cols}
        assert marks == {"C1", "C2", "C3"}

    def test_dimensions_extracted_from_tuple(self, tmp_path):
        """w/h values in plausible mm range (50–2000) must be used as b/l."""
        cols = load(_write(tmp_path, PREVIEW_JSON))
        c1 = next(c for c in cols if c["mark"] == "C1")
        assert c1["b_mm"] == 230
        assert c1["l_mm"] == 300

    def test_oversized_tuple_values_get_defaults(self, tmp_path):
        """w/h outside 50–2000 mm fall back to 230×300."""
        data = {
            "columns": {
                "C1": [100.0, 200.0, 50000.0, 70000.0],  # PDF units, not mm
            }
        }
        cols = load(_write(tmp_path, data))
        assert cols[0]["b_mm"] == 230
        assert cols[0]["l_mm"] == 300

    def test_source_tag_is_json_preview(self, tmp_path):
        cols = load(_write(tmp_path, PREVIEW_JSON))
        assert all(c["source"] == "json-preview" for c in cols)

    def test_coordinates_default_to_zero(self, tmp_path):
        """Preview has no world origin; x_mm/y_mm must default to 0."""
        cols = load(_write(tmp_path, PREVIEW_JSON))
        assert all(c["x_mm"] == 0 for c in cols)
        assert all(c["y_mm"] == 0 for c in cols)

    def test_empty_map_raises(self, tmp_path):
        from struds.draw import dxf_import as di
        with pytest.raises(di.ImportError):
            load(_write(tmp_path, {"columns": {}}))


# ── Shape 3: candidates-only map ─────────────────────────────────────────────

class TestCandidatesOnly:
    def test_returns_correct_count(self, tmp_path):
        cols = load(_write(tmp_path, CANDIDATES_ONLY_JSON))
        assert len(cols) == 3

    def test_metre_coords_converted_to_mm(self, tmp_path):
        cols = load(_write(tmp_path, CANDIDATES_ONLY_JSON))
        c1 = next(c for c in cols if c["mark"] == "C1")
        assert c1["x_mm"] == 5569
        assert c1["y_mm"] == 9734

    def test_default_dimensions_applied(self, tmp_path):
        cols = load(_write(tmp_path, CANDIDATES_ONLY_JSON))
        assert all(c["b_mm"] == 230 for c in cols)
        assert all(c["l_mm"] == 300 for c in cols)

    def test_source_tag_is_json_candidates(self, tmp_path):
        cols = load(_write(tmp_path, CANDIDATES_ONLY_JSON))
        assert all(c["source"] == "json-candidates" for c in cols)

    def test_missing_all_column_keys_raises(self, tmp_path):
        from struds.draw import dxf_import as di
        with pytest.raises(di.ImportError):
            load(_write(tmp_path, {"provenance": {}}))


# ── API endpoint round-trip ───────────────────────────────────────────────────

class TestApiEndpointRoundTrip:
    """POST /api/import/dxf returns a column list; that list must survive a
    second load() call (i.e., the endpoint output is itself valid input)."""

    def test_endpoint_output_is_reimportable(self, tmp_path):
        """Columns returned by /api/import/dxf can be fed back into load()."""
        p = _write(tmp_path, HANDOFF_JSON)
        cols = load(p)

        # Simulate what /api/import/dxf returns to the caller
        api_response = {"columns": cols, "count": len(cols)}

        # Write the API response as a new JSON file and re-import it
        p2 = tmp_path / "api_response.json"
        p2.write_text(json.dumps(api_response), encoding="utf-8")

        cols2 = load(p2)
        assert len(cols2) == len(cols)
        for a, b in zip(cols, cols2):
            assert a["mark"]  == b["mark"]
            assert a["x_mm"]  == b["x_mm"]
            assert a["y_mm"]  == b["y_mm"]
            assert a["b_mm"]  == b["b_mm"]
            assert a["l_mm"]  == b["l_mm"]

    def test_handoff_columns_list_matches_candidates_positions(self, tmp_path):
        """The 'columns' list and 'column_candidates' map in a handoff JSON
        must resolve to the same set of marks at the same mm coordinates."""
        # Load via Shape 1 (columns list)
        cols_list = load(_write(tmp_path, HANDOFF_JSON, "list.json"))

        # Load via Shape 3 (candidates map, columns key stripped)
        candidates_only = {
            "column_candidates": HANDOFF_JSON["column_candidates"]
        }
        cols_cands = load(_write(tmp_path, candidates_only, "cands.json"))

        list_by_mark  = {c["mark"]: c for c in cols_list}
        cands_by_mark = {c["mark"]: c for c in cols_cands}

        assert set(list_by_mark) == set(cands_by_mark)
        for mark in list_by_mark:
            # Coordinates must agree to within 1 mm (floating-point rounding)
            assert abs(list_by_mark[mark]["x_mm"] - cands_by_mark[mark]["x_mm"]) <= 1
            assert abs(list_by_mark[mark]["y_mm"] - cands_by_mark[mark]["y_mm"]) <= 1
