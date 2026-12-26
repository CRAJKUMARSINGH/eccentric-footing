# Numeric tolerance policy

Every `pytest.approx` in a property file cites a section here. A tolerance with
no stated reason is a coin flip and belongs in review.

## §1 Geometry — 25 mm (pinned fixtures 0 mm)
Pads round to 25 mm via `GROW_PLAN_MM` / `GROW_DEPTH_MM`, so 25 mm absorbs one
rounding step and cannot hide a step change. A pinned fixture states geometry
outright, so it gets 0 mm and compares exactly.

## §2 Pressure — 0.5 kPa
Below the precision a schedule reports (whole kPa). Larger drift is visible on a
drawing.

## §3 Contact fraction — 0.002
One part in 500. Above float noise (1e-15), below engineering meaning: the 2/3
floor is 0.667 and nothing sits within 0.002 of it without a pinned fixture.

## §4 Stress — 0.005 MPa
Three decimals of a shear or bearing stress. `tau_c` and `0.45 fck` both land in
the 0.6–4.5 MPa band, so 5 kPa is 0.1–0.8 % — tight enough to catch a
coefficient, loose enough to survive float ordering.

## §5 Ratios, factors, algebraic identities — 1e-9 absolute, or 1e-6 relative
`ks`, `beta`, kern offsets. These are identities, not measured quantities, so
they get epsilon.

## §6 Continuity across a boundary — 2 % relative
A single step either side of a branch point. The band is wide because the point
is that the curve does not jump, not that it is flat.

## §7 Forbidden
Status, `governing`, `feasible`, arrangement, enum members, hold ids,
`deck_sha256`. A tolerance on any of these is a decision to stop noticing.

## Changing a tolerance
State in the PR which physical precision changed. Golden fixtures carry
`tolerance.rationale` citing a section here.
