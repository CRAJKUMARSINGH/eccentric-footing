# Audit pack — v1.0.0

Prepared 27 Jun 2026. Baseline: tag `pre-hardening`, commit `a5de616`.
Re-run independently on 26 Jun by _name_ from a clean clone, using
`docs/audit/REVIEW-CHECKLIST.md`.

## Baseline vs now

| Metric | Baseline | Now | Δ |
|---|---|---|---|
| tests passed | 2223 | 2223 | +0 |
| coverage, solver core | not captured | not captured | — |
| `KNOWN_RED` | 1 | 1 | −0 |
| mutation score | 0.0 % | 0.0 % | +0 |
| golden fixtures | 0 | 26 | +26 |
| open holds, CRITICAL | — | 12 | — |
| open holds, MAJOR | — | 7 | — |

`tests passed` and `KNOWN_RED` read the same at the tag and at v1.0 because the
baseline was frozen on a tree that already carried the hardening; the phases
that were meant to move the count are the fixtures and properties counted
separately below. `coverage` is *not captured* — the `coverage` package is not
installed on this workstation, so `baseline.json` records `percent: null` rather
than a guess (see `BASELINE-NUMBERS.md`). `mutation score` stays 0.0 % because
`mutmut` is not installed; `gate_mutation` ratchets the recorded figure and
passes, but no mutant has been run.

## Gate results
`gate_api` ✅ · `gate_golden` ✅ · `gate_units` ✅ · `gate_peb` ✅ ·
`gate_mutation` ✅ · `gate_tolerance` ✅ · `gate_session` ✅ ·
`gate_pragma` ✅ · `gate_gate` ✅ · `baseline --check` ✅

## Open holds
The published severity register (`docs/HOLDS.md`, matched to `peb/severity.py`
by `P09`), CRITICAL first. Nothing is overridden: `docs/audit/overrides.json`
is empty, so every id below is open.

**CRITICAL — 12.** `bolt_shear`, `bolt_bearing`, `block_shear`, `edge_distance`
(IS 800 10.3.3–12.8.3.3) · `base_bearing`, `anchor_interaction`, `anchor_edge`
(IS 456 34.4 / IS 800 10.2.4.2) · `one_way_shear`, `punch_ok`, `flexure_x`,
`flexure_y` (IS 456 34.2.4 / 31.6.3 / 38.1) · `section-unverified` (project
library — the designation has no source row). Every CRITICAL carries a clause;
none is overridden.

**MAJOR — 7.** `dev_ok` (ADR 0001: straight-bar embedment is the conservative
reading) · `plate_bending`, `weld`, `haunch_depth`, `stiffener`, `apex_plate_t`
(the plate or weld redistributes before it fails) ·
`section-unverified-legacy` (approximate data, but the number exists). None
overridden.

**MINOR — 1.** `grout_pocket` (a construction instruction, not a capacity).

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
