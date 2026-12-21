# Tutorial 16 — rerun STRUDS with the eccentric footing *inside* the plot limit

**Goal.** Rerun STRUDS on the RAJAT VILLA data with the eccentric footing **not**
crossing the plot limit, and record exactly which strap beams the repository then
draws. This is the control case for the strap-beam capability: once the pad fits
inside the plot, does STRUDS still omit the strap, or does it draw one?

**Where this runs.** On the machine that has STRUDS installed and the RAJAT VILLA
data (`RAJAT VILLA/*.std`, `RAJAT.bld`, `RAJATFDR.html`, `RAJATD.*`). The pack
copy of this file is the procedure; the recorded result lives in
`docs/tutorial_16_strap_analysis.md`.

**Code + materials.** IS 456:2000, IS 1904:2021 · M25 concrete, Fe415 steel ·
7620 × 15000 mm plot. Under the revised project basis the net SBC is 250 kN/m² at
750 mm founding depth (the older RV-SD-01-R1 sheets used 300 kN/m² gross at
1800 mm — they are historical).

## Prerequisites

- [ ] A *copy* of the RAJAT VILLA data in a disposable working folder — never
  edit the originals in place.
- [ ] STRUDS installed; record the installed version and the selected footing
  type and settings.
- [ ] The eccentric footing geometry edited so the pad/resultant stays **within**
  the plot boundary (no projected edge past the plot line).

## Steps

1. Copy `RAJAT VILLA` to a scratch folder; open the model in STRUDS.
2. Set the footing so its eccentric edge lies **inside** the plot limit.
3. Run the footing design and the drawing export for plan, elevation and sections.
4. Capture: the footing schedule (`RAJATFDR.html`), the plan, and the sections.
5. Compare each strap ID the schedule lists against the three views — present,
   missing, unreadable or unavailable, per view.
6. Record the finding in the table below and cross-check against
   `docs/tutorial_16_strap_analysis.md`.

## Record — what straps the repo draws

| Strap | Axis | e (mm) | Mu (kN·m) | Section (mm) | Bars | In schedule | In plan | In section | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FG1→FG4 | Y | 310 | 223 | 400×500 | 6-T20 | | | | |
| FG3→FG5 | Y | 310 | 223 | 400×500 | 6-T20 | | | | |
| FG4→FG2 | X | 463 | 614 | 480×700 | 11-T20 | | | | |
| FG5→FG2 | X | 463 | 614 | 480×700 | 11-T20 | | | | |
| FG6→FG2 | X | 463 | 630 | 480×700 | 11-T20 | | | | |
| FG7→FG2 | X | 425 | 582 | 405×750 | 9-T20 | | | | |
| FG8→FG6 | Y | 173 | 74 | 400×450 | 2-T20 | | | | |
| FG8→FG9 | X | 125 | 57 | 330×450 | 2-T20 | | | | |
| FG9→FG2 | Y | 510 | 586 | 550×650 | 11-T20 | | | | REVIEW (12.19 m span) |
| FG10→FG7 | Y | 173 | 74 | 400×450 | 2-T20 | | | | |
| FG10→FG9 | X | 125 | 57 | 330×450 | 2-T20 | | | | |

`e` is the column-centre eccentricity on the constrained side
(`e = L/2 − col_dim/2 − cover`); `Mu` is the ULS strap moment (`P × e × 1.5`).

## Decision rule (single pad vs. strap)

A single eccentric pad is acceptable only when **all three** hold:

1. Eccentricity inside the kern — `e ≤ L/6` → trapezoidal pressure, no uplift.
2. Peak pressure inside SBC — `q_max = (P/A)(1 + 6e/L) ≤ SBC`.
3. Contact fraction ≥ 2/3 of the base area.

If any fails (or the plot boundary prevents enlarging the pad into the kern), a
strap beam transferring the out-of-balance moment to a stiffer interior or
opposite-edge footing is required.

## Findings

- [ ] Pad fits inside the plot after the rerun.
- [ ] Straps present in plan/section: ______
- [ ] Straps still omitted by STRUDS: ______
- [ ] Points to raise with the responsible engineer: ______

**Safety.** The 12.19 m FG9→FG2 strap must not be issued for construction without
an independent check of flexure, shear, torsion and deflection; see
`docs/tutorial_16_strap_analysis.md` §3. The 100 mm compressible void under every
strap soffit (IS 456 Cl 22.2) must be verified on site.

## Related inputs

Recorded analysis: `docs/tutorial_16_strap_analysis.md` · Schedule:
`design-projects/rajat-villa/output/FOOTING DESIGN/STRAP_BEAM_DESIGN.html` · Grid:
`design-projects/rajat-villa/input/RAJAT_FIXED.std` · Footing schedule: `design-projects/rajat-villa/input/RAJATFDR.html`.
