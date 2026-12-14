# Contributing

## Before you push

`make verify` runs lint, checks the clause index, and tests both applications.
On Windows, run `python -m tools.verify`.
Use `--phase test` for the root suite or `--phase packaged-test` for the packaged
STRUDS suite. The suites run in separate Python processes from their own
directories because both expose a `struds` package.

`pre-commit install` once per clone. The clause hook rewrites and re-stages
`docs/clauses.md` for you — you do not need to run the generator by hand.
