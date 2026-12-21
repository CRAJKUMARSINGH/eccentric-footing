# RESTRUCTURE-PLAN.md — code/project separation

Goal (user directive): repo root holds **all code**; each design project gets a
subfolder under `design-projects/` holding only that project's input /
output / process files. No `jin*`/`jinly*` prefixes on general code; no
general code inside project folders.

## Status

- Project-data migration: DONE by parallel session — commit `9ef90fd`
  (`RAJAT VILLA/` → `design-projects/rajat-villa/{input,output,...}`,
  `Jinalaya/` → `design-projects/rajat-villa/jinalaya/`). Second wave
  (`JINLY/` → `design-projects/rajat-villa/jinly/`) staged, pending commit.
- jin*-prefix corrections at root: DONE — `3ed1fbe`
  (`jinalaya_remediate.py`, `jinalaya_sizes.py` → project folder;
  `jinly_pid.txt` deleted; test shims updated).

## Remaining work — hoist the common design engine to repo root

The Phase A–F engine is shared by Jinalaya **and** TASK-01 but currently lives
inside `design-projects/rajat-villa/jinalaya/`:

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
