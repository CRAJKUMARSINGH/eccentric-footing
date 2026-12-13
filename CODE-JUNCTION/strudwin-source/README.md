# STRUDWIN — Structural design automation suite

Browser-based automation for RC design per **IS 456:2000** with **IS 875** load combinations (SI units). Strudwin reads drawings and tables, runs the design checks, and emits calculation reports, CSV extracts, dimensioned drawings and ready-to-run **STAAD.Pro** input files.

## Modules

| Module | What it does |
| --- | --- |
| **Isolated footing** | Eccentric/concentric isolated footing: biaxial compression-only contact solver (kern closed form → tension-edge shrink iteration → deterministic far-corner search), bearing, flexure, one-way shear (Table 19), two-way/punching shear (k4), development length, column–footing bearing. Auto-design picks the least-volume passing section and can auto-select grade/steel/bars. |
| **Combined footing** | Two columns on one pad: resultant eccentricity feeds the contact solver; longitudinal V/M diagram (with column point loads) drives hogging (top) and sagging (bottom) steel; transverse cantilever design per column; punching per column; end anchorage. Auto-size balances the left overhang and searches B/h. |
| **Strap footing** | Property-line column: balanced-pressure statics — strap force F = P1·e1/d makes the exterior footing pressure uniform; footing 1 designed for P1 + F, footing 2 for P2 − F; strap beam checked for constant shear V = F and hogging moment F·ℓc. |
| **STAAD generator** | Parametric STAAD.Pro command files (`.STD`) for shear wall, lift core, staircase, sunshade (chhajja) and slab-from-node-table. Open directly in STAAD.Pro. |
| **Import & automate** | Reads TXT design briefs, CSV/TSV node tables, ASCII DXF drawings and (best-effort) PDF briefs, then drives the modules. |
| **Saved designs** | Any footing module's live state can be saved (name + notes) to the built-in database and reloaded later. |

---

## What you can input

### 1. TXT design brief (also from PDF, best-effort)

Line-based, case-insensitive. `#` or `//` starts a comment. Sections end at the next `WORD:` or blank-value line.

```
PROJECT: PL column F2, community hall
MODULE: isolated

FOOTING: L=4.0, B=2.5, H=600
COLUMN: L=400, B=300
OFFSET: L=200, B=0

DL=600 LL=300 WL=0
ML=30 MB=0

SOIL: SBC=150, GAMMA_SOIL=18, DEPTH=1.5
MATERIAL: FCK=20, FY=415, COVER=50, BAR=12
FACTORS: GD=1.5, GL=1.5, GW=0
AUTO: SIZE=on, KERN=off, MATERIALS=off
```

`MODULE` routes the brief: `isolated`, `combined`, `strap`, `shear-wall`, `lift-core`, `stair`, `sunshade`, `slab`. Unknown keys are reported, never silently dropped.

### Variable guide

**Footing — isolated** (`MODULE: isolated`)

| Key | Meaning | Unit |
| --- | --- | --- |
| `FOOTING` | L, B, H (comma list) | m, m, mm |
| `COLUMN` | column size along L × along B | mm |
| `OFFSET` | column offset from footing centre (L, B; + = high-pressure side) | mm |
| `DL` / `LL` / `WL` | service dead / live / wind axial | kN |
| `ML` / `MB` | service moment → eccentricity along L / B | kN·m |
| `SBC` | net allowable bearing pressure | kPa |
| `GAMMA_SOIL` | soil unit weight (informational) | kN/m³ |
| `DEPTH` | founding depth below grade | m |

**Materials & factors** (all modules): `FCK` (MPa), `FY` (MPa), `COVER` (mm), `BAR` (mm), `GD`/`GL`/`GW` (IS 875 partial factors; presets 1.5(DL+LL), 1.2(DL+LL+WL), 1.5(DL+WL)).

**Auto flags**: `AUTO: SIZE=on` runs the sizing search on arrival; `MATERIALS=on` also auto-selects concrete grade (M20→M35), steel (Fe415/Fe500) and bar diameter; `KERN=on` restricts auto-size to full-contact sections.

**Combined** (`MODULE: combined`): `FOOTING: L,B,H` and two column sections —
`C1: DL=400, LL=200, X=600, LEN=400, WID=300` (X from the left edge, mm), same for `C2`.

**Strap** (`MODULE: strap`):
`F1: L=3.2, B=2.4, H=700, E1=550, COLL=400, COLB=300` (exterior footing; E1 = column offset toward the property line), `F2: L, B, H` (interior), `P1: DL, LL`, `P2: DL, LL`, `BEAM: W=400, D=750, SPAN=3600` (mm).

