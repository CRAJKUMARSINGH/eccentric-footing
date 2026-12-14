# Design Document — Footing DXF Drafting Module

## Overview

The feature adds CAD drafting output to the RAJAT VILLA footing pipeline: a
footing layout plan DXF, one detail sheet DXF per passing footing group, and a
bar bending schedule emitted as CSV and as a DXF table. Drafting is a pure
consumer of the design records produced by
`scripts/generate_edge_footing_designs.py`; it performs no design calculation.
The implementation mirrors the existing lift drafting pair
(`lift_drafting.py` + `lift_design.py`): a root library module owns DXF/BBS
generation, and the design generator invokes it behind an ezdxf availability
guard.

### Key decisions

1. **One new root module `footing_drafting.py`.** It follows the
   `lift_drafting.py` shape: module-level `LAYERS`, ezdxf `R2010` documents,
   millimetre units, closed axis-aligned polylines for pads/columns/straps.
   `footing_dxf.py` stays untouched: it is the *intake* rectangle extractor and
   must keep its current behaviour.
2. **Grid-relative layout coordinates.** The layout plan uses the support grid
   from `rajat_project.py` (`REFERENCE_GRID`, 3 × 4 node lattice = 7,620 ×
   12,180 mm centres) as its coordinate frame: node (i, j) maps to
   (i · 3810, j · 4060) mm, origin at the grid front-left node. Pads are placed
   at their column node with the record's `xp`/`yp` offset applied.
3. **Plot envelope as configuration.** Across the grid equals the plot
   (7,620 mm), so the envelope is `x ∈ [0, 7620]`. Longitudinally the plot is
   2,820 mm longer than the grid; the design assumes the surplus lies on the
   front (−y) side and exposes it as `FRONT_SURPLUS_MM = 2820`, giving
   `y ∈ [-2820, 12180]`. If survey confirms a different split, only this
   constant changes; the containment property is evaluated against the
   configured envelope.
4. **Boundary-safe placement with refusal.** Pad rectangles are derived from
   the record's projections. For corner/edge position classes the boundary-side
   projection must equal the footing cover (50 mm) within 1 mm; anything larger
   raises `BoundaryProjectionError` and no DXF is written (Requirement 2.2).
5. **Issued vs held outputs.** Detail sheets are generated only for records
   with `ok_all` true and `infeasible` false; held groups appear as HOLD rows
   in the BBS outputs. Every sheet carries a status stamp naming the open
   check, so nothing reads as a construction-issue drawing while ULS biaxial
   and strap verification items remain open.
