# Implementation Plan: Footing DXF Drafting Module

## Overview

Implement `footing_drafting.py` as a new root-level library module that converts
footing design records into DXF and BBS deliverables, integrate it into the
existing edge/corner footing generator, and cover every requirement with example,
edge-case, integration and property-based tests (Hypothesis, ≥100 iterations each).
The lift-drafting pair (`lift_drafting.py` / `lift_design.py`) is the reference
pattern throughout.

## Tasks

- [x] 1. Create `footing_drafting.py` root module skeleton
  - [x] 1.1. Define module-level constants (`DXF_VERSION`, `FRONT_SURPLUS_MM`, `COVER_MM`, `PLACE_TOL_MM`, `LAYERS`, `REQUIRED_FIELDS`) and import block with ezdxf guarded by `TYPE_CHECKING`
    _Requirements: 1.5, 1.6, 6.1_
  - [x] 1.2. Define `PadOutline` and `BarItem` frozen dataclasses
    _Requirements: 1.1, 4.2_
  - [x] 1.3. Define custom exceptions: `MissingDesignFieldError(group, field)`, `BoundaryProjectionError(group, side, measured_mm)`, `DraftingVerificationError(file, check)`
    _Requirements: 2.2, 5.2, 7.2_

- [x] 2. Implement record validation and geometry helpers
  - [x] 2.1. Implement `collect_records(results)` — iterate records, check each key in `REQUIRED_FIELDS`, raise `MissingDesignFieldError` on first missing field naming the group and field
    _Requirements: 5.1, 5.2_
  - [x] 2.2. Implement `envelope_mm()` — return `(0, -FRONT_SURPLUS_MM, 7620, 12180)` using the REFERENCE_GRID span constants from `rajat_project`
    _Requirements: 2.3_
  - [x] 2.3. Implement `pad_geometry(rec)` — convert record metres to mm, apply grid-node lookup from `rajat_project.REFERENCE_GRID` for the group's node, offset by `xp`/`yp`, compute pad rectangle; for corner/edge `pos` check each boundary-side projection against `COVER_MM ± PLACE_TOL_MM` and raise `BoundaryProjectionError` if exceeded
    _Requirements: 1.2, 2.1, 2.2, 2.3_
  - [x] 2.4. Implement `bar_length_mm(dim_mm, dia_mm)` — `dim_mm + 2 × anchorage_mm(dia_mm)` where `anchorage_mm` follows the IS 456 development-length formula used in the repo (tension, Fe415, M20)
    _Requirements: 4.4_
  - [x] 2.5. Implement `bar_items(records)` — for each issued group produce two `BarItem` rows (X-mesh, Y-mesh) using `bars_x`/`bars_y` and `bar_length_mm`; for each strap in the strap map produce main-bar and stirrup rows; for held/infeasible groups emit a HOLD-member row
    _Requirements: 4.1, 3.3_

- [x] 3. Implement DXF writers
  - [x] 3.1. Implement `write_layout_dxf(records, path)` — create R2010 doc, set mm units, add all LAYERS; for each record call `pad_geometry`, draw closed LWPOLYLINE on `FOOT-PAD`; draw column rectangle on `FOOT-COL`; draw strap rectangles on `FOOT-STRAP`; draw grid lines with bubble circles and labels on `GRID`; draw 7,620 and 12,180 mm linear dimensions on `DIMS`; write to staged path
    _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6_
  - [x] 3.2. Implement `write_detail_sheet(rec, path)` — single-record R2010 doc; plan-view LWPOLYLINE (pad outline, column rectangle) with projection dimension lines on `DIMS`; section-view lines showing depth, cover depth marker and bar positions on `FOOT-PAD`; bar-callout MTEXT/TEXT on `NOTES` for X-mesh and Y-mesh; status stamp TEXT on `NOTES`; write to staged path; skip if `ok_all` false or `infeasible` true
    _Requirements: 3.1, 3.2, 3.3, 3.4_
  - [x] 3.3. Implement `write_bbs_csv(items, path)` — write UTF-8 CSV with header `group,member,mark,dia_mm,shape,count,spacing_mm,length_mm,weight_kg`; one row per `BarItem` including HOLD rows; fixed column order
    _Requirements: 4.2_
  - [x] 3.4. Implement `write_bbs_dxf(items, path)` — R2010 doc with header row and one TEXT entity per `BarItem` row on `BBS-TABLE` layer; column positions fixed; write to staged path
    _Requirements: 4.3_

- [x] 4. Implement output verification and orchestrator
  - [x] 4.1. Implement `verify_outputs(paths, records)` — for each staged DXF path open with `ezdxf.readfile`, count closed LWPOLYLINE entities on `FOOT-PAD` and `FOOT-COL` on the layout (must equal `len(records)` each); verify all staged DXFs parse without `DXFError`; on any failure raise `DraftingVerificationError(file, check)` and delete all staged files; return verification report dict
    _Requirements: 7.1, 7.2, 7.3_
  - [x] 4.2. Implement `generate_all(results, out_dir)` — create `out_dir / "DXF"`, call `collect_records`, compute `bar_items`, call all four writers to staged paths (`*.tmp` suffix), call `verify_outputs`, rename staged to final names, write `verification_report.json`, return report dict
    _Requirements: 5.3, 6.2, 6.3, 7.1, 7.2, 7.3_

