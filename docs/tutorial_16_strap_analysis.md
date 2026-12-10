# Tutorial 16 — Strap / Grade Beam Design: RAJAT VILLA Case Study

**Project:** RAJAT VILLA residential building, 7620 × 15000 mm plot  
**Codes:** IS 456:2000, IS 1904:2021  
**Materials:** M25 concrete, Fe415 steel  
**SBC:** 300 kN/m² gross, founding depth 1800 mm  

---

## 1. What the Repository Strap Schedule Says

Source: `RAJAT VILLA/FOOTING DESIGN/STRAP_BEAM_DESIGN.html`

The strap schedule connects eccentric edge/corner footings to the nearest interior or opposite-edge footing. Each entry shows the axis of eccentricity, the resulting design moment, the beam section chosen, and the reinforcement outcome.

| Strap | Axis | e (mm) | Mu (kN·m) | Section (mm) | Bars | Verdict |
|-------|------|--------|-----------|--------------|------|---------|
| FG1→FG4 | y | 310 | 223 | 400×500 | 6-T20 | OK |
| FG3→FG5 | y | 310 | 223 | 400×500 | 6-T20 | OK |
| FG4→FG2 | x | 463 | 614 | 480×700 | 11-T20 | OK |
| FG5→FG2 | x | 463 | 614 | 480×700 | 11-T20 | OK |
| FG6→FG2 | x | 463 | 630 | 480×700 | 11-T20 | OK |
| FG7→FG2 | x | 425 | 582 | 405×750 | 9-T20 | OK |
| FG8→FG6 | y | 173 | 74 | 400×450 | 2-T20 | OK |
| FG8→FG9 | x | 125 | 57 | 330×450 | 2-T20 | OK |
| FG9→FG2 | y | 510 | 586 | 550×650 | 11-T20 | **REVIEW** (12.19 m span) |
| FG10→FG7 | y | 173 | 74 | 400×450 | 2-T20 | OK |
| FG10→FG9 | x | 125 | 57 | 330×450 | 2-T20 | OK |

**Notes on the schedule:**
- `e` is the column-centre eccentricity on the constrained side: `e = L/2 − col_dim/2 − cover`.
- `Mu` is the strap design moment at ULS: `Mu = P_strap × e × LF` where `LF = 1.5`.
- Strap widths are set to ≥ column width + 2 × cover on each side.
- Depths satisfy `Mu ≤ 0.138 fck b d²` (singly reinforced limit, IS 456 Annex G).
- 2-T20 is the minimum bar count for a grade beam (IS 456 Cl 26.5.2.1 — 2 bars top and bottom).

---

## 2. When a Strap Is Needed versus When a Single Eccentric Pad Suffices

A single isolated eccentric pad can carry a column whose resultant falls within the kern without lifting a corner.

**Single eccentric pad is acceptable when ALL three conditions hold:**

1. **Eccentricity within kern:** `e ≤ L/6` (where L is the pad dimension opposing the moment)  
   → Pressure distribution is trapezoidal, no tension, no uplift.

2. **Peak pressure within SBC:** `q_max = (P/A)(1 + 6e/L) ≤ SBC`

3. **Contact fraction ≥ 2/3:** At least two-thirds of the base area is in compression.

**A strap beam is required when any condition fails:**
- `e > L/6` → triangular or partial-contact pressure; q_max spikes above SBC.
- Plot boundary prevents enlarging the pad to bring e back inside the kern.
- `q_max` after full-contact sizing exceeds SBC.

For IS 456 / fieldReady practice the strap transfers the out-of-balance moment  
`Mu_strap = P₁ × e` (service) → `1.5 × P₁ × e` (ULS) to a stiffer interior or  
opposite-edge footing, so each pad can be designed for concentric load only.

---

## 3. The FG9→FG2 Long-Span Problem

FG9 (rear edge-Y position) connects to FG2 (front edge-Y, 12.19 m away along Z).

**Why it is flagged REVIEW:**

- Span = 12.19 m — far beyond the 4–5 m practical limit for isolated strap beams.
- At this span a 550×650 mm beam carrying Mu = 586 kN·m has significant self-weight  
  (~8.7 kN/m) that itself adds eccentricity and deflection.
- Differential settlement between FG2 and FG9 over 12 m can reverse the strap moment,  
  invalidating the design assumption.
- Shear at the strap ends requires stirrups at a spacing calculated from IS 456 Cl 26.5.1.6,  
  which may be very tight over the full 12.19 m length.

**What to do instead:**

