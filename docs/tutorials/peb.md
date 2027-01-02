# Tutorial — design a pre-engineered steel building (PEB)

**Goal.** Design a steel portal-frame shed, warehouse or factory (a
pre-engineered building) from a single input: geometry, loads and code, then get
the STAAD model deck, a summary, a results file and a drawing set. The engine is
self-contained and separate from the STRUDWIN RCC chain.

**Engine.** `peb/`, run with `python -m peb.run`. Pure Python for the model and
screening checks; the STAAD confirmation is **desktop-only**. The output is a
screening design, explicitly marked as such until the holds are cleared.

## Before you start

You need an input file: a nested or flat JSON, or a `key,value` CSV. A sample is
`peb/example_input.json`; fifteen more cover warehouses, factories, a hangar, a
sports hall, a cold store and more under `peb/samples/`. Write a blank sheet with
SAMPLE defaults:

```powershell
python -m peb.run --write-template my_peb.json
```

## Quick start — dry run

```powershell
python -m peb.run --input peb/example_input.json --out out/tutorial_peb --dry-run
```

Real output:

```text
gallery: out\tutorial_peb\07_drawings\DRAWINGS.html
OK [dry-run] PEB1: 23 files, issue=SCREENING-ONLY (5 open hold(s)) -> out/tutorial_peb
```

The `--dry-run` flag generates every file and never calls STAAD, so it works on
any platform. Exit code 0.

## What it writes

| Folder | Contents |
| --- | --- |
| `01_input/input.json` | The resolved input, echoed back |
| `02_model/<name>.std` | The STAAD model deck |
| `03_summary/summary.json` | Loads, combinations, geometry and screening results |
| `04_staad_results/` | Filled by STAAD; empty in a dry run |
| `05_report/results.json` | Status, file index, hold register summary |
| `06_optimization/` | Only with `--optimize`: `candidates_ranked.csv`, `best.json`, `best_<name>.std` |
| `07_drawings/` | Sheet SVGs, a combined PDF, per-sheet DXFs, `DRAWINGS.html` and an index |

The `03_summary/summary.json` carries the design basis. For the example
(a 24 m span, 30 m long, 5-bay, 8 m eave, with an EOT crane), it reports 17 IS 800
combinations, 6 frames, a 12.06 m rafter and the IS 875-3 / IS 1893 inputs:

```text
building_length_m 30.0   n_frames 6   span 24.0   eave_height 8.0
combinations       1.5(DL+LL) ... 1.2(DL+LL+EL-)   (17 total)
wind               pz 0.9126 kPa   vz 39.0 m/s
seismic            T 0.4043 s   base_shear 4.107 kN   ah 0.06667
line_loads         dead 0.9   live 3.42   wind_roof -7.1183 kN/m
```

## The screening-only contract

The results file states this plainly, and so should you:

```json
{
  "status": "dry-run",
  "issue_status": "SCREENING-ONLY",
  "open_holds": [
    "staad_verification", "code_checks", "connection_checks",
    "anchor_layout", "soil_foundation"
  ],
  "usage": "SCREENING / VERIFY ONLY — permitted for study and review. NOT
            permitted for construction, procurement, fabrication, or tendering
            until every hold is CLEARED and the register is signed off."
}
```

A dry run is not a design. Treat the output as a screening result until STAAD has
confirmed it and every hold above is cleared.

## Confirm in STAAD

Point the run at a STAAD executable to fill `04_staad_results/`:

```powershell
python -m peb.run --input peb/example_input.json --out out/peb --staad-cmd "C:\path\to\STAAD.Pro"
```

`--staad-cmd` (or the `STAAD_CMD` environment variable) is required for any
non-dry run; without it the command exits **3**. Exit codes: **0** ok,
**2** bad input, **3** non-dry run without STAAD.

**Desktop-only.** STAAD.Pro and this confirmation run were not executed here.

## Drawings

The default `core` sheet set is written on every run: general arrangement, portal
elevation, foundation layout, footing detail, base plate and anchors, purlin
layout, material schedule and sheet register. The rest are opt-in groups:

```powershell
python -m peb.run --list-drawings                 # the full catalogue
python -m peb.run --input peb/example_input.json --out out/peb --drawings all
python -m peb.run --input peb/example_input.json --out out/peb --drawings crane
```

Some sheets are gated on the input (a crane runway only draws for a real EOT
crane; a strap beam only for a boundary column). The index file tells you what
was drawn and why a sheet was skipped.

## Browse and export

Start the Flask app (`python app_server.py`) and open `/peb/drawings` to browse
the sheets, or export directly:

```text
GET /api/peb/drawings/<name>          JSON index
GET /api/peb/drawings/<name>.pdf      combined PDF
GET /api/peb/drawings/<name>.dxf      per-sheet DXF
```

## Optimise and export the STAAD inputs

Search section, haunch and spacing catalogues (simplified checks):

```powershell
python -m peb.run --input peb/example_input.json --out out/peb --dry-run --optimize
```

Export the STAAD input for every example project into one folder:

```powershell
python -m peb.staad_inputs --out staad_input
```

Writes `staad_input/<name>.std` plus `staad_input/INDEX.{md,json}`.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Exit 3, "non-dry-run without STAAD" | No `--staad-cmd`/`STAAD_CMD` | Add the STAAD executable, or use `--dry-run` |
| Exit 2 | Bad input | Fix the JSON/CSV; `--write-template` for a valid starting sheet |
| A sheet is missing | Gated on the input | Check `drawing_index.json` for the reason |
| `04_staad_results` empty | Dry run | Run with `--staad-cmd` |

## Related

- Integration notes: [PEB_INTEGRATION.md](../PEB_INTEGRATION.md)
- Portfolio of sample inputs: [SAMPLE_PORTFOLIO.md](../SAMPLE_PORTFOLIO.md)
- PEB hold philosophy: [ADR 0008](../adr/0008-peb-hold-philosophy.md)
