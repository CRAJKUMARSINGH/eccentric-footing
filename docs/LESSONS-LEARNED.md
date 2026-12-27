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
| E4 | τbd set to compression value for tension | τbd,t = 2.24 / τbd,c = 2.80 for **M25**; grade adopted M25 2026-12-27, canonical in `project_basis.json` | `docs/FINDINGS.md` F-02 — **resolved** |
| E5 | Historical drawing treated as current basis | RV-SD-01-R1 (300 kN/m² gross, 1800 mm) is historical; current basis = 250 **net**, 750 mm below NGL (assumed) | `docs/FINDINGS.md` F-04 — **resolved** |
| E6 | Punching checked on full perimeter at edges | Reduced boxed perimeter implemented: 3-sided edge, 2-sided corner (`punch_perim`/`punch_check`) | `scripts/generate_edge_footing_designs.py` lines 382–410 — **done** |
| E7 | `py_UmomBiax` assumed usable for footing slabs | It is a column/section solver needing P≈0 dedicated model; not a drop-in | `AGENTS.md`, `py_RC_Design_pkg` |
| E8 | Partial-contact iteration had no convergence cap | Fixed: 100-iter cap + backtracking + `'Pressure solver did not converge'` status in `src/calculate.js` | `docs/FINDINGS.md` F-01 — **implemented**, tolerance sign-off pending |
| E9 | `.bld` magic bytes assumed correct | Magic `85 EB D1 3F` + 20 kB floor + atomic writes enforced on import; true CRC infeasible until format documented | `docs/FINDINGS.md` F-03 — **resolved offline**, live-export check pending |
| E10 | STRUDS report read with wrong encoding | `DETAILED FOOTING DESIGN.html` is cp1252; `RAJATFDR.html` is UTF-8 | AGENTS.md workspace layout |

## Open items before sign-off (RAJAT VILLA)

Resolved 2026-12-27 (agent-adopted, engineer spot-check welcome):
- Footing grade → **M25** (F-02, E4); SBC 250 kPa → **net** (F-04, E5);
  founding depth → **750 mm below existing ground level, assumed**;
  load combinations → SLS DL+LL, ULS 1.5(DL+LL) and 1.5DL+1.2LL+1.2WL —
  all canonical in `project_basis.json`.

Still open:
- Biaxial column check
- Confirm ULS/section-check coverage in the edge-footing generator before
  issuing construction drawings (strap design + reduced punching exist;
  full ULS sweep not yet signed off)
- Engineer spot-check of the adopted basis (grade, NGL reference, combos)
- Partial-contact solver tolerance sign-off (F-01)
- `.bld` verification against a known-good live export (F-03 residual)

## One-line summary

Trust verified outputs and receipts, not intentions; derive every number from `project_basis.json`; trial each beam/column independently and record every step; keep folders, logs, and the design system intact.
