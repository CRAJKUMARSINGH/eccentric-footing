# OWNERS — single writer per path prefix (VEN.txt Part G.1)

An agent writes only inside a prefix it owns. Shared prefixes are integrator-only.
Other agents are working this job simultaneously; a live claim in `agents/claims/`
overrides this table for its TTL.

| Path prefix | Owner | Backup | Notes |
|---|---|---|---|
| `schema/` | integrator | — | shared, integrator-only |
| `src/jinly/review/rules.py` | integrator | — | shared registry, integrator-only |
| `CONVENTIONS.md` | integrator | — | shared |
| `src/jinly/io/` | integrator | — | adapters |
| `src/jinly/analyse/` | integrator | — | fingerprint |
| `tests/` | integrator | — | shared test floor |
| `01_source_frozen/` | integrator | — | read-only after freeze |
| `05_design/` | ws2-derive | — | fresh derivation output |
| `04_review/` | ws1-review | — | findings, verdicts |
| `07_runs/` | ws1-review | — | .anl / .out ingestion |
| `agents/` | integrator | — | claims, freeze, handoffs, board |

## Existing (pre-spec) tooling — not owned by this tree

These predate the VEN.txt structure and stay where they are:

- `design-projects/rajat-villa/jinalaya/jinalaya.py` — versioned `.std` reviser, `struds_ready`, header fix
- `design-projects/rajat-villa/jinalaya/design_review.py` — verdict / compare / stage_bld
- `design-projects/rajat-villa/jinalaya/jinly_lint.py` — deck lint + `.err` report
- `design-projects/rajat-villa/jinalaya/import_jinly.py` — STRUDS GUI import driver
- `design-projects/rajat-villa/jinalaya/*.std` — the working decks (`jinly0/1/2.std`)

The `src/jinly` package is the spec-conformant spine; it reads the same decks.
