# Requirements Document

## Introduction

RAJAT VILLA footing analysis and edge/corner pad sizing already run in
`scripts/generate_edge_footing_designs.py`, but the project has no structural
drafting output for footings: reports are HTML/PDF only, and construction-issue
drawings cannot be produced from the repository. This spec defines a DXF drafting
feature that turns the footing design records into issue-ready CAD deliverables:

1. A footing **layout plan DXF** placing all pads, columns, strap beams, grid
   lines and overall dimensions on the support-grid coordinate system.
2. A **detail sheet DXF per footing group** containing a plan view, a section
   view, bar callouts and pad dimensions.
3. A **bar bending schedule (BBS)** emitted both as a DXF table and as a CSV
   file.

The feature follows the existing lift-drafting precedent (`lift_drafting.py` +
`lift_design.py`): ezdxf-based, R2010 DXF, millimetre units, named layers, and a
graceful skip when ezdxf is unavailable. Drafting consumes design results; it
never re-derives them. Design completeness (ULS biaxial section check, strap
verification) remains out of scope here and sheets must carry status flags so
unverified items cannot be mistaken for signed-off construction drawings.

## Glossary

- **DXF Drafting Module**: the new drafting component (a root library module
  mirroring `lift_drafting.py`, plus generator integration) that converts
  design records into DXF and BBS deliverables.
- **Footing Design Record**: the per-group result dictionary produced by
  `scripts/generate_edge_footing_designs.py` (`L`, `B`, `D`, `xp`, `yp`, `l`,
  `b`, bar selections, strap results, `ok_all`, position class).
- **Footing Group (FG)**: one STRUDS footing group FG1–FG10 in the RAJAT VILLA
  schedule.
- **Layout Plan DXF**: a single DXF file showing every footing pad, column
  outline, strap beam, grid line and dimension in plan.
- **Detail Sheet DXF**: a per-FG DXF file with a footing plan view, a section
  view, bar callouts and dimensions.
- **Bar Bending Schedule (BBS)**: the schedule of reinforcement bars (mark,
  diameter, shape, spacing/count, length, weight) covering footing bottom mesh
  both ways and strap main/stirrup bars.
- **Strap Beam**: the grade beam tying a boundary footing to an interior or
  opposite-edge footing, as listed in the generator's strap map.
- **Position Class**: corner, edge-X, edge-Y or interior classification of an
  FG in the boundary map.
- **Support Grid**: the 7,620 × 12,180 mm column-centreline grid verified by
  `rajat_project.py` against `RAJAT_FIXED.std`.
- **DXF Round-Trip**: reading a generated DXF back with ezdxf and extracting
  geometry/entities for verification against the source design records.

## Requirements

### Requirement 1: Layout plan DXF

**User Story:** As a structural engineer, I want one DXF plan showing every
footing pad, column and strap beam in its true grid position, so that I can
coordinate the foundation layout with the site and the rest of the drawing set.

#### Acceptance Criteria

1.1 THE DXF Drafting Module SHALL generate a layout plan DXF that contains one
closed rectangular polyline per footing pad (10 pads) and one closed rectangular
polyline per column outline (10 columns), drawn in millimetre units.

1.2 WHEN the layout plan DXF is generated, THE DXF Drafting Module SHALL place
each pad so that its column sits at the pad position implied by the footing
design record's column offset (`xp`, `yp`), within a 1 mm tolerance.

1.3 THE DXF Drafting Module SHALL draw every strap beam in the strap map as a
beam-width rectangle along the centrelines of the two tied footing groups.

1.4 THE DXF Drafting Module SHALL draw the support-grid lines with grid bubble
labels and overall grid dimensions (7,620 mm across, 12,180 mm longitudinal).

1.5 THE DXF Drafting Module SHALL organise layout plan entities into named
layers (pads, columns, straps, grid, dimensions, text) following the layer-name
convention of `lift_drafting.py`.

1.6 THE DXF Drafting Module SHALL write DXF files in the R2010 format.

### Requirement 2: Boundary-safe pad placement

**User Story:** As a checking engineer, I want the layout plan to reproduce the
boundary-side cover-only overhang of every edge and corner footing, so that the
drawing cannot show a pad crossing the plot line.

#### Acceptance Criteria

2.1 WHILE a footing group is classified corner or edge, THE DXF Drafting Module
SHALL place its pad so that the projection beyond the column face on each
boundary side equals the footing cover (50 mm), within a 1 mm tolerance.

2.2 IF a footing design record carries a non-cover projection on a boundary
side, THEN THE DXF Drafting Module SHALL refuse to generate the layout plan DXF
and report the offending footing group and the measured projection.

