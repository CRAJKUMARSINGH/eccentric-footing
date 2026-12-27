# CI triage

## Lanes

| workflow | trigger | runner | command |
|---|---|---|---|
| `offline.yml` | push/PR to main | `windows-latest` | `pytest -m offline` |
| `live.yml` | manual (`workflow_dispatch`) | `self-hosted, struds` | `pytest -m live` |
| `release.yml` | tag `v*` | `windows-latest` | `tools/release_gate.py` |

The default `addopts` already excludes `live` and `pinned`; the offline lane
adds `-m offline` explicitly so only deterministic tests gate PRs.

## Failure triage

1. **Receipt first.** Every pipeline abort writes `receipt.json` with
   `code`/`code_name`/`message`/`remediation`. Map the code via
   `docs/PRODUCT.md#failure-codes` before touching code.
2. **Resume mismatch (17).** Compare `input_manifest.json` hashes and
   `state.solver.sha256`; use `intake_hash.diff_manifests` for R2 detail.
   Never hand-edit `pipeline_state.json` — it is chmod 0444 at terminal.
3. **Dialog hangs (14/15).** Check `evidence/*-evidence.json` for the dialog
   title; extend `struds_dialogs.classify` or the AFR table rather than
   adding sleeps.
4. **Access denied (16).** UIPI/elevation — see AFR-04. Run elevated; do not
   work around by lowering integrity.
5. **Solver unpinned (22).** Re-pin deliberately with
   `python tools/pin_solver.py <exe>` after validating the new binary.

## Register discipline

New automation failures go through `tools/afr_new.py`, get a scenario in
`tests/fakes/fake_solver.py`, and only flip to FIXED when
`tests/test_afr_regressions.py` reproduces the failure and the typed abort.
