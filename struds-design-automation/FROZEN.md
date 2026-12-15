FROZEN — canonical tree is src/struds/. Port target only, do not edit.

## Status

`src/struds/` is the tree under test contract. This directory is a previous
generation, frozen mid-flight; it is not a copy that drifted and it is not kept
in step.

Concretely: the canonical tree carries `components/`, `codes/`, `units/`,
`explain/` and `rules/` packages that have no counterpart here, while
`design/`, `binder/`, `draw/`, `sched/`, `opt/`, `projects/`, `review/`, `web/`,
`diff.py`, `doctor.py`, `txn.py`, `pipeline.py`, `column_symmetry.py`,
`grouping.py` and `gate.py` exist only in this tree. (`design/` exists in both
now — canonical grew its own; R07 compares top-level entries, so only entries
the canonical tree lacks count.)

## Rules

1. The only CI that gates a merge is `.github/workflows/verify.yml` at the root,
   and it tests the canonical tree.
2. `.github/workflows/packaged.yml` tests this tree and only this tree, scoped by
   `working-directory`. It is blocking: the frozen layer is not allowed to rot.
   The distribution here is named `struds-legacy` and installs into its own
   environment. Do not `pip install -e` both layers together: they share the
   import name `struds` and the console script, so whichever installed last wins.
3. `tools.gate_repo` gate `R07` holds the packaged-only entry set as a frozen
   list. A new entry here that the canonical tree lacks fails the gate — the gap
   may not grow.
4. Do not add a module to both trees. A module that has to change goes canonical
   and this tree keeps its old copy until the layer is retired.

## Retiring it

The layer is retired when `design/`, `binder/` and `draw/` have canonical
equivalents, at which point `PACKAGED_ONLY` in `tools/gate_repo.py` empties and
this directory is deleted.
