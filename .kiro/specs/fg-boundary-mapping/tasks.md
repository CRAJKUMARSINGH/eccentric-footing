# Implementation Plan: FG Boundary Mapping Module

## Overview

Implement `fg_boundary_map.py` as a new root-level library module that extracts
the FG → column-node position map directly from the three RAJAT VILLA source
files (`RAJAT_FIXED.std`, `RAJATFDR.html`, `DETAILED FOOTING DESIGN.html`),
derives the lattice, boundary classification and boundary-side list for every
FG group, cross-checks the result against the verified classification already
used by `rajat_project` and `footing_drafting`, and writes the derived map as
an atomic JSON artifact consumed by `footing_drafting` and the strap loop.

The companion test file `tests/test_fg_boundary_map.py` verifies all extraction,
cross-check, artifact, and determinism requirements.

## Tasks

- [x] 1. Create `fg_boundary_map.py` root module skeleton
  - [x] 1.1. Add module docstring, `sys.path` shim, and imports block; define
    module-level path constants (`_VILLA`, `STAAD_MODEL`, `SCHEDULE_HTML`,
    `DETAIL_REPORT`, `MAP_ARTIFACT`) pointing at the `RAJAT VILLA/` subfolder
    _Requirements: 1.1, 1.2, 1.3_
  - [x] 1.2. Define `ExtractionError(ValueError)` and `MismatchError(ValueError)`
    custom exceptions with constructor signatures `ExtractionError(source, section)`
    and `MismatchError(fg, derived, verified)`
    _Requirements: 1.4, 3.2_
  - [x] 1.3. Define `FGEntry` frozen dataclass with fields: `fg`, `column`,
    `node`, `lattice_i`, `lattice_j`, `x_mm`, `y_mm`, `position`, `boundaries`
    _Requirements: 2.1, 2.2, 2.3, 2.4, 4.1_

- [x] 2. Implement source parsing helpers
  - [x] 2.1. Implement `parse_staad_supports(path)` → `dict[int, tuple[float,float,float]]`
    — read the STAAD file (UTF-8-sig), extract the `JOINT COORDINATES` section,
    pull X/Y/Z per node, then identify each `FIXED` support node; raise
    `ExtractionError(path, "JOINT COORDINATES")` or
    `ExtractionError(path, "SUPPORTS")` if either section yields zero entries
    _Requirements: 1.1, 1.4_
  - [x] 2.2. Implement `parse_schedule(path)` → `dict[str, dict]`
    — read `RAJATFDR.html` (UTF-8), locate the footing-schedule table, extract
    per-row: footing group name, column number, axial load, Mx, My; raise
    `ExtractionError(path, "schedule table")` if fewer than 10 rows are found
    _Requirements: 1.2, 1.4_
  - [x] 2.3. Implement `parse_detail_report(path)` → `dict[str, dict]`
    — read `DETAILED FOOTING DESIGN.html` (cp1252), split on `Design of FG\d+`,
    extract column size `(b x l)` and working/ultimate loads per FG; raise
    `ExtractionError(path, "Design of FGn")` if fewer than 10 groups are found
    _Requirements: 1.3, 1.4_

- [x] 3. Implement lattice derivation and position classification
  - [x] 3.1. Implement `_derive_lattice(support_coords)` → `dict[int, tuple[int,int]]`
    — take the dict of node → (X, Y, Z) from `parse_staad_supports`; collect
    distinct rounded X values and distinct (negated) Z values; sort each set
    ascending; assign lattice index i by X rank and j by Z rank; return
    `{node: (i, j)}` for every support node
    _Requirements: 2.2, 2.3_
  - [x] 3.2. Implement `_classify_position(i, j, max_i, max_j)` → `str`
    — corner if on both X and Y extremes (i∈{0,max_i} and j∈{0,max_j});
    edge if on one extreme only; interior otherwise; return strings matching
    `rajat_project` / `footing_drafting` vocabulary (`"corner"`, `"edge_x"`,
    `"interior"`)
    _Requirements: 2.4_
  - [x] 3.3. Implement `_boundary_sides(i, j, max_i, max_j)` → `list[str]`
    — return a subset of `["left", "right", "front", "rear"]` for the
    grid-extreme sides the node sits on; `i==0` → `"left"`, `i==max_i` → `"right"`,
    `j==0` → `"front"`, `j==max_j` → `"rear"`
    _Requirements: 2.4_

