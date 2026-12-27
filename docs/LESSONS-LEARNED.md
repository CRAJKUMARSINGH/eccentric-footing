# LESSONS-LEARNED.md — one-page checklist

What failed before, the rule now, and where it is enforced. Read alongside `AGENTS.md` standing orders.

## Process lessons

| # | What went wrong | Rule now | Enforced by |
|---|---|---|---|
| L1 | Runs reported as done on "button clicked" / import error | Completion = fresh `mtime` + phase receipt under `output/runs/<id>/receipts/` | `STRUDS-RUNBOOK.md`, `make run-status` |
| L2 | Agents skipped procedure or opened no run | Every agent/run: `python tools/run_state.py open --agent "<name>"` first | `make runbook`, `make run-status` |
| L3 | A PASS copied from one beam/grid to another | Per-beam trial order, independently, every project. Never copy PASS, never Ignore shear failure | `docs/RCC-MEMBER-REVISION.md`, AGENTS.md §4 |
| L4 | Trial-and-error without record | Record every trial, update analysis model, rerun, require independent review before issue | AGENTS.md §4–5 |
| L5 | Numbers/FG roles hard-coded in generators | Single source: `design-projects/rajat-villa/input/project_basis.json` via `project_basis.py` | AGENTS.md, project_basis wrapper |
| L6 | Folders deleted when empty | Folders always stay (`ATTACHED ASSETS\`, `CODE-JUNCTION\` mandatory) | AGENTS.md §1 |
| L7 | Session logs went stale | `creat.md` / `readme.md` refreshed ≥ every 12 min | AGENTS.md §2 |
| L8 | UI drift from engineering-manual aesthetic | DESIGN.md tokens only; `python -m tools.design_lint --check` ratchet gate | `DESIGN.md`, `tools/design_baseline.json` |

## Engineering lessons

| # | What went wrong | Rule now | Enforced by |
|---|---|---|---|
| E1 | Elongated, unbuildable pads sized | Compact near-square pads, aspect ≤ ~1.1; strap/combined when isolated pad impractical | `scripts/generate_edge_footing_designs.py` |
| E2 | Edge/corner pads without boundary overhang | Cover-only overhang on boundary side(s); column-centre eccentricity `e = L/2 − col/2 − cover` | `project_basis.FG_POSITION` |
| E3 | Bearing pressure unstable for edge/corner resultants | Include footing concrete + soil self-weight in pressure equilibrium; rigid biaxial partial-contact solver | `src/calculate.js` port, edge generator |
| E4 | τbd set to compression value for tension | τbd,t = 2.24 / τbd,c = 2.80 for **M25** (script is M25-aligned); AGENTS.md still says M20 — grade conflict open | `docs/FINDINGS.md` F-02 — **needs grade confirmation** |
| E5 | Historical drawing treated as current basis | RV-SD-01-R1 (300 kN/m² gross, 1800 mm) is historical; current basis = 250 net, 750 mm — but net/gross still unconfirmed | `docs/FINDINGS.md` F-04 — **still open** |
| E6 | Punching checked on full perimeter at edges | Reduced boxed perimeter implemented: 3-sided edge, 2-sided corner (`punch_perim`/`punch_check`) | `scripts/generate_edge_footing_designs.py` lines 382–410 — **done** |
| E7 | `py_UmomBiax` assumed usable for footing slabs | It is a column/section solver needing P≈0 dedicated model; not a drop-in | `AGENTS.md`, `py_RC_Design_pkg` |
| E8 | Partial-contact iteration had no convergence cap | Fixed: 100-iter cap + backtracking + `'Pressure solver did not converge'` status in `src/calculate.js` | `docs/FINDINGS.md` F-01 — **implemented**, tolerance sign-off pending |
| E9 | `.bld` magic bytes assumed correct | `docs/STD_BLD_FORMAT.md` documents format as sample-derived, unverified; CRC/length check still missing | `docs/FINDINGS.md` F-03 — **partially addressed** |
| E10 | STRUDS report read with wrong encoding | `DETAILED FOOTING DESIGN.html` is cp1252; `RAJATFDR.html` is UTF-8 | AGENTS.md workspace layout |

## Open items before sign-off (RAJAT VILLA)

- Reference level for the 750 mm founding depth
- Controlling load combinations
- Biaxial column check
- Strap/combined-footing design for the 8 boundary footings
- ULS/section checks + reduced punching perimeter in edge-footing generator
- Net vs gross confirmation for SBC 250 kN/m² (F-04)
- Footing concrete grade M20 vs M25 — resolves F-02 and the AGENTS.md constant (E4)
- Partial-contact solver tolerance sign-off (F-01)

## One-line summary

Trust verified outputs and receipts, not intentions; derive every number from `project_basis.json`; trial each beam/column independently and record every step; keep folders, logs, and the design system intact.
