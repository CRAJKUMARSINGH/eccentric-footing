# Tutorial — revise an existing design

**Goal.** Change a design that already exists: a frozen prior issue plus an
authorized change, or review findings that must be closed. The deliverable is a
new revision with the original preserved, every affected member re-checked, and
the reason for each change on record.

**Engine.** The procedure is `docs/RCC-MEMBER-REVISION.md` (the standing beam
and column revision standard). The tooling is the `struds` CLI (`group`, `apply`,
`undo`, `review`) and the Jinalaya revision pipeline under
`design-projects/rajat-villa/jinalaya/`. Parts need STRUDWIN/STAAD; those are
marked **desktop-only**.

A revision in the design register follows the sequence **A, B, D through Z**: you
skip the fresh-design review step C and instead freeze an existing issue at B.

## Before you start

You need two things the repository insists on:

1. The exact frozen prior issue — model, calculations, drawings, and the signed
   change request. Keep it. Do not edit it.
2. A change, expressed as a set of findings or a client instruction, each mapped
   to the members, loads, reactions, sheets and tests it touches.

Never carry a PASS across members or projects. The trial sequence is reusable;
the verified outcome belongs to one model revision only.

## Step 1 — freeze the baseline (B)

Archive the prior issue and record its id. A revision requires a distinct prior
issue id: you cannot revise "the current model" unless you can name the exact
version you started from. Write the change request down before editing anything.

## Step 2 — define the changes (D)

Map each change or finding to affected members, load paths, reactions,
foundations, sheets and tests. This is where you decide which members are even in
scope. Record why unaffected work is retained.

## Step 3 — diagnose before you resize

Match the observation to the required action. The two common beam cases are
different, and only one is a sizing problem:

| Observation | Required action | Stop when |
| --- | --- | --- |
| Stirrup spacing warning only | Keep the layout, try the next larger link (10, 12, 16 mm), then the next leg count (4, 6, 8) | No arrangement fits while meeting every spacing rule |
| Beam exceeds maximum shear resistance | Revise the section, then reanalyse | Extra links never cure a concrete shear-capacity failure |
| Column over the steel target | Trial a practical cage within the 4% ceiling | Required or provided steel exceeds the governing cap |
| Column fails biaxial interaction | Review concurrent actions, axes, slenderness, second order | A smaller percentage alone cannot clear it |

Never use **Ignore** to clear a shear failure. A cleared dialog is not a design
approval.

## Step 4 — beam and column decision sequence

For a beam:

1. Spacing warning: trial 10, 12, 16 mm link diameter, then 4, 6, 8 legs. One
   active option at a time. Read back the actual diameter, leg count and spacing.
2. Maximum shear failure: keep grades, resize the section (Step 5). Recompute
   flexure, compression steel, ductility, serviceability, torsion, development
   and joint anchorage after each change.

For a column:

1. Provided percentage is `100 x sum of actual bar areas / gross area`. The 4.0%
   project ceiling stands; 4.0093% exceeds 4.0%. Provide the value the check
   needs, never the software maximum field.
2. At the governing station use concurrent `Pu`, `Mux`, `Muy` from one
   combination, then check IS 456 Cl 39.6:
   `(Mux/Mux1)^an + (Muy/Muy1)^an <= 1.0`.
3. If it still fails, resize in the relevant local direction (Step 5).

## Step 5 — the shared section trial order

This is the owner's search order, not a universal code rule. Each arrow needs a
fresh check and a persistent failure. Stop at the first feasible candidate.

- Raise any width below 300 mm to 300 mm at the same depth.
- Then depth by 150 mm, width by 50 mm once, then depth by 100 mm per trial.

```text
Beam   230 x 450 -> 300 x 450 -> 300 x 600 -> 350 x 600 -> 350 x 700
Column 230 x 300 -> 300 x 300 -> 300 x 450 -> 350 x 450 -> 350 x 550
```

A larger beam raises joint and column demands; a larger column changes stiffness
and footing reactions. A local redesign has no authority to close the global
loop by itself.

