# project-objective.md — eccentric-footing design contract

The single source of truth for what this repo must do on every run, by any agent.
Updated every review cycle. Referenced by `AGENTS.md` (START HERE quickstart)
and `STRUDS-RUNBOOK.md` (the canonical run method).

## 1. Mandated chain (every new run)

DECODE shared inputs (prior design versions optional, never assumed) →
DRAFT StrudWin model → RUN/GENERATE → LIST components not covered by StrudWin →
DESIGN those in STAAD → aggregate multi-folder output → update this file.

```bash
make struds        # dry-run demo of the STRUDWIN chain — works on ANY platform
make struds-live   # live GUI run — Windows + STRUDS 2009 (strudwin.exe) ONLY
make struds-staad  # list components that must be designed in STAAD instead
```

`--execute` fails fast with an actionable message on non-Windows machines.
Completion is judged on verified outputs (fresh `mtime`, `.bld` magic/size),
never on "a button was clicked".

## 2. Stage table

| Stage | Artefact | Status |
|---|---|---|
| DECODE | `project_intake.py`, `fg_boundary_map.py`, grammar spec, tests green offline | DONE |
| DRAFT StrudWin model → `*.bld` | state machine + `--resume` checkpoint (`STATE.md`) | IN PROGRESS |
| RUN / GENERATE (analysis + RCC design) | AFR-01/02/03 fixes offline-verified, live re-run pending | PARTIAL |
| LIST of elements due for STAAD | `staad_due_elements.py` emits `staad_due_elements.json` | DONE (this patch) |
| DESIGN (lift, stairs, shear wall, lintels, sunshades, plinth beam) | `lift_design.py`, `staircase_design.py`, `shear_wall_design.py`, `lintel_design.py`, `sunshade_design.py`, `plinth_beam_design.py` | DONE (this patch) |
| OUTPUT aggregation | `run_aggregator.py` run-level index over `output/` | DONE (this patch) |
| UI design-system lint | `tools/design_lint.py --check` | CLEAN — 13 surfaces, 0 violations |
| Engineering review (Jinalaya) | `Jinalaya/review_runner.py` → `jinly_review.{json,md}` | NOT OK — see §3 |
| REVIEW | `DESIGN-REVIEW.md`, `AUTOMATION_FAILURE_REGISTER.md`, this file | ACTIVE |

## 3. Current review status (2026-12-20) — delta vs previous reviews

Previous review baseline (two `jinaly-design-review` cycles, 2026-12-19):
UI design lint went **BASELINED (73) → CLEAN (13 surfaces, 0 violations)** —
PlanetScale migration COMPLETE; Jinalaya engineering review **NOT OK unchanged**
(verdict NOT OK, deck lint PASS, FAIL=9 columns 38/44/53/58/59/63/65/164/165,
WARN=284; recommended: upsize 9 columns, adopt jinly2.std practical sizes, fix
column min steel 0.37%→0.8% on 66 columns, beam cover 25→30 mm on 218 beams,
confirm ~174 kPa net SBC, reconcile deck grid ~0.84 m short).

This run (2026-12-20, HEAD `f8a1f20` — Ven ec patch v2 + tail batches applied):

- Repo-committed `DESIGN-REVIEW.md` regenerated — matches the live CLEAN lint.
- Jinalaya engineering verdict carried forward **NOT OK** (unchanged; live
  re-verification pending on the STRUDWIN desktop).
- Automated execution by agents: **only Devin has produced a `.bld`** (automated
  StrudWin run). Trae AI and Kiro AI have never completed a run — root cause was
  code ambiguity (module-scope Windows imports, no advertised entry point, doc
  sprawl, no fail-fast); fixed by Ven ec F1–F5.
- Native STRUDS live run remains **BLOCKED/PENDING** on the Windows STRUDS 2009
  machine (offline-verified fixes awaiting live confirmation: AFR-01/02/03
  marked FIXED/PARTIAL "live re-run pending"). Live Jinalaya phases 3–6
  (`python Jinalaya/jinly_pipeline.py 5s --phase 3-6 --execute`) also pending —
  RCC Design mode needs valid RCC sections attached first.
- Open engineer sign-offs: OQ-1 founding depth 1800 mm confirm, OQ-2 seismic
  combination for Jinalaya, OQ-3 SBC test origin; structural findings
  F-01/F-03/F-05/F-08/F-09 await designer input.
- Scheduled two-hour review workflow: present, but its approval-only issue was
  **not yet observed posting** — verify next cycle.

## 4. Open items and next action

1. Live STRUDWIN run on the Windows box: `make struds-live` per
   `STRUDS-RUNBOOK.md` (open run → dry-run → phase-by-phase live → verify
   evidence → close). Requires `strudwin.exe` + session lock free.
2. Jinalaya jinly5s phases 3–6 once RCC sections exist (beam 300×450,
   column 300×600; STRUDS Attach Section per floor or RCC module definition).
3. Designer sign-offs OQ-1/2/3 and F-01/03/05/08/09 before any construction
   drawing is issued.
