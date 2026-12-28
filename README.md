# eccentric-footing

Eccentric and strap footing design to IS 456, plus a portal-frame engine, with
gates that make the numbers hard to change by accident.

Designs: eccentric / boundary RCC footings, straps, columns and beams, stair,
lift, sunshade and lintel members, and pre-engineered steel buildings (PEB).

## Quickstart

```bash
pip install -e .[dev]
make verify                     # every gate (Windows: python -m tools.verify)
python -m struds.cli design --help
```

## What is where

| Path | Holds |
|---|---|
| `src/struds/api/` | the public design entry point (ADR 0006) |
| `src/struds/components/` | implementation, private |
| `src/struds/struds/` | STRUDS desktop pipeline (see `docs/OPERATIONS.md`) |
| `peb/` | portal-frame engine |
| `tests/golden/` | frozen engineering decisions |
| `tests/oracles/` | teaching references (ADR 0007) |
| `tools/` | gates; `tools.verify` runs all of them |
| `docs/adr/` | why things are the way they are |
| `docs/RULEBOOK.md` | the RCC beam/column revision rulebook (mandatory) |
| `docs/DESIGN-WORKFLOW.md` | the mandatory A-Z design register |
| `docs/PRODUCT.md` | product surface, solver requirements, exit codes |
| `design-projects/rajat-villa/` | RAJAT VILLA input, output and review data |

## Solver and preflight contract

The desktop run needs STRUDWIN 2009 (and STAAD for the STAAD lanes). Prerequisites
and install conventions are in `docs/PRODUCT.md#solver-requirements`. Every run
starts with the typed, receipted preflight (`python struds_preflight.py`); failures
are stable exit codes documented in `docs/PRODUCT.md#failure-codes`. A run that is
not verified against a fresh receipt is not a result.

## Gates

`make verify` — `python -m tools.verify` on Windows — runs: lint, docs,
codes-doc, docs-links, prose, repo, runbook, design, gate-api, gate-units,
gate-golden, gate-tolerance, pragma, session, matrix, changelog, pack-sync,
nav, test, packaged-test, gate, gate-footing, e2e.

`gate` and the golden and tolerance gates are the ones that surprise you. Read
`docs/CONTRIBUTING.md` before your first PR.

## Contracts

Units (ADR 0005) · API stability (`docs/audit/API-POLICY.md`) · goldens
(`docs/audit/GOLDEN-POLICY.md`) · holds (`docs/HOLDS.md`) · tolerances
(`docs/TOLERANCE.md`).

## History

Chronological log, append-only: `docs/ops/SESSION-LOG.md`. The live chat mirror
is `creat.md`.
