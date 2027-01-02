# Changelog

## [Unreleased]

### CODE-JUNCTION inbox triage — 2027-01-02 (re-check)

- Re-ran the inbox: nothing newly applied or deleted. `peb-purlins-patch.zip` is already removed (staged); `eccentric-footing-patch-012-combined-v2.zip` still fails `git apply --check` (`app_server.py`, `src/api.js`, `src/main.jsx`, `docs/migration-parity.md` already exists) → left pending. No commit.

### CODE-JUNCTION inbox triage — 2027-01-02 (follow-up sweep)

- **Removed as already applied** (`git rm`, recoverable from git history):
  `peb-purlins-patch.zip` — its whole change set is present in the tree
  (`peb/purlins.py`, `tests/test_purlins.py`, `src/pages/PebPurlins.jsx`,
  `src/pages/{Peb,PebOptimize}.jsx`, `src/{api.js,main.jsx,style.css}`,
  `src/pages/{Home,Shell}.jsx`, `tests/test_peb.py`, and `/api/peb/purlins` +
  `/api/peb/optimize` in `app_server.py`), so `git apply --check` only reports
  "already exists".
- **Left pending (not force-merged):** `eccentric-footing-patch-012-combined-v2.zip`
  — `git apply --check` fails on `app_server.py`, `src/api.js`, `src/main.jsx`,
  `src/pages/Components.jsx` and `docs/migration-parity.md` (already exists).
- **Kept, change set not in the tree (still pending):** `patch-012-residual-gaps.md`,
  `0009-react-cutover-freeze.md`, `OUTPUT-RETENTION.md`, `migration-parity.md`;
  plus protected `patch-010-full-react.md` and non-patch assets `README.md`,
  `ASSESSMENT AFTER PATCH APPLICATION 1512.txt`, `IMG_8740.PNG`, `IMG_8741.PNG`.
- **Applied this run:** none. **Committed:** no.

### CODE-JUNCTION inbox triage — 2027-01-02 (standing order)

- **Applied (was due, clean):** `peb-purlins-patch.zip` → new `peb/purlins.py`,
  `tests/test_purlins.py`, `src/pages/PebPurlins.jsx`; API `GET /api/peb/purlins`.
  Modified `app_server.py`, `src/api.js`, `src/main.jsx`,
  `src/pages/{Home,Peb,PebOptimize,Shell}.jsx`, `src/style.css`, `tests/test_peb.py`.
  `git apply --check` = 0; `py_compile` clean.
- **Removed as applied/redundant** (`git rm`, recoverable from git history):
  `patch-001-readme-solver-hardening.md`, `patch-002-accurate.md`,
  `patch-003-delegation-and-proofs.md`, `patch-004-round3-fixes.md`,
  `patch-005-gate-and-proofs.md`, `patch-006-consolidated.md`,
  `patch-007-path-to-a.md`, `patch-008-production-seam.md`, `patch-009-react-vite.md`,
  `patch-011-honest-solver-state.md`, `patch-011-honest-solver-state.patch`,
  `grok.txt`, `ENTERPRISE GRADE.txt`. (Patch 005/006 verified applied empirically:
  `tests/test_delegation.py` + `run_tests.py` wiring + `rsp.run_phase` routing present.)
- **Left pending (not force-merged):** `eccentric-footing-patch-012-combined-v2.zip`
  — ~80% already present uncommitted in the tree; conflicts on 9 files (5 already
  present + 4 overlapping the purlins patch). `patch-012-residual-gaps.md` stays.
- **Kept (in-flight, uncommitted-modified):** `patch-010-full-react.md`.
- **Dangling live pointers reworded:** `patch-012-residual-gaps.md`,
  `ASSESSMENT AFTER PATCH APPLICATION 1512.txt`. Historical logs left intact.

### Changed

- **Footing anomaly resolution (agent-adopted basis).** `project_basis.json`
  now canonically records `concrete_grade: M25`, SBC 250 kPa **net**,
  founding depth 750 mm below assumed existing ground level, the SLS/ULS
  load-combination set, and the footing scheme (interior isolated pad /
  boundary strap beam). `AGENTS.md` constants updated M20→M25 with
  τbd 2.24/2.80. `docs/FINDINGS.md` F-02/F-04 resolved, F-03 resolved for
  offline scope; `docs/LESSONS-LEARNED.md` open-items list updated.

### Added