| Option | Description | When appropriate |
|--------|-------------|-----------------|
| Combined footing (FG2+FG9) | Single trapezoidal or rectangular pad spanning both columns, sized for uniform pressure. IS 456 Cl 34.3. | Preferred when columns share a party wall and soil is uniform. |
| Raft foundation | Extend to full plan area; distribute all 10 column loads. IS 1904:2021 Cl 24. | Preferred when SBC < 100 kN/m² or differential settlement risk is high. |
| Intermediate piles/pads | Drive piles at FG2 and FG9 independently; pile cap transfers moment to rock. | Preferred when rock is accessible within 6 m. |

The 12.19 m strap in its current form **must not be issued for construction** without an independent structural check of the full-span beam for flexure, shear, torsion, and deflection under combined self-weight and strap load.

---

## 4. How to Verify Strap Adequacy

### 4.1 Flexure (IS 456 Cl 22, Annex G-1.1)

```
Mu_strap = P₁ × e × 1.5                     (ULS)
Mu_lim   = 0.138 × fck × b × d²             (singly reinforced limit)

If Mu ≤ Mu_lim: singly reinforced OK
Else: add compression steel or increase section.

Ast_req  = 0.5 × (fck/fy) × [1 − √(1 − 4.6Mu/(fck·b·d²))] × b × d
```

Minimum steel: `Ast_min = 0.85 × b × d / fy` (IS 456 Cl 26.5.1.1)

### 4.2 Shear (IS 456 Cl 40)

```
Vu = P₁ × e / L_strap   (reaction at footing)   × 1.5
τv = Vu / (b × d)
τc = table value from IS 456 Table 19 for pt% and fck=25

If τv > τc: provide stirrups
Asv_req = (τv − τc) × b × sv / (0.87 × fy)
```

Minimum stirrup: 2-legged T8 at `sv = 0.75d or 300 mm whichever is less` (IS 456 Cl 26.5.1.6).

### 4.3 Development Length

```
Ld = (φ × 0.87 × fy) / (4 × τbd)
   = (20 × 0.87 × 415) / (4 × 1.92 × 1.25)   for T20 Fe415 M25
   = 752 mm
```

Bottom bars must extend at least `Ld = 752 mm` past the column face into the footing pad (IS 456 Cl 26.2.1). Top bars at strap ends (hogging zone) need the same anchorage into the footing.

### 4.4 Torsion Check

Where the strap is offset from the footing centroid, torsional moment `T = Vu × offset` arises. Verify IS 456 Cl 41 for combined flexure-torsion.

---

## 5. IS 456 Clauses Applicable

| Clause | Topic |
|--------|-------|
| **Cl 22** | Effective span, bending moment and shear force diagrams |
| **Cl 26.5.1** | Minimum tension reinforcement in beams; min 2 bars; min 0.85bd/fy |
| **Cl 33.2** | Footing depth for one-way shear; critical section at d from column face |
| **Cl 34.2** | Footing flexure design; bending moment at column face |
| **Cl 40.1** | Nominal shear stress τv = Vu/(b×d) |
| **Cl 41** | Combined flexure, shear and torsion for beams |
| **Cl 26.2.1** | Development length Ld for tension bars |
| **Annex G-1.1** | Limiting moment of resistance; Mu_lim = 0.138 fck b d² |

---

## 6. The 100 mm Void Rule and Why It Matters

IS 456:2000 Cl 22.2 and fieldReady practice both require that **the soffit of a strap beam must NOT bear on the soil**. A 100 mm compressible fill (lean concrete, polystyrene, or sand) must be placed under the strap before casting.

**Why this matters:**

- If the strap bears on soil it acts as a strip foundation, taking load away from the pads. The load redistribution reverses the design assumption — pads are now under-sized for the load they actually carry.
- Heave in expansive soils (black cotton, or clay after saturation) lifts the strap, introducing upward forces and reversing moments in the beam.
- Differential settlement between strap mid-span and footing pads can crack the strap if it has picked up bearing load.

**Site check:** After strap formwork is struck, verify the 100 mm gap is intact along the full length before backfilling.

---

## 7. STRUDS DSL Fixture Lines (grammar from `ATTACHED ASSETS/1.txt`)

The Lark grammar in `src/struds/grammar/instruction.lark` and the fixture in `fixtures/rajat_villa.txt` express design objects as structured DSL statements. Each strap beam would be expressed as follows:

