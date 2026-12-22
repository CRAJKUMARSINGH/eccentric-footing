# project-onjective.md — Jinalaya / RAJAT RCC automation objective

> Recurring artifact: **draft/update this file during every design-review run.**
> Owner: any agent. Keep it the single statement of the app objective and the
> canonical run contract.

## 1. Objective

Give **any** agent (Trae, Kiro, Devin, a human) **one deterministic path** from
raw building inputs to finished structural outputs. The app uses two engines:

| Engine | Covers | Runs where |
|--------|--------|-----------|
| **STRUDWIN 2009** (`strudwin.exe`) | Preliminary building model → analysis → RCC design → native footing design (phases 0–6) | **Windows desktop only** |
| **STAAD (offline generators)** | The components STRUDWIN does not design: **lift, stairs, shear walls, sunshades, lintels, plinth beams** | Any host (pure Python) |

Everything else — report/schedule HTML, PDF binders, DXF, the review spine — is
offline and reproducible.

## 2. The canonical run (one command)

```bash
python run_all.py [--building jinly|rajat] [--version 2s] [--brief BRIEF.json] [--plan PLAN.pdf] [--out DIR] [--compare PREV_DIR] [--execute] [--json]
```

Every new run by anybody must flow through this single entrypoint. It executes,
in order:

1. **DECODE** the plan & structure from inputs shared. Accepts an existing deck
   `.std`, a prior design version (sibling `.bld` header — magic `85 EB D1 3F` —
   plus any accumulated `project_state.json` and the version lineage), a
   **building brief** JSON (`--brief`) synthesized into a deck via
   `design-projects/rajat-villa/jinalaya/building.py`, or a **scanned plan PDF** (`--plan`) taken through
   offline OCR intake (`design-projects/rajat-villa/jinalaya/plan_intake.py`; OCR proposes, never decides —
   no deck is fabricated if the raster/OCR stack is unavailable, the step is
   `INTAKE_UNAVAILABLE` and the run exits 1). The deck is run through the repo
   STRUDS-dialect gate (`design-projects/rajat-villa/jinalaya/deck_gate.py`) — 0 ERROR required before any
   GUI → `01_plan/plan_summary.json` (+ `01_plan/intake.json` for `--plan`).
2. **DRAFT + RUN the STRUDWIN model** (desktop-required) → `02_strudwin/status.json`.
   When the desktop is present and `--execute` is set, the step **actually
   delegates to `design-projects/rajat-villa/jinalaya/file_first_import.py`** (gate → snapshot → import →
   verify → promote) and **asserts the produced `.bld`** (magic `85 EB D1 3F` +
   size floor + companions). `RUN` is the only success state; a missing/foreign
   artifact is `FAILED` (exit 1) and no desktop is `BLOCKED` (exit 3) — a
   dry-run can never be reported as a run.
3. **LIST DUE STAAD elements** (lift, stairs, shear_wall, sunshade, lintel,
   plinth_beam) → `03_staad_due/due.json`.
4. **RUN the STAAD design** for each due element that has a generator →
   `04_staad/<slug>/<slug>.std`.
5. **AGGREGATE + VERDICT + COMPARE** — `05_aggregate/MANIFEST.json` +
   `05_aggregate/REPORT.md` + a single consolidated **`05_aggregate/BINDER.md`**
   (plan → STRUDWIN → due list → each component design); a durable one-file
   verdict **`00_run_summary.json`** at the run root; and, when a previous run is
   available (`--compare PREV_DIR`, else the newest sibling run under
   `output/automation/`), a mechanical **`06_diff/DRIFT.md`** comparison (verdict,
   plan source/counts/storeys, STRUDWIN status, due set, per-element STAAD status).

Output root (multi-folder presentation is intentional):
`output/automation/<UTC-timestamp>/` with `00_run_summary.json`, subfolders
`01_plan/ … 05_aggregate/`, and `06_diff/`.

### Why this exists (behavior-variance fix)

Before this entrypoint, there were 7+ competing entrypoints
(`run_struds_pipeline.py`, `design-projects/rajat-villa/jinalaya/jinly_pipeline.py`, `design-projects/rajat-villa/jinalaya/jinly_runner.py`,
`scripts/run_struds_robot.py`, the offline `struds` CLI, …), a silent dry-run
default (`--execute` opt-in, exit 10), Windows-only hard-coded paths, and no test
that a `.bld` is produced. Agents therefore diverged — Devin happened onto a
desktop route and produced a `.bld`; Trae/Kiro never found one command. `run_all.py`
collapses that to one documented command and **fails loudly**:

- `exit 0` — offline steps completed; desktop step green **or** BLOCKED-without-`--execute`.
- `exit 3` — `--execute` requested but the STRUDWIN desktop is unavailable (it never claims success).
- `exit 1` — an offline step failed to produce its artifact.

## 3. Companion reviewers (unchanged, run each cycle)

- UI guardrail: `python -m tools.design_lint --check` (PlanetScale `DESIGN.md`).
- Engineering review: `python design-projects/rajat-villa/jinalaya/review_runner.py` → `design-projects/rajat-villa/jinalaya/jinly_review.{json,md}`.
- Design-system source: https://github.com/VoltAgent/awesome-design-md (PlanetScale entry).

## 4. Status snapshot (this review)

| Item | Status |
|------|--------|
| UI design system | **CLEAN** — 13 surfaces, 0 violations |
| Offline automation (`run_all.py`) | **WORKING** — verified offline on Linux |
| STRUDWIN desktop run | **BLOCKED** here (needs Windows + `C:\STRUDWIN\strudwin.exe`) |
| STAAD generators present | lift, stairs, shear_wall, sunshade, **lintel, plinth_beam** |
| STAAD generators **missing** | **none** — all due elements covered |
| Prior-version decode | **WORKING** — reads prior `.bld` header + version lineage (no `project_state.json` yet) |
| Brief-input decode | **WORKING** — `--brief` synthesizes a deck via `design-projects/rajat-villa/jinalaya/building.py` |
| Plan-PDF decode | **WIRED** — `--plan` runs OCR intake (`design-projects/rajat-villa/jinalaya/plan_intake.py`); loud `INTAKE_UNAVAILABLE` here (no pymupdf); never fabricates a deck (added cycle 7) |
| STRUDS-dialect deck gate | **WIRED** — `design-projects/rajat-villa/jinalaya/deck_gate.py` runs in DECODE; shipped deck = CLEAN (0 ERROR) |
| Consolidated binder | **WORKING** — `05_aggregate/BINDER.md` merges all sheets (added cycle 5) |
| `.bld` production assertion | **WIRED** — `verify_bld()` gate + real `file_first_import` delegation; `RUN`/`FAILED`/`BLOCKED` (added cycle 6) |
| Run verdict | **WORKING** — durable `00_run_summary.json` (verdict + exit code + roll-up) (added cycle 8) |
| Cross-run comparison | **WORKING** — `--compare PREV_DIR` → `06_diff/DRIFT.md` (or auto vs newest sibling run) (added cycle 8) |
| Engineering backlog — FAIL=9 | **REMEDIATED IN DECK** — the 9 as-found FAIL columns (38, 44, 53, 58, 59, 63, 65, 164, 165) are already upsized in `jinly2s.std` (+50–150 mm; asserted by `test_jinly2_rounded_sizes_are_practical`). Closure needs STRUDWIN re-analysis (desktop) to confirm IR ≤ 1.0 |
| Engineering backlog — WARN=284 | **OPEN (designer input)** — 218 beam cover 25→30 mm + 66 column min-steel < 0.8 %; needs schedule update + re-analysis; **no offline code fix** (raising cover lowers moment capacity ~1.1 %, must be re-checked) |
| PEB / portal-frame module | **WORKING** — `peb/` (integrated from `peb-integration-patch.zip`); `python -m peb.run … --dry-run` → `.std`, 17 tests pass, exit codes 0/2/3 |

### 4a. PEB (pre-engineered steel building) companion

A second, self-contained engine beside STRUDWIN/STAAD for **steel portal frames**
(PEB sheds/warehouses/factories). Canonical one-command run:

```bash
python -m peb.run --input peb/example_input.json --out out/peb [--dry-run] [--optimize] [--staad-cmd STAAD_CMD]
```

- Input: JSON (nested or flat dotted keys) or CSV `key,value`; write a template
  with `--write-template PATH`. Schema in `peb/schema.py` (IS or ASCE design code,
  span 6–90 m, crane capacity mandatory).
- Output (multi-folder): `01_input/` · `02_model/<name>.std` · `03_summary/` ·
  `04_staad_results/` · `05_report/results.json`; `--optimize` adds
  `06_optimization/{candidates_ranked.csv,best.json,best_<name>.std}`.
