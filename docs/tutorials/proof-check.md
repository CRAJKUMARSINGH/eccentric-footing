# Tutorial — proof-check an earlier design

**Goal.** Independently verify a design someone else submitted, without editing
it. You reproduce the baseline checks, compare the submitted sections against an
independent design run, and produce one consolidated verdict with an action list.
The submission is preserved; your output is a review, not a redesign.

**Engine.** The offline Jinalaya review spine under
`design-projects/rajat-villa/jinalaya/`, driven by `review_runner.py`. For a
single component, the engine's `check` path gives a one-pass verdict. The review
sequence in the design register is **A through Z** (review before editing).

## Before you start

You need the frozen submission: the model deck, the member schedules and the
drawings. Link them in the register at B. Do not change them — a proof check
produces findings, and a later revision is a separate task.

## Run the offline review spine

One command runs the spine in order: submitted verdict, STRUDS import-loss,
deck lint, section compare, then enrich.

```powershell
python design-projects/rajat-villa/jinalaya/review_runner.py
```

It prints the rolled-up verdict and the action list:

```text
review: NOT OK — verdict NOT OK, deck lint PASS
  blocking members: [38, 44, 53, 58, 59, 63, 65, 164, 165]
  - Upsize the 9 FAIL column(s) (38, 44, 53, 58, 59, 63, 65, 164, 165) or raise
    the concrete grade / add compression steel.
  - Review 218x beam: cover 25 mm below 30 mm moderate-exposure minimum
  - Review 66x column: steel 0.37% below min 0.8%
  - Adopt jinly2.std practical sizes for the FAIL columns pending STRUDWIN
    re-analysis; jinly1's raw sizes (0.531x0.974 m etc.) are not buildable as is.
  ...
  -> jinly_review.md
```

Pass `--version N` to pin a specific deck version:

```powershell
python design-projects/rajat-villa/jinalaya/review_runner.py --version 4
```

## Read the verdict

The runner writes one consolidated artefact,
`design-projects/rajat-villa/jinalaya/jinly_review.md` (and a JSON twin):

```markdown
# Jinalaya — design review: **NOT OK**

Building `jinly` · deck version 4
Engineering verdict: **NOT OK** · deck lint: **PASS**

- Blocking members: [38, 44, 53, 58, 59, 63, 65, 164, 165]
- FAIL findings: 9, WARN findings: 284
- Section changes vs submitted: 9
```

| Field | Meaning |
| --- | --- |
| Engineering verdict | Rolled-up OK / CONDITIONAL / NOT OK |
| Deck lint | Structural sanity of the deck, separate from the design verdict |
| Blocking members | Members whose failure blocks sign-off |
| FAIL / WARN counts | Hard failures vs advisory findings |
| Section changes | How many sections differ from the submitted set |
| STRUDS import status | Statements ignored and member ids unresolved on import |

A **NOT OK** verdict is a normal, useful result: it is the reason to open a
revision. The action list under it is your findings register for step C.

## What each spine stage checks

| Stage | Question it answers | Artefact |
| --- | --- | --- |
| submitted verdict | What did the submission itself claim, per member? | `jinly_verdict.json` |
| import-loss | Did the deck import cleanly, or lose members and sections? | `jinly0.err.report.json` |
| deck lint | Is the deck internally sane (incidences, units, load cases)? | `jinly4.lint.json` |
| section compare | Do the submitted sections match an independent design run? | `jinly4_compare.json` |
| enrich | What exact bar counts close each deficit? | `jinly_verdict_enriched.json` |

Import loss is a real finding. In the captured run, 25 statements were ignored
and 59 beam ids were unresolved, so the section compare had to be read against
the canonicalised deck, not the submitted one.

## Proof-check one component

For a single member, the component engine's `check` gives a verdict on the exact
geometry you hand it, and never resizes:

```python
from struds.components.eccentric_footing import check

r = check(P_kN=1079.369, Mx_kNm=35.684, col_x_mm=230, col_y_mm=450,
          length_mm=2000, width_mm=2450, depth_mm=625,
          net_sbc_kpa=250, df_mm=750)
print(r["feasible"], r["checks"]["qmax_kpa"], r["checks"]["punch_ok"])
```

```text
True 259.1 True
```

This is the right tool for "someone drew a 2000 x 2450 x 625 pad — is it
adequate?": it answers without changing the drawing. See
[eccentric-footing](eccentric-footing.md) for the full `check` reference.

## Desktop-only — reproduce the import

**Desktop-only.** To independently reproduce the STRUDS import and the live
analysis, import the frozen deck into STRUDWIN and run the design pass. Follow
[the desktop runbook](../../STRUDS-RUNBOOK.md). This confirms the import-loss
findings against the state of the deck, which the offline spine can only infer.
Not run here.

## Close the review in the register

Record each finding at C with id, location, severity, evidence, owner and the
required correction. A clean review is recorded explicitly. If the review leads
to changes, that is a separate [revision](revision.md); the review itself leaves
the submission untouched.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Verdict is NOT OK | Findings exist | Expected; work them as the action list, or open a revision |
| Import status shows ignored statements | Deck not canonicalised | Re-import through the canonical deck (`jinly2.std` in the sample) |
| Section compare reads oddly | Compared against a lost import | Fix the import first, then re-run the compare |

## Related

- The standard to apply when fixing findings: [RCC-MEMBER-REVISION.md](../RCC-MEMBER-REVISION.md)
- Making the revision: [revision](revision.md)
- Component verdicts: [eccentric-footing](eccentric-footing.md)
- Register sequence: [DESIGN-WORKFLOW.md](../DESIGN-WORKFLOW.md)
