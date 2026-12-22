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
| Engineering review (Jinalaya) | `design-projects/rajat-villa/jinalaya/review_runner.py` → `jinly_review.{json,md}` | NOT OK — see §3 |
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
  (`python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 5s --phase 3-6 --execute`) also pending —
  RCC Design mode needs valid RCC sections attached first.
- Open engineer sign-offs: OQ-1 confirm reference level for 750 mm (depth confirmed 2026-12-21), OQ-2 seismic
  combination for Jinalaya, OQ-3 SBC test origin; structural findings
  F-01/F-03/F-05/F-08/F-09 — **designer sign-off DONE 2026-12-20**.
- Live run 2026-12-20 (`jinly_pipeline.py 5s --phase 3-6 --execute`):
  phase 6 SAVE+EXPORT **PASS** (`jinly5s.std` 8,837 B re-exported);
  phase 3 ANALYSE ran ~3 min but produced **no `.ESR` and `.bld` hash
  unchanged** — analysis results are not persisted for this imported model;
  phases 4–5 FAIL — Mode>RCC Design (WM_COMMAND 40207, menu verified
  enabled) is silently ignored by STRUDS; `design.exe` never spawns.
  Working hypothesis: the imported `.bld` has **no RCC sections attached**
  (the .std deck carries none; attach combo offers only auto `Sec1/CSec2/
  Sec3`), so RCC mode has nothing to design. Needs preliminary sections
  defined in STRUDS (beam ~300×450, column ~300×600) or a section-attach
  run (`run_struds_pipeline.py --phase 2` is RAJAT-hardcoded — needs a
  Jinalaya-aware section map first).
- Scheduled two-hour review workflow: present, but its approval-only issue was
  **not yet observed posting** — verify next cycle.

## 4. Open items and next action

1. ~~Designer sign-offs~~ DONE 2026-12-20.
2. Live STRUDWIN run per `STRUDS-RUNBOOK.md`: phase 3 evidence gap — either
   make STRUDS persist analysis results for imported decks (investate why no
   `.ESR`/`.bld` delta) or accept the solver-completion signal; phases 4–5
   need preliminary RCC sections on `jinly5s` before Mode>RCC will engage.
3. Jinalaya jinly5s phases 3–6 once RCC sections exist (beam 300×450,
   column 300×600; STRUDS Attach Section per floor or RCC module definition).
4. No construction drawing until phases 4–5 produce `.fds`/`.cds` evidence.

### 2026-12-21 RAJAT continuation
- User confirmed 750 mm founding depth with reference level pending. Historical pad depths exceed 750 mm for FG1 through FG7 and FG9.
- Run 20261221T011106Z passed live STRUDWIN phases 1 through 3 with RAJAT.ESR refreshed at 12:28:02 local. Its original 1800 mm basis is superseded. Lift JSON is stale.
- Run 20261221T065525Z records revised inputs and lift, stair and sunshade due list. RCC driver could select the open jinly5s session. No phases 4 through 6, verified STAAD designs or construction release from these attempts.
- Corrected launcher and runbook, isolated workflow test checkpoint writes. The shared checkpoint retains last completed phase 3. The phase 1 incomplete entry came from a test.
2026-12-21 12:40 local. Run 20261221T065525Z targeted RAJAT with jinly5s open. User requested staged stirrup trials. 12 mm selections advanced B12, B20 and B22. B5 shear capacity dialog reports 316.41 above 265.93 for 230 x 450 M20. No pass. STRUDS debug assertions during trial require review.
Run 20261221T065525Z phase 4 ended INCOMPLETE 12:45:50 local. B14 divisions 0 and 10 advanced after 12 mm selections. Four debug assertions recorded. B5 maximum shear decision pending, FDS unchanged. 57 targeted tests plus 12 review/property tests passed. Full suite was red before fixes and lint reported 219 issues. Corrected RAJAT review schedule source to output. RAJT0 verdict REJECT for pressure and geometry.
2026-12-21 Standing order for every project. Confirmed 300 mm initial width, then depth +150, width +50, depth +100 mm repeatedly on continued maximum shear failure. Independent trials only. AGENTS.md and STRUDS-RUNBOOK.md updated. RAJAT B5 through B8 trialled at 300 x 450. Fresh RAJA011D.bms, no verified FDS/CDS. Later B6 trial stopped at design.exe wincore.cpp line 3475 assertion. Reanalysis required.
2026-12-21 12:59. User requested rerun and authorised abort of the asserted RAJAT process only. Preserved pre-retry-1254 files. Phase 4 reran on the saved model. 60 tests passed. All four BMS files refreshed (first unchanged in content), model and CDS/FDS unchanged. Column maximum percentage dialog 2.01861 vs 2 percent, previous biaxial factor 1.16. No sign-off.
2026-12-21 RCC revision standard and review sheet added. Group-only 230 x 350 trial at 2% displayed 2.06057% with previous factor 0.99. Subsequent 4% limit trials ended at 230 x 300, 4.0093% and previous factor 3.24. Windows elevation cancelled before resizing. Group ID and final interaction unverified. 63 targeted tests and runbook gate passed. No issue.
2026-12-21 Multi-storey beam grouping. Restored STAAD range expansion, added read-only GET/POST /project/beam-groups and README section 8. 68 RAJAT beams screened into 17 four-level candidates. No common design assigned. Signed analysis actions and member checks required.