- Exit codes: **0** ok · **2** bad input · **3** non-dry-run without STAAD
  (`--staad-cmd`/`STAAD_CMD`). Same loud-failure contract as `run_all.py`.
- **STAAD input for all example projects** (separate module + folder):
  `python -m peb.staad_inputs [--out staad_input]` builds one `staad_input/<name>.std`
  per example project (15 portfolio samples + `peb/example_input.json`) plus
  `staad_input/INDEX.{md,json}`. Independent of a design run; exit 0 ok · 2 bad input.
- Loads: dead/live/wind (IS 875) + seismic (IS 1893) + EOT crane; 17 IS 800
  limit-state combinations (or ASCE 7/AISC). Screening check only — verify in
  STAAD. Details: `docs/PEB_INTEGRATION.md`; samples: `docs/SAMPLE_PORTFOLIO.md`
  (`python -m peb.samples --all`). Tests: `tests/test_peb.py`.

## 5. Review history

- **2026-12-21 (PEB integration)** — integrated `peb-integration-patch.zip` into
  the repo: added the self-contained `peb/` package (schema, generator, optimize,
  aggregate, run, samples + `samples/` + `input_template.csv` + `example_input.json`),
  `docs/PEB_INTEGRATION.md`, `docs/SAMPLE_PORTFOLIO.md`, `tests/test_peb.py`.
  No existing module touched. Verified from repo root:
  `python -m peb.run --input peb/example_input.json --out out/peb --dry-run` →
  exit **0** (`02_model/PEB1.std` + `05_report/results.json`); non-dry-run → exit
  **3** (STAAD absent, loud); bad input → exit **2**; `python -m peb.samples --all`
  → 15 samples + regenerated portfolio (byte-identical to shipped doc);
  `pytest tests/test_peb.py` → **17 passed**. Companion `run_all.py` /
  Jinalaya / harness-contract tests unaffected.

- **2026-12-21 (PEB STAAD-input export)** — added the separate module
  `peb/staad_inputs.py` (`python -m peb.staad_inputs`): writes one STAAD input
  deck `staad_input/<name>.std` per example project (15 portfolio samples +
  `peb/example_input.json`) plus `staad_input/INDEX.{md,json}` — a dedicated
  folder, independent of a design run. Verified: **16** decks, **0** errors,
  exit 0; 2 new tests in `tests/test_peb.py`.

- **2026-12-20 run (cycle 20 — actionable, "Both")** — no upstream change (HEAD
  `c92ad48`). Worked both standing blockers as far as the sandbox allows:
  - **Desktop (`--execute`):** `run_all.py --building jinly --execute` on Linux
    exits **3** with `02_strudwin/status.json` `BLOCKED` — loud, never a false
    success; the `.bld` assertion is covered by tests
    (`test_desktop_claimed_but_bld_missing_is_failed`). A live `.bld` still needs
    the Windows box.
  - **Engineering (FAIL=9 / WARN=284):** confirmed the 9 FAIL columns are already
    upsized in the current deck `jinly2s.std` (compare changed set == the FAIL set;
    +50–150 mm). The reviewer stays **NOT OK** because it screens the *as-found*
    submitted design (`DESIGN_REPORT_01.assessment.json`); the WARNs are 218 beam
    cover + 66 column min-steel. Residual = desktop re-analysis (no honest offline
    code fix). Artifacts updated this cycle.

- **2026-12-20 run (cycle 19)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle, identical to cycles 9–18. Verified offline: `run_all.py
  --building jinly` → 171 joints / 308 members / 28 supports / 5 storeys, deck gate
  0 ERROR / 20 WARN, 6/6 STAAD `.std`, verdict **`OFFLINE_OK_DESKTOP_BLOCKED`**
  (exit 0), 10 artifacts; 2nd run → `06_diff/DRIFT.md` = **0 changes**; `pytest
  tests/test_run_all.py` → **16 passed**; design-lint CLEAN; engineering NOT OK
  (FAIL=9). Open items unchanged (Windows STRUDWIN desktop run; engineering
  FAIL/WARN backlog).

