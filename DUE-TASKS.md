# Due tasks — D-01 … D-11

Every requirement accumulated in the thread, mapped to where it is satisfied:
**here** (this repo / the deploy pack) or **your machine** (STRUDS, RAJAT data,
Netlify login). Status reflects the current tree; tick a box when the acceptance
evidence exists.

---

### D-01 — Landing page: Zone A (statements) + Zone B (Excel nodes)
**Goal.** A landing page with fixed locations for the user-statement facility
(Zone A) and the Excel node sheet (Zone B). A third zone, **Zone C** (PDF /
hand-sketch / image upload for centre-line derivation), is specified in
`STATEMENTS-GRAMMAR.md` §3.
**Deliverable.** Landing mockup with Zone A and Zone B laid out.
**Runs.** Here. **Acceptance.** Both zones are visible in one screenful and
wired to their intake handlers. **Status.** [x] mockup / [x] wired
(Zone A `/parse` + `/statements/correct`; Zone B `/staad/slab-sheet`; Zone C
`/drafting` handoff with `review_state`/provenance — `structcalc_landing.html`).

### D-02 — Binder discipline (A4 landscape, 15 mm, B&W)
**Goal.** Every binder is whole-page A4 landscape, 15 mm margins only, black &
white only, and no drawing fills less than 70 % of its frame.
**Deliverable.** `BINDER-SPEC.md` + frame enforcement.
**Runs.** Here. **Acceptance.** Checklist in `BINDER-SPEC.md` §5 all pass.
**Status.** [x] spec · [x] every binder re-verified — all six live binders
(BINDER_A, BINDER_B, DESIGN_BINDER, FINAL_BINDER, both STRUDS sandboxes) are
A4 landscape with zero colour pixels (PyMuPDF raster audit, 2026-12); margins
and the ≥70 % fit rule are enforced centrally in `design_pdf.py`.

### D-03 — Five-week strap-beam plan
**Goal.** A 5-week markdown plan for the strap-beam capability, Week 1 kickoff
items actionable immediately.
**Deliverable.** `5-WEEK-PLAN.md`.
**Runs.** Here. **Acceptance.** Week 1 items each have a named owner and
evidence. **Status.** [x] drafted · [ ] Week 1 native export reproduced
(blocked on STRUDS being available on this machine; the DXF audit and
ground-floor repetition items from Week 1 are both done — see D-07).

### D-04 — Tutorial 16 rerun (STRUDS, RAJAT data)
**Goal.** Rerun STRUDS with the eccentric footing **inside** the plot limit and
record which straps the repo draws.
**Deliverable.** `TUTORIAL-16.md` (procedure) → result in
`docs/tutorial_16_strap_analysis.md`.
**Runs.** **Your machine** (needs STRUDS + RAJAT data). **Acceptance.** The
record table is filled and cross-checked. **Status.** [x] strap analysis record
complete (`docs/tutorial_16_strap_analysis.md` — 10 straps, all checks pass,
anchorage hook requirement documented; spec task 7.3 closed 2026-12-14).
Procedure doc (`TUTORIAL-16.md`) in place. The STRUDS native-export step (record
the installed version + views) still runs on your machine.

### D-05 — Structured statement grammar + correction loop
**Goal.** A structured statement grammar and a correction loop so statemental
instructions are validated and repaired before they are applied.
**Deliverable.** `STATEMENTS-GRAMMAR.md` §1 (spec); code lands in Week 1 of the
plan.
**Runs.** Here. **Acceptance.** Invalid statements return a named error code and
a suggested correction. **Status.** [x] spec · [x] correction loop coded
(`/parse` diagnostics + `/statements/correct` + Zone A repair button;
`tests/test_statement_diagnostics.py`).

### D-06 — Excel node-sheet ingestion (STAAD-Bentley tables)
**Goal.** Ingest STAAD/Bentley-style node and rectangular-slab tables from an
Excel sheet / CSV paste.
**Deliverable.** `STATEMENTS-GRAMMAR.md` §2 (schema frozen for Week 1).
**Runs.** Your machine supplies the sheet; the parser runs here.
**Acceptance.** A pasted node + rect-slab sheet yields a STAAD `.STD` model.
**Status.** [x] schema frozen · [x] sheet importer wired
(`excel_nodes.parse_node_sheet`/`parse_rect_slab_sheet` →
`struds.staad_generators.generate_rect_slabs` → `POST /staad/slab-sheet`;
`tests/test_intake_endpoints.py`).

