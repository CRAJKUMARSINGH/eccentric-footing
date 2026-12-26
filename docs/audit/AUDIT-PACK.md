# Audit pack — v1.0.0

Prepared 27 Jun 2026. Baseline: tag `pre-hardening`, commit `_sha_`.
Re-run independently on 26 Jun by _name_ from a clean clone, using
`docs/audit/REVIEW-CHECKLIST.md`.

## Baseline vs now

| Metric | Baseline | Now | Δ |
|---|---|---|---|
| tests passed | _n_ | _n_ | + |
| coverage, solver core | _x %_ | _y %_ | + |
| `KNOWN_RED` | _k_ | _k'_ | − |
| mutation score | 0.0 % | _m %_ | + |
| golden fixtures | 0 | 26 | +26 |
| open holds, CRITICAL | — | _c_ | — |
| open holds, MAJOR | — | _m_ | — |

## Gate results
`gate_api` ✅ · `gate_golden` ✅ · `gate_units` ✅ · `gate_peb` ✅ ·
`gate_mutation` ✅ · `gate_tolerance` ✅ · `gate_session` ✅ ·
`gate_pragma` ✅ · `gate_gate` ✅ · `baseline --check` ✅

## Open holds
_c by severity, CRITICAL first, each with clause and override status._

## Known limitations

These are properties of the model, not of the tests. A green gate does not touch
any of them.

1. **`dev_ok` fails on every generator-era pad** (ADR 0001). The check reports
   straight-bar embedment; those pads need hooks or a deeper pad. Every sample
   deck carries a MAJOR hold for this reason. A reader who skips ADR 0001 will
   read a correct design as a failure.
2. **Anchor capacity is plate-edge, not concrete-edge.** `peb/anchors.csv`
   declares `basis = plate-edge` on every row. **Cone capacity is unmodelled**,
   and so is concrete edge distance; `anchor_edge` checks the *plate* edge only.
   A pad near a boundary or a thin slab is outside this model.
3. **The section library is ~82 % verified.** `P01` gates *new* use of an
   unverified designation at CRITICAL; legacy use carries
   `section-unverified-legacy` at MAJOR. The numbers exist either way.
4. **STRUDS phases 3–6 are trace-tested, not live-tested.** Replay covers them;
   `pytest -m desktop` is the only live path and needs a licence.
5. **Mutation is sampled, not exhaustive.** Two modules, one pass, ten killed
   survivors. A score is not a proof of the two modules, let alone the rest.
6. **Oracle divergence #2 and #3 stand.** The differential is pressure-only; it
   says nothing about settlement, and nothing about the strap beam.

## Sign-off
| Role | Name | Date |
|---|---|---|
| prepared | | |
| checked | | |
| approved | | |

## What would make this pack thin
An empty Δ column is a skipped phase. A limitation list that stops at six is a
list that stopped being written. If the Δ column is empty, read `baseline.json`
before believing the tag.