2.3 THE DXF Drafting Module SHALL keep every generated pad footprint inside the
plot boundary implied by the support grid plus the agreed front set-back.

### Requirement 3: Per-group detail sheet DXFs

**User Story:** As a structural engineer, I want one detail sheet DXF per
footing group with a plan view, a section view and bar callouts, so that each
footing can be detailed and checked in CAD.

#### Acceptance Criteria

3.1 WHEN a footing design record has `ok_all` true, THE DXF Drafting Module
SHALL generate one detail sheet DXF for that footing group containing a pad plan
view with column outline and projections dimensioned, and one section view
showing pad depth, cover and bar placement.

3.2 THE DXF Drafting Module SHALL annotate each detail sheet with the footing
group's bar callouts (bar mark, diameter, number of bars or spacing) for the
bottom mesh in both directions.

3.3 IF a footing design record has `ok_all` false or is marked infeasible, THEN
THE DXF Drafting Module SHALL NOT generate a detail sheet for that group and
SHALL list the group with a hold status in the bar bending schedule output.

3.4 THE DXF Drafting Module SHALL stamp every detail sheet with a status note
recording the design-basis status of its footing group (pass, or the specific
open check), so that no sheet can be mistaken for a signed-off construction
drawing while ULS biaxial and strap verification items remain open.

### Requirement 4: Bar bending schedule

**User Story:** As a site engineer, I want a bar bending schedule covering all
footing reinforcement, so that bars can be ordered, cut and bent from one
document.

#### Acceptance Criteria

4.1 THE DXF Drafting Module SHALL generate a bar bending schedule covering the
bottom mesh of every issued footing group (both directions) and the main and
stirrup bars of every strap beam in the strap map.

4.2 THE DXF Drafting Module SHALL emit the bar bending schedule as a CSV file
with one row per bar mark and columns for footing group, bar mark, member,
diameter, shape, number, spacing, length and total weight.

4.3 THE DXF Drafting Module SHALL also render the same bar bending schedule as
a DXF text/table entity in a dedicated schedule DXF file.

4.4 THE DXF Drafting Module SHALL compute each bar's scheduled length from the
pad geometry and development anchorage, not from rounded report text.

### Requirement 5: Single source of design truth

**User Story:** As a maintainer, I want drafting to read footing geometry and
reinforcement only from the footing design records, so that drawings can never
disagree with the design calculations.

#### Acceptance Criteria

5.1 THE DXF Drafting Module SHALL obtain all pad geometry, column sizes,
positions, depths and bar selections exclusively from the footing design records
produced by the edge/corner footing generator.

5.2 IF a value required for drafting is missing from a footing design record,
THEN THE DXF Drafting Module SHALL fail that footing group's output with an
explicit missing-field error naming the field and the group.

5.3 WHEN the edge/corner footing generator runs, THE generator integration
SHALL invoke the DXF Drafting Module after design records are complete, without
re-running any design calculation.

### Requirement 6: Dependency handling and repeatability

**User Story:** As a user on a machine without ezdxf, I want report generation
to keep working and to tell me that DXF output was skipped, so that a missing
optional dependency never blocks the design pipeline.

#### Acceptance Criteria

6.1 IF the ezdxf package is unavailable, THEN THE generator integration SHALL
complete all non-DXF outputs, print one message stating that DXF drafting was
skipped, and exit without a traceback.

6.2 WHEN the drafting outputs are regenerated from unchanged design records, THE
DXF Drafting Module SHALL produce byte-identical DXF and CSV outputs (excluding
DXF header timestamps and handles).

6.3 THE DXF Drafting Module SHALL write all outputs under the existing footing
design output directory, keeping the folder structure intact.

### Requirement 7: Output verification

**User Story:** As a checking engineer, I want generated DXF files verified by
reading them back, so that a corrupt or incomplete drawing set is caught before
issue.

#### Acceptance Criteria

7.1 WHEN DXF outputs are written, THE DXF Drafting Module SHALL re-open each
DXF with ezdxf, confirm it parses without error, and confirm the layout plan
contains exactly 10 pad polylines and 10 column polylines.

7.2 WHEN a verification check fails, THE DXF Drafting Module SHALL raise a
reportable error naming the file and the failed check, and SHALL leave no
partially verified output set behind.

7.3 THE DXF Drafting Module SHALL expose a verification report listing each
output file with its entity counts and verification status.

## Out of Scope

- The signed-off PDF design binder and PDF/A-2b compilation (separate binder
  feature).
- Completion of the open design items themselves (biaxial section check,
  strap beam ULS verification, founding-depth reference confirmation): drafting
  surfaces their status; it does not close them.
- STAAD/STRUDS desktop automation and the React footing calculator.
