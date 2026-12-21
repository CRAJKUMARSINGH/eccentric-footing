# Requirements Document

## Introduction

The RAJAT VILLA pipeline currently derives each footing group's plan position
from a hand-coded constant: `rajat_project.REFERENCE_GRID` maps nodes 1–10 to
grid lattice positions, and `footing_drafting.FG_NODE` maps FG1–FG10 to
(i, j) nodes based on the position classification resolved on 2026-12-11.
AGENTS.md still records the underlying gap: the FG→column-node and
edge-direction map has never been extracted from the source model data, only
asserted. If the STAAD/STRUDS source changes (member renumbering, support
relocation, schedule regrouping), the drafting and strap layouts silently
drift from reality because nothing re-derives the map from source.

This spec closes that gap with a source-derived extractor: parse the fixed
STAAD model (`RAJAT FIXED.std` joints/supports), the STRUDS footing schedule
(`RAJATFDR.html`, UTF-8) and the detailed STRUDS report
(`DETAILED FOOTING DESIGN.html`, cp1252), derive each footing group's column,
grid node, plan coordinates and boundary classification from those sources, and
cross-check the derived map against the verified classification already used by
the design tools. The extractor writes a single JSON artifact that becomes the
source of truth consumed by `footing_drafting` and the strap design loop, with
the hand-coded constants retained only as a cross-check reference.

## Glossary

- **FG Boundary Mapping Module**: the new extraction component (root library
  module plus tests) that derives and validates the FG position map.
- **Source Model**: `design-projects/rajat-villa/input/RAJAT_FIXED.std` — the STAAD export with
  joints, members and the ten fixed supports.
- **Footing Schedule**: `design-projects/rajat-villa/input/RAJATFDR.html` — UTF-8 STRUDS footing
  schedule linking footing groups FG1–FG10 to column designations.
- **Detailed Report**: `design-projects/rajat-villa/input/DETAILED FOOTING DESIGN.html` — cp1252
  STRUDS report with per-group loads and column geometry.
- **Derived Map**: the extractor's output mapping each FG to its column id,
  node index, grid lattice position (i, j), plan coordinates in millimetres,
  position class, and boundary side list.
- **Verified Classification**: the position classes recorded in AGENTS.md and
  encoded in `rajat_project` (corners FG1/FG3/FG8/FG10; edges FG4–FG7;
  interior FG2/FG9) and `footing_drafting.FG_NODE`.
- **Map Artifact**: `fg_boundary_map.json` — the persisted Derived Map.
- **Boundary Side**: one of `left`, `right`, `front`, `rear` — grid-extreme
  sides on which a footing's column sits.

## Requirements

### Requirement 1: Source model parsing

**User Story:** As a checking engineer, I want the extractor to read support
nodes and their coordinates directly from the STAAD model, so that the plan
positions come from source data rather than from a hand-maintained constant.

#### Acceptance Criteria

1.1 THE FG Boundary Mapping Module SHALL parse the fixed STAAD model
(`RAJAT_FIXED.std`) and extract every fixed-support node with its plan
coordinates (X, Y) and node number.

1.2 THE FG Boundary Mapping Module SHALL parse the footing schedule
(`RAJATFDR.html`, UTF-8) and extract the footing group identifiers with their
linked column designations and reported service and ultimate loads.

1.3 THE FG Boundary Mapping Module SHALL parse the detailed STRUDS report
(`DETAILED FOOTING DESIGN.html`) using cp1252 decoding and extract each
footing group's column dimensions and working/ultimate loads.

1.4 IF any expected section is absent or yields zero entries, THEN THE FG
Boundary Mapping Module SHALL raise a reportable extraction error naming the
source file and the missing section.

### Requirement 2: Derived map construction

**User Story:** As a structural engineer, I want each footing group mapped to
its column, node and plan coordinates from parsed source data, so that layout,
drafting and strap routing all use one verified map.

#### Acceptance Criteria

2.1 THE FG Boundary Mapping Module SHALL link every footing group to its
column designation using the schedule linkage, and to a support node using the
coordinate lattice derived from the parsed supports.

2.2 THE FG Boundary Mapping Module SHALL assign each footing group a grid
lattice position (i, j) derived from ordering the parsed support coordinates
by distinct X values and distinct Y values.

2.3 THE FG Boundary Mapping Module SHALL compute each footing group's plan
coordinates in millimetres from the parsed source coordinates, normalised to
the front-left grid origin, without using any hand-coded per-FG constant.

2.4 THE FG Boundary Mapping Module SHALL classify each footing group's
position class (corner, edge, interior) from its lattice position on the
grid extremes, and SHALL derive its boundary side list from the same lattice
extremes.

2.5 THE FG Boundary Mapping Module SHALL include every footing group FG1–FG10
in the Derived Map exactly once, and SHALL treat an absent or duplicate group
as an extraction error.

### Requirement 3: Cross-check against the verified classification

**User Story:** As a checking engineer, I want the derived map compared
against the existing verified classification, so that a silent drift between
source data and the design tools is caught loudly.

#### Acceptance Criteria

3.1 THE FG Boundary Mapping Module SHALL compare the Derived Map's position
classes and node assignments against `rajat_project`'s verified position map
and `footing_drafting.FG_NODE`.

3.2 WHEN the Derived Map disagrees with the verified classification for any
footing group, THEN THE FG Boundary Mapping Module SHALL raise a reportable
mismatch error naming the group, the derived value and the verified value,
and SHALL NOT write the Map Artifact.

3.3 THE FG Boundary Mapping Module SHALL expose the cross-check result (match
count, mismatch list) as part of its return value for logging and tests.

### Requirement 4: Map artifact consumption

**User Story:** As a maintainer, I want drafting and strap routing to read the
FG position map from the extracted artifact, so that all layout outputs share
one source of truth derived from the model.

#### Acceptance Criteria

4.1 THE FG Boundary Mapping Module SHALL write the Derived Map to
`fg_boundary_map.json` containing, per footing group: name, column id, node
number, lattice position (i, j), plan coordinates in millimetres, position
class and boundary sides.

4.2 WHEN `footing_drafting` resolves a footing group's grid node, THE module
SHALL read the Map Artifact when present and SHALL fall back to its built-in
constants only when the artifact is absent.

4.3 WHEN the strap design loop routes straps between footing groups, THE
generator integration SHALL resolve tied-group node positions through the same
Map Artifact-backed lookup.

4.4 THE FG Boundary Mapping Module SHALL write the Map Artifact atomically
(staged file then rename) so that an interrupted run never leaves a partial
artifact.

### Requirement 5: Determinism and verification

**User Story:** As a checking engineer, I want extraction to be deterministic
and verified against the source, so that repeated runs cannot produce
inconsistent maps.

#### Acceptance Criteria

5.1 WHEN extraction runs twice against unchanged source files, THE FG Boundary
Mapping Module SHALL produce byte-identical Map Artifacts.

5.2 THE FG Boundary Mapping Module SHALL expose a verification report listing
per-source entry counts (supports parsed, schedule groups parsed, report
groups parsed) and the cross-check status.

5.3 THE FG Boundary Mapping Module SHALL perform all file reads read-only and
SHALL NOT modify any source model, schedule or report file.

## Out of Scope

- Re-running STRUDS/STAAD analysis or regenerating the source files.
- Changing pad or strap design logic; only the position/node lookup changes.
- The biaxial column section capacity check (separate spec:
  `biaxial-column-check`).