### D-07 — Ground-floor sheet repetition for floors 2..10
**Goal.** Generate the repeated storey sheets from one ground-floor source
instead of hand-copying.
**Deliverable.** `5-WEEK-PLAN.md` Week 1 item 3.
**Runs.** Here. **Acceptance.** Sheets for floors 2..10 are emitted from the
ground-floor source. **Status.** [x] done — `project_intake.py` `REPEAT`
floor rows expand the ground worksheet into floors 2..10 (verified: 10 floors,
elevations 3.2 m apart, STAAD geometry emitted;
`tests/test_statement_diagnostics.py::test_ground_floor_template_exports_ten_levels`).

### D-08 — Centre-line derivation (PDF / sketch / image)
**Goal.** Derive centre lines from a sample project PDF, a hand sketch or an
uploaded image (Zone C).
**Deliverable.** `STATEMENTS-GRAMMAR.md` §3; derivation is the Week 5 review
workflow.
**Runs.** Here. **Acceptance.** A reviewed centre-line set is produced with
provenance and a review state. **Status.** [x] spec · [x] derivation coded
(`pdf_drafting.geometry_handoff` emits `review_state: "HOLD"`, `applied: False`,
source sha256/page/instructions provenance; Zone C UI wired to `/drafting`
handoff action).

### D-09 — STRUDS input bridge (no DXF import)
**Goal.** Document the correct bridge: STRUDS does **not** take DXF. Native
`.std` + OpenSTAAD in, DXF out only.
**Deliverable.** `STRUDS-INPUT-BRIDGE.md`.
**Runs.** Here. **Acceptance.** The bridge is documented end-to-end with the
native path and the DXF-output-only limit. **Status.** [x] documented.

### D-10 — Netlify deploy (auto-struct.netlify.app)
**Goal.** Static deploy of `site/` with `netlify.toml`, `site/_headers` and the
blank-remote fix (main vs. master).
**Deliverable.** `DEPLOY-NETLIFY.md` + `netlify.toml` + `site/_headers`.
**Runs.** **Your machine** (Netlify login). **Acceptance.**
`https://auto-struct.netlify.app/` loads the calculator and the plan draws.
**Status.** [x] files present · [ ] deploy confirmed.

### D-11 — "Add to project" accumulation + strap auto-suggest
**Goal.** An "Add to project" action that rolls designed components into a
schedule / binder entry, and a strap auto-suggest that opens the strap designer
with the failing pad pre-filled.
**Deliverable.** `COMPONENT-ADDITION.md` (endpoints, `project_state.json`
schema, binder integration, tests, §2 `strap_required` banner).
**Runs.** Here. **Acceptance.** Adding two components produces one binder entry;
an infeasible pad raises the strap banner with the pad pre-filled.
**Status.** [x] spec · [x] endpoints coded (`project_components.py` +
`GET/POST/DELETE /project/components` + `/binder`; `components.html`;
`tests/test_project_components.py`, `tests/test_components.py`).

---

## Also open

- [ ] **Deferred — Connect the STRUDS Astro landing page to FastAPI.** Revisit
  only if the Flask and plain HTML decision in `AGENTS.md` changes. The scaffold
  is in `struds-design-automation/_archive/web/`. Verify that the page can load
  a sample from `/api/sample`, submit it to `/api/parse` on port 8000, and display
  validation results and connection errors.

---

## Consistency pass (Gen.txt / Gg11.txt Supreme Patch — 2026-12-16)

