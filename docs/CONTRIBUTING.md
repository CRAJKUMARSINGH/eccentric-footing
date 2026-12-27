# Contributing

Branch `w<NN>-<slug>`; one PR per week; every PR green on `verify --all`; no
`xfail` without a ticket; `KNOWN_RED` shrinks only; `git mv` to `_quarantine/`
before any deletion; a CHANGELOG bullet that leads with Added, Changed, Fixed or
Removed so `tools/changelog.py` classifies it; golden changes fill the **Golden
impact** section; an `API_VERSION` bump in the same commit as any surface change;
and an ADR before the second argument about the same thing.

## Before you push

`make verify` runs lint, checks the clause index, and tests both applications.
On Windows, run `python -m tools.verify`.
Use `--phase test` for the root suite or `--phase packaged-test` for the packaged
STRUDS suite. The suites run in separate Python processes from their own
directories because both expose a `struds` package.

`pre-commit install` once per clone. The clause hook rewrites and re-stages
`docs/clauses.md` for you — you do not need to run the generator by hand.

## Running things

A stock Windows box has no `make`. Run every target through the checked-in
runner instead — it reads the `Makefile`, so the commands never drift:

```
python tools/run_task.py --list         # every target and its description
python tools/run_task.py verify-fast    # lint, docs, gate, tests
python tools/run_task.py verify         # every phase, packaged layer included
python tools/run_task.py gate           # repository invariants only
```

With GNU make available, the same targets read:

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