2026-12-21 evening — codex weave (user directive: beam shear + column systematic design orders adopted simultaneously). beam_shear.py now carries persistent TrialState (output/beam_shear_trials.json; atomic dump; storey reset at Select Load Combination; geometry caps 450 x 900; PASS lock; external-section-change guard) and phase 4 loads/dumps it, so a trial aborted by a design.exe assertion resumes at its position instead of restarting the sequence. New column_resize.py encodes the column codex (decide + resolve_column_dialog) and phase 4 drives it: steel above 4.0% resizes via the shared trial order (230x300 -> 300x300 -> ...), a software limit below the ceiling with steel within it raises the limit to 4% for one group only, trials past 450x750 escalate, and the dialog's previous biaxial factor is never treated as the final interaction result. answer_design_dialog now recovers design.exe debug assertions (wincore.cpp:3475 class) by label-based Ignore before raising; it raises only when the assertion box survives Ignore. 78 targeted tests green offline. Live trial application remains gated on an elevated console matching design.exe integrity; B5 next codex trial is 300x600 and the 230x300 column group's next trial is 300x300, both recorded as pending reanalysis.

## 5. PEB companion engine (pre-engineered steel buildings)

A second, self-contained engine beside STRUDWIN/STAAD for **steel portal frames**
(PEB sheds/warehouses/factories), integrated 2026-12-21 from
`CODE-JUNCTION` `peb-integration-patch.zip` + the reverify bundle's
`staad_inputs` extension. Canonical one-command run:

```bash
python -m peb.run --input peb/example_input.json --out out/peb [--dry-run] [--optimize] [--staad-cmd STAAD_CMD]
```

- Input: JSON (nested or flat dotted keys) or CSV `key,value`; `--write-template PATH`
  emits a blank sheet with SAMPLE defaults. Schema in `peb/schema.py` (IS or ASCE
  design code, span 6–90 m, crane capacity mandatory).
- Output: `01_input/ · 02_model/<name>.std · 03_summary/ · 04_staad_results/ ·
  05_report/results.json · 07_drawings/`; `--optimize` adds `06_optimization/`.
- Exit codes: **0** ok · **2** bad input · **3** non-dry-run without STAAD.
- STAAD input for all example projects (separate module + folder):
  `python -m peb.staad_inputs [--out staad_input]` → `staad_input/<name>.std`
  (15 portfolio samples + `peb/example_input.json`) + `INDEX.{md,json}`.
- Loads: IS 875 dead/live/wind + IS 1893 seismic + EOT crane; 17 IS 800
  combinations (or ASCE 7/AISC). **Screening check only — verify in STAAD.**
- Detailed drawings: `peb.run` writes `07_drawings/` with 15 SVG sheets,
  combined PDF, per-sheet DXF, `drawing_index.json` and `DRAWING_INDEX.md`;
  Flask serves `/peb/drawings` and `/api/peb/drawings/<name>[.pdf|.dxf]`.
  Screening only — connection forces, anchor layouts, soil/foundation data,
  fabrication dimensions and code checks remain unverified.
- Docs: `docs/PEB_INTEGRATION.md`, `docs/SAMPLE_PORTFOLIO.md`; tests:
  `tests/test_peb.py` (23).

2026-12-21 — PEB integration landed: `peb/` package, `staad_input/` decks,
`docs/PEB_INTEGRATION.md`, `docs/SAMPLE_PORTFOLIO.md`, `tests/test_peb.py`.

2026-12-21 — PEB detailed drawings landed: `peb/drawings.py` (15 sheets),
`peb.run` export to `07_drawings/`, Flask viewer/API, `tests/test_peb.py` and
`tests/test_nav_contract.py` updated. Outputs remain screening-only; no
construction release.

### 2026-12-21 22:58 UTC / Supplementary drawings

Eccentric footing review 20261221T225514Z. User requested reinforcement depiction and permanent supplementary drafting. Both apps now offer /drafting/eccentric. Eight working A4 sheets checked against current records, 15 mm clear margins, plan, two sections, elevation and bottom mesh. Pitch differs from schedule and X lower is assumed. RCC checkpoint incomplete, unresolved group identity, missing STAAD report. No construction release.


### 2026-12-22 — A–Z design workflow
- Implemented the shared work register for fresh design, revision and review plus revision. The README and docs/DESIGN-WORKFLOW.md describe all 26 steps, J–T component coverage, independent checking and signed-issue records.
- The CLI and local apps share receipt checks. The register binds desktop runs to revisions, checks evidence hashes, requires explicit scope and retests, and invalidates later decisions on reopen.
- Verification with isolated data passed 68 targeted repository tests and one console test, the runbook check and design lint. This verifies workflow behaviour only.
- RAJAT 20261221T065525Z remains blocked. Decode and list are closed. Draft, run, design and aggregate remain open. No issue authorization or live engineering result was created in these software checks.
