# OWNERS — single writer per prefix
| prefix | owner | backup |
|---|---|---|
| 00_inbox, 01_source_frozen | integrator | — |
| 02_ir, 03_fingerprint | ws1-io | integrator |
| 04_review, src/jinly/review | ws1-rules | integrator |
| 05_design, src/jinly/emit | ws2-derive | integrator |
| 06_diff, 07_runs, 08_release | integrator | — |
| schema/, src/jinly/review/rules.py, CONVENTIONS.md | integrator ONLY | — |
| agents/ | all (claims/handoffs) | — |
