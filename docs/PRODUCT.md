# PRODUCT — eccentric-footing

Single-user, Windows-first RCC + PEB footing workflow: STAAD/STRUDS intake →
STRUDWIN model → solver → post-process → drawings → optional PEB design →
export bundle. Determinism, recoverability and observability are the product;
GUI automation reliability is the primary risk surface.

## Layout

- `run_struds_pipeline.py` — existing phase CLI (`--phase`, `--resume`,
  `--execute`, `--dry-run`); the live entry point.
- `pipeline.py` + `pipeline_phases.py` + `pipeline_state.py` — resumable
  state-machine orchestrator with typed phase errors and two-phase commit.
  See `docs/PIPELINE_STATE.md`.
- `struds_preflight.py` — phase-0 solver probe (PF-01..08) with atomic
  receipts. `struds_driver.py` — real driver adapter (hooks marked ADAPT).
- `intake_hash.py` — canonical intake identity (`sha256:` digest) used for
  resume validation.
- `peb/` — pre-engineered steel building engine (`python -m peb.run`).
- `tools/` — gates, preflight, receipts, AFR tooling, release tooling.
- `tests/` — offline suite by default; `live`/`struds`/`desktop` markers opt
  into GUI lanes.

## Solver requirements

- STRUDS 2009 `strudwin.exe` at `C:\STRUDWIN` (or `STRUDS_EXE`), plus
  `design.exe` for RCC design phases.
- STAAD.Pro for PEB STAAD confirmation (`--staad-cmd`/`STAAD_CMD`).
- Live runs need Windows + an elevated console (UIPI blocks PostMessage from
  lower-integrity processes — see AUTOMATION_FAILURE_REGISTER.md AFR-04).

## Failure codes

Stable exit codes; every abort writes `receipt.json` atomically.

| code | name | meaning |
|---|---|---|
| 0 | OK | success |
| 10 | NOT_INSTALLED | solver exe not found / unusable |
| 11 | UNLICENSED | launched but no idle window (licence/splash) |
| 12 | LAUNCH_FAIL | spawn or early exit failure |
| 13 | MODEL_BUILD_FAIL | `.bld` not produced or 0-byte |
| 14 | DIALOG_HANG | unclassified/lingering modal, phase timeout |
| 15 | MFC_ASSERT | MFC debug assertion dialog |
| 16 | ACCESS_DENIED | UIPI/PostMessage error(5) |
| 17 | RESUME_MISMATCH | resume validation R1–R6 failed |
| 18 | DESIGN_FAIL | design/check failure |
| 19 | INSTANCE_BUSY | `.solver.lock` held by live process |
| 20 | INTERNAL | unexpected error (receipt has repr) |
| 21 | INTAKE_INVALID | intake.json missing/malformed/empty |
| 22 | SOLVER_UNPINNED | solver hash differs from `solver_pins.json` |

Remediation strings live in `struds_preflight.REMEDIATION` and are embedded in
receipts. Machine-readable copy: `docs/EXIT_CODES.json` is **retired** — this
table and the enum are canonical (guarded by `tests/test_doc_contract.py`).

## Solver verdict

One answer to "can this machine run a live phase now?", from
`solver_status.availability()`. `GET /api/solver` returns it as `state`, the
automation dashboard shows it, and `tools/lane_entry.py` records it in the
preflight receipt. It is read-only: it never starts the solver.

| state | code | meaning |
|---|---|---|
| READY | 0 | Windows, automation modules, `strudwin.exe` present and pinned, desktop idle, and the process is Administrator-elevated |
| BUSY | 19 | a live process holds `struds_session.lock` |
| UNPINNED | 22 | solver present, hash absent from or different to `solver_pins.json` |
| UNAVAILABLE | 10 | wrong platform, missing modules, no solver executable, or elevation not confirmed |

The tool has one operator. `POST /api/pipeline/run` refuses a second trigger
while the first is running (409), refuses the delegated lane unless the state
is READY (409, with the verdict) and unless the body names an `intake` file
inside the repository (400). The child process output is appended to
`output/pipeline_trigger.log`.

`python tools/lane_entry.py --execute` drives the solver only when
`ECC_LANE=delegated`. On any other lane it needs `--simulate`, and the run
directory is stamped `SIMULATED.json`: those artefacts are not deliverables.

Environment: `STRUDS_LOCK_WAIT_S` (default 30) bounds how long
`run_struds_pipeline.py` waits for a busy desktop; `STRUDS_RUNLOG` redirects
`output/pipeline_run.jsonl` (the test suite sets it).

## CI lanes

- `offline` — deterministic, no GUI/network (`pytest -m offline`).
- `live` — real solver/STAAD host only (`pytest -m live`, self-hosted runner).
- Release gate: `python tools/release_gate.py` (offline tests + ruff + doc
  contract). See `docs/RELEASE.md`.
