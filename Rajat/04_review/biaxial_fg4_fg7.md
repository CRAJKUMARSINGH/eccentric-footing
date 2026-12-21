# Biaxial check — FG4–FG7 footing-slab sections (P ≈ 0)

Closes the **footing-slab** half of R-COL-001 using the dedicated
strain-compatibility model `Rajat/src/rjly/review/biaxial.py` (IS 456:2000 limit
state, P ≈ 0 footing-slab flexure case). Model validated by an in-file benchmark
that reduces to the standard IS 456 singly-reinforced Mu formula.

## 1. Model validation (benchmark, `python Rajat/src/rjly/review/biaxial.py`)

Parabolic-rectangular concrete (0.446 fck plateau, 0.0035 max strain, Cl 38.1),
steel Es = 200 000 MPa / 0.87 fy. Reduction to the closed-form IS 456 Mu:

| b×D×d (mm) | bars (As) | fck/fy | IS 456 Mu (kN·m) | model Mu (kN·m) | Δ |
|---|---|---|---|---|---|
| 300×500×450 | 4-T20 (1256.6) | 25/415 | 172.148 | 172.591 | **+0.258 %** |
| 1000×600×550 | 6-T20 (1885.0) | 20/415 | 347.292 | 347.656 | **+0.105 %** |
| 1000×700×620 | 8-T16 (1608.5) | 25/500 | 410.964 | 411.267 | **+0.074 %** |
| doubly-symmetric square 500 (4 corner T20) | — | 25/415 | MX = MY (symmetry) | 97.339 / 97.339 | **0.000 %** |

**Benchmark: PASS** — every case within 0.3 % of the IS 456 formula.

## 2. Section and reinforcement used (SOURCED)

Section, reinforcement and moments are all taken from the **STRUDS schedule**
so the check is internally consistent (single source):

| Item | FG4 / FG5 | FG6 | FG7 | Source |
|---|---|---|---|---|
| Pad (X × Y × D) mm | 1975 × 2050 × 675 | 2000 × 2075 × 675 | 1925 × 2150 × 675 | `RAJATFDR.html`; `FOOTING DESIGN SUMMARY.csv` |
| Concrete / steel | M20 / Fe415 | M20 / Fe415 | M20 / Fe415 | `RAJATFDR.html` |
| Bottom steel \|\| X / \|\| Y | 16-#10 / 16-#10 | 17-#10 / 16-#10 | 17-#10 / 15-#10 | `RAJATFDR.html` |
| Effective depth d | 675 − 50 (cover) − 5 = **620 mm** | 620 mm | 620 mm | cover 50 + Ø10/2 (basis) |
| Factored Mx / My (kN·m) | 6.61 / 35.50 | 3.20 / 36.53 | 3.20 / 36.53 | `FOOTING DESIGN SUMMARY.csv` |

**ASSUMPTION (in caps):** the section is modelled as a single bottom bar layer at
effective depth d, with the bar count of the primary (My-resisting) mesh spread
uniformly across the section breadth b (= the larger plan dimension). The
perpendicular mesh is not mobilised in this P ≈ 0 model; the model is
deliberately conservative for the dominant direction.

**ASSUMPTION (in caps):** cover 50 mm, Ø10 bar (per the STRUDS schedule bars).

> **Run caveat (PRELIMINARY on section choice).** The repository carries two
> design generations: the STRUDS schedule above, and a later repo-generated
> edge/corner run (`edge_corner_summary.csv`, FG4 = 1650 × 2125 × 950 with a
> T12 mat). This check uses the STRUDS generation because the WMx/WMy pairs are
> sourced from the same STRUDS run; mixing generations would be inconsistent.
> The utilisation is low enough (see §3) that the PASS conclusion is insensitive
> to the generation.

## 3. Results

| FG | Section b×D×d (mm) | bars | Mx cap (kN·m) | My cap (kN·m) | radial cap (kN·m) | applied Mx/My (kN·m) | \|M\| (kN·m) | utilisation | verdict |
|---|---|---|---|---|---|---|---|---|---|
| FG4 | 2050×675×620 | 16-T10 | 275.53 | 462.70 | 462.70 | 6.61 / 35.50 | 36.11 | **0.078** | **PASS** |
| FG5 | 2050×675×620 | 16-T10 | 275.53 | 462.70 | 462.70 | 6.61 / 35.50 | 36.11 | **0.078** | **PASS** |
| FG6 | 2075×675×620 | 17-T10 | 292.41 | 496.59 | 496.59 | 3.20 / 36.53 | 36.67 | **0.074** | **PASS** |
| FG7 | 2150×675×620 | 17-T10 | 292.66 | 514.06 | 514.06 | 3.20 / 36.53 | 36.67 | **0.071** | **PASS** |

The governing neutral-axis orientation is 90° (the demand is dominated by My) with
a direction alignment of 0.987–0.998, i.e. the applied moment vector is well
captured by the solution. Utilisation ≈ 7–8 % — the reported biaxial pairs are
far below the footing-section capacity.

## 4. Scope statement (what this does and does not close)

- **Closed (footing-slab section):** the P ≈ 0 footing-slab biaxial capacity at the
  FG4–FG7 bases is now on record and PASSes.
- **Not covered by this model:** the *column-section* biaxial check (the 833–1283 kN
  column axial at the FG4–FG7 bases). That is a P ≠ 0 problem — the same
  limitation AGENTS.md records for `py_UmomBiax` — and remains a separate item.
- **Loads are provisional:** the WMx/WMy pairs are from the gravity-only STRUDS run
  (see `04_review/fds_cds_decode.md` §3). Once R-LOD-001 (combination register,
  `05_design/RAJT1.COMB.md`) is closed with a seismic zone, the moments will change
  and this check must be re-run on the governing envelope.

## Sources

- `design-projects/rajat-villa/input/RAJATFDR.html`, `design-projects/rajat-villa/output/FOOTING DESIGN/FOOTING DESIGN SUMMARY.csv`
- `design-projects/rajat-villa/output/FOOTING DESIGN/edge_corner_summary.csv` (later generator run, referenced)
- `Rajat/src/rjly/review/biaxial.py`; IS 456:2000 Cl 38.1