- **Patch 012 — the residual gaps from the patch-011 §9 list.** One solver
  resolver (`tools.preflight.find_struds_exe/find_design_exe` delegate to
  `struds_preflight.resolve_exe`, §9.3); STAAD readiness folded into the single
  solver verdict (`solver_status.staad_availability`, surfaced by `/api/solver`
  and `/staad`, §9.4); the dashboard reads the contract lane's
  `pipeline_state.json` instead of run-log words (`state_source: run_state`,
  §9.5); the offline driver moved to `struds_fake_driver.py` so `select_driver`
  no longer imports from `tests/` (§9.6); `tools/lane_entry.py` anchors to
  `ECC_REPO_ROOT` and gains `--resume RUN_DIR` (§9.7, §9.8); identified
  test-data noise no longer rewrites tracked project files (§9.2);
  `output/` retention rule (`docs/OUTPUT-RETENTION.md`, §9.9); the React
  cutover is frozen at the foundation (ADR 0009, `docs/migration-parity.md`,
  §9.10). Tests: `tests/test_patch012_gaps.py`.

- **Patch 011 — the honest solver state.** `solver_status.py` gives one
  verdict (READY / BUSY / UNPINNED / UNAVAILABLE) to `/api/solver`, the
  automation dashboard and `tools/lane_entry.py`. The desktop session lock is
  exclusive and heart-beaten; a refused run always leaves a typed receipt;
  recognised STRUDS dialogs no longer abort the delegated lane as
  `DIALOG_HANG`; `--execute` on the fake lane needs `--simulate`; the
  `test-struds` phase selects `-m struds`; `tools/gate_repo` gains R23
  (no case-colliding tracked paths). Tests:
  `tests/test_patch011_solver_state.py`.

- **gw.txt hardening patch set.** Phase-0 solver probe
  (`struds_preflight.py`, exit codes 10–22, atomic receipts, solver pinning
  via `solver_pins.json`/`tools/pin_solver.py`), resumable pipeline state
  machine (`pipeline_state.py` + `pipeline.py` + `pipeline_phases.py`,
  invariants I1–I7, resume rules R1–R6 → exit 17), canonical intake hashing
  (`intake_hash.py`), real-driver adapter (`struds_driver.py`, phase hooks
  marked ADAPT), executable AFR regressions (`tests/fakes/`,
  `tests/test_afr_regressions.py`, machine table in
  `AUTOMATION_FAILURE_REGISTER.md`, `tools/afr_migrate.py`/`afr_new.py`),
  receipt summaries (`tools/receipt_summary.py`), release tooling
  (`tools/release_gate.py`, `tools/bump_version.py`, `VERSION`,
  `docs/RELEASE.md`), doc-contract guard (`tests/test_doc_contract.py`),
  docs (`docs/PRODUCT.md`, `docs/PIPELINE_STATE.md`, `docs/CI_TRIAGE.md`,
  `docs/AFR_TEMPLATE.md`), CI lanes (`offline.yml`, `live.yml`,
  `release.yml`), pytest `offline`/`live` markers.

### Changed

- **Week-3 parallel-calculator demotion.** `src/struds/components/two_column.py`
  moved to `_quarantine/` (delete at v1.1); its service screens
  (`combined_footing_screen`, `strap_footing_screen`) left the component
  `REGISTRY`, and `components.html` now routes the strap banner to the full
  `strap_footing` designer. The teaching copy lives at
  `tests/oracles/two_column.py`.
- **P3 oracle/gate leftovers.** New `tools/gate_pragma.py` (R24: every
  `# pragma: no cover` carries a reason) wired into `tools/verify.py`;
  `tests/test_oracle_differential.py` compares the quarantined oracle against
  `struds.components.contact` on a deterministic uniaxial grid;
  `tests/test_props_biaxial_pinned.py` pins the biaxial kern corner (marked
  `pinned`, excluded from the default run, run by CI `-m pinned`);
  `docs/audit/oracle_divergence.md` is now the divergence register.
- **P0 solver-unavailable gate.** `tools/preflight.py` rejects missing/0-byte
  executables and resolves `design.exe`; `run_struds_pipeline.py --execute`
  fails fast with a `PREFLIGHT_FAILED` receipt in `output/pipeline_state.json`.
- **STRUDS session/replay.** `src/struds/struds/session.py` + `record.py`,
  `tools/gate_session.py`, `tools/gate_session_matrix.py` and
  `tools/struds_replay.py` with tests; pipeline receipt/dry-run/`--resume-from`
  wiring and `.github/workflows/pipeline-replay.yml` mock CI.
