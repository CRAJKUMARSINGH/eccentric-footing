# AGENTS.md — RAJAT VILLA RCC footing workflow

Purpose: give any agent a deterministic path for RCC building analysis → footing design → drafting/reporting. The construction issue hold was released 2026-12-11; verify the remaining open inputs before sign-off.

## START HERE — agent quickstart (all agents, read first)

Run the mandated chain on every new run: DECODE shared inputs (prior design
versions optional, never assumed) → DRAFT StrudWin model → RUN/GENERATE →
LIST components not covered by StrudWin → DESIGN those in STAAD → aggregate
multi-folder output → update `project-objective.md`.

```bash
python tools/preflight.py   # readiness: platform, deps, strudwin.exe
make struds                 # dry-run demo of the whole chain — ANY platform
make struds-live            # live GUI run — Windows + STRUDS 2009 ONLY
make struds-list            # LIST: components StrudWin does not cover
make struds-staad           # DESIGN: run the due list through STAAD
make aggregate              # run index over the newest output/runs/<id>
```

A stock Windows box has no `make`. Run the same targets through the checked-in
runner instead — `python tools/run_task.py struds`, `python tools/run_task.py
verify-fast` — which reads `Makefile` so the recipes never drift.

The full procedure — preflight, attestation, elevated launch, resume, staleness
verification, reporting — is `STRUDS-RUNBOOK.md` and is mandatory. `--execute`
fails fast with an actionable message on non-Windows machines and when no run
is open.

## PEB (pre-engineered steel buildings) — companion entrypoint

Steel portal-frame sheds/warehouses/factories are covered by a second,
self-contained engine in `peb/` (not STRUDWIN). One command:

```bash
python -m peb.run --input peb/example_input.json --out out/peb [--dry-run] [--optimize] [--staad-cmd STAAD_CMD]
```

Exit codes: **0** ok · **2** bad input · **3** non-dry-run without STAAD
(`--staad-cmd`/`STAAD_CMD`). Output: `01_input · 02_model/<name>.std ·
03_summary · 04_staad_results · 05_report/results.json · 07_drawings`
(15 SVG sheets + combined PDF + per-sheet DXF + index; `06_optimization/`
with `--optimize`). Loads: IS 875 dead/live/wind + IS 1893 seismic + EOT crane,
17 IS 800 combinations (or ASCE 7/AISC); **screening check only — confirm in
STAAD**. Docs: `docs/PEB_INTEGRATION.md`, `docs/SAMPLE_PORTFOLIO.md`; tests:
`tests/test_peb.py`. Web viewer: `/peb/drawings`; JSON/PDF/DXF exports:
`/api/peb/drawings/<name>[.pdf|.dxf]`.

Export the STAAD input for **all** example projects into one folder:

```bash
python -m peb.staad_inputs [--out staad_input]
```

Writes `staad_input/<name>.std` (15 portfolio samples + `peb/example_input.json`)
plus `staad_input/INDEX.{md,json}`. Exit 0 ok · 2 bad input.

Do NOT treat an import error or a dry-run as a completed design: completion is
judged on verified outputs (fresh `mtime` + a phase receipt under
`output/runs/<run-id>/receipts/`), never on "a button was clicked".

## Design system (mandatory for all UI work)

**Always read `DESIGN.md` before any UI, HTML, CSS, report-preview, calculator page, binder viewer, or landing-page work.**

Match its tokens, typography, spacing, components, and overall technical / plain-text-manual aesthetic.

### Project context (do not ignore)

This repo is a **technical civil / structural engineering tool**:
- RCC eccentric footing design (IS 456)
- STRUDS automation + pipeline
- Calculation binders (PDF A/B), schedules, drawings, DXF
- Web UI for uploading instruction files, running checks, generating binders
- Dense tables, precise numbers, engineering deliverables

It is **not** a consumer SaaS, marketing site, or playful product.

### Design rules for this domain

