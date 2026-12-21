# Coordination board — Rajat workstreams

- WS-1 (review): rule battery `src/rjly/review/rules.py`, verdict
  `04_review/RAJT0.REV.*`. Owner: rjly-rules.
- WS-2 (derive): pad/strap generator changes under repo `scripts/`, brief
  `05_design/RAJT1.CBR.md`. Owner: ws2. Must not read the WS-1 verdict before
  `agents/freeze/ws2_geometry` exists.
- Shared and hot: `design-projects/rajat-villa/input/project_basis.json` (integrator only),
  `scripts/generate_edge_footing_designs.py` topology tables.

## Published findings (visible to every agent)

- R-GEO-002 CRITICAL — straps FG4/FG5/FG6/FG7 → FG2 are diagonal grid links
  (5.57–8.97 m centre-to-centre) designed as 3.81 m axial spans. The strap
  topology itself must be redesigned (aligned tie / combined footing /
  two-span strap); every downstream strap number for those four footings is
  provisional.
