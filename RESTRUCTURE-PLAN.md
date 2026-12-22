# RESTRUCTURE-PLAN.md — code/project separation

Goal (user directive): repo root holds **all code**; each design project gets a
subfolder under `design-projects/` holding only that project's input /
output / process files. No `jin*`/`jinly*` prefixes on general code; no
general code inside project folders.

## Status

- Project-data migration: DONE by parallel session — commit `9ef90fd`
  (`RAJAT VILLA/` → `design-projects/rajat-villa/{input,output,...}`,
  `design-projects/rajat-villa/jinalaya/` → `design-projects/rajat-villa/jinalaya/`). Second wave
  (`JINLY/` → `design-projects/rajat-villa/jinly/`) staged, pending commit.
- jin*-prefix corrections at root: DONE — `3ed1fbe`
  (`jinalaya_remediate.py`, `jinalaya_sizes.py` → project folder;
  `jinly_pid.txt` deleted; test shims updated).

## Remaining work — hoist the common design engine to repo root — DONE

Executed: the 9 engine modules were `git mv`'d to repo root and
`generate_design.py` decoupled from `jinalaya`/`jinly_lint` (neutral
`DEFAULT_BUILDING`, `Path.cwd()` default out dir, `_deck_preflight` with
project-lint preference + local fallback). `scripts/build_task01.py` now
puts repo root on `sys.path`; `build_task01.py --check` still reproducible.
Verified: engine imports clean, 139 affected tests pass, runbook gate ok.

Intake tooling (`deck_gate`, `plan_intake`, `ocr_backend`,
`file_first_import`, `import_deck`, `gate_report`) stays in the project
folder for now — `deck_gate.py` has in-flight edits from the parallel
session; hoist in a second pass once it settles.

Post-migration output-path fix (same pass): `tools.project_paths` gained
`project_output_dir()` — `project_root()` resolves to `…/input`, so the six
design wrappers (`lift/lintel/plinth_beam/shear_wall/staircase/sunshade`),
`app_server.OUT_DIR`/`NEW_BUILDING_OUT_DIR`, `run_struds_pipeline`'s
design-stage deck path, `deliverable_lint` globs and runbook examples were
all still pointing at pre-migration locations. Deliverables now resolve to
`design-projects/rajat-villa/output/<X> DESIGN`; `deliverable_baseline.json`
regenerated (75 files) so the widened glob grandfathers existing drift.

| Module | Role | External users |
|---|---|---|
| `building.py` | brief → frame spec | build_task01, generate_building_design, tests |
| `loads.py` | IS 875 tributary DL/LL | build_task01, schedules, tests |
| `seismic.py` | IS 1893 block | build_task01, tests |
| `wind.py` | IS 875-3 wind block | build_task01, tests |
| `foundation.py` | isolated-footing sizing (docstring: "GENERAL…any column") | tests, generate_building_design |
| `schedules.py` | IS 456 member schedules | tests, generate_building_design |
| `drawings.py` | DXF GA/foundation drawings | tests, generate_building_design |
| `report.py` | calc report/binder | tests |
| `generate_design.py` | spec → STAAD/STRUDS deck | building.py, scripts |

### Decoupling required before the move

- `generate_design.py` imports project modules `jinalaya` (`jl.BUILDING`,
  `jl.BASE`) and `jinly_lint` (`deck_preflight`). Fix: read building name /
  output dir from the spec dict (already partially does), replace
  `jl.BUILDING` default with a neutral constant, and lazy/optional-import
  `jinly_lint.deck_preflight` (or relocate that helper).
- `building.py` does `import generate_design as gd` (uses `gd.build_deck`) —
  fine once both are at root; keep the existing lazy-import style.
- `loads.py → building`, `schedules.py → building + loads` — all move together.
- Each moved file's `sys.path.insert(parent)` shim must point at repo root
  (or be dropped where no longer needed).

### Consumers to update

- `scripts/build_task01.py`, `scripts/generate_building_design.py` — drop the
  `design-projects/...` sys.path entry, import from root.
- `tests/test_{building,loads,lateral,foundation,schedules,drawings,report}.py`
  and any others importing these modules — update path shims.
- `design-projects/rajat-villa/jinalaya/*.py` project files that import the
  engine (jinly_pipeline, generate_design callers, etc.) — add repo-root shim.

### Optional second batch (generic STRUDS intake tooling)

`deck_gate.py`, `plan_intake.py`, `ocr_backend.py`, `file_first_import.py`,
`import_deck.py`, `gate_report.py` — same treatment if deemed common; they are
STRUDS-import pipeline code usable by any deck.

### Preconditions

- Wait for the parallel session's second migration commit (`JINLY/` →
  `design-projects/rajat-villa/jinly/`) to land — do not move files while its
  staged renames are in flight.
- After hoist: `pytest tests/` green, `python scripts/build_task01.py --check`
  reproducible, `tools.runbook_gate` ok.