1. Prefer light / neutral backgrounds (`canvas: #fafafa`) with strong hierarchy and high contrast for tables, schedules, and calculation sheets.
2. Use the single 16 px monospace voice for body, labels, numbers, and table cells — this is intentional and matches engineering manuals.
3. Keep hairline 1 px borders, square (or near-square) corners, dotted rules, and ASCII-style diagrams where useful.
4. Reserve orange (`primary: #f35815`) only for primary actions ("Generate binder", "Run check", "Submit").
5. Use blue (`link: #0b6ec5`) for navigational / secondary links and selected states.
6. Avoid heavy gradients, playful illustrations, neon accents, large display serifs, or marketing-style hero imagery — they clash with professional structural-engineering deliverables.
7. Keep the design system simple so generated PDFs, HTML summaries, and the web UI stay visually consistent.

### How to apply

- Landing / tool pages → follow PlanetScale page rhythm (yellow strip → nav → barred title → sections divided by dotted rules).
- Calculator / form UIs → use the form-panel, text-input, select-input, and button primitives.
- Report / binder previews → treat as dense tables + mono body; prefer `resource-table` / `feature-table` patterns.
- Any new component must be composed from existing tokens in `DESIGN.md`; do not invent new colors or type scales.

Source of design system: https://github.com/VoltAgent/awesome-design-md (PlanetScale entry)
Reference: https://getdesign.md/planetscale/design-md

## Decisions you must read before changing

0002 contact solver · 0003 growth · 0006 API surface · 0005 units · 0004/0008 holds.
Full index: docs/adr/README.md.

## Standing orders (never override)

