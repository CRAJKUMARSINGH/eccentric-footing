# Design Document — Strap Beam ULS Verification

## Overview

The existing `strap_design()` function in
`scripts/generate_edge_footing_designs.py` sizes strap beams for flexure
(balanced-moment depth and T20 bar count) and estimates a conservative shear;
it emits `long_span` and `over` flags but no formal IS 456 PASS/FAIL per check.
This feature promotes the strap outputs to full ULS verification: a companion
`strap_check()` function runs five independent checks (flexure, min-steel, shear,
anchorage, span-depth) and sets per-check flags and an `ok_all` aggregation;
a torsion review flag is set for spans > 6 m. The existing HTML schedule is
regenerated with the breakdown, and a new CSV is written.

### Key decisions

1. **Extend, not replace, `strap_design()`.** The sizing logic stays; a new
   `strap_check(sd)` function consumes the `strap_design()` result dict and adds
   check fields. This avoids re-running sizing during verification and keeps both
   paths testable independently.
2. **Checks reference only the existing repo formulae.** `ast_flex()`, `tau_c()`,
   and `balanced_moment()` already exist in the generator. `bar_length_mm` for
   anchorage follows the same `fy / (4 × τbd) × dia` formula. No new IS 456 math
   is introduced without a cross-reference to a clause already cited in the repo.
3. **Hook anchorage note is advisory, not a redesign.** When straight anchorage
   fails, `strap_check()` records an advisory note with the hook-reduced Ld and
   re-evaluates PASS/FAIL under that reduced length. The note travels through to
   the HTML and CSV outputs; it does not alter the bar schedule.
4. **Mt modification factor uses the IS 456 Cl 23.2.1 table.** The factor is a
   function of the service stress `fs = 0.58 × fy × Ast_req/Ast_prov` and the
   ratio `Ast_prov/(b × d)`; a lookup table over the common range (0.5–2.0) is
   embedded in `strap_check()`, consistent with how `tau_c` is handled.
5. **`ok_all` excludes the torsion flag and `StrapSoilBearingWarning`.** These
   are review/notice items, not computable pass/fail checks. `ok_all` is strictly
   the conjunction of flexure, min-steel, shear, anchorage and span-depth checks.
   SKIP replaces FAIL when a required input is absent.
6. **Atomic regeneration of schedule files.** Both `STRAP_BEAM_DESIGN.html` and
   `STRAP_BEAM_DESIGN.csv` are written to staged names, then renamed; a failure
   in either leaves the previously generated versions intact.

## Architecture

```mermaid
flowchart TD
  G["scripts/generate_edge_footing_designs.py<br/>_generate_reports()"]
  SD["strap_design(Mu, span, bw) — existing sizing"]
  SC["strap_check(sd, D_pad) — NEW ULS check"]
  RH["write_strap_html(strap_results) — updated HTML"]
  RC["write_strap_csv(strap_results) — NEW CSV"]
  OH["FOOTING DESIGN/STRAP_BEAM_DESIGN.html"]
  OC["FOOTING DESIGN/STRAP_BEAM_DESIGN.csv"]

  G -->|"per strap"| SD
  SD -->|"sd dict"| SC
  SC -->|"extended dict"| RH
  SC -->|"extended dict"| RC
  RH --> OH
  RC --> OC
```

`strap_check()` is a pure function: given the design dict and the pad thickness
at each end, it returns a new dict with no side effects. The generator passes the
enclosing footing pad's `D` (m) as `D_pad_near` and looks up the target pad's `D`
for `D_pad_far`; both are checked for anchorage.

## Components and Interfaces

Addition to `scripts/generate_edge_footing_designs.py`:

```python
# IS 456 Cl 23.2.1 Mt lookup table: (pt_pct, Mt)
MT_TABLE = [(0.5,2.00),(0.75,1.90),(1.00,1.75),(1.50,1.47),(2.00,1.28)]

def mod_factor_mt(Ast_prov_mm2: float, b_m: float, d_m: float) -> float:
    """IS 456 Cl 23.2.1 tension-steel modification factor."""

def strap_check(sd: dict, D_pad_near_m: float, D_pad_far_m: float) -> dict:
    """
    Returns sd augmented with:
      flex_ok: bool   — Ast_prov >= Ast_req (Annex G-1.1) AND >= min-steel
      flex_shortfall_mm2: float
      shear_ok: bool  — tv <= tc OR stirrup spacing satisfies demand AND ≤ min(0.75d, 300)
      sv_max_mm: float
      anch_near_ok: bool; anch_far_ok: bool; anch_hook_note: str | None
      Ld_mm: float
      ld_ratio: float; ld_perm: float; sd_ok: bool
      torsion_review: bool
      void_warning: bool
      ok_all: bool    — flex_ok AND shear_ok AND anch_near_ok AND anch_far_ok AND sd_ok
      checks_skipped: list[str]
    """

def write_strap_html(strap_results: list[dict], path: Path) -> Path:
    """Regenerate STRAP_BEAM_DESIGN.html with per-check columns."""

def write_strap_csv(strap_results: list[dict], path: Path) -> Path:
    """Write STRAP_BEAM_DESIGN.csv; header + one row per strap."""
```

Updated `_generate_reports()` call sequence (strap section):

```python
for name, straps in STRAPS.items():
    for target, axis, span in straps:
        sd = strap_design(Mu, span, bw)
        sd['name'] = f"{name} → {target}"
        D_near = footing_records[name]['D']
        D_far  = footing_records[target]['D']
        sd = strap_check(sd, D_near, D_far)
        strap_results.append(sd)
write_strap_html(strap_results, OUT_DIR / "STRAP_BEAM_DESIGN.html")
write_strap_csv(strap_results, OUT_DIR / "STRAP_BEAM_DESIGN.csv")
```

## Data Models

Input fields consumed by `strap_check()` from `strap_design()` output:
`Mu` (kN·m), `Vu` (kN), `D` (m), `d` (m), `bw` (m), `Ast` (mm²), `nt` (int),
`aprov` (mm²), `tv` (mN/mm² × 1000), `tc` (mN/mm² × 1000), `sv` (mm), `long_span`.

Additional inputs: `D_pad_near_m`, `D_pad_far_m` (from enclosing footing records).

Output fields added to the returned dict:

| Field | Type | Meaning |
|---|---|---|
| `flex_ok` | bool | Ast_prov ≥ Ast_req AND ≥ min-steel |
| `flex_shortfall_mm2` | float | Ast_req − Ast_prov (≤ 0 means PASS) |
| `shear_ok` | bool | Shear demand satisfied AND spacing ≤ limit |
| `sv_max_mm` | float | min(0.75d, 300) in mm |
| `anch_near_ok` | bool | D_pad_near − cover ≥ Ld (straight) |
| `anch_far_ok` | bool | D_pad_far − cover ≥ Ld (straight) |
| `anch_hook_note` | str/None | Advisory note when hook needed |
| `Ld_mm` | float | Required development length |
| `ld_ratio` | float | Actual l/d |
| `ld_perm` | float | Permissible l/d = 20 × Mt |
| `sd_ok` | bool | ld_ratio ≤ ld_perm |
| `torsion_review` | bool | span > STRAP_SPAN_MAX |
| `void_warning` | bool | void provision not confirmed |
| `ok_all` | bool | flex_ok AND shear_ok AND anch_near_ok AND anch_far_ok AND sd_ok |
| `checks_skipped` | list | Names of checks skipped due to missing inputs |

CSV header:
`name,axis,e_mm,Mu,Vu,b_mm,D_mm,d_mm,Ast_req,Ast_prov,flex_ok,shear_ok,sv_max_mm,Ld_mm,anch_near_ok,anch_far_ok,ld_ratio,ld_perm,sd_ok,torsion_review,void_warning,ok_all`

## Error Handling

