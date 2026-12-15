# Requirements Document

## Introduction

The RAJAT VILLA column groups carry biaxial moments (for example FG4–FG7 with
WMx and WMy both present, and FG9 with WMx only), and AGENTS.md lists the
biaxial column check among the open items that must close before construction
sign-off. The repository already contains a verified biaxial strain-compatibility
solver — Doug Jenkins' `py_UmomBiax` in `py_RC_Design_pkg/RC_design.py` — but it
expects pyxll-style `ConcA/Reo/Loads` arrays and an axial load, and the repo
notes it is not a drop-in for footing slab bending. No tool currently computes
biaxial capacity for the RAJAT VILLA column sections and compares it with the
reported demands.

This spec builds a dedicated biaxial section-check capability for the RAJAT
VILLA column groups: construct the rectangular column section model (size,
cover, bar layout, M20/Fe415) from the rationalised column design data, port
or wrap the strain-compatibility solver to compute uniaxial and biaxial moment
capacities at the group's axial load, verify the solver against closed-form
uniaxial cases and against the reference py_RC package before trusting it, and
report capacity/demand ratios with PASS/FAIL per column group.

## Glossary

- **Biaxial Check Module**: the new component (root library module plus
  tests) that builds column section models and performs biaxial capacity
  checks.
- **Column Section Model**: the rectangular reinforced-concrete section
  (breadth, depth, cover, bar diameter and layout, M20 concrete, Fe415 steel)
  for one rationalised column group.
- **Strain-Compatibility Solver**: the section analysis routine that computes
  moment capacity at a given axial load by enforcing plane-sections-remain-plane
  equilibrium, following the `py_UmomBiax` method.
- **Reference Solver**: `py_RC_Design_pkg/RC_design.py` (`py_UmomBiax`), used
  only as a benchmark oracle.
- **Demand Pair**: the reported factored moments (Mu_x, Mu_y) for a column
  group, derived from the verified working moments by the load factor.
- **Capacity Pair**: the solver-computed ultimate moment capacities
  (Mu_cap_x, Mu_cap_y) at the group's factored axial load.
- **Interaction Check**: the biaxial verification comparing the Demand Pair
  with the Capacity Pair using a strain-compatibility interaction surface or a
  validated load-contour relation.
- **Column Group**: one rationalised RAJAT VILLA column group (A–E families
  with b ∈ {230, 300} and l ∈ {300, 450, 525, 600}).

## Requirements

### Requirement 1: Column section model construction

**User Story:** As a structural engineer, I want each column group's reinforced
section built explicitly from the rationalised design data, so that capacity is
computed on the section that will actually be built.

#### Acceptance Criteria

1.1 THE Biaxial Check Module SHALL construct a Column Section Model for every
rationalised column group from `design_data.py`, including breadth, depth,
cover, bar diameter, bar count and layout, concrete grade M20 (or the grade
recorded in the design data) and steel grade Fe415.

1.2 THE Biaxial Check Module SHALL validate each constructed section (positive
dimensions, bar layout inside cover limits, minimum and maximum steel per
IS 456 Cl 26.5.3) and SHALL mark a section invalid with a named error when
validation fails.

1.3 THE Biaxial Check Module SHALL expose the constructed sections for
inspection and testing independently of the capacity computation.

### Requirement 2: Strain-compatibility capacity computation

**User Story:** As a checking engineer, I want biaxial moment capacities
computed by strain compatibility at each group's axial load, so that the check
reflects real section behaviour rather than an unvalidated approximation.

#### Acceptance Criteria

2.1 THE Biaxial Check Module SHALL compute uniaxial capacity about each axis
(Mu_cap_x, Mu_cap_y) at a specified axial load for every Column Section Model
using a strain-compatibility solver following the `py_UmomBiax` method.

2.2 THE Biaxial Check Module SHALL compute the biaxial interaction between
axes at the same axial load, either by tracing the strain-compatibility
interaction curve or by a load-contour relation validated per Requirement 3.

2.3 WHEN the axial load for a group is absent from the design data, THE Biaxial
Check Module SHALL mark that group's capacity computation SKIP with the missing
input named, and SHALL exclude it from PASS/FAIL aggregation.

2.4 THE solver SHALL converge to equilibrium within configurable strain and
force tolerances, and SHALL report non-convergence as a SKIP with diagnostics
rather than a silent PASS.

### Requirement 3: Benchmark validation before use

**User Story:** As a responsible engineer, I want the solver benchmarked
against the reference package and closed-form cases, so that no biaxial PASS
mark is issued on an unvalidated solver.

#### Acceptance Criteria

3.1 THE Biaxial Check Module SHALL include a benchmark that reproduces a
closed-form singly-reinforced uniaxial case (rectangular section, known Ast,
zero axial load) and SHALL require agreement within 2 %.

3.2 THE Biaxial Check Module SHALL include a benchmark against the reference
solver (`py_RC_Design_pkg` `py_UmomBiax`) on at least one representative
section and load point, and SHALL require agreement within 5 % or SHALL
record the deviation as an unresolved calibration finding that blocks PASS
marks for biaxial results.

3.3 IF the reference package cannot be imported in the running environment,
THEN THE Biaxial Check Module SHALL record the benchmark as SKIP and SHALL
label all biaxial capacity results as benchmark-pending.

### Requirement 4: Interaction check and reporting

**User Story:** As a checking engineer, I want per-group capacity/demand
ratios with PASS/FAIL under biaxial interaction, so that sign-off can see at a
glance which column groups are adequate.

#### Acceptance Criteria

4.1 THE Biaxial Check Module SHALL compare each group's Demand Pair with its
Capacity Pair using the validated biaxial interaction relation, and SHALL
compute capacity/demand ratios for both axes and the interaction utilization.

4.2 THE Biaxial Check Module SHALL mark each group PASS when all ratios are at
or below unity and FAIL otherwise, with the governing ratio identified.

4.3 THE Biaxial Check Module SHALL emit a per-group schedule (HTML and CSV)
listing section, axial load, demands, capacities, ratios, benchmark status and
overall status, using the staged-then-atomic write pattern used elsewhere in
the repo.

4.4 WHEN the generator integration runs after column design data is complete,
THE integration SHALL invoke the Biaxial Check Module once per run and append
its results to the design outputs without re-running any sizing calculation.

### Requirement 5: Solver behavioural invariants

**User Story:** As a maintainer, I want the solver's structural behaviour
verified by property-based tests, so that regressions in the section solver
are caught independently of the RAJAT fixture.

#### Acceptance Criteria

5.1 THE Biaxial Check Module's test suite SHALL include property-based tests
with at least 100 iterations per property covering: uniaxial capacity
monotonically non-decreasing in provided steel area; symmetric sections
yielding equal capacities about both principal axes; capacity monotonic in
axial load up to the balanced point; and the biaxial interaction point lying
on or inside the uniaxial capacity envelope.

5.2 THE Biaxial Check Module SHALL perform no design modification of its own;
it reads design data and reports checks only.

## Out of Scope

- Redesigning column sections or bars when a check FAILs (reporting only).
- The P≈0 footing-section strain-compatibility model (separate future spec
  per AGENTS.md).
- STRUDS/STAAD automation and load-combination re-derivation.