**STAAD generators** (`MODULE: shear-wall | lift-core | stair | sunshade`):

| Section | Keys |
| --- | --- |
| `WALL:` | `LEN` (m), `HT` (m), `TH` (mm), `MESH=nx×nz`, `DL` (kN/m top), `LL` (kN/m top), `H` (kN lateral, in-plane) |
| `CORE:` | `LEN`, `WID` (m), `TH` (mm), `STOREY` (m), `DL`/`LL` (kN per storey), `H` (kN along X) |
| `STAIR:` | `WAIST` (mm), `WID` (m), `BL`/`TL` (m landings), `RISE`/`TREAD` (mm), `STEPS`, `FIN` (kN/m²), `LL` (kN/m²) |
| `SHADE:` | `LEN` (m), `PROJ` (m), `TH` (mm), `SPACING` (m), `COL` (mm sq.), `BEAMW`/`BEAMD` (mm), `STUB` (m), `FF` (kN/m²) |

Applying a STAAD brief switches to the STAAD generator with the file already built.

### 2. Node table for slab generation (CSV / TSV / pasted from Excel)

A coordinate table of slab nodes/columns in **metres**:

```
node,x,y
1,0,0
2,5,0
3,5,4
4,0,4
5,2.5,0
6,2.5,4
```

- Header row optional (`node,x,y[,z]`); comma, semicolon, tab (direct Excel paste) or whitespace separated.
- The **unique X and Y ordinates** form the plate grid; nodes lying on grid intersections become slab supports (`PINNED` or `FIXED`).
- Slab parameters: thickness (mm), floor finish (kN/m²), live load (kN/m², IS 875 Table 1), fck — entered beside the table.
- Output: a STAAD `.STD` plate model with selfweight + finish (DL), live (LL) and the IS 875 combinations.

### 3. DXF drawing (ASCII)

- Export from AutoCAD/LibreCAD/BricsCAD as **R12 / ASCII DXF** (`SAVEAS` → DXF; binary DXF is not read).
- Parsed entities: `LINE`, `LWPOLYLINE` (closed or open), `POLYLINE`+`VERTEX`, `CIRCLE`, `TEXT`/`MTEXT`.
- Loose `LINE` segments are chained into closed loops by endpoint matching.
- The **largest closed outline is proposed as the footing** (bounding box → L × B); the **largest circle (or smallest other loop) as the column**; the column centroid offset becomes the eccentricity.
- Drawing units: choose metres or millimetres (auto-suggested from the drawing scale); the preview flips the DXF Y-axis to screen orientation.
- Geometry is sent to the Isolated module with load/soil/material defaults — edit them after import.

### 4. PDF brief (best-effort)

Text-based PDFs (print-to-PDF of a typed brief) are scanned for text streams; scanned/image PDFs return guidance instead of garbage. If extraction fails, copy the brief into a `.txt` file.

### 5. DWG / Excel (not read directly)

- **DWG** is a closed binary format — export `DXF` (R12/ASCII) from CAD and import that.
- **XLS/XLSX** — save the sheet as **CSV UTF-8** (or copy the range and paste directly into the node-table box).

---

## What Strudwin outputs

| Output | Where |
| --- | --- |
| Design checks with demand / capacity / utilisation (PASS / FAIL / **WITHHELD** states) | every module |
| Printable step-by-step calculation report (Print → PDF) | every module |
| CSV extract (inputs + checks + reinforcement schedule) | every module |
| Dimensioned plan + section drawing (SVG) | footing modules |
| Pressure distribution and V/M diagrams | footing modules |
| STAAD `.STD` command files | STAAD generator, node-table slab |
| Saved design records (name, notes, inputs JSON) | sidebar → Saved designs |

## Contact-model notes

- Compression-only, rigid footing, linear pressure plane `q = a + b·x + c·y` anchored at the compressed corner; kern (full contact) is closed-form; partial contact is solved by the shrink-on-tension iteration with a deterministic far-corner fallback; non-convergence / resultant beyond the edge / zero load → **WITHHELD**, never a wrong number.
- Regression invariant: with one moment zero and `e > D/6` the solver reproduces the exact uniaxial triangle `Lc = 3(D/2 − e)`, `q_max = 2P/(B·Lc)`.
- Pressures are **net** (footing self-weight and overburden excluded); moments entered as service values are amplified proportionally with the axial load factor blend.

## Verification

All engines are verified against hand calculations: contact invariants (uniaxial triangle, biaxial equilibrium closure), strap statics (F, q1, q2 exact), combined-footing diagram closure (V and M return to zero at the free ends), and STAAD load totals.