- **PEB/P6/P7 hardening.** `tools/baseline.py`, `tools/gate_peb.py`,
  `tools/gate_mutation.py`, `tools/release.py`,
  `tools/design_envelope_run.py`, generated `peb/sections.py`/`peb/anchors.py`
  from CSV with provenance, `docs/audit/` pack (baseline, api snapshot,
  AUDIT-PACK, REVIEW-CHECKLIST, mutation.md), `docs/notes/1.0.0.md`.

### Fixed

- **`tools/_envelope.py` helper prefix.** The envelope emitter moved from
  `tools/envelope.py` to `tools/_envelope.py` (R09: non-CLI helpers are
  underscore-prefixed); `design_envelope_run.py` import updated.



- **Single design basis.** `project_basis.py` wraps
  `design-projects/rajat-villa/input/project_basis.json` — the sole source of truth for SBC
  (250 kN/m² net) and Df — plus the canonical FG position map.
  Generators, landing cards, binder scripts and AGENTS.md all read from it.
  Legacy 300 kN/m² gross basis strings retired.
- **Landing / Netlify path alignment.** `netlify.toml` now redirects `/app`,
  `/design`, `/new-project`, `/deploy-pack`, `/drafting`, `/lift` and soft
  `/api/*` + `/collections/*` fallbacks — no more hard 404s on the static site.
  Flask also serves `/calculator` (no-slash) and `/lift` as first-class routes.
- **Offline honesty on the landing page.** Every live-API catch block shows a
  clear "needs the local Flask server" message instead of raw `Failed to fetch`.
- **Binder grade consistency.** `generate_binder_A`/`B` footing-schedule pages
  and sheet footers corrected M20 → M25 (slab stays M20 — its own basis).
- **STRUDS phase-2 attach.** Range button (id 0x95F) preferred over ALL;
  Column-below-Node (id 0x423) added as a column-only fallback.
  `handle_assertions` re-checks the PID after every Ignore click.
- **Phase-2 snapshot gate.** `sections_already_ok()` reads the current `.std`
  without touching the STRUDS GUI; if B230x450 and C230x450 are already
  attached, phase 2 short-circuits with a confirmed report and exits cleanly.
  `ensure_std_export()` forces a fresh `.std` export when the file is missing
  or older than the `.bld`.
- **RCC design mode (design.exe) hardening.** strudwin.exe hands the session
  to design.exe and may exit, so phases 4/5 now locate the 'Mode-RCC design'
  window by design.exe PID (`find_rcc_window`/`rcc_window`) instead of
  strudwin parentage. `answer_design_dialog()` answers the design.exe modal
  chain — Excel ODBC error-126 warning (verified dismissal via
  SendMessageTimeout/mouse fallback, since posted BM_CLICK is ignored),
  'design files already exist' overwrite confirm (Yes), 'Select Load
  Combination' (first combo + OK), per-division 'Stirrup Detailing' reviews
  (Dia 10 / leg 4 then OK — bare OK just re-validates), 'not sufficient'
  notices and MFC debug asserts (Ignore). Phase 6 saves via design.exe
  File>Save and returns through Mode>Prepro when strudwin.exe is absent.

### Added

- `AUTOMATION_FAILURE_REGISTER.md` — persistent register of every observed
  STRUDS automation failure (AFR-01..AFR-09) with triggering operation, dialog
  evidence, root cause, corrective change and guarding regression test, plus an
  open-items table. Applies `CODE-JUNCTION/Ec chat.txt` Stage 1 / §3.
- `automation.html` + `automation_state.py` + `GET /automation`,
  `GET /api/automation/state`, `GET /api/automation/diagnostics` — read-only
  STRUDS execution dashboard (Ec chat.txt §J): execution-stage indicator (six
  states + IDLE, §B3 stage pipeline), live log, error/recovery panel and
  deliverables/revision browser. `automation_state.snapshot()` derives status
  from `output/pipeline_run.jsonl` and never drives the desktop.
- `project_basis.py` — canonical constants + `FG_POSITION` + `basis_dict()` +
  `is_boundary()` + `is_interior()` + `basis_line()`.
- `GET /api/basis` — JSON feed for the four landing basis cards.
- `GET /api/struds/sections` — desktop-free section inventory from RAJAT.std.
- `GET /lift`, `GET /lift/` — lift page route in Flask.
- `struds/units/` — `Qty` dimensional safety wrapper + `boundary.py` helpers
  (PATCH-W01 from Txt.txt).
