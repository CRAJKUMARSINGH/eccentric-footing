# RAJT1 — Controlling Load-Combination Register

Closes finding **R-LOD-001** (controlling load combinations unconfirmed) to the
extent the record allows. Job: RAJAT VILLA. Basis: IS 875 (Parts 1–3) loads,
IS 1893 (Part 1) seismic, IS 456:2000 limit-state combinations.

> **No site value is asserted here.** The seismic zone Z, the soil type and the
> frame classification are **not on record** in this repository. Every seismic
> combination below is therefore **parametric in Z** — the demand it produces is
> a function of Z, not a fixed number. See `04_review/seismic_screen.md`.

## 1. What the STRUDS design actually used

The STRUDS schedule states a single load combination:

| Evidence | Value | Source |
|---|---|---|
| Schedule load-combination column | `1.50 DL + 1.50 LL` | `design-projects/rajat-villa/input/RAJATFDR.html` |
| Vendor design cache (CDS) `CLoadCombination` | `1.50 DL + 1.50 LL` (only one present) | `04_review/fds_cds_decode.md` §3 |
| Design-report header | `Load combination = 1.50DL + 1.50LL` | `design-projects/rajat-villa/output/FOOTING DESIGN/FG1_DESIGN.html`, `.../FG4_DESIGN.html` |

No **seismic (EQ)** and no **wind (WL)** combination is present in the design
cache. The STRUDS run is **gravity-only**.

## 2. LF 1.5 service→ULS reconciliation (verified, not assumed)

The brief states the 1.5 factor was verified on FG1. Confirmed here directly
from the STRUDS design report `design-projects/rajat-villa/output/FOOTING DESIGN/FG1_DESIGN.html`:

| Quantity | Value | Basis |
|---|---|---|
| Factored axial on column, **P** | 694.23 kN | report |
| Working axial on column, **Pw** | 462.82 kN | report ("from analysis results") |
| Ratio P / Pw | 694.227 / 462.82 = **1.5000** | computed |
| Factored BM WMy, **My** | 5.81 kN·m | report |
| Working BM WMy | 3.88 kN·m | report |
| Ratio My / WM_y | 5.814 / 3.88 = **1.4985** | computed |

The factored schedule = **1.5 × the service schedule** for both axial and
moment. This is the single LS (load-factor) the STRUDS run carries; it is the
1.5 of `1.50 DL + 1.50 LL` (IS 456:2000 Cl 36.4 / Table 18), **not** a partial
safety factor for concrete or steel.

Working-load reconciliation therefore: `service = schedule_factored / 1.5`.
The reader applies the same relation (`Rajat/src/rjly/io/reader.py`,
`loads.service_from_factored`).

## 3. Controlling combination set (limit state)

Factor notation: DL, LL, EQ, WL. Signs: ± where the load is reversible.

### 3.1 Gravity — as designed (IS 456:2000 Table 18)

| ID | Combination | Factors (DL, LL, EQ, WL) | Applicability |
|---|---|---|---|
| C-G1 | 1.5 DL + 1.5 LL | 1.5, 1.5, 0, 0 | **Applied** — the only combo in the STRUDS run |

### 3.2 Seismic (IS 1893-1:2016 Cl 6.3.1.2) — PARAMETRIC in Z

| ID | Combination | Factors (DL, LL, EQ, WL) | Applicability |
|---|---|---|---|
| C-E1 | 1.5 (DL ± EQ) | 1.5, 0, ±1.5, 0 | zone_parameter = true |
| C-E2 | 1.2 (DL + LL ± EQ) | 1.2, 1.2, ±1.2, 0 | zone_parameter = true |
| C-E3 | 0.9 DL ± 1.5 EQ | 0.9, 0, ±1.5, 0 | zone_parameter = true |

These are the standard IS 1893 limit-state expressions. The **only** uncertainty
is the site Z (and soil / frame type), which scales EQ. Per
`04_review/seismic_screen.md` the corresponding base shear and per-footing
overturning moment are (reference: W = 9049.8 kN, H = 9.75 m, I = 1.0, R = 3.0):

| Reference case | VB (kN) | M_base (kN·m) | M per footing (kN·m) |
|---|---|---|---|
| Zone II, medium soil (Z = 0.10) | 495.7 | — | ≈ 337 |
| Zone III, medium soil (Z = 0.16) | 793.1 | 5413 | ≈ 541 |
| Zone IV, medium soil (Z = 0.24) | 1189.7 | 8119 | ≈ 812 |

Existing demand in the schedule (factored Mx/My) is 3.2–36.5 kN·m, so the
±EQ combination governs by roughly 10–22× once Z ≥ III. **Z is left as a
parameter — no zone is asserted.**

### 3.3 Wind (IS 875 Part 3 / IS 456:2000 Table 18) — where applicable

| ID | Combination | Factors (DL, LL, EQ, WL) | Applicability |
|---|---|---|---|
| C-W1 | 1.5 (DL ± WL) | 1.5, 0, 0, ±1.5 | wind_parameter = true |
| C-W2 | 1.2 (DL + LL ± WL) | 1.2, 1.2, 0, ±1.2 | wind_parameter = true |
| C-W3 | 0.9 DL ± 1.5 WL | 0.9, 0, 0, ±1.5 | wind_parameter = true |

Wind governs a low-rise (H ≈ 9.75 m) villa only for high basic wind speed; the
basic wind speed Vb is a site parameter (IS 875 Part 3 Fig 1) and is **not on
record**. Wind is carried in the register for completeness; it is expected to be
non-governing versus the gravity and seismic sets for this configuration.

## 4. LF against the factored schedule — reconciliation

| Path | Service→ULS LF | Status |
|---|---|---|
| STRUDS schedule (all FGs) | 1.5 | applied (gravity only) |
| This register — gravity C-G1 | 1.5 | matches STRUDS |
| This register — seismic C-E1/E2/E3 | 1.5 / 1.2 / 1.5·(EQ) | **not yet run** — parametric in Z |
| This register — wind C-W1/W2/W3 | 1.5 / 1.2 | **not yet run** — parametric in Vb |

No discrepancy found in the gravity LF. The seismic/wind rows are the gap that
keeps R-LOD-001 open: they exist as required combinations but their demand is
unquantified until Z (and Vb) are supplied.

## 5. Actions to close R-LOD-001

1. Supply seismic zone Z (IS 1893-1:2016 Fig 1) and soil type (geotech).
2. Confirm frame classification (OMRF R = 3 / SMRF R = 5).
3. Supply basic wind speed Vb (IS 875 Part 3) or record wind as non-governing.
4. Re-run STRUDS with the C-E\* / C-W\* rows added; return the governing envelope.

Until (1)–(3) are supplied the combination set here is **complete as a register
but not resolvable to numbers**. Machine-readable mirror: `RAJT1.COMB.json`.

## Sources

- `design-projects/rajat-villa/input/RAJATFDR.html`, `design-projects/rajat-villa/output/FOOTING DESIGN/FG1_DESIGN.html`
- `Rajat/04_review/fds_cds_decode.md`, `Rajat/04_review/seismic_screen.md`
- IS 456:2000 Table 18 / Cl 36.4; IS 1893 (Part 1):2016 Cl 6.3.1.2; IS 875 Parts 1–3
