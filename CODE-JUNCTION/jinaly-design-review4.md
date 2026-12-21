# Jinaly — Automated Project Design Review

Recurring design-review run · generated 2026-12-19
Repo: `github.com/CRAJKUMARSINGH/eccentric-footing` (`ecc*`, branch `main`)
Catalog reference: `github.com/VoltAgent/awesome-design-md` (134 DESIGN.md entries)

---

## 1. Scope & method

Both automated reviewers defined in [AGENTS.md](file:///workspace/ecc-review/AGENTS.md) were executed against a fresh clone:

| Step | Command | Result |
|------|---------|--------|
| UI design-system guardrail | `python -m tools.design_lint --check` | exit 0 — no new drift |
| UI review artefact | `python -m tools.design_lint --json` | `BASELINED` |
| Engineering review spine | `python design-projects/rajat-villa/jinalaya/review_runner.py` | `NOT OK` (verdict NOT OK, deck lint PASS) |

The two reference repos were cloned read-only to `/workspace/awesome-design-md`
(catalog) and `/workspace/ecc-review` (the project). No repo files were edited;
the only writes were the reviewer's own artefacts (`design-projects/rajat-villa/jinalaya/jinly_review.*`).

---

## 2. Review status

### 2a. UI design-system compliance — **BASELINED** (migration in progress)

Source of truth [DESIGN.md](file:///workspace/ecc-review/DESIGN.md) is a verbatim copy of the catalog's
PlanetScale entry (18 colours, 2 px corner token), adopted 2026-12-17.

```
status: BASELINED   palette_size: 18   max_radius_px: 2.0
scanned: 12   violations: 73   baselined: 73   regressions: 0   burned_down: 0
```

- **0 new drift, 0 cleared** since the baseline was captured → the guardrail is
  green and the ratchet is holding.
- Only **1 of 12** scanned surfaces is fully clean: [index.html](file:///workspace/ecc-review/index.html) (the React mount host).
- The 73 known items are spread across **11 surfaces not yet migrated**, dominated
  by off-palette (D01) and legacy-theme (D02) colours. Full per-line listing is in
  [DESIGN-REVIEW.md](file:///workspace/ecc-review/DESIGN-REVIEW.md).

Surface status:

| Surface | Drift | Notes |
|---------|-------|-------|
| `index.html` | 0 | clean |
| [site/index.html](file:///workspace/ecc-review/site/index.html) | 4 | tokens adopted; residual `#d14a10` hover + a D04 focus ring |
| [src/style.css](file:///workspace/ecc-review/src/style.css) | 1 | tokens adopted; residual D04 focus ring |
| [components.html](file:///workspace/ecc-review/components.html) | 5 | legacy amber/red |
| [new_project.html](file:///workspace/ecc-review/new_project.html) | 6 | legacy green/orange |
| [pdf_drafting.html](file:///workspace/ecc-review/pdf_drafting.html) | 9 | legacy multi-colour (cyan/green/violet/red) |
| [footing_calculator.html](file:///workspace/ecc-review/footing_calculator.html) | 6 | legacy rajat orange (`#bf4b2a`) |
| [structcalc_landing.html](file:///workspace/ecc-review/structcalc_landing.html) | 10 | legacy dark-green landing |
| [deploy_pack.html](file:///workspace/ecc-review/deploy_pack.html) | 1 | legacy orange |
| [site/landing.html](file:///workspace/ecc-review/site/landing.html) | 1 | legacy orange |
| `design-projects/rajat-villa/output/LIFT DESIGN/RAJAT_VILLA_LIFT_SKETCH.html` | 26 | teal/navy palette (generated sketch) |
| `struds-design-automation/src/struds/web/static/index.html` | 4 | legacy amber (port-8000 console) |

### 2b. Jinalaya engineering review — **NOT OK**

`python design-projects/rajat-villa/jinalaya/review_runner.py` → [jinly_review.md](file:///workspace/ecc-review/design-projects/rajat-villa/jinalaya/jinly_review.md) /
[jinly_review.json](file:///workspace/ecc-review/design-projects/rajat-villa/jinalaya/jinly_review.json):

```
status: NOT OK   verdict: NOT OK   deck lint: PASS   version: 3
fail_members: 9   warn_findings: 284   changed_sections: 9
import_ignored_statements: 25   beam_ids_unresolved: 59
blocking members: 38, 44, 53, 58, 59, 63, 65, 164, 165
```

Top required actions (full list in the artefact): upsize the 9 FAIL columns;
adopt `jinly2.std` practical (25 mm-rounded) sizes pending STRUDWIN re-analysis;
fix column minimum steel (66 columns at 0.37 % < 0.8 %); revise beam cover
25 → 30 mm on 218 beams (moderate exposure); confirm the ~174 kPa net SBC; and
reconcile the deck grid (~0.84 m short, three bays drifting) against the drawing.

### 2c. Still in progress

- **UI migration**: 11 legacy surfaces remain; guardrail prevents *new* drift but
  the baseline has not yet burned down (0 cleared).
- **Jinalaya live runs** (needs a desktop): live phases 3–6 for `jinly3s.bld`
  (`python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --execute`) and the canonical
  `jinly3.bld` import are not yet done.
- **Open structural findings**: F-01 / F-03 / F-05 / F-08 / F-09 await designer input.

---

## 3. Catalog comparison & recommended design(s)

All 16 shortlisted catalog entries were read and compared against the repo's
actual domain (technical civil/structural tool: dense IS 456 calculation tables,
schedules, PDF binders, DXF, Flask + React UI → see the repo surfaces above).
The comparison separated **document-first / flat / square** entries from
**marketing / gradient / rounded** entries.

**Structure verdict:** the repo's requirement — off-white canvas, one monospace
voice, 1 px square boxes, dotted rules, ASCII diagrams, no gradients/shadows/
illustrations — is matched by exactly one archetype, and the repo already uses it.

### 3.1 Primary recommendation — keep **PlanetScale** as the single base (no change)

PlanetScale is the correct and sufficient base system for this repo, and it is
already in place. Concrete evidence from the repo:

- [`site/index.html`](file:///workspace/ecc-review/site/index.html#L9-L27) and
  [`src/style.css`](file:///workspace/ecc-review/src/style.css#L1-L9) already declare the full
  PlanetScale token block (`--canvas:#fafafa`, `--primary:#f35815`, `--link:#0b6ec5`,
  single `ui-monospace` stack) and rebuild the page rhythm from it: barred `h1`
  (2 px orange left rule), dotted-rule section breaks, square `1 px var(--rule)`
  panels, `resource-table`-style `metrics`, and `pill`/`badge` runs.
- The domain rules in `AGENTS.md` (orange for actions only, blue for links, no
  gradients/illustrations, compose only from DESIGN.md tokens) are the PlanetScale
  doctrine applied to engineering deliverables.

Do **not** introduce a second full design system. `AGENTS.md` explicitly forbids
inventing colours/type scales, and mixing systems is the fastest way to reintroduce
the drift the guardrail is already tracking.

### 3.2 Secondary recommendation — borrow a few *patterns* (not systems) from two entries

Where PlanetScale's table primitives under-serve a specific surface, borrow the
pattern and re-express it in PlanetScale tokens:

1. **GitLab — for schedule / binder / report-preview surfaces.**
   GitLab is the closest structural sibling (square cards, flat surfaces, no
   shadows; mono only as small bracketed "eyebrow" labels). Adopt its
   `[ FINAL COLUMN SCHEDULE ]`-style mono eyebrow labeling for the schedule and
   binder HTML in `design-projects/rajat-villa/output/FOOTING DESIGN/` and `output/`, and its
   edge-sharing square cells — both compose cleanly from the existing
   `section-heading` / `resource-table` tokens. This directly targets the
   deliverable surfaces currently outside the lint scope but inside the product.

2. **IBM (Carbon) — for form / navigation chrome only.**
   IBM's systematic grid, mono pairing and square controls match the Flask tool
   pages ([new_project.html](file:///workspace/ecc-review/new_project.html),
   [pdf_drafting.html](file:///workspace/ecc-review/pdf_drafting.html)). Borrow only
   its form/nav discipline (label-above-field, consistent 8 px grid), which
   PlanetScale's `form-panel` / `text-input` / `select-input` primitives already
   describe — so no new tokens.

### 3.3 Do **not** adopt (structural conflicts with the repo's rules)

| Entry | Why it conflicts |
|-------|------------------|
| Vercel, Stripe | mesh gradients + pill CTAs — banned by DESIGN.md |
| Sentry | neon palette, mascots, rounded corners, starfield |
| Databricks, Tailwind defaults | rounded cards + soft shadows + broad palettes |
| Palantir, Linear, ClickHouse | flat/dense is right, but **dark-first** canvas conflicts with the off-white manual |
| McKinsey, Oracle, SAP | flat + square is right, but **sans-serif display voice** — opposite of the repo's mono-manual identity |

---

## 4. Gaps & next steps

**UI / design system**
1. Migrate the 11 legacy surfaces listed in §2a to PlanetScale, then re-capture the
   ratchet with `python -m tools.design_lint --update-baseline`, and re-emit
   `--report DESIGN-REVIEW.md`. Highest value first: `structcalc_landing.html`
   (10) and `pdf_drafting.html` (9).
2. Clear the two D04 focus-ring shadows — `box-shadow:0 0 0 1px` in
   [site/index.html](file:///workspace/ecc-review/site/index.html#L61) and
   [src/style.css](file:///workspace/ecc-review/src/style.css#L38) — replacing them with
   the documented 1 px rule elevation (PlanetScale allows only the `0 1px 2px` field hint).
3. The generated deliverable HTML (`design-projects/rajat-villa/output/FOOTING DESIGN/*`, `output/`) is
   intentionally outside the lint `TARGETS`; consider a separate deliverable-lint so
   those stay token-consistent too.

**Engineering (Jinalaya)**
4. Resolve the 9 blocking FAIL columns and the 284 warnings: adopt `jinly2.std`
   practical sizes, fix column min steel (0.8 %) and beam cover (30 mm).
5. Confirm the geotechnical net SBC (~174 kPa lower bound) and reconcile the deck
   grid (~0.84 m short) with the drawing grid before re-issue.
6. Run the pending desktop phases: `python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --execute`
   for live phases 3–6.

---

## 5. Evidence / artefacts

- `tools/design_lint.py --check` → exit 0 · `--json` → `BASELINED` (73/73, 0 new)
- [DESIGN-REVIEW.md](file:///workspace/ecc-review/DESIGN-REVIEW.md) · [tools/design_baseline.json](file:///workspace/ecc-review/tools/design_baseline.json)
- [design-projects/rajat-villa/jinalaya/jinly_review.json](file:///workspace/ecc-review/design-projects/rajat-villa/jinalaya/jinly_review.json) · [design-projects/rajat-villa/jinalaya/jinly_review.md](file:///workspace/ecc-review/design-projects/rajat-villa/jinalaya/jinly_review.md)
- Catalog: `awesome-design-md/design-md/{planetscale,gitlab,ibm,...}/DESIGN.md`