- [x] 4. Implement cross-check against verified classification
  - [x] 4.1. Implement `_cross_check(derived_map, rajat_fg_pos, drafting_fg_node)`
    → `dict` with keys `"match_count"` and `"mismatches"` (list of dicts)
    — for every FG in derived map, compare `position` and `(lattice_i, lattice_j)`
    against `rajat_fg_pos[fg]` (from `rajat_project.FG_POSITION`) and
    `drafting_fg_node[fg]` (from `footing_drafting.FG_NODE`); collect every
    disagreement; raise `MismatchError` naming the first disagreement if any
    _Requirements: 3.1, 3.2, 3.3_

- [x] 5. Implement extraction orchestrator and atomic artifact writer
  - [x] 5.1. Implement `extract(write=True, model=None, schedule=None, detail=None)`
    → `dict` — orchestrate all three parsers, `_derive_lattice`, position
    classification, boundary sides, `_cross_check`; build the per-FG entry list
    matching the `FGEntry` fields; build and return the result dict with keys
    `"entries"`, `"verification"` (counts + cross-check status), `"sources"`
    (resolved file paths + mtimes); do NOT write unless `write=True`
    _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 5.2, 5.3_
  - [x] 5.2. Implement `_atomic_write(path, data)` — serialise `data` to JSON
    (indent 2, `sort_keys=True`) into `path.with_suffix('.json.tmp')`, then
    `Path.rename()` to `path`; this ensures an interrupted run never leaves a
    partial artifact
    _Requirements: 4.4_
  - [x] 5.3. Ensure `extract` calls `_atomic_write` when `write=True`, writing
    to `MAP_ARTIFACT` (`fg_boundary_map.json` at repo root)
    _Requirements: 4.1, 4.4_
  - [x] 5.4. Implement `load_map(path=None)` → `list[dict]` — read and return
    the `"entries"` list from the artifact at `path` (default `MAP_ARTIFACT`)
    _Requirements: 4.2, 4.3_

- [x] 6. Add `__main__` block
  - [x] 6.1. `if __name__ == "__main__":` block: parse optional `--model`,
    `--schedule`, `--detail`, `--no-write` flags; call `extract(write=not args.no_write)`;
    print one-line summary (entry count, cross-check match count, artifact path
    or `--no-write`); on `ExtractionError` / `MismatchError` print the error and
    exit with code 1
    _Requirements: 5.2_

- [x] 7. Update `footing_drafting.py` to consume the Map Artifact
  - [x] 7.1. Add `_load_fg_node_from_artifact()` helper near the top of the
    module — try to read `fg_boundary_map.json` from the repo root; if present
    and valid, return `{entry["fg"]: (entry["lattice_i"], entry["lattice_j"]) ...}`;
    if absent or invalid, return `None`
    _Requirements: 4.2_
  - [x] 7.2. Modify `grid_node(group)` to call `_load_fg_node_from_artifact()`
    first; fall back to the built-in `FG_NODE` dict only if the artifact is
    absent or the group is not found in it; keep `FG_NODE` as-is for the fallback
    _Requirements: 4.2_

