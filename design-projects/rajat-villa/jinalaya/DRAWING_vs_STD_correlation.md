# DRAWING ↔ `jinly0.std` CORRELATION — Padam Prabhu Jinalay

**Purpose.** Read the *submitted drawing PDFs* (the "existing design output") and correlate them,
member-by-member and grid-line-by-grid-line, with the derived STAAD deck `design-projects/rajat-villa/jinalaya/jinly0.std`.
This is the **workstream-1 review** ("assess the submitted design … decide OK or NOT OK").

**Method.** Every drawing PDF in `F:\PADAMPRABHU JINALAY` has **0 extractable text** and **0 embedded
images** — all annotation is vector *outlines*. Depth therefore required rendering each sheet to a
~4200 px raster and reading the schedules/dimension chains visually, then entering the values as
data and correlating them numerically against the deck grid. Machine-readable form:
[DRAWING_vs_STD_correlation.json](file:///e:/Rajkumar/eccentric-footing/design-projects/rajat-villa/jinalaya/DRAWING_vs_STD_correlation.json).

---

## 1. Input inventory

| File | Content | Text layer |
|------|---------|-----------|
| `DESIGN REPORT 01.pdf` (247 pp) | STAAD analysis + concrete-design report | 665 093 chars |
| `PDJ ST-DRAFT 01.pdf` | COLUMN LAYOUT PLAN + column schedule | 0 |
| `PDS ST-DRAFT 02 .pdf` | FOOTING LAYOUT PLAN + footing schedule + sections | 0 |
| `PDJ ST-DRAFT 03.pdf` | Lower-ground plinth-beam layout | 0 |
| `PDJ ST-DRAFT 04.pdf` | Lower-ground roof beam & slab layout | 0 |
| `PDS ST-DRAFT 05.pdf` | Upper-ground roof beam & slab layout | 0 |
| `PDJ ST-DRAFT 06.pdf` | Mezzanine roof beam & slab layout | 0 |
| `PADAMPRABHU JINALAY ROOF BEAM 1.pdf` | Ground roof beam & slab layout | 0 |
| `PADAMPRABHU JINALAY column 11.pdf` | Column layout (C6–C9) | 0 |
| `PADAMPRABHU JINALAY strong room.pdf` | Strong-room plan | 0 |
| `PADMAPRABHU JAIN MANDEER NEW.pdf` | Mandir ground-floor plan + levels | 0 |

**Designer of record (title block):** ER. SANJAY JI JAIPUR, structural consultant ER. GOURAV BAROD;
architect Shripal Jain (Naugama, Dist. Banswara, Rajasthan). Drawings dated `07 May 2026`, `REV 00`,
`SCALE NTS`, `STATUS PRELIMINARY FOR APPROVAL`.
**Deck provenance:** `DESIGN REPORT 01.pdf` input file `…\JAIN MANDIR 00 R2.STD`, STAAD.Pro V8i
SELECTseries6 20.07.11.33, `MAY 6 2026`, material **M25 / FE500**.

---

## 2. Plan-grid correlation (drawing grid 1–7  ↔  deck X)

Drawing vertical chain (feet) → metric: 14‑0″, 9‑10″, 10‑6″, 9‑11″, 14‑0″, 12‑2″
with a 9″ kerb offset before grid 1. Deck X main lines: `0 / 4.275 / 7.275 / 10.475 / 13.675 / 17.325 / 20.625 m`.

| bay | drawing (m) | deck X (m) | Δ (m) | verdict |
|-----|------------:|-----------:|------:|---------|
| 1‑2 | 4.267 | 4.275 | +0.008 | **match** |
| 2‑3 | 2.997 | 3.000 | +0.003 | **match** |
| 3‑4 | 3.200 | 3.200 | 0.000 | **match** |
| 4‑5 | 3.023 | 3.200 | **+0.177** | mismatch (deck 175 mm wider) |
| 5‑6 | 4.267 | 3.650 | **−0.617** | mismatch (deck 615 mm short) |
| 6‑7 | 3.708 | 3.300 | **−0.409** | mismatch (deck 410 mm short) |

Total drawing length **21.46 m** vs deck **20.63 m** → **the deck is 0.84 m (≈2′‑9″) short**.
The first three bays are exact to < 1 cm (they were clearly taken 1:1 from the drawing, inch→mm);
the last three bays drift. **Deck X is not a faithful copy of the drawing grid.**

Horizontal chain (A–D): A‑B 44′-0″, B‑C 27′-10″, C‑D 16′-2″. Deck Z main lines `0 / 4.575 / 8.125 / 12.7 m`;
only A‑B (13.41 m) is a plausible partner for the deck Z extent (12.70 m, ≈ −5% ). A‑D total = 26.8 m is
**not** modelled in the deck at all.

---

## 3. Storey-height correlation (drawing section  ↔  deck Y)

| drawing | metric | deck Y spacing | Δ |
|---------|-------:|---------------:|--:|
| 11′‑0″ (RL1→RL2) | 3.353 | 3.354 (7.450→10.804) | **+0.001** |
| 13′‑6″ (RL2→RL4) | 4.115 | 4.125 (10.804→14.929) | **+0.010** |

Vertical geometry is a **near-exact match** — the deck level heights were taken from the drawing.
(Deck Y = `0 / 3.0 / 7.45 / 10.804 / 14.929 m`; the report’s own joints carry a `+3.0 m` shift = the
foundation-to-plinth lift.)

---

## 4. Column-schedule correlation

Drawing schedule (inches) vs deck column sections (PRIS YD×ZD, mm). Deck column counts in brackets.

| drawing type | size (in) | mm | deck PRIS section | members |
|--------------|-----------|----|-------------------|--------:|
| C1 | 9″×9″ | 225×225 | `0.225×0.225` | 4 |
| C2 | 9″×18″ | 225×450 | `0.225×0.45` | 8 |
| C3 | 14″×14″ | 350×350 | `0.35×0.35` | 14 |
| C4 | 18″×18″ | 450×450 | `0.45×0.45` | 8 |
| C5 | 24″×24″ | 600×600 | `0.6×0.6` | 8 |
| C6–C9 | 18″×33″ | 450×825 | `0.45×0.825` | 48 |

**All six distinct column sizes present in the drawing appear verbatim in the deck**, converted
inch→mm and rounded to 25 mm. Column correlation: **OK**.

---

## 5. Beam / slab-schedule correlation

Drawing beam sizes: 9″×16″, 9″×12″, 12″×12″, 18″×24″ (+ deeper plinth/shikhar beams on other sheets).
Deck beam sections (PRIS YD=depth × ZD=width): `0.4×0.225` (16″×9″) ×149, `0.6×0.3` (24″×12″) ×18,
`0.4×0.3` (16″×12″) ×16, `0.9×0.4` (36″×16″) ×9, `0.6×0.45` ×8, `0.8×0.45` ×8, `0.9×0.5` ×6, `0.3×0.3` (12″×12″) ×4.

The common drawing beams (9″×16″, 9″×12″→`0.4×0.3`, 12″×12″, 24″×12″) **all map cleanly** to a deck
section; the deck additionally carries deeper sections for the plinth/shikhar beams, which the
drawing shows on the other sheets. Slab schedule: S1 two-way 5″ (127 mm), S2 two-way 6″ (152 mm).

---

## 6. Footing schedule — the drawing’s footing design (NOT in the deck)

`PDS ST-DRAFT 02` carries the full **footing schedule F1–F8** and SECTION 1‑1 / footing detail.
Metric conversion (for direct use in the STRUDS footing module):

| type | L | B | D | size (mm) | bottom mesh |
|------|---|---|---|-----------|-------------|
| F1 | 2′‑6″ | 2′‑6″ | 8″ | 762 × 762 × 203 | ⌀10 @ 150 c/c |
| F2 | 5′‑9″ | 6′‑6″ | 20″ | 1753 × 1981 × 508 | ⌀10 @ 125 c/c |
| F3 | 4′‑10″ | 4′‑10″ | 16″ | 1473 × 1473 × 406 | ⌀10 @ 150 c/c |
| F4 | 6′‑10″ | 6′‑10″ | 20″ | 2083 × 2083 × 508 | ⌀10 @ 100 c/c |
| F5 | 9′‑6″ | 9′‑6″ | 28″ | 2896 × 2896 × 711 | ⌀12 @ 100 c/c |
| F6 | 6′‑6″ | 7′‑9″ | 20″ | 1981 × 2362 × 508 | ⌀10 @ 125 c/c |
| F7 | 9′‑0″ | 10′‑3″ | 28″ | 2743 × 3124 × 711 | ⌀12 @ 100 c/c |
| F8 | 8′‑0″ | 9′‑3″ | 24″ | 2438 × 2819 × 610 | ⌀12 @ 125 c/c |

Concrete **M25 (RMC)**, footing mesh ⌀10/⌀12, Development `Ld`/`Ldc`, `#8mm@100c/c` dowels, `P.C.C. THK 150`.

> **KEY FINDING.** The STAAD report `DESIGN REPORT 01.pdf` contains the strings `FOOTING` and `RAFT`
> **0 times** (verified by direct keyword count) — i.e. the submitted STAAD model and the derived
> `jinly0.std` contain **no foundation design at all**. The footing design exists only on the drawing
> (`PDS ST-DRAFT 02`). So the deck can only be driven through the STRUDS footing module once a
> `FOOTING DESIGN` block built from this F1–F8 schedule (+ support reactions) is appended. This is a
> **real gap**, not a modelling nicety.

---

## 7. Verdict of the correlation

| check | result |
|-------|--------|
| Column sizes (drawing ↔ deck) | **OK** — 6/6 exact |
| Storey heights (drawing ↔ deck) | **OK** — Δ ≤ 10 mm |
| Grid bays 1‑3 (drawing ↔ deck) | **OK** — Δ ≤ 8 mm |
| Grid bays 4‑7 (drawing ↔ deck) | **NOT OK** — deck 0.84 m short overall |
| Horizontal A‑D grid | **NOT MODELLED** — only A‑B is represented |
| Footing design in deck/report | **MISSING** — drawing-only, must be added |
| Concrete grade | drawing **M25** = report **M25** (agree); workspace RAJAT-basis default **M20** must be overridden for Jinalaya |

**Conclusion (workstream-1):** the submitted design is **sound in section choice** (columns, storey
heights and typical beams agree with the deck) but is **incomplete and locally inconsistent** —
the plan grid is truncated in the deck, the A‑D direction is not represented, and the whole
foundation design is absent from the analysis model. It is **NOT OK for sign-off as a complete
package**; the columns/beams can be accepted, the grid and foundation must be corrected.

## 8. How this now feeds STRUDWIN (workstream-2)

`jinly0.std` is the version‑0 (submitted) deck; `jinly1.std` is the revision. The corrected grid
(bays 4‑7, A‑D extent) and the appended F1–F8 footing block belong in `jinly1`. Drive the deck through
STRUDWIN with the parameterised pipeline:

```
python run_struds_pipeline.py --project "E:\Rajkumar\eccentric-footing\Jinalaya" --building jinly --version 1
```

`jinly1` must (a) re-space X bays 4‑7 to 3.023 / 4.267 / 3.708 m, (b) add the A‑D Z grid,
(c) append the footing design from §6, (d) settle the M20/M25 grade conflict before the concrete check.