- [x] `project_basis.py` — SBC / Df / setback / FG map as single source of truth
- [x] `netlify.toml` — full redirect set + `/api/*` + `/collections/*` soft fallbacks
- [x] Landing + Netlify path alignment (`/calculator`, `/app`, `/design`, `/lift` etc.)
- [x] Flask routes: `/calculator` alias + `/api/basis` + `/api/struds/sections` + `/lift`
- [x] README.md replaced with clean project front-door
- [x] AGENTS.md position map and constants aligned to `project_basis`
- [x] STRUDS phase-2: Range-first (id 0x95F) + Column-below-Node (id 0x423) fallback
- [x] Phase-2 snapshot gate: `sections_already_ok()` + `ensure_std_export()` added
- [x] `struds/units/` Qty wrapper (Txt.txt PATCH-W01)
- [x] `struds/codes/tables.py` grade-aware τc (Txt.txt PATCH-W02)
- [x] `strap_footing._bars` under-reinforcement fix (Txt.txt PATCH-W03)
- [x] `strap_footing` KeyError on qmax fix + typed errors (Txt.txt PATCH-W04)
- [x] `ds/` 21-sheet Excel generator (GENERATE SHEETS 28.txt)
- [x] Generators fully switched to `project_basis` imports — verified 2026-12-18: edge engine reads `rajat_project.load_basis()` for SBC/Df (`scripts/generate_edge_footing_designs.py` `SBC = BASIS["net_sbc_kpa"]`, `DF = BASIS["founding_depth_mm"]/1000`); Binder A/B import `project_basis.DF_MM` with `design_data.SBC_NET` (both fallbacks retained). No SBC/Df literals remain in the generators.
- [ ] Live desktop confirmation of phase 2–6 after Range-first + snapshot gate
- [x] Spot-check one regenerated Binder A PDF header — done 2026-12-18: regenerated `BINDER_A_CALCULATIONS_20261218_1926.pdf` header reads "SBC = 250 kN/m² net (canonical — design-projects/rajat-villa/input/project_basis.json)" and "Df = 1800 mm (canonical via project_basis.json)". The old "should read 250 / 750" expectation is stale: the founding depth was reconciled 750→1800 in project_basis.json on 2026-12-16 (see STATE.md); 1800 is the current canonical. Fixed-name copy refreshed in `design-projects/rajat-villa/output/FOOTING DESIGN/BINDER_A_CALCULATIONS.pdf`.
- [x] Push commits to remote — resolved 2026-12-19: `master` was retired
  2026-12-14 and the repo now tracks the single branch `main`; the components
  commit and every later commit are on `origin/main` (single branch confirmed,
  repo synced). The old `origin/master` target no longer exists.
- [ ] Port the eccentric-footing engine to TypeScript **only if** the target site
  is JS-side; the Python engine is the reference.
  - Closed as not applicable 2026-12-18: the JS-side target already exists —
    `src/calculate.js` / `src/main.jsx` implement the rigid-footing biaxial
    contact solver for the deployed calculator — so the port condition is
    satisfied without new work; Python stays the reference engine.

## Code defects (open from STATE.md review)

- [x] **W1** `eccentric_footing.design()` Qty boundary wired — verified 2026-12-18: `design()` coerces every numeric input through `_qty_to_float(..., "kN"/"kNm"/"mm"/"kPa")` with cap validation before arithmetic; covered by the W1 tests in `tests/test_qty.py` (`test_footing_design_accepts_qty_loads` etc.), green in the targeted run.
- [x] **W4** `bearing_pressure` `resultant_at_or_beyond_edge` path: `qmax=0.0`
  is now explicit in the error return — `KeyError` fixed.
- [x] **docstring** `min_steel_slab` now cites IS 456 Cl 26.5.2.1(b) correctly
  (was citing the shear clause; fixed 2026-12-16).
- [x] **RESOLVED** tree question — `src/struds/` and
  `struds-design-automation/src/struds/` both live; **canonical = `src/struds/`**.
  Decided 2026-12-19 from packaging evidence: the root `pyproject.toml` packages
  `src/` as the distribution named **`struds`** (`struds = "struds.cli:main"`,
  `packages.find where = ["src"]`), and every root consumer — Flask
  `app_server.py`, `tools/`, `scripts/`, root modules, and `tests/` (via
  `conftest.py` pythonpath `src`) — imports that tree.
  - The nested `struds-design-automation/` builds a **separate** distribution
    named **`struds-legacy`** (its own `pyproject.toml`, `install.ps1`, FastAPI
    web app). It also claims the top-level `struds` package name, so the two
    must never be installed into the same environment (import collision).
  - They are **not** mirror duplicates: the legacy tree adds `binder/`, `draw/`,
    `web/`, `opt/`, `pipeline.py`; the canonical tree owns `components/`
    footing/strap design (`eccentric_footing.py`, `strap_footing.py`, …).
  - No merge, rename, or move performed. The legacy tree is retained and unused
    by the root suite, pending a separate decision to retire it.
  - Supersedes the 2026-12-18 recommendation, which had canonical and legacy
    reversed.

## Consistency pass (2026-12-16 — supreme patch)