- [x] 8. Write `tests/test_fg_boundary_map.py`
  - [x] 8.1. Write `test_all_fg_groups_present` — call `extract(write=False)`,
    assert `len(entries) == 10` and every `"FG1"` through `"FG10"` is present
    _Requirements: 2.5_
  - [x] 8.2. Write `test_node_coordinates_match_staad` — for each entry assert
    that `x_mm` and `y_mm` match the STAAD source coordinates (after normalising
    to front-left origin) within 10 mm
    _Requirements: 1.1, 2.3_
  - [x] 8.3. Write `test_lattice_positions_consistent` — assert corner entries
    have `(i, j)` with `i ∈ {0, max_i}` and `j ∈ {0, max_j}`; edge entries have
    exactly one extreme axis; interior entries have no extreme axis
    _Requirements: 2.2, 2.4_
  - [x] 8.4. Write `test_position_class_matches_verified` — assert every entry's
    `position` matches `rajat_project.FG_POSITION[fg]` exactly
    _Requirements: 3.1, 3.3_
  - [x] 8.5. Write `test_cross_check_passes` — call `extract(write=False)`,
    assert `verification["cross_check"]["mismatches"] == []` and
    `verification["cross_check"]["match_count"] == 10`
    _Requirements: 3.3_
  - [x] 8.6. Write `test_artifact_written_and_roundtrips` (tmp_path) — call
    `extract(write=True, ...)` with paths redirected to a temp model/html copy;
    assert `fg_boundary_map.json` exists; load it back; assert all 10 entries
    present with consistent field values
    _Requirements: 4.1, 4.4_
  - [x] 8.7. Write `test_deterministic` — call `extract(write=False)` twice;
    assert the JSON serialisation is byte-identical both times
    _Requirements: 5.1_
  - [x] 8.8. Write `test_source_files_unmodified` — record mtime of the three
    source files before `extract(write=False)`, call it, assert mtimes unchanged
    _Requirements: 5.3_
  - [x] 8.9. Write `test_extraction_error_on_bad_staad` (tmp_path) — write a
    truncated STAAD file without a SUPPORTS section; assert `ExtractionError`
    is raised naming the file and the missing section
    _Requirements: 1.4_
  - [x] 8.10. Write `test_boundary_sides_correct` — assert FG1/FG3/FG8/FG10
    each have exactly two boundary sides; FG4/FG5/FG6/FG7 each have exactly one;
    FG2/FG9 have an empty boundary list
    _Requirements: 2.4_

- [x] 9. Checkpoint — run full suite and validate end-to-end
  - [x] 9.1. Run `python fg_boundary_map.py` and confirm: 10 entries parsed,
    10/10 cross-check matches, `fg_boundary_map.json` written with correct content
    _Requirements: 4.1, 5.2_
  - [x] 9.2. Run `python -m pytest tests/test_fg_boundary_map.py -v` and confirm
    all tests pass
    _Requirements: 1.1–5.3_
  - [x] 9.3. Confirm `footing_drafting.grid_node("FG1")` returns the same value
    when `fg_boundary_map.json` is present (artifact path) and when it is renamed
    away (fallback path)
    _Requirements: 4.2_

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2", "1.3"] },
    { "id": 1, "tasks": ["2.1", "2.2", "2.3"] },
    { "id": 2, "tasks": ["3.1", "3.2", "3.3"] },
    { "id": 3, "tasks": ["4.1"] },
    { "id": 4, "tasks": ["5.1", "5.2", "5.3", "5.4"] },
    { "id": 5, "tasks": ["6.1"] },
    { "id": 6, "tasks": ["7.1", "7.2"] },
    { "id": 7, "tasks": ["8.1", "8.2", "8.3", "8.4", "8.5", "8.6", "8.7", "8.8", "8.9", "8.10"] },
    { "id": 8, "tasks": ["9.1", "9.2", "9.3"] }
  ]
}
```

## Notes

- `RAJAT_FIXED.std` node numbers 1–10 are the fixed supports; Y coordinate (height)
  is irrelevant to plan classification — plan position uses X and Z (negated to
  give positive "depth from front").
- The STAAD coordinate frame has Z negative going "into the page" (front = least
  negative Z, i.e. Z = −9.734). Negating Z gives a positive depth coordinate with
  front = smallest value.
- The schedule HTML (`RAJATFDR.html`) contains column numbers `C1`–`C10` matching
  STRUDS footing group numbers `FG1`–`FG10`; `parse_schedule` relies on this
  one-to-one correspondence.
- `footing_drafting.FG_NODE` is derived from `rajat_project.REFERENCE_GRID` using
  the same `{FG{n}: REFERENCE_GRID[n]}` mapping; the cross-check in task 4.1
  therefore verifies both sources simultaneously.
- The artifact path `fg_boundary_map.json` is at the repo root (same level as
  `footing_drafting.py`) so `footing_drafting` can locate it without path
  arithmetic.
- The `footing_drafting.grid_node` fallback (task 7.2) is a no-op during normal
  operation once the artifact exists; it protects CI runs where the artifact
  has not been generated yet.