- **2026-12-20 run (cycle 18)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle, identical to cycles 9–17. Verified offline: `run_all.py
  --building jinly` → 171 joints / 308 members / 28 supports / 5 storeys, deck gate
  0 ERROR / 20 WARN, 6/6 STAAD `.std`, verdict **`OFFLINE_OK_DESKTOP_BLOCKED`**
  (exit 0), 10 artifacts; 2nd run → `06_diff/DRIFT.md` = **0 changes**; `pytest
  tests/test_run_all.py` → **16 passed**; design-lint CLEAN; engineering NOT OK
  (FAIL=9). Open items unchanged (Windows STRUDWIN desktop run; engineering
  FAIL/WARN backlog).

- **2026-12-20 run (cycle 17)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle, identical to cycles 9–16. Verified offline: `run_all.py
  --building jinly` → 171 joints / 308 members / 28 supports / 5 storeys, deck gate
  0 ERROR / 20 WARN, 6/6 STAAD `.std`, verdict **`OFFLINE_OK_DESKTOP_BLOCKED`**
  (exit 0), 10 artifacts; 2nd run → `06_diff/DRIFT.md` = **0 changes**; `pytest
  tests/test_run_all.py` → **16 passed**; design-lint CLEAN; engineering NOT OK
  (FAIL=9). Open items unchanged (Windows STRUDWIN desktop run; engineering
  FAIL/WARN backlog).

- **2026-12-20 run (cycle 16)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle, identical to cycles 9–15. Verified offline: `run_all.py
  --building jinly` → 171 joints / 308 members / 28 supports / 5 storeys, deck gate
  0 ERROR / 20 WARN, 6/6 STAAD `.std`, verdict **`OFFLINE_OK_DESKTOP_BLOCKED`**
  (exit 0), 10 artifacts; 2nd run → `06_diff/DRIFT.md` = **0 changes**; `pytest
  tests/test_run_all.py` → **16 passed**; design-lint CLEAN; engineering NOT OK
  (FAIL=9). Open items unchanged (Windows STRUDWIN desktop run; engineering
  FAIL/WARN backlog).

- **2026-12-20 run (cycle 15)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle, identical to cycles 9–14. Verified offline: `run_all.py
  --building jinly` → 171 joints / 308 members / 28 supports / 5 storeys, deck gate
  0 ERROR / 20 WARN, 6/6 STAAD `.std`, verdict **`OFFLINE_OK_DESKTOP_BLOCKED`**
  (exit 0), 10 artifacts; 2nd run → `06_diff/DRIFT.md` = **0 changes**; `pytest
  tests/test_run_all.py` → **16 passed**; design-lint CLEAN; engineering NOT OK
  (FAIL=9). Open items unchanged (Windows STRUDWIN desktop run; engineering
  FAIL/WARN backlog).

- **2026-12-20 run (cycle 14)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle, identical to cycles 9–13. Verified offline: `run_all.py
  --building jinly` → 171 joints / 308 members / 28 supports / 5 storeys, deck gate
  0 ERROR / 20 WARN, 6/6 STAAD `.std`, verdict **`OFFLINE_OK_DESKTOP_BLOCKED`**
  (exit 0), 10 artifacts; 2nd run → `06_diff/DRIFT.md` = **0 changes**; `pytest
  tests/test_run_all.py` → **16 passed**; design-lint CLEAN; engineering NOT OK
  (FAIL=9). Open items unchanged (Windows STRUDWIN desktop run; engineering
  FAIL/WARN backlog).

- **2026-12-20 run (cycle 13)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle, identical to cycles 9–12. Verified offline: `run_all.py
  --building jinly` → 171 joints / 308 members / 28 supports / 5 storeys, deck gate
  0 ERROR / 20 WARN, 6/6 STAAD `.std`, verdict **`OFFLINE_OK_DESKTOP_BLOCKED`**
  (exit 0), 10 artifacts; 2nd run → `06_diff/DRIFT.md` = **0 changes**; `pytest
  tests/test_run_all.py` → **16 passed**; design-lint CLEAN; engineering NOT OK
  (FAIL=9). Open items unchanged (Windows STRUDWIN desktop run; engineering
  FAIL/WARN backlog).

- **2026-12-20 run (cycle 12)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle, identical to cycles 9–11. Verified offline: `run_all.py
  --building jinly` → 171 joints / 308 members / 28 supports / 5 storeys, deck gate
  0 ERROR / 20 WARN, 6/6 STAAD `.std`, verdict **`OFFLINE_OK_DESKTOP_BLOCKED`**
  (exit 0), 10 artifacts; 2nd run → `06_diff/DRIFT.md` = **0 changes**; `pytest
  tests/test_run_all.py` → **16 passed**; design-lint CLEAN; engineering NOT OK
  (FAIL=9). Open items unchanged (Windows STRUDWIN desktop run; engineering
  FAIL/WARN backlog).

