# Contributing

## Before you push

`make verify` runs lint, the clause-document check, and the tests. It is the
same command CI runs; if it passes locally it passes there.

`pre-commit install` once per clone. The clause hook rewrites and re-stages
`docs/clauses.md` for you — you do not need to run the generator by hand.