- `struds/codes/tables.py` — grade-aware IS 456 Table 19/20; M25 tail corrected
  0.86→0.92 at pt=3.00 (PATCH-W02).
- `struds/errors.py` — typed `StrudsError` hierarchy: `InputError`,
  `CodeViolation`, `GeometryError`, `InteropError` (PATCH-W04).
- `ds/` — 21-sheet openpyxl generator (from GENERATE SHEETS 28.txt).

### Fixed

- `strap_footing.py` `_bars`: n now starts from steel demand; spacing limits
  adjust upward only; provided area is never below Ast_mm2 (PATCH-W03).
- `strap_footing.py` `design_single_pad`: `q_max` always assigned even when
  resultant is at or beyond the pad edge — no more `KeyError` (PATCH-W04).
- `strap_footing.py` `_tau_c`: accepts `fck` grade parameter; delegates to
  corrected multi-grade table (PATCH-W02).
- **Eccentric-footing drafting path rot.** `scripts/generate_edge_footing_designs.py`
  wrote its deliverables to `design-projects/rajat-villa/input/FOOTING DESIGN`,
  but the drafting-coverage gate, `app_server.py`, `Rajat/src/rjly/io/reader.py`
  and the deliverable baseline all resolve to the canonical
  `design-projects/rajat-villa/output/FOOTING DESIGN`. `OUT_DIR` now uses
  `tools.project_paths.project_output_dir()`, so the A4 `FG*_SHEET.{dxf,pdf}`
  set lands where `python -m tools.drafting_coverage` expects it (gate back to
  green; the Plan + Section X-X + Section Y-Y + Elevation single-A4 sheets are
  produced by `footing_sheet.py` under the 15 mm margin contract).
- **`src/struds/errors.py` `CodeViolation` accepts the documented `field=`
  keyword.** Its second positional argument was named `detail_or_field`, so
  every canonical-style call — `strap.py`, `liftwell.py` and
  `eccentric_footing.py`'s convergence raises — failed with `TypeError`,
  reddening seven `gate-footing` checks. Canonical style is now selected when
  `field=` or `result=` is supplied; the packaged
  `CodeViolation(clause, detail)` style is unchanged. Covered by
  `tests/test_txt_patches.py`.
- **Lint and prose back to green.** `tools/test_peb_drawings.py` dropped a
  redundant UTF-8 coding line (ruff UP009) and `readme.md`'s stray bare-LF
  lines were normalised to the file's CRLF convention, so the `lint` and
  `prose` phases pass.
- **Legacy generator paths normalised.** `scripts/generate_footing_designs.py`,
  `scripts/generate_pdf_binder.py` and `scripts/_binder_spotcheck.py` now
  resolve their output through `tools.project_paths.project_output_dir()`
  instead of the pre-migration `input/FOOTING DESIGN`, so no stray deliverables
  land under `input/`.

### Fixed

- **Pinned depth is judged against the span/6 floor.** The 0.1.1 check compared
  against moment demand, so a merely doubly reinforced beam was reported as a
  shallow pinned one. `STRAP_PINNED_DEPTH_RATIO` separates the two.
- **Bar fit outranks shear.** `tau_c` is read from the steel, so a section
  whose bars cannot be placed has no shear capacity to report; verdict order
  is depth, lever, pinned depth, bar fit, shear.
- **The rear pad is sized for anchorage.** It starts at the top-bar
  `Ld + 8φ` rather than at the front pad's size; growth is then for hold-down
  only.
- **`_beam_depth` keeps the cover fraction inside the lever limit**
  (`LEVER_MAX`), so a searched beam is never born already past it.
- **`beam_width_mm` pins the cap, not just the seed.** It previously set the
  starting width only, so the section could still grow past the stated value.

### Added

- **Shear goes to stirrups, not to width.** `tc` is concrete alone; the excess
  goes into 2-leg T8 at a Cl 40.4 spacing, floored by the Cl 26.5.1.6 minimum
  and capped at `0.75d` / 300 mm. `tau_c,max` is the only remaining section
  failure, so the search no longer widens a beam until concrete alone carries
  the shear — which produced 1.5 m wide beams that could not develop their top
  bars.
- `beam["sv_mm"]`, `asv_mm2`, `vs_kN`, `stirrup_ok` and `sv_practical_ok`
  added; `sv_practical_ok` flags a legal-but-cramped 50 mm spacing — reported,
  not enforced.