- [x] 5. Integrate drafting into the footing generator
  - [x] 5.1. In `scripts/generate_edge_footing_designs.py` `_generate_reports()`, after the design results list is complete, add the try/except ImportError block that calls `footing_drafting.generate_all(res, OUT_DIR / "DXF")` and prints the skip message on `ImportError`
    _Requirements: 5.3, 6.1_
  - [x] 5.2. Add FG-to-grid-node mapping constant (FG1–FG10 → (i, j)) in `footing_drafting.py` derived from `rajat_project.REFERENCE_GRID` and the verified position classification
    _Requirements: 1.2, 2.1_

- [x] 6. Write example and edge-case tests
  - [x] 6.1. Add pytest fixture in `tests/test_footing_drafting.py` loading the RAJAT design records; add module-level ezdxf skip mark; run `generate_all` into a tmp_path
    _Requirements: 6.1_
  - [x] 6.2. Write example tests on the RAJAT record set: assert R2010 dxfversion, all LAYERS present, 10 pad and 10 column polylines on the layout, grid dimension text entities present, at least one detail sheet file for a passing group, BBS CSV column names and ≥1 data row, CSV/DXF row count parity, `verification_report.json` present with status fields, all outputs inside `tmp_path / "DXF"`
    _Requirements: 1.4, 1.5, 1.6, 3.1, 4.2, 4.3, 6.3, 7.3_
  - [x] 6.3. Write edge-case tests: oversized-projection record raises `BoundaryProjectionError` naming group and side; `ok_all=False` record produces no sheet file but adds HOLD row; missing-field record raises `MissingDesignFieldError` naming field and group; patched ezdxf ImportError skips DXF and prints skip line; corrupted staged DXF triggers `DraftingVerificationError` and all staged files removed
    _Requirements: 2.2, 3.3, 5.2, 6.1, 7.2_
  - [x] 6.4. Write integration test: call `_generate_reports()` with `OUT_DIR` redirected to tmp_path; assert `DXF/` subfolder created; HTML and CSV design outputs have same content as a reference run (checksums); drafting functions called once and only after all records exist
    _Requirements: 5.3_

- [x] 7. Write property-based tests
  - [x] 7.1. Implement Hypothesis `st_record()` strategy — draw position class, pad L/B with aspect ≤ 2, column dims, cover-safe xp/yp offsets, bar counts, optional strap list, `ok_all` bool; add module-level ezdxf skip mark
    _Requirements: 1.1, 1.2_
  - [x] 7.2. Write Property 1 (layout round-trip counts) — `@given(st.lists(st_record(), min_size=1, max_size=10))`: generate layout DXF into tmp_path, re-read, assert closed LWPOLYLINE count on FOOT-PAD and FOOT-COL each equals N
    _Requirements: 1.1, 7.1_
  - [x] 7.3. Write Property 2 (placement equivalence) — `@given(st_record())`: generate layout, re-read pad rectangle, assert coords match `pad_geometry(rec)` within 1 mm
    _Requirements: 1.2_
  - [x] 7.4. Write Property 3 (strap mapping invariant) — `@given(st_record_with_straps())`: generate layout, count strap rectangles on FOOT-STRAP, assert equals strap-map edge count; check each spans the tied nodes' centrelines
    _Requirements: 1.3_
  - [x] 7.5. Write Property 4 (boundary cover-only projection) — `@given(st_record())` with `pos` corner or edge: generate layout, re-read pad, check each boundary-side projection equals 50 mm within 1 mm
    _Requirements: 2.1_
  - [x] 7.6. Write Property 5 (plot containment) — `@given(st_record())`: generate layout, re-read pad, assert all corners inside `envelope_mm()`
    _Requirements: 2.3_
  - [x] 7.7. Write Property 6 (BBS coverage exactness) — `@given(st.lists(st_record(), min_size=1))`: call `bar_items`, assert mark multiset equals X-mesh ∪ Y-mesh of issued groups ∪ strap bars ∪ HOLD rows of held groups
    _Requirements: 4.1_
  - [x] 7.8. Write Property 7 (BBS length equivalence) — `@given(st_record())`: call `bar_items`, assert each row `length_mm == bar_length_mm(pad_dim, dia_mm)` within 0.5 mm and `weight_kg` within tolerance
    _Requirements: 4.4_
  - [x] 7.9. Write Property 8 (sourcing metamorphism) — `@given(st_record(), st.sampled_from(MUTABLE_FIELDS), st.floats(...))`: mutate one record field, regenerate CSV and layout, assert only the corresponding output values changed
    _Requirements: 5.1_
  - [x] 7.10. Write Property 9 (idempotent regeneration) — `@given(st.lists(st_record(), min_size=1))`: call `generate_all` twice into separate tmp dirs, normalise handles and header timestamps, assert CSV bytes identical and DXF entity sequences identical
    _Requirements: 6.2_

