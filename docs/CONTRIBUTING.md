# Contributing

## Before you push

`make verify` runs lint, checks the clause index, and tests both applications.
On Windows, run `python -m tools.verify`.
Use `--phase test` for the root suite or `--phase packaged-test` for the packaged
STRUDS suite. The suites run in separate Python processes from their own
directories because both expose a `struds` package.

`pre-commit install` once per clone. The clause hook rewrites and re-stages
`docs/clauses.md` for you — you do not need to run the generator by hand.

## Running things

```
make verify-fast   # lint, docs, gate, tests — what CI runs on a push
make verify        # every phase, packaged layer included
make gate          # repository invariants only
```

`make verify` needs both layers installed, in separate environments. The root
layer is `pip install -e ".[ci]"`; the packaged layer is
`pip install -e ".[dev]"` from `struds-design-automation/`.

Desktop phases — `run_struds_pipeline.py`, anything importing `pywin32` — need a
windowed Windows host with STRUDS installed. They are marked `desktop` and are
not part of CI.
