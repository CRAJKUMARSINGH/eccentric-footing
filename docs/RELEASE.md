# RELEASE

## Versioning

`VERSION` at repo root holds `MAJOR.MINOR.PATCH`. Bump with
`python tools/bump_version.py X.Y.Z`; verify tag alignment with
`python tools/bump_version.py --check` (latest `v*` tag must equal VERSION).

## Gate

Before tagging, run:

```bash
python tools/release_gate.py --tag vX.Y.Z
```

Stages: `pytest -m offline` → `ruff check .` → doc-contract tests. Any
failure blocks the tag. P0 AFR rows must be FIXED with a passing scenario.

## Tagging

1. `python tools/bump_version.py X.Y.Z` and commit.
2. `python tools/release_gate.py --tag vX.Y.Z` — must pass.
3. `git tag vX.Y.Z && git push origin vX.Y.Z` — triggers `release.yml`.

## Solver pinning

If the supported solver build changes, re-pin deliberately:

```bash
python tools/pin_solver.py C:\STRUDWIN\strudwin.exe
python tools/pin_solver.py --verify
```

`struds_preflight --require-pin` (or `SOLVER_UNPINNED` code 22) fails runs on
unpinned/mismatched binaries.

## Rollback

Revert the release commit and move the tag; do not rewrite published tags.
Receipts and `pipeline_state.json` are per-run and unaffected.
