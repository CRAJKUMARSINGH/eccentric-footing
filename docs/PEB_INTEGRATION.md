# PEB integration

Self-contained module `peb/` for pre-engineered building portal frames (STAAD).

## Run (any agent or human)
1. `python -m peb.run --input peb/example_input.json --out out/peb --dry-run`
2. Inspect `out/peb/02_model/PEB1.std` and `03_summary/summary.json`.
3. With STAAD: `python -m peb.run --input <file> --out out/peb --staad-cmd <exe>` (or set `STAAD_CMD`).
4. Test: `python -m pytest tests/test_peb.py -q`

Exit codes: 0 ok, 2 bad input, 3 STAAD missing (non dry-run), 4 generated .std failed bridge checks.
Shortcut: `make peb` (dry-run on the example input, output in `out/peb`, which is git-ignored).

## Output layout
`01_input` · `02_model` (.std) · `03_summary` · `04_staad_results` (drop STAAD .anl/.out here) · `05_report/results.json` · `07_drawings` (SVG sheets, combined PDF, per-sheet DXF, `drawing_index.json`)

## Detailed drawings
Every `peb.run` writes `07_drawings/`: 15 review sheets covering GA, portal elevation, column/rafter details, knee/ridge connections, base plate/anchors, purlins/girts, roof/wall bracing, crane runway, foundation/pedestal schematic, bolt/weld schedule and material take-off. If `--optimize` wrote `06_optimization/best.json`, the drawings use that candidate input while keeping the project name.

Exports are **screening only**: member sizes, connection geometry, bolt/weld quantities and foundation sizes are indicative and must be verified in STAAD / engineering design before construction. PDF needs `pymupdf`; DXF needs `ezdxf` (both are in the `collections` extra). Missing optional exporters are recorded in `drawing_index.json.errors` without failing the run.

## Engineering hold gate (issue status)

Every run evaluates six pre-issue holds (`peb/checks.py`) and writes
`05_report/hold_register.json` + `05_report/HOLD_REGISTER.md`:

1. `staad_verification` — parses `04_staad_results/*.anl` for zero errors, completion banner, reactions/member forces, DL equilibrium closure.
2. `code_checks` — IS 800:2007 buckling (Cl 7.1.2.1), shear, bending, N-M interaction, section class (Table 2), slenderness (Table 3).
3. `connection_checks` — knee end plate, ridge splice, base plate bearing/thickness (IS 800 Cl 10, IS 456 Cl 34.4).
4. `anchor_layout` — anchor tension/shear/interaction, edge distance, pitch, embedment, pedestal clearance.
5. `soil_foundation` — `OPEN_INPUT_MISSING` until `foundation.sbc_kpa`, `foundation.founding_depth_m` and `foundation.source_ref` (geotech report) are supplied; then bearing/overturning/sliding/uplift checks.
6. `fabrication_dimensions` — cut lengths, bracket elevation, bolt gauge clearance, weld min/max (IS 800 Table 21), approximate-section flags.

Overall `issue_status`: `SCREENING-ONLY` while any hold is `OPEN_FAIL` / `OPEN_INPUT_MISSING` / `OPEN_STAAD_PENDING`; `REVIEW-READY` when all technical holds pass; `FOR-CONSTRUCTION` only when every hold is `CLEARED` **and** `signoff.engineer/licence/date` are set. No hold is ever cleared by assumption — missing geotechnical data stays open.

The register markdown carries an engineering notice, per-hold status table, and per-hold **required actions** (section upgrade path for failed code checks, connection redesign steps, required geotech inputs, sign-off fields). Every SVG/PDF/DXF sheet title block prints the live open-hold count and points to `HOLD_REGISTER.md`; `results.json` embeds `hold_summary.usage` stating permitted and prohibited uses.

The Flask app also serves the same sheets at `/peb/drawings` and exports `/api/peb/drawings/<name>.pdf` or `.dxf` (zip) for the bundled examples.

## STAAD input folder (all example projects)
A separate module exports the STAAD deck for **every** example project into one folder:

```bash
python -m peb.staad_inputs [--samples DIR] [--extra FILE] [--out DIR]   # default out: staad_input/
```

Reads `peb/samples/*.json` (the 15 portfolio projects) plus `peb/example_input.json`, builds the
deterministic deck for each via `peb.generator.build_std`, and writes `staad_input/<name>.std`
(one per project) together with an `INDEX.md` / `INDEX.json` mapping. Independent of a design
run (no per-project `01_input … 05_report` tree). Exit codes: 0 ok · 2 bad input.

## Input sheet (form-style)
Inputs are one flat sheet: `group.field,value` rows (CSV) or flat/nested JSON. Blank cell = default.
`python -m peb.run --write-template peb/my_inputs.csv` writes every field with **SAMPLE placeholder defaults**
(not taken from any external tool or post). Edit values, then run with `--input peb/my_inputs.csv`.
`design_code` = `IS` (IS 875/1893/800) or `ASCE` (ASCE 7 wind `qz=0.613 Kz Kzt Kd Ke V²`, ELF `Cs`, LRFD 2.3.1 combos;
extra fields `loads.wind_kz/kzt/kd/ke`, `seismic.sds/sd1`). With IS the ASCE-only fields are ignored, and vice versa.
Column/rafter names come from a small built-in section table; add real sections in `peb/schema.py` `SECTIONS`.