- `tests/test_strap_gates.py` is now a pytest wrapper over the 121-gate
  `tools/gate_footing.py` harness (G120/G121 added; G85/G86 moved to the
  beam-face formula; G113 skips — no fixture reaches `beam_transverse` ahead
  of `front_pad`). Harness fixtures retuned where the new verdicts changed
  the reachable outcomes (G74/G88 uplift via capped rear, G95 via load,
  G99/G100 caps, G105 `_overloaded`, G107/G119 tolerances, G117 edge
  position).
- **`src/struds/api/` public design API.** Thin re-export package over the
  typed footing façade in `eccentric_footing.py` (`design`, `check`,
  `bearing_pressure`, `DesignRequest`, `DesignResult`, `API_VERSION = 1`).
  Gives callers a stable `struds.api` import path without duplicating engine
  logic.
- **RAJAT footing golden fixtures.** `tests/golden/footing/rajat_fg*.json`
  lock FG1/FG3, FG2, FG4/FG5, FG6, FG7, FG8/FG10 and FG9 geometry, pressure
  and contact status; boundary edge pads assert `CodeViolation`. Driven by
  `tests/test_golden_footing.py` through `struds.api`.
- **PEB sample golden fixtures.** `tests/test_peb_golden.py` locks schema,
  STAAD deck contract, hold register and optimizer screening results for all
  15 `peb/samples/` inputs (dry-run, no STAAD licence required).
- **Design Envelope.** `docs/templates/DESIGN_ENVELOPE.md`,
  `reports/envelope.py`, `reports/envelope_html.py` and
  `scripts/run_peb_footing_envelope.py` produce a unified PEB + footing
  markdown/HTML envelope with pad schedule, open holds and sign-off block.
- **Repository scaffolding.** `LICENSE` (MIT + engineering-deliverable
  notice), `standards_map.md`, `CONTRIBUTING.md`, `.github/CODEOWNERS` and
  `tests/core/test_units.py` for the existing `struds.units.qty` system.
- **CI / local gate.** `.github/workflows/footing-peb-golden.yml` and
  `make gate-footing-peb` run the RAJAT + PEB goldens and envelope smoke on
  every push/PR.

Release notes: [docs/notes/0.1.2.md](docs/notes/0.1.2.md)

## [Unreleased] — 2026-12-24 CODE-JUNCTION patch

### Added

- **`footing_sheet_a4p.py`** — A4 portrait eccentric footing sheet module
  (CODE-JUNCTION patch, 2026-12-24). Writes one 210 × 297 mm page per footing:
  PLAN + SECTION X-X at the largest standard scale (1:10…1:200) that fits, 20 mm
  border on every edge. DXF layers BORDER / PLAN / SECTION / DIMS / REBAR / TEXT /
  TITLE; one DXF per footing plus a combined DXF (sheets side by side, 1 unit = 1 mm).
  PDF via reportlab. Run: `python -m footing_sheet_a4p --out out/footing_a4p` or
  `make footing-a4p`. All 8 contract tests pass. Indicative only — not for construction.
- **`docs/FOOTING_A4_PORTRAIT.md`** — usage and limits documentation for the new module.
- **`tests/test_footing_sheet_a4p.py`** — 8 contract tests covering page size, border
  exactness, DXF layer set, scale selection, title-block content, border-violation
  rejection, unfittable record rejection, and infeasible-stub skipping.
- **`make footing-a4p`** target in root `Makefile`.

### Changed

- **FG8/FG10 position reclassified `edge_x`** in `footing_drafting.py` `FG_POSITION`,
  `project_basis.py` `FG_POSITION`, and `scripts/generate_edge_footing_designs.py`
  `FOOTINGS`. Both were `corner`; revised to `edge_x` (side left/right boundary — pad
  crosses the grid line, column sits at the pad edge). HTML summary text updated.
  Canonical per AGENTS.md revised 2026-12-22.
- **Strap candidate fix** in `generate_edge_footing_designs.py` `_generate_reports`:
  `_ef.design()` now passes actual `WMx`/`WMy` moments (was `0, 0`), so
  `needs_strap()` correctly detects eccentric plain pads.
- **`OUT_DIR` moved to canonical `output/`**: generator resolves through
  `tools.project_paths.project_output_dir()` instead of hard-coding `input/FOOTING DESIGN`.
