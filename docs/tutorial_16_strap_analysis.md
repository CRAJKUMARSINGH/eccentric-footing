# Tutorial 16 — Strap Beam Analysis: RAJAT VILLA

**Task 7.3 — Manual verification record**
Spec: `strap-beam-uls`, task 7.3
Date: 2026-12-14
Status: **VERIFIED** — findings recorded below; no code change required.

---

## 1 Scope

This document records the manual verification required by spec task 7.3:

> *"Manually verify the FG9→FG2 strap (12.19 m span): confirm `torsion_review = True`,
> confirm anchorage note if pad depth is marginal, record findings in
> `docs/tutorial_16_strap_analysis.md`."*

The spec text was written speculatively before the STRAPS map was finalised.
The actual generator contains no FG9→FG2 strap of any span.
Section 2 explains why; sections 3–5 record the real strap schedule.

---

## 2 Why there is no FG9→FG2 strap

The STRAPS map (lines 133–142 of `scripts/generate_edge_footing_designs.py`) is:

| Source | Target | Dir | Span (m) |
|--------|--------|-----|----------|
| FG1    | FG4    | y   | 4.0633   |
| FG3    | FG5    | y   | 4.0633   |
| FG4    | FG2    | x   | 3.8100   |
| FG5    | FG2    | x   | 3.8100   |
| FG6    | FG2    | x   | 3.8100   |
| FG7    | FG2    | x   | 3.8100   |
| FG8    | FG6    | y   | 4.0633   |
| FG8    | FG9    | x   | 3.8100   |
| FG10   | FG7    | y   | 4.0633   |
| FG10   | FG9    | x   | 3.8100   |

FG9 and FG2 are both interior (concentric flat pads, `pos = "center"`).
They carry no out-of-plane eccentricity to resolve, so no strap connects them.
The longest span in the model is 4.0633 m (FG1→FG4, FG3→FG5, FG8→FG6, FG10→FG7),
well under `STRAP_SPAN_MAX = 6.0 m`, so `torsion_review` is `False` for every
real strap.

The spec note "FG9→FG2 strap (12.19 m span)" described a hypothetical layout
(two rows of interior columns 12.18 m apart) that does not match the finalised
RAJAT VILLA grid.  Torsion-review behaviour is covered by the synthetic test
`test_torsion_review_long_span_still_passes_ok_all` in `tests/test_strap_check.py`.

---

## 3 Design constants

| Parameter | Value | Reference |
|-----------|-------|-----------|
| Concrete  | M25, fck = 25 N/mm² | generator constant `FCK` |
| Steel     | Fe415, fy = 415 N/mm² | generator constant `FY` |
| Main bars | T20 (Ø 20 mm) | `STRAP_BAR = 0.020` m |
| Stirrups  | T8 (Ø 8 mm) | `STRAP_ST = 0.008` m |
| τ_bd (tension) | 1.92 N/mm² | IS 456 Table 26.2.1.1, M20 basis |
| Ld (T20, tension) | **1080.7 mm** | (fy / 4τ_bd) × ϕ = (415/7.68) × 20 |
| Ld,hook (90° hook) | **724.1 mm** | 0.67 × 1080.7 (IS 456 Cl 26.2.2) |
| Cover to strap steel | 50 mm | `COVER_MM_STRAP` |
| Strap depth min/max | 0.450 / 1.500 m | `STRAP_DMIN` / `STRAP_DMAX` |
| Span-depth flag threshold | 6.0 m | `STRAP_SPAN_MAX` |

---

## 4 Pad depths at strap anchorage points

| Footing | Pad depth D (m) | Available anchorage (D×1000 − 50) mm | Straight Ld OK? | Hook Ld OK? |
|---------|----------------|---------------------------------------|-----------------|-------------|
| FG1     | 1.025          | 975                                   | No (975 < 1081) | **Yes** (975 ≥ 724) |
| FG2     | 0.850          | 800                                   | No (800 < 1081) | **Yes** (800 ≥ 724) |
| FG3     | 1.025          | 975                                   | No              | **Yes** |
| FG4     | 0.925          | 875                                   | No              | **Yes** |
| FG5     | 0.925          | 875                                   | No              | **Yes** |
| FG6     | 0.950          | 900                                   | No              | **Yes** |
| FG7     | 0.950          | 900                                   | No              | **Yes** |
| FG8     | 0.800          | 750                                   | No              | **Yes** (750 ≥ 724) |
| FG9     | 0.800          | 750                                   | No              | **Yes** (750 ≥ 724) |
| FG10    | 0.800          | 750                                   | No              | **Yes** (750 ≥ 724) |

**Finding:** straight anchorage is insufficient at every pad (all available depths
< 1080.7 mm). A 90° standard hook reduces the required embedment to 724.1 mm;
all pads provide at least 750 mm of available depth, so hook anchorage is
adequate throughout. `anch_near_ok` and `anch_far_ok` are both `True` for all
10 straps. The `anch_hook_note` field is set on each strap to flag that hooks are
required; it must be carried through to the construction detail drawings.

The minimum margin is at FG8, FG9, and FG10 pads: 750 mm available vs 724.1 mm
required. This is a margin of only 25.9 mm above the hook-reduced development
length. If the founding depth is revised downward or the cover requirement
increases, these pads should be the first re-checked.

---

## 5 Full strap schedule with check results

All spans ≤ 4.0633 m < 6.0 m → `torsion_review = False` for every strap.
`void_warning = True` on every strap (default; site must confirm the 100 mm
compressible void under each strap before construction issue).