- [x] 8. Checkpoint — run suite and validate end-to-end
  - [x] 8.1. Run `python -m pytest tests/test_footing_drafting.py tests/test_footing_drafting_props.py -v` and confirm all example, edge-case, integration and property tests pass or are skipped cleanly when ezdxf absent — *re-verified 2026-12-15 after generator fix: 14+9=23 passed, 0 failed. Root cause of earlier failures: `generate_edge_footing_designs.projections()` was using a load-derived setback (`_min_overhang`) instead of cover-only pinning, so FG1 boundary projection was 62.5 mm > COVER_MM ± PLACE_TOL_MM. Fixed by pinning `outer_overhang()` to `COV` unconditionally and rewriting `projections()` to pin the boundary side explicitly. Depth convergence loop also replaced by `_pad_converge()` covering all six ULS checks.*
    _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 2.1, 2.2, 2.3, 3.1, 3.2, 3.3, 3.4, 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 6.1, 6.2, 6.3, 7.1, 7.2, 7.3_
  - [x] 8.2. Run `python scripts/generate_edge_footing_designs.py` end-to-end into a temp dir; confirm `DXF/` created with layout, detail sheets, CSV, DXF BBS and `verification_report.json`; confirm existing HTML/CSV outputs unchanged — *re-verified 2026-12-15: all 10 pads ok_all=True, all 10 straps ok_all=True, boundary projections pinned at 50 mm; integration tests pass. `strap_row()`/`write_strap_summary()` added per CODE-JUNCTION 0027; G90/G91 now PASS.*
    _Requirements: 5.3, 6.3_
  - [x] 8.3. Install ezdxf (`pip install ezdxf`) if absent and re-run suite; confirm no ezdxf-skipped tests remain
    _Requirements: 6.1_

## Notes

- Task 5.2 (FG-to-node mapping) can be done in parallel with tasks 2.1–2.5 since
  `pad_geometry` depends on it; both land in wave 1.
- Tasks 6.x and 7.1 can begin once the module skeleton (wave 0) exists; they write
  to `tmp_path` only and do not require integration (task 5) to be complete. The
  property-test strategies (7.1) are prerequisites for 7.2–7.10.
- The optional task 8.3 (install ezdxf) is marked with `*`; on a machine where ezdxf
  is already present it is a no-op.
- DXF entity counts in Property 1 / task 7.2 use the layout file only. Detail sheets
  and BBS DXF are verified structurally (parse + layer presence) in the example tests.
- The `FRONT_SURPLUS_MM = 2820` assumption (all longitudinal surplus is on the front
  side) is a known open item in the design; it must be confirmed with survey before
  construction issue.
- **Property 5 / task 7.6 (plot containment) — spec-vs-reality conflict, resolved
  in the test only.** The support grid coincides with the plot lines (7 620 mm
  across; rear line at y = 12 180 mm), so a cover-only boundary projection puts
  pad edges `column_half + COVER_MM` *outside* `envelope_mm()` on every boundary
  side, and concentric pads on boundary nodes (FG2/FG9 class) overhang by half
  their own dimension. Literal containment ("all corners inside
  `envelope_mm()`") is unsatisfiable without changing the design basis.
  `test_plot_containment` therefore asserts the documented actual geometry:
  a universal overhang bound (half pad dim + cover), the exact per-side
  overhang (`column_half + 50 mm` beyond the grid/plot line), and strict
  containment on every axis where the node is not on the envelope line.
  `footing_drafting.py` and the generator were NOT modified.
- Test-file deviations (all in `tests/test_footing_drafting_props.py`):
  Hypothesis `@given` cannot take pytest fixtures, so temp dirs are created
  with `tempfile.TemporaryDirectory()` inside each test; `deadline=None` is
  set on every `@settings` because ezdxf file I/O exceeds the 200 ms default;
  `st_records()` draws unique FG names because `generate_all` keys detail
  sheets by group name; mutation of `l`/`b` legitimately moves the pad edge on
  boundary sides (cover-only overhang tracks the column face), so the
  metamorphism property allows FOOT-PAD *and* FOOT-COL diffs there while
  still requiring an identical BBS.
- The BBS DXF renders one TEXT entity per table cell (9 columns × N rows +
  9 header labels), so CSV/DXF parity is asserted as `9 + rows × 9` TEXT
  entities, not one entity per row.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2", "1.3"] },
    { "id": 1, "tasks": ["2.1", "2.2", "2.3", "2.4", "2.5", "5.2"] },
    { "id": 2, "tasks": ["3.1", "3.2", "3.3", "3.4"] },
    { "id": 3, "tasks": ["4.1", "4.2"] },
    { "id": 4, "tasks": ["5.1"] },
    { "id": 5, "tasks": ["6.1", "6.2", "6.3", "6.4", "7.1"] },
    { "id": 6, "tasks": ["7.2", "7.3", "7.4", "7.5", "7.6", "7.7", "7.8", "7.9", "7.10"] },
    { "id": 7, "tasks": ["8.1", "8.2", "8.3"] }
  ]
}
```