```
# FG1→FG4  (axis Y, e=310mm, Mu=223 kN·m)
strap_beam FG1_FG4 {
    from_footing : FG1
    to_footing   : FG4
    axis         : Y
    eccentricity : 310 mm
    design_mu    : 223 kNm
    section      : 400 x 500 mm
    main_bars    : 6 T20
    stirrups     : T8 @ 175 mm
    void_below   : 100 mm
}

# FG3→FG5  (axis Y, e=310mm, Mu=223 kN·m)
strap_beam FG3_FG5 {
    from_footing : FG3
    to_footing   : FG5
    axis         : Y
    eccentricity : 310 mm
    design_mu    : 223 kNm
    section      : 400 x 500 mm
    main_bars    : 6 T20
    stirrups     : T8 @ 175 mm
    void_below   : 100 mm
}

# FG4→FG2  (axis X, e=463mm, Mu=614 kN·m)
strap_beam FG4_FG2 {
    from_footing : FG4
    to_footing   : FG2
    axis         : X
    eccentricity : 463 mm
    design_mu    : 614 kNm
    section      : 480 x 700 mm
    main_bars    : 11 T20
    stirrups     : T8 @ 150 mm
    void_below   : 100 mm
}

# FG5→FG2  (axis X, e=463mm, Mu=614 kN·m)
strap_beam FG5_FG2 {
    from_footing : FG5
    to_footing   : FG2
    axis         : X
    eccentricity : 463 mm
    design_mu    : 614 kNm
    section      : 480 x 700 mm
    main_bars    : 11 T20
    stirrups     : T8 @ 150 mm
    void_below   : 100 mm
}

# FG6→FG2  (axis X, e=463mm, Mu=630 kN·m)
strap_beam FG6_FG2 {
    from_footing : FG6
    to_footing   : FG2
    axis         : X
    eccentricity : 463 mm
    design_mu    : 630 kNm
    section      : 480 x 700 mm
    main_bars    : 11 T20
    stirrups     : T8 @ 150 mm
    void_below   : 100 mm
}

# FG7→FG2  (axis X, e=425mm, Mu=582 kN·m)
strap_beam FG7_FG2 {
    from_footing : FG7
    to_footing   : FG2
    axis         : X
    eccentricity : 425 mm
    design_mu    : 582 kNm
    section      : 405 x 750 mm
    main_bars    : 9 T20
    stirrups     : T8 @ 160 mm
    void_below   : 100 mm
}

# FG8→FG6  (axis Y, e=173mm, Mu=74 kN·m)
strap_beam FG8_FG6 {
    from_footing : FG8
    to_footing   : FG6
    axis         : Y
    eccentricity : 173 mm
    design_mu    : 74 kNm
    section      : 400 x 450 mm
    main_bars    : 2 T20
    stirrups     : T8 @ 200 mm
    void_below   : 100 mm
}

# FG8→FG9  (axis X, e=125mm, Mu=57 kN·m)
strap_beam FG8_FG9 {
    from_footing : FG8
    to_footing   : FG9
    axis         : X
    eccentricity : 125 mm
    design_mu    : 57 kNm
    section      : 330 x 450 mm
    main_bars    : 2 T20
    stirrups     : T8 @ 200 mm
    void_below   : 100 mm
}

# FG9→FG2  (axis Y, e=510mm, Mu=586 kN·m — REVIEW: 12.19m span)
strap_beam FG9_FG2 {
    from_footing : FG9
    to_footing   : FG2
    axis         : Y
    eccentricity : 510 mm
    design_mu    : 586 kNm
    section      : 550 x 650 mm
    main_bars    : 11 T20
    stirrups     : T8 @ 130 mm
    void_below   : 100 mm
    flag         : REVIEW  # span 12190 mm exceeds practical strap limit
}

# FG10→FG7  (axis Y, e=173mm, Mu=74 kN·m)
strap_beam FG10_FG7 {
    from_footing : FG10
    to_footing   : FG7
    axis         : Y
    eccentricity : 173 mm
    design_mu    : 74 kNm
    section      : 400 x 450 mm
    main_bars    : 2 T20
    stirrups     : T8 @ 200 mm
    void_below   : 100 mm
}

# FG10→FG9  (axis X, e=125mm, Mu=57 kN·m)
strap_beam FG10_FG9 {
    from_footing : FG10
    to_footing   : FG9
    axis         : X
    eccentricity : 125 mm
    design_mu    : 57 kNm
    section      : 330 x 450 mm
    main_bars    : 2 T20
    stirrups     : T8 @ 200 mm
    void_below   : 100 mm
}
```

**Grammar reference:** `src/struds/grammar/instruction.lark` — the `strap_beam` verb is one of the 40 DSL verbs. Parse with `python -m struds.cli parse fixtures/rajat_villa.txt`.

---

## Cross-references

- Footing sizes and loads: `RAJAT VILLA/FOOTING DESIGN/STRAP_BEAM_DESIGN.html`
- Column grid and node numbers: `RAJAT VILLA/RAJAT_FIXED.std`
- Footing schedule (service loads): `RAJAT VILLA/RAJATFDR.html`
- Design generator: `generate_final_binder.py` — `design_footing()` function
- DSL fixture: `fixtures/rajat_villa.txt`
- Grammar: `src/struds/grammar/instruction.lark`
