# OWNERS — Rajat review/derivation workstreams

Single-writer per prefix; claims live in `agents/claims/`.

| Prefix | Owner | Backup |
|---|---|---|
| `00_inbox/` | integrator | any |
| `01_source_frozen/` | freeze agent | integrator (read-only once hashed) |
| `02_ir/`, `03_fingerprint/` | rjly-io agent | integrator |
| `04_review/` | rjly-rules agent | integrator |
| `05_design/` | ws2 agent | integrator |
| `06_diff/`, `07_runs/`, `08_release/` | integrator | — |
| `schema/`, `src/rjly/review/rules.py`, `CONVENTIONS.md` | integrator only | — |
| repo `scripts/generate_edge_footing_designs.py` | ws2 agent | integrator |
| repo `design-projects/rajat-villa/input/project_basis.json` | integrator only | — |

WS-1 (review) and WS-2 (derive) stay sealed until both publish: WS-2 must not
read `04_review/RAJT0.REV.json` before its own pad geometry is frozen
(`agents/freeze/ws2_geometry`).