## Input fields
span, bay_spacing, n_bays, eave_height, roof_slope_deg, column, rafter (ISMB400/500/600, ISWB600),
loads{dead, live, wind_vb, wind_k1..k4, cpe_*, cpi}, seismic{zone_factor, importance, response_reduction, soil}, crane{capacity_kn>0, bracket_height, vertical_kn, min_vertical_kn, lateral_kn}. All of dead, live, wind, seismic, crane are always generated (defaults apply when omitted).
Units: m, kN, kN/m2, degrees.

## Assumptions / limits
- Draft: prismatic sections approximate tapered members; section properties need checking.
- Wind: pz = 0.6 Vz² with user-supplied Cpe/Cpi (not auto-derived from IS 875-3 tables).
- Single 2D frame, pinned bases; no member code-check stage.
- Load cases: 1 DL, 2 LL (IS 875-2), 3/4 WL (IS 875-3, cpi ±), 5/6 EL ±X (IS 1893), 7 crane vertical, 8 crane surge.
- Seismic (IS 1893-1): Ah=(Z/2)(I/R)(Sa/g), T=0.085h^0.75, seismic weight = roof DL + 25% crane vertical; base shear split to eave joints.
- EOT crane: wheel loads given as design values (impact included by user) applied at bracket joints; one position only, no moving-load envelope.
- 17 IS 800:2007 Table 4 strength combinations (DL/LL/CL/WL/EL, incl. 0.9DL uplift cases); serviceability not generated.
- STAAD load-direction syntax not validated against a STAAD install; review the .std before use.

## One-click optimisation (`--optimize`)
`python -m peb.run --input peb/example_input.json --out out/peb --optimize --dry-run`

Enumerates `optimization.columns x rafters x haunch_factors x bay_spacings` (building length kept, bays re-rounded),
generates a model per candidate, scores by steel weight, and picks the lightest candidate whose utilization
(max of column, rafter, deflection, sway) is within `optimization.utilization_limit`. Ties break on utilization then name.
Outputs in `06_optimization/`: `candidates_ranked.csv`, `best.json`, `best_<name>.std`.

**WARNING - simplified checks.** Utilization uses a closed-form two-hinged-portal estimate with elastic section capacity,
placeholder axial capacity (no buckling per IS 800 cl 7.1.2 / AISC), approximate haunch stiffness/weight, and no
purlin/bracing/connection/base-plate design. It is a screening aid only. **Verify the chosen candidate in STAAD.**
Catalog/limits (`fy_mpa`, `gamma_m0`, sway and deflection ratios) are editable in the input sheet as `optimization.*`
(CSV lists use `a;b;c`). Section properties in `SECTIONS` are rounded handbook values - verify.

## Sample portfolio
`python -m peb.samples --all` regenerates 15 illustrative samples (`peb/samples/*.json`), their dry-run models and
optimisation under `out/samples/`, and `docs/SAMPLE_PORTFOLIO.md`. Sample data is invented, not from real projects.
`BU<depth>` sections are approximate built-up I-sections (250x16 flanges, 8 mm web) - replace with real fabricated sizes.

## How PEB connects to the existing STRUDS -> STAAD flow
Follows `STRUDS-INPUT-BRIDGE.md`: repo data -> native `.std` -> STAAD.Pro / STRUDS -> design output.

| Step | Existing | PEB module |
|---|---|---|
| Generate `.std` | `src/struds/staad_generators.py` (`emit_staad`, `StaadFile`) | `peb/generator.py`; `peb/bridge.py` wraps the result in the same `StaadFile` (when `struds` is importable) |
| Units / terminator | `UNIT METER KN`, `PERFORM ANALYSIS`, `FINISH` | same, enforced by `peb.bridge.check_std` (run exit code 4) |
| Open in STAAD/STRUDS | `run_struds_pipeline.py`, `struds_session.py`, `RUN_STRUDS_ROBOT_ELEVATED.bat` | copy `out/peb/02_model/<name>.std` in, or pass `--staad-cmd`; no change to those scripts |
| Read results | `tools/staad_report.py`, `tools/std_sections.py` | `peb/aggregate.py` reads `04_staad_results` into `05_report/results.json` |
| Output convention | `out/` (git-ignored) | `out/peb/NN_<stage>/` |

Differences, on purpose: `emit_staad` writes a concrete material block, so it is not reused for steel.
PEB `.std` files carry a fixed job date (byte-identical reruns) where `emit_staad` stamps today's date.
`tools/std_sections.py` matches concrete `B/C <w>x<h>` labels only, so it does not read ISMB/BU names.
PEB is deliberately outside `src/struds` (no edits to existing modules, no packaged-layer impact).
