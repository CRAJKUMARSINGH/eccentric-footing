# PEB integration

Self-contained module `peb/` for pre-engineered building portal frames (STAAD).

## Run (any agent or human)
1. `python -m peb.run --input peb/example_input.json --out out/peb --dry-run`
2. Inspect `out/peb/02_model/PEB1.std` and `03_summary/summary.json`.
3. With STAAD: `python -m peb.run --input <file> --out out/peb --staad-cmd <exe>` (or set `STAAD_CMD`).
4. Test: `python -m pytest tests/test_peb.py -q`

Exit codes: 0 ok, 2 bad input, 3 STAAD missing (non dry-run).

## Output layout
`01_input` · `02_model` (.std) · `03_summary` · `04_staad_results` (drop STAAD .anl/.out here) · `05_report/results.json`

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