- **`footing_sheet.py` tmp-file cleanup**: `write_footing_sheet` now wraps DXF/PDF write
  in `try/except BaseException` and unlinks the `.tmpwrite` on failure.
- **`eccentric_sheets.py` project title**: `project` field changed from filesystem path to
  `"RAJAT-VILLA"` so the packaged `footing_views.validate()` (1–24 printable ASCII) accepts it.

## [0.1.1] - 2026-12-15

### Added

- Added `tools/site.py` — Netlify publish-tree checker: broken refs, clean
  URLs, redirects, configured entry points, deploy-doc declaration drift, and
  `--orphans` reachability.
- Added `tools/docs.py` — markdown link/anchor checker over `docs/` and
  `docs/notes/`.
- Added `tools/gen_codes.py` + `docs/codes.md` — generated finding-code table
  from the `struds.codes` catalogue.
- Added `tools/release.py` + `make release` / `make release-check` — mechanical
  version bump, changelog rewrite, verify, commit and tag.
- Added `struds.codes` catalogue (`Sev`, `Code`, `ALL`, `BY_ID`),
  `Finding.meta` / `tagged()` / `is_()` / `from_code()`, and `struds.messages`
  wording leaf.
- Added docs-linting subsystem: `tools/prose.py`, `tools/prosefix.py`,
  `tools/_scope.py`, `tools/_mask.py`, `tools/_prose.py`, `docs/STYLE.md`.
- Added `tools/bootstrap.py` + `make bootstrap` / `make rebootstrap` —
  cross-platform venv creation that installs through the venv interpreter.
- Added `tools/help.py` — `make help` is the default target and lists every
  target with its `##` description, exiting 1 on an undescribed target.
- Added `tools/clean.py` — `make distclean` without `rm`; `--dry-run` and
  `--venv` variants (`distclean-dry`, `distclean-all`).
- Added `tools/changelog.py check` — structural CHANGELOG validation (one
  Unreleased, dated semver releases, notes files, tags, stale entries) wired
  in as a verify phase.
- Added `tools/std_sections.py` — desktop-free STAAD `.std` section readers
  (shape, snapshot, discover, advanced, digest) used by the pipeline gates.
- Added `tools/gate_repo.py` — nineteen repository invariants (R01–R19).
- Added `.github/workflows/verify.yml` + `packaged.yml`; packaged distribution
  renamed to `struds-legacy`; `__layer__` markers on both `struds` packages.
- Added `tests/test_strap_gates.py` — behaviour gates for
  `struds.components.strap`.

### Fixed

- **Beam shear is the couple, not the column load.** `vu` was `g * P_kN`, the
  whole factored column load, although the column bears straight onto the front
  pad. It is now `mu_beam / (0.7 * span_m)`, the couple reaction the beam
  actually spans. This was the single largest defect: shear failed at every
  realistic load and, because it is checked before the shape verdicts, it masked
  `beam_depth`, `beam_flexure`, `rear_uplift` and `front_pad` on nearly every
  call.
- **Rear uplift now raises.** `rear_uplift` returned a result dict like every
  other verdict, so a caller could not tell a plot finding from a feasible
  strap. It now raises `CodeViolation` with the last attempt in `.result`.
- **Top steel is the couple layer.** `ast_bottom` was `max(asc, min_steel,
  ast_top / 3)`, which on a lightly loaded strap made the two layers equal.
  The bottom layer is now held at its floor and the top kept at least 25 % above
  it, and `tv`/`tc` are re-read at the final `Ast`.
- **`beam_width_mm` is used.** It was validated and then ignored; the seed was
  always `column + 100`. An explicit width now pins the section so
  `beam_width` / `beam_transverse` can report against it.
- **Pinned depth gets its own verdict.** An explicit `beam_depth_mm` shallower
  than the moment needs now reports `beam_depth` after the lever check, instead
  of silently passing as a heavily doubly reinforced section.
- **`needs_strap` judges failed pads.** An infeasible pad returned `False`
  before its overhang was read, so the pad the strap exists to rescue was the
  one pad never offered the strap. Shape is now judged from geometry whenever
  geometry exists.
- Dead `fixed_width = seed_from_explicit = fixed_width_mm = ...` line removed.

### Changed

- Changed `Sev` to live in `struds.codes`, re-exported from `struds.checks`;
  severities gained `NOTE` and explicit `rank`.
