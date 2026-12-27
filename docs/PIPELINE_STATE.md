# PIPELINE_STATE — resumable run state machine

`pipeline_state.py` owns durable state; `pipeline.py` drives phases;
`pipeline_phases.py` holds the per-phase adapters. Invariants are enforced in
code, not convention.

## Phases

`PREFLIGHT → INTAKE → MODEL_BUILD → SOLVE → POSTPROCESS → DRAWINGS →
PEB_DESIGN → EXPORT`

`phase_index` is monotonic (I1). `phase_state` is `entered` then `done`
(two-phase commit, I3). `attempts[phase]` counts entries; `MAX_ATTEMPTS = 2`
(I4). Every `save()` increments `checkpoint_seq` (I5). `.solver.lock` is
claimed during PREFLIGHT (I6). Evidence is captured before the receipt on
every abort (I7).

## Resume rules

`validate_resume()` returns violated rules; any violation aborts with exit
17 (`RESUME_MISMATCH`) and a receipt listing the rules.

- **R1** state file parses and `schema_version` matches.
- **R2** `input_hash` equals `intake_hash.input_hash(current intake)` —
  provenance fields (`created_at`, `operator`, …) are excluded by the
  normalizer; bump `NORMALIZER_VERSION` on any normalization change.
- **R3** `state.solver.sha256` equals the current solver binary hash.
- **R4** every recorded artifact exists under `run_dir` with matching
  sha256 (artifacts are stored as `artifacts/<PHASE>/<name>`).
- **R5** run is not already terminal.
- **R6** the in-flight phase has attempts remaining.

## Artifacts and receipts

- Phase outputs are staged in `staging/<PHASE>/` and atomically moved to
  `artifacts/<PHASE>/` only on success.
- `input_manifest.json` records the canonical intake + excluded keys.
- `receipt.json` is written atomically on every abort and chmod'd read-only
  at termination together with `pipeline_state.json`.
- `evidence/<ts>-evidence.json` captures hwnds/dialogs before the receipt.

## Driver protocol

`pipeline.Driver` is a dataclass of callables: `launch`, `find_window`,
`press`, `watcher`, `kill`, plus `settle_reacquire` used by the retry loop.
Phase hooks (`build_model`, `solve`, `postprocess`, `draw`) are duck-typed
on the driver object. `struds_driver.StrudsDriver` is the real adapter;
`tests/fakes/fake_solver.FakeDriver` is the offline one.