- `StrapSoilBearingWarning` — not a Python exception; a flag in the result dict
  (`void_warning`) set when the strap record has no confirmed void provision.
  Rendered as a note row in HTML and a `True` cell in CSV (Requirement 6.2).
- Missing required input — any `strap_check()` input field that is `None` or
  absent causes the affected check to record `"SKIP"` in `checks_skipped` and
  exclude that check from `ok_all`; the strap continues rather than raising
  (Requirement 7.5, 8.3).
- Unrecoverable per-strap error — if `strap_check()` raises unexpectedly, the
  generator catches it, logs the strap ID and exception, adds the strap ID to a
  `failed_ids` list, and continues. `failed_ids` appears in the summary
  (Requirement 8.3).
- Schedule file writes are staged (`*.tmp`) and renamed only after both HTML and
  CSV succeed, so a mid-write failure leaves the previous outputs intact.

## Testing Strategy

Tests live in `tests/test_strap_check.py` and
`tests/test_strap_check_props.py`.

1. **Example tests** (`test_strap_check.py`): run `strap_check()` on every
   real RAJAT strap record (from the AGENTS.md schedule table) and assert the
   extended dict is present, all checks run, all 10 straps pass their existing
   nominal status, void note present in HTML/CSV, CSV column set matches spec,
   CSV/HTML row parity, FG9→FG2 strap has `torsion_review = True`.
2. **Edge-case tests**: one-bar under-reinforced record → `flex_ok=False`,
   `flex_shortfall_mm2 > 0`; sv = 0.75d + 1 → `shear_ok=False`; D_pad below
   cover + Ld → `anch_near_ok=False` and hook note present; l/d just above
   limit → `sd_ok=False`; missing `bw` field → check in `checks_skipped`;
   `ok_all` aggregation over all 2^5 = 32 combinations of the five boolean
   checks.
3. **Integration test**: run `_generate_reports()` in temp dir; assert both
   HTML and CSV written; check column headers; confirm footing pad records
   unchanged (checksums).
4. **Property tests** (`test_strap_check_props.py`) with Hypothesis,
   `max_examples >= 100`.

## Correctness Properties

### Property 1: Ast_req equivalence

For any valid (Mu > 0, b > 0, d > 0), `strap_check()` produces `Ast_req` equal
to the analytic IS 456 Annex G-1.1 result `ast_flex(Mu, b, d)` within 0.1 mm².
**Validates: Requirements 1.1**

### Property 2: Minimum-steel monotonicity

For any (b, d) pair with `Ast_prov` swept from 0 to `Ast_min`, `flex_ok` is
always False; for `Ast_prov ≥ Ast_min` with `Ast_prov ≥ Ast_req`, `flex_ok` is
always True.
**Validates: Requirements 1.2, 1.4**

### Property 3: Shear demand monotonicity

For fixed (b, d, pt), increasing `Vu` while holding `sv` constant eventually
causes `shear_ok` to transition from True to False and never back.
**Validates: Requirements 2.1, 2.2**

### Property 4: Development length arithmetic

For any T20 bar (dia = 20 mm), `Ld_mm` equals `(415 / (4 × 1.92)) × 20 = 1078 mm`
within 0.5 mm; for other bar diameters the result is proportional.
**Validates: Requirements 3.1**

### Property 5: l/d monotonicity

For fixed (d, Mt), increasing `clear_span` eventually causes `sd_ok` to become
False and never recover.
**Validates: Requirements 4.1, 4.3**

### Property 6: Torsion-flag isolation

For any strap with span > 6 m and all other checks passing, `torsion_review` is
True and `ok_all` is True; `torsion_review` is always False for span ≤ 6 m.
**Validates: Requirements 5.1, 5.2**

### Property 7: ok_all conjunction

`ok_all` is True if and only if `flex_ok AND shear_ok AND anch_near_ok AND
anch_far_ok AND sd_ok`. Exhaustive over all 32 boolean combinations.
**Validates: Requirements 7.4**