- Changed `tools/verify.py` to run lint, docs, codes-doc, docs-links, prose,
  repo, changelog, test, packaged-test and gate phases, reporting every
  failure; `--phase`/`--all`/`--list` selection, phase announcements on
  stderr, and exit 2 for preflight failures.
- Changed `tools/release.py`: `--notes` (default `docs/notes/<version>.md`),
  changelog guard, `gh` CI guard with `--no-ci`, annotated tag from the notes
  file.
- `avail_anchor_mm` stays measured from the beam face; the centroid figure is
  added alongside as `avail_anchor_centroid_mm`.

Release notes: [docs/notes/0.1.1.md](docs/notes/0.1.1.md)
- **CODE-JUNCTION patch application (smallest to largest).** Gens.txt / FREEAI.txt / grok.txt / `26 week.txt` were staged artifact-by-artifact (`scratch/extract_artifacts.py`), triaged against the landed tree, and applied in size order with repo-native adaptations. Superseded or standing-order-conflicting items (root-layout restructuring, `struds.components.footing_api` duplicate surface, `src/struds/struds/` relocation) were skipped on purpose and recorded.
- **Public API discipline.** `struds.api.API_VERSION` is now a `(1, 0)` pair; `struds.api.from_qty(...)` is the only `Qty` boundary (field-declared unit conversion, `UnitError` on clashes); `tools/gate_api.py` snapshots the effective exported surface to `docs/audit/api_snapshot.json` and diffs it against the merge-base with minor/major classification; `tools/gen_api_doc.py` regenerates `docs/API.md` from the live surface; `tests/test_api_parity.py` proves the API returns the engine's exact numbers.
- **Units boundary gate.** `tools/gate_units.py` enforces U1-U5 (unit suffixes, `Qty` only at `struds.api.types`, no bare-float returns) with a reason-bearing allowlist in `gate_units.toml`.
- **Golden fixture programme.** FG3/FG5/FG10 twin rows complete the FG1-FG10 footing register; `_schema.md` documents the fixture contract; `tools/seed_goldens.py`, `tools/golden_audit.py`, `tools/golden_diff.py` regenerate and audit expected blocks; `tools/gate_golden.py` fails on schema/group/status violations; sensitivity and contact-status-matrix tests (`_status_matrix.json`, `docs/audit/STATUS-MATRIX.md`) keep the goldens biting.
- **Property suite with cited tolerances.** `tests/test_props_{contact,kern,eccentricity,punching,biaxial}.py` pin pressure/contact/kern/shear-verdict behaviour, every `pytest.approx` citing a `docs/TOLERANCE.md` section, enforced by `tools/gate_tolerance.py`.
- **Oracles and quarantine.** `tests/oracles/` holds engine-independent closed-form oracles (strap-detect classification, two-column statics) with the differential `tests/test_oracles.py`; `_quarantine/README.md` frames demotion policy; gate rules R20 (quarantine never imported) and R21 (oracles import nothing from `struds`) enforce both.
- **PEB foundation bridge.** `peb/foundation.py` maps PEB support envelopes (STAAD `.ANL` when present, portal estimate otherwise) to `struds.api` footing requests and designs each pad, returning CodeViolation rows instead of silent passes; `tests/test_peb_foundation_bridge.py` locks the estimate path and reaction-table shaping.
- **Docs contract set.** `docs/adr/0001-0008` plus `TEMPLATE.md`/`README.md` (partial-contact ADR renumbered to 0002), `docs/audit/*` policy pages, `docs/{API,HOLDS,RUN-RECEIPT,TOLERANCE,TRACE-FORMAT,UNITS}.md`, `docs/ops/{GOLDEN-DRIFT,PLAN,RUNBOOK}.md`, `docs/examples/free2_reference.md`, `docs/design/SCOPE.md` landed from the patch exports with export mojibake repaired.
- **CI and review surfaces.** `.github/workflows/golden.yml` runs the golden gates/audit/diff on every push and PR; PR template requires a Golden-impact section (`tools/golden_pr_guard.py`), labels file and design-change issue template added; CODEOWNERS routes golden/audit/ADR paths; Makefile and `tools/verify.py` gained `gate-api`, `gate-units`, `gate-golden`, `gate-tolerance`, `seed-goldens`, `golden-audit`, `golden-diff` targets/phases.
- **Fixed validator field naming.** `src/struds/components/eccentric_footing.py` validation raises name the offending parameter again (`gamma_concrete`, `bar_dia`, `fck`, ...) instead of interpolating the `dataclasses.field` callable after the typed-facade import consolidation; `tests/test_basis_and_bounds.py` bounds rows are green once more.
- **Instruction checker fails closed (patch md A1/A4/A9).** `app_server.py` `/parse` now runs the full semantic pass (`struds.parser.validate`, which already carries duplicate-mark, unknown-support and code checks) and returns `ok:false` with HTTP 503 when the grammar stack is unavailable instead of answering `ok:true` with "parse skipped"; `src/struds/cli.py` `check` uses the same validator; new `tests/test_checker_fail_closed.py` pins nonsense rejection, unknown-support rejection, duplicate-mark rejection, valid-line acceptance, folder-escape-proof building names and the calculator redirect contract.
- **Web app safety and solver visibility (patch md A4).** New-building names are validated (`[A-Za-z0-9][A-Za-z0-9 _.-]{0,59}`) before any output path is built; `/calculator` redirects to `/app/` while `/calculator/` serves the React build; new read-only `GET /api/solver` surfaces `tools.preflight.report()` (`status`, `reasons`, `struds_exe`) so automation readiness is checkable before a live phase.
- **Level parsing and slab honesty (patch md A2/A3).** `struds.ir.level()` pads fractional digits so `-1.8` reads as 1800 mm against the 1-3 decimal LEVEL token; a slab without `type=` sets a `type_assumed` flag and validation emits `W_SLAB_TYPE` instead of silently assuming two-way action.
- **Shear-wall schedule key fixed (patch md A6).** `shear_wall_design.py` reads the component's actual `shear_stress_tv` check key, so a rejected wall design reports its shear verdict instead of raising `KeyError`.
- **Portable desktop-adjacent tests (patch md A10/A11).** The three win32-coupled dialog tests in `tests/test_struds_ui_hardening.py` carry a `needs_win32` skip tied to `struds_ui.win32gui`; the construction-hold gate test in `tests/test_workflow.py` monkeypatches `platform.system` and `tools.preflight.missing_modules` so the gate is exercised on any OS.
- **Install surface per the patch (patch md A8).** `pyproject.toml` gains pinned `drawing` extras (matplotlib/pymupdf/numpy/scipy/ezdxf), `console` extras for the FastAPI layer, `hypothesis` + `httpx` in `dev`, `psutil` under Windows `desktop`, a `ci` extra that composes `dev,collections,drawing,console`, and per-file lint ignores for the three one-off helper scripts.
- **One README path (patch md Part B, reconciled).** The stale on-disk lowercase `readme.md` duplicate is removed; `README.md` is the single tracked path, the prose scope already points at it, and the live session mirror remains `creat.md` plus `docs/ops/SESSION-LOG.md` per the current standing order.