- **2026-12-20 run (cycle 11)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle, identical to cycles 9–10. Verified offline: `run_all.py
  --building jinly` → 171 joints / 308 members / 28 supports / 5 storeys, deck gate
  0 ERROR / 20 WARN, 6/6 STAAD `.std`, verdict **`OFFLINE_OK_DESKTOP_BLOCKED`**
  (exit 0), 10 artifacts; 2nd run auto-detected the 1st sibling → `06_diff/DRIFT.md`
  = **0 changes**; `pytest tests/test_run_all.py` → **16 passed**; design-lint CLEAN;
  engineering review NOT OK (FAIL=9). Open items unchanged (Windows STRUDWIN desktop
  run; engineering FAIL/WARN backlog).

- **2026-12-20 run (cycle 10)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle, identical to cycle 9: nothing new to fix. Verified offline:
  `run_all.py --building jinly` → decode 171 joints / 308 members / 28 supports /
  5 storeys, deck gate 0 ERROR / 20 WARN, 6/6 STAAD `.std`, verdict
  **`OFFLINE_OK_DESKTOP_BLOCKED`** (exit 0), 10 artifacts; a second run auto-detected
  the first sibling and wrote `06_diff/DRIFT.md` = **0 changes**; `pytest
  tests/test_run_all.py` → **16 passed**. Companion reviews: design-lint CLEAN;
  Jinalaya engineering review NOT OK (FAIL=9 columns). Open items unchanged: the
  live Windows STRUDWIN desktop run + the engineering FAIL/WARN backlog.

- **2026-12-20 run (cycle 9)** — no upstream change (HEAD `c92ad48`, local == remote).
  Re-verification cycle: nothing new to fix — every anti-ambiguity gap closed in
  cycles 1–8 still holds. Verified offline: `run_all.py --building jinly` →
  decode 171 joints / 308 members / 28 supports / 5 storeys, deck gate 0 ERROR /
  20 WARN, 6/6 STAAD `.std`, verdict **`OFFLINE_OK_DESKTOP_BLOCKED`** (exit 0),
  10 artifacts; a second run auto-detected the first sibling and wrote
  `06_diff/DRIFT.md` = **0 changes**; `pytest tests/test_run_all.py` → **16 passed**.
  Companion reviews: design-lint CLEAN; Jinalaya engineering review NOT OK
  (FAIL=9 columns — needs designer/Windows). Only open items remain the live
  Windows STRUDWIN desktop run and the engineering FAIL/WARN backlog.

- **2026-12-20 run (cycle 8)** — no upstream change (HEAD `c92ad48`). Made the
  recurring "compare against the previous review" **mechanical and reproducible**:
  every run now writes a durable one-file verdict **`00_run_summary.json`** (verdict
  `FAILED` / `GREEN` / `OFFLINE_OK_DESKTOP_BLOCKED` / `OFFLINE_OK`, exit code, plan
  source/counts/storeys, STRUDWIN status + `.bld` assertion, due set, per-element
  STAAD statuses, artifact count), and **`--compare PREV_DIR`** (or the newest
  sibling run under `output/automation/`) writes **`06_diff/{drift.json,DRIFT.md}`**
  diffing verdict, plan source/counts/storeys, STRUDWIN status, due set and each
  STAAD output. Verified: two identical runs → 0 changes; `pytest
  tests/test_run_all.py` → **16 passed** (3 new). Companion reviews: design-lint
  CLEAN; Jinalaya engineering review NOT OK (FAIL=9).

- **2026-12-20 run (cycle 7)** — no upstream change (HEAD `c92ad48`). Closed the
  **PDF plan-intake** gap: `run_all.py` gained `--plan PLAN.pdf`, which delegates
  to `design-projects/rajat-villa/jinalaya/plan_intake.py` (rasterize → deskew → split → OCR dual-pass →
  assemble → emit_deck → gate) so a run can decode the **plan drawing itself**.
  OCR proposes, never decides: if the raster/OCR stack is absent the step is
  `INTAKE_UNAVAILABLE` (recorded in `01_plan/intake.json`) and the run exits 1 —
  no deck is ever fabricated. Verified: offline run still `plan_source=deck`,
  6/6 `.std`, exit 0; `--plan <non-pdf>` exits 1 with `INTAKE_UNAVAILABLE` and no
  `plan.std`; `pytest tests/test_run_all.py` → **13 passed** (2 new). Companion
  reviews: design-lint CLEAN; Jinalaya engineering review NOT OK (FAIL=9).

