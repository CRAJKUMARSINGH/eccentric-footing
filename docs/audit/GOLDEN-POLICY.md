# Golden policy

A golden fixture is a frozen engineering decision. Drift is information.

## Legitimate regeneration
1. The behaviour change is intended and separately reviewed.
2. `python -m tools.golden_audit` output is pasted into the PR's
   **Golden impact** section.
3. A human reads each delta and states whether the physics is right.
4. Only then `python -m tools.seed_goldens --clear`.

## Never
- Regenerate in the same commit as an unrelated change.
- Regenerate to clear a red CI you have not diagnosed.
- Hand-edit `expected`. The engine is the source; if it is wrong, fix the
  engine and let the fixture follow.
- Leave `"seed": true` on a merged fixture — `gate_golden` fails on it.

## Tolerance changes
Tolerance is a design decision. Changing one requires a line in the PR body
saying what physical precision changed and why.