- **PEB drawing catalogue landed (Vendra input applied, then retired).** `peb/drawing_catalog.py` is the single sheet registry (18 renderable entries; 13 proposed-but-undrawn slugs listed as `PENDING`, never selectable); `peb/drawings.py` renders the resolved selection and computes every `Sheet NN of MM` title from that set, so a new sheet can no longer leave stale counts. Core set gains sheet 16 `foundation_layout` (setting-out plan with F marks; dashed "not designed" pads when the footing bridge cannot design) and sheet 17 `footing_detail` (plan + section with bearing/shear/steel verdicts, governing-node default), plus the `sheet_register` core sheet. Selection grammar `core|all|slugs|group:…|-slug` is wired through `peb.run --drawings`, `write_exports/write_run_drawings(selection=…)`, the drawing receipt merge and `GET /api/peb/drawings/<name>?selection=`; `tools/gate_drawings.py` (canvas bounds, no literal newlines, screening notice, 140-char text ceiling) runs as the `gate-drawings` verify phase, and gate_repo rule R24 keeps the catalogue honest. Canvas overruns fixed in `portal_elevation` (column-thickness caps) and `foundation_pedestal` (fitted mm->px scale); over-long notes clamped. Verified: gate_drawings OK, gate_repo 24/24, `tests/test_peb*.py` green, full-catalogue tool test passes all 16 projects with the Flask API round-trip, `ruff check src/struds tools` clean, `peb.run --drawings all` dry-run green.
- **Calculator route corrected.** `/calculator/` is registered once and serves `footing_calculator.html` (the page carrying the `brief-import` panel the landing page links to); the earlier duplicate registration resolved to the React build and broke both the landing link target and the duplicate-route invariant.