- **2026-12-20 run (cycle 6)** — no upstream change (HEAD `c92ad48`). Closed the
  last anti-ambiguity gap, **AFR OPEN-05** (no `.bld`-production assertion): the
  desktop step now **actually delegates** to `design-projects/rajat-villa/jinalaya/file_first_import.py`
  (gate → snapshot → import → verify → promote) when the desktop is present and
  `--execute` is set, and **asserts the produced `.bld`** (magic + size floor +
  companions) via the new `verify_bld()` helper. Status is `RUN` (only success
  state), `FAILED` (exit 1) or `BLOCKED` (exit 3); the assertion is recorded in
  `02_strudwin/status.json`, `REPORT.md` and `BINDER.md`. Verified: offline run
  still `plan_source=deck`, 6/6 `.std`, `bld_assertion=null` (no desktop);
  `pytest tests/test_run_all.py` → **11 passed** (3 new: assertion gate +
  desktop-FAILED + desktop-RUN). Companion reviews: design-lint CLEAN; Jinalaya
  engineering review NOT OK (FAIL=9).

- **2026-12-20 run (cycle 5)** — closed the aggregation gap (the headline
  "aggregating outputs thereof"). `aggregate()` now writes a single consolidated
  **`05_aggregate/BINDER.md`** that stitches plan → STRUDWIN status → due list →
  each component design (title + params + loads + file/sha) → file index, and
  `MANIFEST.json` gains a `components` index. Markdown-only, so no design drift.
  `run_staad` now captures each element's `title`+`summary`. Verified default run:
  BINDER has 6/6 component sheets; `pytest tests/test_run_all.py` → **8 passed**.

- **2026-12-20 run (cycle 4)** — upstream advanced 6 commits (`4bb76ef` →
  `c92ad48`, the VEN-1912/TASK-01 work) adding `design-projects/rajat-villa/jinalaya/building.py`,
  `plan_intake.py`, `deck_gate.py`, `file_first_import.py`, `loads.py`,
  `seismic.py`, `wind.py`. Wired two of them into the golden path DECODE step:
  the **deck gate** (`deck_gate.gate`) now runs before any GUI, and a new
  `--brief BRIEF.json` input synthesizes a deck via `building.assemble_deck`.
  Verified: default run `plan_source=deck`, deck gate CLEAN (0 ERROR, 20 WARN);
  brief run `plan_source=brief` decoded the synthesized deck (60 joints / 115
  members / 10 supports, 6 storeys); `pytest tests/test_run_all.py` → **7 passed**.

- **2026-12-20 run (cycle 3)** — closed the DECODE gap. `run_all.py` now
  implements `decode_prior_version()`: it validates the prior `.bld` header
  (magic + size + mtime), reads any accumulated `project_state.json`, and lists
  the version lineage, emitting all of it into `01_plan/plan_summary.json` and
  `05_aggregate/REPORT.md`. Verified: prior `jinly2s.bld` (87 320 B, magic OK)
  consumed, "fresh decode" branch explicit when no prior state exists;
  `pytest tests/test_run_all.py` → **5 passed**.

- **2026-12-20 run** — closed the STAAD coverage gap. Added
  `generate_lintel` + `generate_plinth_beam` to
  `src/struds/staad_generators.py` (registered in `GENERATORS` as `lintel`
  and `plinth-beam`) and wired both into `run_all.py`'s `ELEMENTS`. Both are
  member/beam models: lintel = simply-supported beam over the opening
  (`span + 2×bearing`, PINNED ends, wall-above UDL); plinth beam = continuous
  beam on column lines (`range_of` supports, PINNED, wall-above UDL). Verified:
  `run_all.py` writes all **6/6** `.std`; `pytest tests/test_run_all.py` → 4
  passed.
- **2026-12-19 run** — whole-repo automation review. Added `run_all.py`
  golden path + `tests/test_run_all.py` (offline-verified). Confirmed gap:
  lintel / plinth-beam generators missing; STRUDWIN desktop step is
  Windows-gated. UI design system CLEAN; Jinalaya engineering review NOT OK
  (FAIL=9, WARN=284).
