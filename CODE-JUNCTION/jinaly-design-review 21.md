# Jinaly — Automated Project Design Review

Recurring design-review run · generated 2026-12-19
Repo: `github.com/CRAJKUMARSINGH/eccentric-footing` (`ecc*`, branch `main`, HEAD `4bb76ef`)
Catalog reference: `github.com/VoltAgent/awesome-design-md` (134 DESIGN.md entries)

> Cycle delta: the UI design-system migration **completed this cycle** — `design_lint`
> is now **CLEAN** (was `BASELINED` with 73 items). Engineering review is unchanged (`NOT OK`).

---

## 1. Scope & method

Both reviewers defined in [AGENTS.md](file:///workspace/ecc-current/AGENTS.md) were run against a fresh clone of `main`:

| Step | Command | Result |
|------|---------|--------|
| UI design-system guardrail | `python tools/design_lint.py --check` | exit 0 |
| UI review | `python tools/design_lint.py --json` | **CLEAN** — 13 surfaces, 0 violations |
| Engineering review spine | `python design-projects/rajat-villa/jinalaya/review_runner.py` | `NOT OK` (verdict NOT OK, deck lint PASS) |
| Review decision object | `python design-projects/rajat-villa/jinalaya/review_design.py review` | `design_ok=false`, `NOT OK` |

No repo files were edited; the only writes were the reviewers' own artefacts.

---

## 2. Review status

### 2a. UI design-system compliance — **CLEAN** (migration complete)

Source of truth [DESIGN.md](file:///workspace/ecc-current/DESIGN.md) is a verbatim copy of the catalog's
PlanetScale entry (18 colours, 2 px corner token).

```
status: CLEAN   palette_size: 18   max_radius_px: 2.0
scanned: 13   violations: 0   baselined: 0   regressions: 0
baseline design_baseline.json: total 0 (emptied)
```

- The ratchet burned all the way down: **73 → 0** violations across every served surface.
- Independently verified: a repo-wide scan of the HTML/CSS surfaces finds **no** legacy/off-palette
  colour left. E.g. the previously-messiest [RAJAT_VILLA_LIFT_SKETCH.html](file:///workspace/ecc-current/RAJAT%20VILLA/LIFT%20DESIGN/RAJAT_VILLA_LIFT_SKETCH.html)
  and [structcalc_landing.html](file:///workspace/ecc-current/structcalc_landing.html) now emit only
  DESIGN.md tokens (`#fafafa` canvas, `#414141` ink, `#f35815` primary, `#0b6ec5` link, `#c1c1c1` hairline …).
- One **new** surface entered scope this cycle — [automation.html](file:///workspace/ecc-current/automation.html) — and is clean (13 targets, was 12).

All 13 targets OK: `index.html`, `components.html`, `new_project.html`, `pdf_drafting.html`,
`deploy_pack.html`, `footing_calculator.html`, `structcalc_landing.html`, `automation.html`,
`site/index.html`, `site/landing.html`, `src/style.css`, `RAJAT_VILLA_LIFT_SKETCH.html`,
`struds-design-automation/src/struds/web/static/index.html`.

### 2b. Jinalaya engineering review — **NOT OK** (unchanged)

`review_runner.py` → [jinly_review.json](file:///workspace/ecc-current/design-projects/rajat-villa/jinalaya/jinly_review.json); `review_design.py review` → [review_decision.json](file:///workspace/ecc-current/design-projects/rajat-villa/jinalaya/review_decision.json):

```
status: NOT OK   verdict: NOT OK   deck lint: PASS   version: 3
FAIL=9   WARN=284   changed_sections: 9
blocking members: 38, 44, 53, 58, 59, 63, 65, 164, 165
design_ok=false; 9 recommended revisions (jinly0.std vs jinly3.std)
```

Top proposed fixes (full list in the artefacts): upsize the 9 FAIL columns; adopt
`jinly2.std` practical (25 mm-rounded) sizes pending STRUDWIN re-analysis; fix column
minimum steel (66 columns at 0.37 % < 0.8 %); revise beam cover 25 → 30 mm on 218 beams;
confirm the ~174 kPa net SBC; reconcile the deck grid (~0.84 m short) with the drawing.

### 2c. Also new this cycle (non-design workstreams)

The same commit that finished the UI migration also landed reliability/automation work:
`AUTOMATION_FAILURE_REGISTER.md`, `diagnostics/RELIABILITY.md`, `docs/HANG_REPORT.md`,
`scripts/repro_hang.py`, `scripts/run_phase.bat`, `automation_state.py`, stall captures under
`logs/`, new test suites (`tests/test_pipeline_hangs.py`, `test_jinly_runner.py`,
`test_struds_ui_hardening.py`, `test_struds_dialogs.py`, `test_automation_dashboard.py`), and
hardening in `struds_ui.py` / `struds_dialogs.py`. These do not affect the design verdict.

### 2d. Still in progress

- **Stale artefact**: the committed [DESIGN-REVIEW.md](file:///workspace/ecc-current/DESIGN-REVIEW.md) still lists the old `BASELINED 73` drift and disagrees with the live `CLEAN` lint — it was not regenerated after migration.
- **Jinalaya live runs** (need a desktop): phases 3–6 for `jinly3s.bld` (`python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --execute`) and the canonical `jinly3.bld` import.
- **Open structural findings**: F-01 / F-03 / F-05 / F-08 / F-09 await designer input.
- **Scheduled two-hour review**: workflow present; not yet observed posting its approval-only issue.

---

## 3. Catalog comparison & recommended design(s)

All 16 shortlisted catalog entries were read and compared against the repo's actual
domain (technical civil/structural tool: dense IS 456 tables, schedules, PDF binders,
DXF, Flask + React UI). Entries split cleanly into **document-first / flat / square**
vs **marketing / gradient / rounded**.

### 3.1 Primary — **PlanetScale** is the base, and it is now fully applied (verified)

PlanetScale is the only catalog archetype matching the repo's requirement — off-white
canvas, one monospace voice, 1 px square boxes, dotted rules, no gradients/shadows — and
this cycle's `CLEAN` lint confirms it is consistently applied across all 13 served surfaces.
The `AGENTS.md` domain rules (orange for actions only, blue for links, compose only from
DESIGN.md tokens) are PlanetScale doctrine for engineering deliverables.

**Recommendation: keep PlanetScale as the single system.** Do not introduce a second full
system — `AGENTS.md` forbids new tokens, and mixing reintroduces the drift just eliminated.

### 3.2 Secondary — borrow a few *patterns* (not systems), re-expressed in PlanetScale tokens

1. **GitLab — schedule / binder / report surfaces.** Closest structural sibling (square cards,
   flat, no shadows; mono only as bracketed "eyebrow" labels). Adopt its `[ FINAL COLUMN SCHEDULE ]`
   mono eyebrows and edge-sharing square cells for the FOOTING DESIGN and `output/` deliverables.
2. **IBM (Carbon) — form / navigation chrome only.** Borrow its grid and label-above-field
   discipline for [new_project.html](file:///workspace/ecc-current/new_project.html) and
   [pdf_drafting.html](file:///workspace/ecc-current/pdf_drafting.html) — already covered by
   PlanetScale's `form-panel` / `text-input` / `select-input` primitives.

### 3.3 Do **not** adopt (structural conflicts)

| Entry | Why it conflicts |
|-------|------------------|
| Vercel, Stripe | mesh gradients + pill CTAs — banned by DESIGN.md |
| Sentry | neon palette, mascots, rounded corners |
| Databricks, Tailwind defaults | rounded cards + soft shadows + broad palettes |
| Palantir, Linear, ClickHouse | flat/dense is right, but **dark-first** canvas conflicts with the off-white manual |
| McKinsey, Oracle, SAP | flat + square is right, but **sans-serif display voice** — opposite of the mono-manual identity |

---

## 4. Gaps & next steps

**UI / design system**
1. **Regenerate the report artefact**: `python tools/design_lint.py --report DESIGN-REVIEW.md` — the committed file still shows the pre-migration 73-item baseline and now contradicts the live CLEAN result.
2. Keep the guardrail wired into CI (`--check` is already the `design` phase of `tools/verify.py` / [verify.yml](file:///workspace/ecc-current/.github/workflows/verify.yml)) so the CLEAN state can't silently regress.
3. Optional polish: apply the §3.2 GitLab eyebrow / IBM form patterns to the deliverable surfaces (already token-consistent), and consider a deliverable-lint for the generated FOOTING DESIGN HTML.

**Engineering (Jinalaya)**
4. Resolve the 9 blocking FAIL columns and the 284 warnings: adopt `jinly2.std` practical sizes, fix column min steel (0.8 %) and beam cover (30 mm).
5. Confirm the net SBC (~174 kPa lower bound) and reconcile the deck grid (~0.84 m short) with the drawing grid before re-issue.
6. Run the pending desktop phases: `python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --execute`.

---

## 5. Evidence / artefacts

- `tools/design_lint.py --check` → exit 0 · `--json` → `CLEAN` (13 surfaces, 0 violations)
- [tools/design_baseline.json](file:///workspace/ecc-current/tools/design_baseline.json) (total 0) · [DESIGN-REVIEW.md](file:///workspace/ecc-current/DESIGN-REVIEW.md) *(stale — see §4.1)*
- [design-projects/rajat-villa/jinalaya/jinly_review.json](file:///workspace/ecc-current/design-projects/rajat-villa/jinalaya/jinly_review.json) · [design-projects/rajat-villa/jinalaya/review_decision.json](file:///workspace/ecc-current/design-projects/rajat-villa/jinalaya/review_decision.json)
- [.github/workflows/jinalaya-review.yml](file:///workspace/ecc-current/.github/workflows/jinalaya-review.yml) · [design-projects/rajat-villa/jinalaya/review_design.py](file:///workspace/ecc-current/design-projects/rajat-villa/jinalaya/review_design.py)
- Catalog: `awesome-design-md/design-md/{planetscale,gitlab,ibm,...}/DESIGN.md`
