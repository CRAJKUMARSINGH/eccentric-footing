# COORDINATION_NOTES — applying CODE-JUNCTION/Ec deepseek.txt

Short integration note requested by Section 7.7 of `Ec deepseek.txt`. It records
the feature flags, how the two engines plug into the existing spine, and which
parts of that prompt were **already satisfied** by the pre-spec tooling so they
are not duplicated. Governance stays with `OWNERS.md` / `agents/board.md` /
`CONVENTIONS.md`; this file adds nothing to those rules.

## Feature flags

| Flag | Owner module | Default | Effect when `0` |
|---|---|---|---|
| `ENABLE_FRESH_DESIGN` | `design-projects/rajat-villa/jinalaya/generate_design.py` | `1` (on) | `generate()` raises; the CLI exits 1. The existing pipeline is untouched. |
| `ENABLE_REVIEW_ENGINE` | `design-projects/rajat-villa/jinalaya/review_design.py` | `1` (on) | `review()` raises when `0`. The review spine is read-only over artefacts, so it is safe default-on; disabling it leaves the import/analysis/design path unchanged. |

Both flags gate **new** capability only. With them off, `import_jinly.py`,
`run_struds_pipeline.py` and `design-projects/rajat-villa/jinalaya/jinly_pipeline.py` run exactly as before.

## How the two engines integrate

```
                    ┌─────────────────────────────┐
   existing design  │  WS-1  review  (read-only)   │  jinly<N>.std/.bld/.fds + report
   ───────────────► │  review_design.review()       │ ─────────────►  REVIEW_DECISION_SCHEMA.json
                    │   └ design_review.verdict()   │                 {design_ok, reasons, recommended_revisions}
                    │  review_runner.review()       │
                    └──────────────┬──────────────┘
                                   │ recommended_revisions (only when not OK)
                                   ▼
                    ┌─────────────────────────────┐
   spec JSON ──────► │  WS-2  fresh generator        │ ──►  jinly<N>.std  (lint-gated, deterministic)
   (DESIGN_SPEC_SCHEMA)│ generate_design.generate()  │      + jinly<N>.bld.build.json (import plan)
                    └──────────────┬──────────────┘
                                   │  jinly<N>.std
                                   ▼
                    import_jinly.py  ──►  jinly<N>.bld  ──►  jinly_pipeline.py --execute (phases 3–6)
```

- `generate_design.py` emits a **deterministic, lint-clean** `.std`; it refuses
  any deck that fails `jinly_lint.deck_preflight` (no zero-member / dangling-node
  decks reach the importer).
- The generator never writes the binary `.bld`; it records the exact import plan
  (`jinly<N>.bld.build.json`) for `import_jinly.py`, matching how
  `design_review.stage_bld()` already works.
- I/O contracts are `DESIGN_SPEC_SCHEMA.json` (input) and
  `REVIEW_DECISION_SCHEMA.json` (review output) — both machine-readable.

## Already satisfied by pre-spec tooling (do NOT redo)

| Ec deepseek.txt item | Where it lives |
|---|---|
| Dynamic `support_shift()` (no hard-coded `SHIFT_Y`) | `design-projects/rajat-villa/jinalaya/jinalaya_struds.py` `support_shift()` |
| `MEMBER INCIDENCE` + `MEMBER INCIDENCES` prefix match | `design-projects/rajat-villa/jinalaya/jinalaya_struds.py`, `design-projects/rajat-villa/jinalaya/jinly_lint.py` |
| Assert handler clicks **Ignore by label**, not id 5 | `design-projects/rajat-villa/jinalaya/import_jinly.py`; central watcher `struds_dialogs.py` |
| Review engine (verdict / cross-check) | `design-projects/rajat-villa/jinalaya/review_design.py` (Section 3.5 decision object), `design_review.py`, `review_runner.py`, `src/jinly/review/` |
| Naming / versioning (`0` reserved, monotonic) | `design-projects/rajat-villa/jinalaya/CONVENTIONS.md`, `src/jinly/version.py` |
| File-truncation guard | atomic writes in `struds_session.py`; `.bak` archival in `run_struds_pipeline.py` + `generate_design.py` |

## Owned / not touched here

- `run_struds_pipeline.py` is **claimed by another agent** (`AGENTS_COORDINATION.md`,
  IN PROGRESS). The per-stage timeout + `pipeline_state.json` checkpoint/resume item
  is therefore **not** applied in this pass — it belongs to that owner to avoid a
  write collision. `struds_session.SessionLock` + `struds_dialogs.StallError` are the
  building blocks it should consume.
- Shared prefixes (`schema/`, `CONVENTIONS.md`, `tests/`, `src/jinly/io/`,
  `src/jinly/analyse/`) remain integrator-only.