- [x] `project_basis.py` facade over `design-projects/rajat-villa/input/project_basis.json` (SBC / Df / FG map, `basis_dict()`)
- [x] Landing + Netlify path alignment (`/app`, `/design`, `/new-project`, `/deploy-pack`, `/drafting`, `/lift`, `/api/*`, `/collections/*` fallbacks; `/calculator` without slash in Flask)
- [x] Landing offline guard: every live-API catch shows "needs the local Flask server" + static-site banner
- [ ] README.md front-door rewrite — SKIPPED: `README.md`/`readme.md` are the standing-order session-log mirror (same file on case-insensitive FS); session narrative stays there per AGENTS.md order 2
- [x] AGENTS.md: source-of-truth note + position map points at `project_basis.FG_POSITION`
- [x] `design_data.PROJECT.SBC_note` de-contradicted (300 gross line retired)
- [x] `generate_binder_A` M20/M25 mix fixed on the footing schedule + sheet footer
- [x] `design_data.SBC_NET` + binder footing schedules read `project_basis` / project JSON (binder B M20→M25 on footings; slab M20 kept — separate basis)
- [x] STRUDS phase-2: Range-first (id 0x95F) with ALL fallback + PID re-check after assertion Ignore (`ProcessGone`)
- [x] `.std` section snapshot gate: `sections_already_ok()` + `ensure_std_export()` short-circuit phase 2 when B230x450/C230x450 dims already present
- [x] Column-below-Node fallback (id 0x423/1059) wired into `phase2_repair`
- [ ] Live desktop confirmation of phase 2–6 on the strudwin box (phase 2 PASS verified 2026-12-16 via snapshot gate + full attach)
  - Progress evidence 2026-12-18: `.bld` artifacts now exist for jinly0/jinly1
    (86 865 / 87 320 bytes, STRUDWIN magic) and jinly2s (87 320), proving the
    import phase completes on the box; canonical-deck `jinly2.bld` still absent
    — two logged attempts stall at the second 'Building File Open' (see
    `design-projects/rajat-villa/jinalaya/IMPORT_RUNBOOK.md` "Canonical-deck import gap"). Phases 3–6 for
    the Jinalaya building remain to be driven live.
  - 2026-12-19: `design-projects/rajat-villa/jinalaya/jinly_pipeline.py` created — single-command phases
    3–6 driver for jinly2s.bld. Pre-flight (dry-run) passes: 87 320 B, magic OK.
    Run with `--execute` on the live desktop when STRUDS is free.
  - 2026-12-19: `import_jinly.py` hardened for the canonical-deck path (see
    "Canonical-deck import gap" note in IMPORT_RUNBOOK.md): instrumented event
    log, two-stage file-open handling, Correlate-load-cases handled for both
    appearances, idempotent guard if .bld already exists.

---

## CODE-JUNCTION clearing (2026-12-19)

Tree question — **RESOLVED** (see the code-defects entry above): canonical =
`src/struds/` (distribution `struds`); legacy = `struds-design-automation/src/struds/`
(distribution `struds-legacy`). No merge/rename; legacy retained but unused by the
root suite.

CODE-JUNCTION prompt files adjudicated. The seven `Ec *.txt` prompts and
`TRAE_PROMPT_fix_struds_hangs.md` were parallel STRUDS-hardening + Jinalaya
dual-workstream briefs from external tools. Every fix they requested is already
present in the tree (verified 2026-12-19):

| Requested fix | Where it already lives | Status |
| --- | --- | --- |
| Assert dialog handled by **label** (`&Ignore`), never numeric id | `design-projects/rajat-villa/jinalaya/import_jinly.py` L421–445 | applied |
| `MEMBER INCIDENCE` / `INCIDENCES` prefix match | `design-projects/rajat-villa/jinalaya/jinalaya_struds.py` L89 | applied |
| `support_shift()` derived from support joints (no hard-coded `SHIFT_Y`) | `design-projects/rajat-villa/jinalaya/jinalaya_struds.py` L30 | applied |
| `.bld` magic `85 EB D1 3F` checked before import | `design-projects/rajat-villa/jinalaya/jinly_pipeline.py` L45, L74 | applied |
| Bounded phase timeouts / watchdogs (no indefinite waits) | `run_struds_pipeline.py` (launch 45 s, analyse 180 s, design 600 s, export) | applied |
| Review/verdict spine (existing-design assessment) | `design-projects/rajat-villa/jinalaya/review_runner.py`, `review_enrich.py`, `design_review.py` | applied |
| Fresh `.std`/`.bld` writers + round-trip reader | `JINLY/src/jinly/io/{writer_std,reader}.py` | applied |
| Phases 3–6 single-command driver for jinly2s | `design-projects/rajat-villa/jinalaya/jinly_pipeline.py` (+ `IMPORT_RUNBOOK.md`) | applied |

They are therefore **superfluous instruction files and were deleted** (folders kept,
per standing order 1). `JINALAYA-DUAL-WORKSTREAM.txt` is retained — it is the live
canonical prompt (refreshed 2026-12-19).

**Remaining open items are user-only or deferred** (cannot be closed from the repo):
D-03/D-04 STRUDS native export & installed-version record; the live desktop phases
3–6 run on jinly2s; D-10 Netlify deploy confirmation (needs login); the Astro→FastAPI
landing (deferred until the AGENTS.md Flask decision changes).