**Mandatory A–Z design register.** Follow [the project procedure](docs/DESIGN-WORKFLOW.md) at /workflow for fresh design, revision and review plus revision. Preserve the original submission. Declare the component inventory at I, reconcile every family J–T and repeat affected analysis before U. Reopen changed decisions and require independent review before preparing binders.
1. **Keep folders always, even if empty.** Never delete a project folder just because it contains no files. In particular `ATTACHED ASSETS\` and `CODE-JUNCTION\` must always exist. If tidying is needed, delete files inside a folder but leave the folder itself.
2. **Session log sync.** `creat.md` and `docs/ops/SESSION-LOG.md` are mirrors of the live session chat log and must be refreshed at least every 12 minutes with the latest conversation/action state.
3. **The runbook is mandatory.** Every agent, every run: open a run with `python tools/run_state.py open --agent "<name>"` and follow `STRUDS-RUNBOOK.md` end to end. `make runbook` enforces that the file exists and stays complete; `make run-status RUN=<id>` enforces that the run actually progressed. A run reported without green `run-status` is an abandoned attempt, not a result.

4. **Beam shear redesign applies to every project in this repository (standing order, 2026-12-21).** A section or stirrup arrangement that worked on one beam can fail on another beam or project. Use this trial order independently for each affected beam. Never copy a PASS or apply changes to a whole grid.

- For a stirrup spacing warning, try the next larger diameter from 10, 12, 16 mm, then the next higher leg count from 4, 6, 8. Select the appropriate active control and verify the value. Stop once the warning clears. Record any unresolved warning.
- For a maximum shear capacity error on a rectangular beam, keep materials unchanged. Increase widths below 300 mm to 300 mm at the existing depth. Never narrow a wider beam. If the same beam still fails, increase depth by 150 mm, then width by 50 mm, then depth in 100 mm increments. Recheck after each individual change. For a 230 × 450 mm beam the trials are 300 × 450, 300 × 600, 350 × 600, 350 × 700, 350 × 800 mm and so on.
- Respect project geometry and clearance limits. Stop on unsupported sections, uncertain beam identity, conflicting dimensions, exhausted options or unresolved errors. Never use Ignore for shear failure. Record each trial, update the analysis model for changed sections, rerun analysis and verify all relevant checks before sign-off. A cleared dialog alone establishes no design approval.

5. **Standing beam and column revision order for every project.** Follow [RCC member revision standard](docs/RCC-MEMBER-REVISION.md). Column longitudinal steel has a project ceiling of 4.0% or the stricter applicable limit. Check biaxial interaction independently. For rectangular column resizing use the shared width and depth trial order subject to local axes, seismic requirements and project limits. Never transfer a PASS across groups. Record every trial, reanalyse changed sections and require independent review before issue.

## Pipeline hardening docs (gw.txt programme)

Product surface, solver requirements and the stable exit-code table:
[docs/PRODUCT.md](docs/PRODUCT.md). Resumable state machine, invariants I1–I7
and resume rules R1–R6: [docs/PIPELINE_STATE.md](docs/PIPELINE_STATE.md).
Phase-0 probe: `python struds_preflight.py --run-dir <dir> --offline`.
AFR regressions are executable via `tests/test_afr_regressions.py`; CI lanes
in `docs/CI_TRIAGE.md`; release procedure in `docs/RELEASE.md`.

## Workspace layout
- Root: `E:\Rajkumar\eccentric-footing` (git: `github.com/CRAJKUMARSINGH/eccentric-footing`, single branch `main` — `master` retired 2026-12-14)
- **Project data:** `design-projects/rajat-villa/input/` (source files), `design-projects/rajat-villa/output/` (generated deliverables), `design-projects/rajat-villa/jinalaya/` (design-review engine + data). Set `STRUDS_PROJECT=design-projects/rajat-villa/input` or pass `--project` to override.
- **Skeleton (restructured 2026-12-13, project-data split 2026-12-21):**
  - `app_server.py` + root `*.py` LIB modules (`rajat_project`, `pdf_drafting`, `project_intake`, `footing_dxf`, `parse_footings`, `design_data`, `struds_ui`, `lift_design`, `lift_drafting`) — Flask app + shared libraries; run `python app_server.py` → :5000
  - `run_struds_pipeline.py` — STRUDWIN/STAAD desktop automation entry (tests import it; keep at root)
  - `scripts/` — ~50 one-off generators, patchers, probes and .bat helpers (each has a repo-root `sys.path` shim; run from repo root)
  - `struds-design-automation/` — packaged CLI + binder pipeline + web app (`python -m struds.web.app` → :8000); tests: `pytest` in that dir
  - `site/` + `netlify.toml` — static Netlify deploy (auto-struct); `footing_calculator.html`, `structcalc_landing.html`, `new_project.html`, `pdf_drafting.html`, `components.html`, `index.html` are Flask-served pages at root
  - `src/` — React/Vite footing-resultant calculator source; `dist/` its build
  - `design-projects/` — per-project data: `rajat-villa/{input,jinalaya,jinly,output}`; `ATTACHED ASSETS\`, `CODE-JUNCTION\`, `output\`, `docs\`, `fixtures\`, `tests\` — reference, generated output, docs, fixtures, tests
- Building data: `design-projects/rajat-villa/input/`
  - `RAJAT.std` — STAAD coordinates/loads source.
  - `DETAILED FOOTING DESIGN.html` — STRUDS report; **cp1252 encoded** (read with `encoding='windows-1252'`).
  - `RAJATFDR.html` — UTF-8 footing schedule table.
  - `RAJATD.fds`, `RAJATD.cds` — STRUDS binary footing/column design data; classes include `CIndvFootInfoData`, `CFootGroup`, `CColGroup`; not fully parsed.
  - `FOOTING DESIGN\` — generated reports (see status below).
- Root scripts:
  - `parse_footings.py` — extracts key fields from STRUDS HTML.
  - `scripts/generate_footing_design.py` — earlier generator; extracts STRUDS sections to `FOOTING DESIGN`.
  - `scripts/generate_footing_designs.py` — main generator; **centered-column logic** `(L-l)/2`, `(B-b)/2`.
  - `scripts/generate_edge_footing_designs.py` — edge/corner pressure solver + self-weight, compact-pad sizing (elongated-pad defect fixed). Only FG2/FG9 are single concentric pads; the 8 boundary footings are flagged STRAP BEAM. Construction issue released 2026-12-11.
  - `scripts/menu_ids.json` — STRUDS menu IDs if UI automation is needed.
- Reference packages:
  - `FOOTINGS%20---%20RECTANGULAR%20SPREAD%20FOOTING%20ANALYSIS.xls` — rigid rectangular spread footing, pier offsets `Xp/Yp`, biaxial resultant eccentricity, partial contact cases.
  - `FootingBiaxial2.xls` — biaxial isolated footing sheets (load-contour style).
  - `src\calculate.js`, `src\main.jsx`, `src\examples.js` — React footing resultant/contact-pressure logic.
  - `py_RC_Design_pkg\RC_design.py` — Doug Jenkins py_RC Design; `py_UmomBiax` is true strain-compatibility biaxial **column/section** solver; requires pyxll-style `ConcA/Reo/Loads` arrays and axial load. Not a drop-in for footing slab bending (P≈0).

## Verified footing data
Schedule from `RAJATFDR.html` / STRUDS report (P1 = service incl. self-weight, Pu1 = ultimate):
- FG1/FG3: col 0.230×0.300, P1 694.227, Pu1 1019.858, WMx 7.330, WMy 5.814
- FG4/FG5: col 0.380×0.450, P1 1250.567, Pu1 1917.451, WMx 6.611, WMy 35.502
- FG6: col 0.380×0.450, P1 1283.881, Pu1 1984.881, WMx 3.200, WMy 36.533
- FG7: col 0.305×0.525, P1 1283.881, Pu1 1984.881, WMx 3.200, WMy 36.533
- FG8/FG10: col 0.230×0.300, P1 409.442, Pu1 603.863, WMx 3.433, WMy 5.492
- FG9: col 0.230×0.450, P1 1079.369, Pu1 1628.669, WMx 35.684, WMy 0
- FG2 excluded from eccentric set (treated concentric in current outputs).

Geometry: `RAJAT.std` nodes X∈{5.569,9.379,13.189}, Y∈{-9.734,-13.794,-17.854,-21.914}; 10 perimeter columns. STRUDS coords differ (front-left = 5.569,+9.734). **FG→column node/edge-direction map is still not extracted.**

## Design constants currently used
M25/Fe415 (adopted 2026-12-27 — fieldReady-aligned, see `project_basis.json` `concrete_grade`); SBC = 250 kN/m² net (canonical — `design-projects/rajat-villa/input/project_basis.json`, wrapped by `project_basis.py`); cover 0.050 m; min depth 0.150 m; bar dia 10 mm; spacing ≤0.200 m; LF = 1.5 for service moments to ULS; τbd tension 2.24, compression 2.80 N/mm² (M25, IS 456 Cl 26.2.1.1); μ = 0.30.

## Edge/corner footing practice to apply
- Boundary side overhang = cover only. Column-centre eccentricity on constrained side: `e = L/2 − col_dim/2 − cover` (implemented as `OUTER=COV` in the prototype).
- Position map (single source: `project_basis.FG_POSITION`, revised 2026-12-22): FG1/FG3 = corner; FG4/FG5/FG6/FG7/FG8/FG10 = edge-X (left/right boundary — pad crosses the side grid line, column at the pad edge); FG2/FG9 = interior (concentric flat pad, FG9 zero-eccentricity symmetric).
> **Source of truth for numbers and FG roles:** `design-projects/rajat-villa/input/project_basis.json` via `project_basis.py`. Do not hard-code SBC, Df, setback or FG classifications in generators or reports.
- Include footing concrete + soil self-weight in pressure equilibrium; otherwise edge/corner resultants have no stable bearing solution.
- Use rigid-footing biaxial pressure with partial contact (port of `src/calculate.js` or the root `.xls`) for qmax/qmin/contact fraction.
- Constrain plan aspect ratio and projections to constructible/bay/plot limits; if required isolated pad is impractical, recommend combined footing/raft instead of oversized isolated pad.
- Edge/corner punching should use reduced perimeter; current prototype still uses full perimeter (note in reports).

## Current status / limitations
- `FOOTING DESIGN\` contains centered-footing eccentric-load reports (`FG*.html`, `FG*_DESIGN.html`, `ECCENTRIC FOOTING DESIGN.html`, summary/csv). These are **not** plot-boundary-safe edge/corner designs.
- `scripts/generate_edge_footing_designs.py` has the cover-only overhang, the self-weight pressure solver and compact-pad sizing. The earlier elongated-pad defect is fixed (both `size_single_pad` and the strap branch now prefer compact near-square pads, aspect ≤ ~1.1; FG2 is a single concentric flat pad 2200×2200×850). ULS/section checks and the reduced punching perimeter remain incomplete, so do not issue construction drawings from it yet.
- `py_UmomBiax` can improve true biaxial moment capacity, but only after building a dedicated P≈0 footing-section model (rectangular section, bottom mesh both directions) and validating against spColumn/py_RC. It is not a direct footing slab function.

## Revised RAJAT VILLA design basis

- User confirmed 250 kN/m² **net**, 750 mm founding depth, 7,620 × 15,000 mm overall plot, and use of the attached drawing and populated STAAD file.
- `rajat_project.py` verifies the supported grid using `RAJAT_FIXED.std` and drawing RV-SD-01-R1. FG1/FG3 are corners. FG8/FG10 are edge-X (left/right boundary — a rear-row column whose pad crosses the side grid line, column at the pad edge). FG2/FG9 are interior (concentric flat pads; FG9 zero-eccentricity symmetric). FG4/FG5/FG6/FG7 are side edge positions. Earlier classifications in this file describe the legacy workflow.
- RV-SD-01-R1 calculations use 300 kN/m² gross and 1,800 mm founding depth. Its schedules, detail sheets, and PASS marks are historical under the revised design basis.
- The support centerline grid is 7,620 × 12,180 mm. The difference from the overall plot is 0 mm across and 2,820 mm longitudinally (the set-back; the release above assumes a front set-back ≥ 1300 mm for the FG2 pad).
- Construction issue hold **RELEASED 2026-12-11** (`ISSUE_HOLD = False`): the user accepted grid = plot lines, FG2/FG9 as interior concentric pads, and the ~1300 mm FG2 projection past the front grid line (the plot is 2820 mm longer than the grid, so a front set-back fits). Still open before sign-off: confirm the reference level for the 750 mm depth, the controlling load combinations, the biaxial column check, and the strap/combined-footing design for the 8 boundary footings.

## Recommended next-agent workflow
1. Parse `RAJAT.std` + STRUDS footing/column groups to map each FG to column node, plan coords, and boundary edges.
2. Confirm open inputs above with the user.
3. Implement edge/corner geometry: cover-only overhang on boundary side(s), actual position on other sides.
4. Size footings with constrained aspect ratio/projections; check service pressure (correct net/gross SBC) with self-weight and partial contact.
5. ULS checks: actual pressure bending, reduced punching perimeter for edge/corner, one-way shear, bearing, sliding, development.
6. Biaxial section check: use strain-compatibility (py_RC-style) for the footing section or a validated load-contour interaction; benchmark before issuing bars.
7. Generate reports only for footings passing practical constraints; flag combined/raft candidates explicitly.
8. Verification: re-open generated HTML, confirm no FG2 in eccentric set, confirm edge/corner projections show cover-only overhang and unequal inner projections, and confirm all checks are marked OK/FAIL consistently.

## Useful commands
- Read STRUDS HTML safely: `python - <<'PY'
from pathlib import Path
print(Path('design-projects/rajat-villa/input/DETAILED FOOTING DESIGN.html').read_text(encoding='windows-1252')[:1000])
PY`
- Regenerate centered reports (not edge/corner): `python scripts/generate_footing_designs.py`
- Edge/corner generator (compact pads; construction issue released): `python scripts/generate_edge_footing_designs.py`

## struds automation scaffold (applied from 1.txt)
- Grammar: `src/struds/grammar/instruction.lark` — Lark DSL, 40 verbs
- Parser:  `src/struds/parser.py` — `parse()` and `parse_safe()`
- IR:      `src/struds/ir.py` — typed dataclasses + IS 456 validators + `transform(tree)`
- CLI:     `src/struds/cli.py` — `struds parse|check|version`
- DB stub: `src/struds/db/models.py` — SQLite WAL schema
- Fixture: `fixtures/rajat_villa.txt` — RAJAT VILLA in DSL form
- Tests:   `tests/test_parser.py` (run: `python -m pytest tests -v`)
- Install: `install.ps1` (or `pip install -e .`)

Applied from 1.txt: grammar, IR types, CLI, DB stub, fixture, install script.
Not yet applied (later weeks): scipy MILP optimiser, ezdxf drafting, PDF/A-2b binder compiler, digital signatures, full transaction/undo engine.

Interactive UI decision: the app stays **Flask + plain HTML/CSS/JS** (no React/Astro build step). The Astro + Tailwind landing scaffold from 1.txt was built then archived to `struds-design-automation/_archive/web/` — see `_archive/README.md`. Do not revive it.

The struds console (FastAPI, port 8000) has its own static `index.html`. The StructCalc landing page (Flask, port 5000) is plain HTML — intentional for offline single-command start. React 19.1 + Vite 8 runs the footing pressure calculator at `/app/` (built into `dist/`, served by Flask). Three layers, three ports, no cross-dependency.

## Design system (mandatory for all UI work — applied 2026-12-17)

**Always read `DESIGN.md` (repo root) before any UI, HTML, CSS, report-preview, calculator page, binder viewer, or landing-page work.** It is the PlanetScale design system adopted from `CODE-JUNCTION/eccentric-footing-design-patch/` (source: VoltAgent/awesome-design-md).

Domain rules for this repo (technical civil/structural tool — IS 456 footing design, STRUDS pipeline, dense calculation tables, PDF binders):

1. Light neutral canvas `#fafafa`, strong hierarchy, high contrast for tables/schedules/calculation sheets.
2. Single 16 px monospace voice for body, labels, numbers, table cells — intentional engineering-manual feel.
3. Hairline 1 px borders, square corners, dotted rules, ASCII-style diagrams where useful.
4. Orange `#f35815` reserved for primary actions only ("Generate binder", "Run check", "Submit").
5. Blue `#0b6ec5` for navigational/secondary links and selected states; yellow `#fbca00` for announcements.
6. No gradients, playful illustrations, neon accents, or marketing-style hero imagery.
7. Keep it simple so generated PDFs, HTML summaries, and web UI stay visually consistent; compose new components only from existing DESIGN.md tokens.

### Automated design review

Two one-command reviewers enforce the rules above:

- **UI guardrail** — `python -m tools.design_lint --check` (the `design` phase of `tools/verify.py`, and a step in `.github/workflows/verify.yml`). It reads the palette out of `DESIGN.md`, scans the served HTML/CSS surfaces for drift (off-palette/legacy colours, rounded corners, shadows, gradients, non-monospace type) and fails only on **new** drift not listed in `tools/design_baseline.json` (ratchet). Re-capture the baseline with `--update-baseline` as surfaces are migrated; emit the per-branch report with `--report DESIGN-REVIEW.md`.
- **Engineering review** — `python design-projects/rajat-villa/jinalaya/review_runner.py [--version N]`. Runs the offline Jinalaya spine in order (submitted verdict → STRUDS import-loss → deck lint → section compare → enrich) and writes one consolidated `design-projects/rajat-villa/jinalaya/jinly_review.{json,md}` with the rolled-up OK / CONDITIONAL / NOT OK status and action list.