6. **Atomic output set.** All files are written under staged names in the
   output directory (`RAJAT VILLA\FOOTING DESIGN\DXF\`, a new subfolder; the
   parent folder tree is never removed), verified by re-reading them with
   ezdxf, then atomically renamed. A verification failure raises and removes
   the staged files, so no partially verified set survives (Requirement 7.2).
7. **BBS lengths from geometry.** Scheduled bar length = pad dimension in the
   bar direction + 2 × development/anchorage allowance computed from bar
   diameter and grade per IS 456 anchorage rules used elsewhere in the repo —
   never parsed from report text.

## Architecture

```mermaid
flowchart TD
  G["scripts/generate_edge_footing_designs.py<br/>(design records: L,B,D,xp,yp,l,b,bars,straps,ok_all)"]
  R["rajat_project.py<br/>(REFERENCE_GRID, position classes)"]
  D["footing_drafting.py (new)"]
  V["collect_records() -> validate fields"]
  P["pad_geometry()/strap_geometry() -> boundary guard"]
  B["bar_items() -> BBS rows (geometry + anchorage)"]
  W1["write_layout_dxf()"]
  W2["write_detail_sheet()"]
  W3["write_bbs_csv()/write_bbs_dxf()"]
  F["verify_outputs() -> re-open with ezdxf"]
  O1["DXF/FOOTING_LAYOUT.dxf"]
  O2["DXF/FGn_DETAIL.dxf"]
  O3["DXF/FOOTING_BBS.csv + FOOTING_BBS.dxf"]
  O4["DXF/verification_report.json"]

  G -->|"after records, try/except ImportError"| D
  R --> D
  D --> V --> P --> W1
  P --> W2
  B --> W2
  B --> W3
  D --> B
  W1 --> O1
  W2 --> O2
  W3 --> O3
  W1 -->|"staged files"| F
  W2 --> F
  W3 --> F
  F --> O4
  F -->|"rename staged -> final"| O1
```

ezdxf is the only new runtime dependency and it is optional: when the import
fails the generator prints one skip line and completes all non-DXF outputs
exactly like `lift_design.py` does today.

## Components and Interfaces

New module `footing_drafting.py` (root, imported with repo-root `sys.path`
shim like other root libs):

```python
DXF_VERSION = "R2010"
FRONT_SURPLUS_MM = 2820          # configurable plot surplus on the front side
COVER_MM = 50
PLACE_TOL_MM = 1.0
LAYERS = {                        # names follow lift_drafting.py convention
    "FOOT-PAD": 3, "FOOT-COL": 5, "FOOT-STRAP": 7,
    "GRID": 8, "DIMS": 2, "NOTES": 2, "BBS-TABLE": 7, "TITLE": 7,
}
REQUIRED_FIELDS = ("name", "pos", "L", "B", "D", "xp", "yp", "l", "b",
                   "bars_x", "bars_y", "straps", "ok_all", "infeasible")

@dataclass(frozen=True)
class PadOutline:      # millimetres, grid frame
    x0: float; y0: float; x1: float; y1: float

@dataclass(frozen=True)
class BarItem:
    group: str; member: str; mark: str; dia_mm: int; shape: str
    count: int; spacing_mm: int; length_mm: float; weight_kg: float

def collect_records(results: list[dict]) -> list[dict]:
    """Validate REQUIRED_FIELDS per record; raise MissingDesignFieldError."""

def pad_geometry(rec: dict) -> PadOutline:
    """Pad rectangle at the record's grid node with xp/yp applied.
    Raises BoundaryProjectionError when a boundary-side projection exceeds
    cover by more than PLACE_TOL_MM."""

def envelope_mm() -> tuple[float, float, float, float]:
    """Configured plot envelope (x0,y0,x1,y1) used for containment."""

def bar_items(records: list[dict]) -> list[BarItem]:
    """BBS rows: issued-group bottom mesh both ways + strap main/stirrup bars;
    held groups contribute HOLD rows."""

def bar_length_mm(dim_mm: float, dia_mm: int) -> float:
    """dim + 2 × anchorage allowance from dia and steel grade."""

def write_layout_dxf(records: list[dict], path: Path) -> Path: ...
def write_detail_sheet(rec: dict, path: Path) -> Path: ...
def write_bbs_csv(items: list[BarItem], path: Path) -> Path: ...
def write_bbs_dxf(items: list[BarItem], path: Path) -> Path: ...
def verify_outputs(paths: list[Path], records: list[dict]) -> dict: ...
def generate_all(results: list[dict], out_dir: Path) -> dict:
    """Orchestrator: collect -> geometry/BBS -> staged writes ->
    verify -> atomic rename -> verification report dict."""
```

Generator integration (`scripts/generate_edge_footing_designs.py`):
`_generate_reports()` gains, after the design records are final and before
returning:

```python
try:
    import footing_drafting
    dxf_report = footing_drafting.generate_all(res, OUT_DIR / "DXF")
except ImportError as exc:                      # ezdxf (or module) missing
    print(f"DXF drafting skipped ({exc})")      # one line, no traceback
```

Status stamps: `write_detail_sheet` renders the group's status string
(pass, or the named open check such as "REVIEW — strap span exceeds limit")
as a NOTES-layer text block together with the drawing title, per Requirement
3.4.

## Data Models

Input — footing design record fields consumed (all read-only):
`name`, `pos` (corner/edge_x/edge_y/center), `L`, `B`, `D` (m), `xp`, `yp`
(column-centre offset from pad centre, m), `l`, `b` (column size, m),
`bars_x`/`bars_y` (bar count, diameter, spacing), `straps` (list of strap
results: target group, direction, span, section, main/stirrup bars),
`ok_all`, `infeasible`, status string.

Derived — drawing model: `PadOutline` rectangles (mm), column rectangles,
strap rectangles (endpoints at tied groups' column centres, width = strap
width), grid lines with bubble labels and 7,620/12,180 mm dimensions,
`BarItem` rows.

Outputs:
- `DXF/FOOTING_LAYOUT.dxf` — pads, columns, straps, grid, dimensions.
- `DXF/FG{n}_DETAIL.dxf` — one per issued group.
- `DXF/FOOTING_BBS.csv` — header
  `group,member,mark,dia_mm,shape,count,spacing_mm,length_mm,weight_kg`;
  HOLD rows carry `member="HOLD"`.
- `DXF/FOOTING_BBS.dxf` — the same rows as text/table entities on
  `BBS-TABLE`.
- `DXF/verification_report.json` — per file: path, entity counts, checks,
  status.

## Error Handling

- `MissingDesignFieldError(group, field)` — raised by `collect_records`;
  message names both (Requirement 5.2).
- `BoundaryProjectionError(group, side, measured_mm)` — raised by
  `pad_geometry` for any boundary-side projection above cover + tolerance;
  layout generation aborts before any file is renamed (Requirement 2.2).
- `DraftingVerificationError(file, check)` — raised by `verify_outputs`;
  staged files are deleted so no partially verified set remains
  (Requirement 7.2).
- ezdxf/module `ImportError` — caught in the generator; non-DXF outputs
  complete; one skip message; exit status unchanged (Requirement 6.1).
- All writers take explicit `path` arguments (no hidden globals), so tests run
  against temporary directories and never touch live project folders.

## Testing Strategy

Root pytest suite gains two modules (ezdxf-dependent tests are skipped with a
clear reason when ezdxf is absent, matching the optional-dependency design):

1. **Example/fixture tests** (`tests/test_footing_drafting.py`): run
   `generate_all` on the real RAJAT record set into a temp dir and assert —
   R2010 version stamp (1.6), layer names (1.5), grid line and dimension
   entities (1.4), detail sheet plan/section entities and bar callouts for a
   passing group (3.1, 3.2), status stamp text (3.4), BBS CSV schema (4.2),
   CSV/DXF row parity (4.3), verification report contents (7.3), output
   location and untouched folder tree (6.3).
2. **Edge-case tests** (same module): oversized boundary projection aborts
   layout with the named group and measurement (2.2); `ok_all=false` /
   `infeasible` records produce no sheet but a BBS HOLD row (3.3); a record
   with a removed field raises `MissingDesignFieldError` naming field and
   group (5.2); simulated ezdxf absence yields the skip message and complete
   non-DXF outputs (6.1); a corrupted staged DXF trips
   `DraftingVerificationError` and staged cleanup (7.2).
3. **Integration test**: invoke the generator's report entry point with
   `OUT_DIR` redirected to a temp dir and assert the drafting stage runs once,
   after design records exist, with no design recomputation observable
   (unchanged HTML/CSV outputs) (5.3).
4. **Property-based tests** (`tests/test_footing_drafting_props.py`) with
   Hypothesis, `max_examples >= 100` per property, driven by a synthetic
   record strategy (`st.records()`): randomized position classes, pad sizes
   with aspect ≤ 2, column offsets consistent with cover-only boundary
   projections, optional strap maps, randomized pass/hold flags.

## Correctness Properties

All properties below are universal over generated inputs from the synthetic
record strategy; DXF assertions read files back with ezdxf (round-trip).
Hypothesis is the property library (Python/pytest), with at least 100
iterations per property.

### Property 1: Layout round-trip counts

For every generated record set, re-opening the layout DXF yields exactly N
closed axis-aligned pad polylines and N column polylines where N is the record
count, all on the expected layers.
**Validates: Requirements 1.1, 7.1**

### Property 2: Placement equivalence

Every round-tripped pad rectangle equals the rectangle derived from its
record — same grid node, same `xp`/`yp` offset, same L/B extents — within 1 mm.
**Validates: Requirements 1.2**

### Property 3: Strap mapping invariant

The layout contains exactly one strap rectangle per strap-map edge; each spans
the tied groups' column centres along the declared direction with the strap's
beam width.
**Validates: Requirements 1.3**

### Property 4: Boundary cover-only projection

For corner/edge position classes, every round-tripped pad's projection beyond
the column face on each boundary side equals 50 mm within 1 mm.
**Validates: Requirements 2.1**

### Property 5: Plot containment

Every round-tripped pad rectangle lies wholly inside the configured plot
envelope.
**Validates: Requirements 2.3**

### Property 6: BBS coverage exactness

The multiset of BBS bar marks equals the union of bottom-mesh entries (both
directions) of issued groups plus main/stirrup entries of mapped straps; held
groups contribute HOLD rows and no mesh rows.
**Validates: Requirements 4.1**

### Property 7: BBS length equivalence

Each scheduled length equals an independent recomputation
`bar_length_mm(pad dimension, dia)` within 0.5 mm, and weight equals the
repo's per-diameter unit-weight formula within tolerance.
**Validates: Requirements 4.4**

### Property 8: Sourcing metamorphism

Mutating exactly one record field (for example `L` or a bar count) changes
exactly the corresponding drawn geometry/schedule values and leaves all other
outputs unchanged.
**Validates: Requirements 5.1**

### Property 9: Idempotent regeneration

Generating twice from identical records produces identical CSV bytes and
identical DXF entity sequences after normalizing handles and header
timestamps.
**Validates: Requirements 6.2**

Requirements 1.4, 1.5, 1.6, 3.1, 3.2, 3.4, 4.2, 4.3, and 7.3 are covered by
example tests; 2.2, 3.3, 5.2, 6.1, and 7.2 by edge-case tests; 5.3 by the
integration test; and 6.3 by the filesystem smoke check. Every requirement in
`requirements.md` is thereby mapped to at least one executable check.