## Step 6 — group only after individual analysis

Grouping beams or columns for one shared detail is legal only after every member
in the group is analysed on its own. The read-only screen is:

```powershell
$env:PYTHONPATH='src'
python -m struds.cli group fixtures/rajat_villa.txt
```

It reads the instruction DSL, not a STAAD `.std`, and prints candidate groups:

```text
COMPONENT GROUPING REVIEW
Comparison of declared properties. Grouping does not approve a common design.

CG-1 | Column | candidate only
  Members: C1, C3
  Shared inputs: concrete=M25; steel=FE415; section_mm=(230, 300); ...
  Review before adopting a common detail: effective lengths, axial load and
  biaxial moment combinations, and detailing
...
BG-1 | Beam | candidate only
```

`candidate only` is the point: matching inputs are not a common design. Compare
the corresponding signed actions at the same stations and combinations before
adopting a shared mark, and split the group if any member fails.

## Step 7 — apply the change transactionally

Record each attempt as a row (run, member, combination, original section, trial
section, demand, capacity, decision, reason, reviewer). Apply changes through the
transactional path so a wrong change can be reverted:

```powershell
python -m struds.cli apply change.json --dry-run   # preview
python -m struds.cli apply change.json --note "P1: link dia 8->10"
python -m struds.cli undo <txid>                   # revert one transaction
```

`--dry-run` previews; `--note` records why. `undo` takes the transaction id that
`apply` printed, so nothing is silently destructive.

## Step 8 — re-analyse and reconcile

Re-run the affected analysis and design after every section change, then return
the changed sections, masses and reactions to the global model. Repeat until the
analysed and detailed sections match and the whole affected system passes:
drift, stability, adjacent members, foundations, punching, bearing and setback.
Reopen the earliest affected decision after a change, and require an independent
reviewer before preparing binders.

**Desktop-only.** The re-analysis itself is the live STRUDWIN/STAAD pass. Follow
[the desktop runbook](../../STRUDS-RUNBOOK.md) for the attested run and receipts,
and the register at `/workflow` for the D-through-Z record. Not run here.

## Step 9 — record and release

For each attempt retain one row. Missing evidence stays BLOCKED.

```text
run | model hash | revision | storey | member/group | nodes | local axes | station
combination | Pu | Mux | Muy | Vu | torsion | units | original section | trial section
grade | cover | bars | link diameter/legs/spacing | required % | provided % | cap
interaction before/after | shear demand/capacity | warning | decision | reason
analysis hash | calculation reference | report path | reviewer | date
```

Each row is TRIAL, FAIL, BLOCKED or VERIFIED. The register grade at
`python -m struds.cli review --project <id> --rev <rev>` ties the revision to its
hold or clear status:

```text
review PE_1 HOLD
```

## How Jinalaya versions a revision

The Jinalaya pipeline keeps each revision as a numbered deck: `jinly0.std` (the
submitted baseline), then `jinly1`, `jinly2`, and so on, each with a
`_compare.json` against the previous and a `_revision.json` describing the
change. `reviseN.py` scripts produce the next deck. This is the concrete,
file-by-file form of "preserve the original, record the change".

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `group` raises `ParseError ... STAAD SPACE` | You passed a `.std` deck | Pass the instruction DSL file, e.g. `fixtures/rajat_villa.txt` |
| A "candidate only" group was adopted | Screening, not a design | Compare member actions individually; split if any member fails |
| Member passes but building fails | Local fix not reconciled | Return reactions to the global model and re-run; check drift and foundations |

## Related

- The standard itself: [RCC-MEMBER-REVISION.md](../RCC-MEMBER-REVISION.md)
- Register sequence: [DESIGN-WORKFLOW.md](../DESIGN-WORKFLOW.md)
- Proof-check a submission first: [proof-check](proof-check.md)
- Beam grouping API: [BEAM-GROUPING.md](../BEAM-GROUPING.md)