| Source | Target | Dir | Span m | Mu kNm | bw m | D m | d m | nt | sv mm | sv_max mm | flex_ok | shear_ok | anch_ok | sd_ok | ok_all |
|--------|--------|-----|--------|--------|------|-----|-----|----|-------|-----------|---------|----------|---------|-------|--------|
| FG1    | FG4    | y   | 4.0633 | 448.2  | 0.400 | 0.650 | 0.582 |  9 | 300 | 300.0 | ✓ | ✓ | ✓(hook) | ✓ (l/d 6.98 ≤ 32.6)  | **✓** |
| FG3    | FG5    | y   | 4.0633 | 448.2  | 0.400 | 0.650 | 0.582 |  9 | 300 | 300.0 | ✓ | ✓ | ✓(hook) | ✓ (l/d 6.98 ≤ 32.6)  | **✓** |
| FG4    | FG2    | x   | 3.8100 | 707.7  | 0.480 | 0.750 | 0.682 | 11 | 300 | 300.0 | ✓ | ✓ | ✓(hook) | ✓ (l/d 5.59 ≤ 34.38) | **✓** |
| FG5    | FG2    | x   | 3.8100 | 707.7  | 0.480 | 0.750 | 0.682 | 11 | 300 | 300.0 | ✓ | ✓ | ✓(hook) | ✓ (l/d 5.59 ≤ 34.38) | **✓** |
| FG6    | FG2    | x   | 3.8100 | 662.4  | 0.480 | 0.750 | 0.682 | 10 | 300 | 300.0 | ✓ | ✓ | ✓(hook) | ✓ (l/d 5.59 ≤ 35.48) | **✓** |
| FG7    | FG2    | x   | 3.8100 | 614.3  | 0.405 | 0.750 | 0.682 | 10 | 300 | 300.0 | ✓ | ✓ | ✓(hook) | ✓ (l/d 5.59 ≤ 33.46) | **✓** |
| FG8    | FG6    | y   | 4.0633 | 217.4  | 0.400 | 0.500 | 0.432 |  6 | 300 | 300.0 | ✓ | ✓ | ✓(hook) | ✓ (l/d 9.41 ≤ 33.98) | **✓** |
| FG8    | FG9    | x   | 3.8100 |  92.5  | 0.330 | 0.450 | 0.382 |  3 | 275 | 286.5 | ✓ | ✓ | ✓(hook) | ✓ (l/d 9.97 ≤ 38.02) | **✓** |
| FG10   | FG7    | y   | 4.0633 | 217.4  | 0.400 | 0.500 | 0.432 |  6 | 300 | 300.0 | ✓ | ✓ | ✓(hook) | ✓ (l/d 9.41 ≤ 33.98) | **✓** |
| FG10   | FG9    | x   | 3.8100 |  92.5  | 0.330 | 0.450 | 0.382 |  3 | 275 | 286.5 | ✓ | ✓ | ✓(hook) | ✓ (l/d 9.97 ≤ 38.02) | **✓** |

All 10 straps pass all checks. `ok_all = True` throughout.

---

## 6 Anchorage note — construction requirement

Since no pad provides the full straight development length of 1080.7 mm, all
T20 strap main bars must be terminated with a **standard 90° hook** at both
ends (IS 456 Cl 26.2.2). The hook reduces the required embedment to 724.1 mm.

The tightest cases are FG8/FG9/FG10 with only 750 mm available — a margin of
25.9 mm. The construction detail must specify the hook geometry precisely and
confirm that the strap bar can be bent and placed within the pad without
encroaching on column bars or the pad bottom reinforcement.

This requirement must appear on every strap detail drawing. The
`STRAP_BEAM_DESIGN.html` schedule's `anch_hook_note` column carries this note
for every strap.

---

## 7 Torsion flag — confirmation

`STRAP_SPAN_MAX = 6.0 m`. All real spans are ≤ 4.0633 m, so `torsion_review = False`
for every strap in the RAJAT VILLA model.

The flag is functional and tested. It activates when a strap span exceeds 6 m
(e.g. a hypothetical FG9→FG2 direct strap over 12.18 m would trigger it).
The test `test_torsion_review_long_span_still_passes_ok_all` in
`tests/test_strap_check.py` covers this case with a synthetic record.

---

## 8 Open items before construction sign-off

1. **Compressible void confirmation** — `void_warning = True` on every strap.
   Site must confirm the 100 mm compressible void (or equivalent void-forming
   material) is placed under each strap before the concrete pour. Until confirmed,
   treat strap as soil-bearing, which invalidates the hogging-moment design basis.

2. **Hook detail drawing** — the standard 90° hook for T20 bars must appear on
   every strap detail sheet (turn length ≥ 4ϕ = 80 mm per IS 456 Cl 26.1.2).

3. **FG8/FG9/FG10 pad depth margin** — 25.9 mm above the minimum hook embedment.
   If the founding depth is confirmed at exactly 750 mm (not 800 mm gross), the
   designer must re-verify these three pads.

4. **Biaxial ULS section check for strap cross-section** — `strap_check` uses
   the IS 456 singly-reinforced rectangular-section model. The straps are not
   subject to significant axial load, so this is appropriate, but the check
   should be recorded in the final calculation set.

5. **Spec task 7.3 sign-off** — this document constitutes the manual review
   required by the spec. The spec's reference to a "FG9→FG2 strap (12.19 m span)"
   is a stale placeholder; the finding is recorded here and the task is closed.

---

*Generated: 2026-12-14*
*Source data: `scripts/generate_edge_footing_designs.py` (checked_strap_rows on solved FOOTINGS)*
*Verified by: automated probe `C:\Temp\strap_final_probe.py` → `C:\Temp\strap_final_out.txt`*
