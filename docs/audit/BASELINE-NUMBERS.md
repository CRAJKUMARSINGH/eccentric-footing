# Numbers to move

Recorded from `baseline.json` at tag `pre-hardening`, quoted in the programme
issue, re-read in week 26. Three numbers, stated before any work starts.

| Metric | Baseline | Target | Why |
|---|---|---|---|
| tests passed | 2223 | 2343 | coverage and goldens are new tests, not edits |
| coverage on solver core | not captured | ≥ 90 % | P3 exit gate |
| `KNOWN_RED` size | 1 | ≤ 1 | shrinks only, per rule 3 |

Weeks 25–26 re-read this table. A number that did not move names the phase that
was skipped.

## Reading this table on this tree

The baseline was captured at `pre-hardening` (`a5de616`) with the hardening tree
already present, so `tests passed` and `KNOWN_RED` do not move between the tag
and v1.0: the fixtures and properties the phases were meant to add are counted
in `AUDIT-PACK.md` (golden fixtures 0 → 26) rather than as a test-count delta.

`coverage` is recorded as **not captured**, not as 0 %. The `coverage` package
is not installed on this workstation, so `baseline.json` leaves
`coverage.percent` null and says so; a guessed percentage would be worse than a
missing one. Install `coverage` (and `pytest-json-report`, `pytest-cov`,
`pytest-xdist`) and re-run `python -m tools.baseline --write` to fill it.
