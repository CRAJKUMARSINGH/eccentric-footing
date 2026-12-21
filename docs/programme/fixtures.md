# Fixture triage — the basis conflict and the commit order

`docs/programme/fixtures.md`. This is not a patch brief; it is the gate in front of four of them.

## The conflict, in the file

`design-projects/rajat-villa/input/project_basis.json`:

```json
"net_sbc_kpa": 250,
"founding_depth_mm": 750,
"reference": {
  "drawing": "RV-SD-01-R1",
  "gross_sbc_kpa": 300,
  "founding_depth_mm": 1800,
  "pad_depths_mm": [950, 1400, 950, 1175, 1175, 1150, 1150, 725, 1125, 725]
}
```

The revised basis says the pad is founded 750 mm down. The reference drawing it cites is founded **1800 mm** down and shows pads up to **1400 mm** thick. Eight of the ten reference pads are deeper than the revised founding depth.

`scripts/generate_edge_footing_designs.py` takes both from the revised basis:

```python
SBC = float(BASIS["net_sbc_kpa"])
DF  = BASIS["founding_depth_mm"] / 1000
```

so the generator is already producing pads under the 750 basis. `edge_corner_summary.csv` shows the result: 525–875 mm pads, five of ten over 750.

### Three bases, three depth sets

| Artefact | Founding depth | Pad depths | Gross SBC implied |
|---|---|---|---|
| `fixtures/rajat_villa.txt` (binder basis) | `depth=+1.800` | 775, 600 | 300 stated |
| `project_basis.json` → `reference` | 1800 | 950–1400 | 300 stated |
| `project_basis.json` top level (revised) | **750** | — | 263.5 derived |
| `edge_corner_summary.csv` (generated) | 750 (inherited) | 525–875 | 263.5 |

### The arithmetic favours 1800

The net-to-gross conversion is `gross = net + γ_soil · Df`. At `γ_soil` = 18:

- `Df` = 1800 → 250 + 32.4 = **282.4 kPa**, against the file's stated 300 (6 % low)
- `Df` = 750 → 250 + 13.5 = **263.5 kPa**, against the stated 300 (12 % low)

The reference gross SBC of 300 is only consistent with roughly 1.8 m of overburden. The 750 in the revised basis was not derived from the 300; it sits alongside it without reconciling.

Note that 263.5 is exactly the number G01 in the first sandbox surfaced — the gross-SBC path has been dead since W4, so nothing has ever exercised `df_mm` = 750 end to end and noticed.

### Both consequences point the same way

Lowering `Df` from 1800 to 750 makes the pads *larger* (less overburden credit, lower gross SBC) while simultaneously making the depth cap *tighter* (750). Plan area has to absorb what depth used to. Under W12 + W24, the reference pads become infeasible at their own plan: FG2 at 1400 mm depth founded 750 would need a plan large enough to pass punching at 750, and the aspect limit is 2.0.

## Decision

**Raise `founding_depth_mm` to 1800.** My opinion, on the evidence above:

1. The 300 gross SBC in the same file is only reproducible at ~1.8 m.
2. The cited drawing's pads are 950–1400; a 750 founding level puts most of them below their own founding level, which is not a design, it is a number.
3. 750 has never been exercised (G01 dead), so there is no result that depends on it.

If the shallow dig is real — the plot is 7620 × 15000 and 1.8 m is a deep dig next to a boundary — then 750 becomes a *separate basis* with its own re-sized pads, and `reference.pad_depths_mm` stops being a target. What is not defensible is 750 with the reference pads still quoted as the expectation.

The decision is the user's; it changes `project_basis.json`, the generator output, and the villa's binder. Write it into `STATE.md` before touching fixtures.

## Second conflict — the generator and the module disagree

The generator carries its own section checks and they do not match `eccentric_footing`:

| | `generate_edge_footing_designs.py` | `eccentric_footing.py` (HEAD) | `eccentric_footing` after W22 |
|---|---|---|---|
| Punching arm | `cw = min(l+d, L)` — over-long | `col + d`, over-long | `min(d/2, overhang)`, clipped |
| `ks` basis | `min(b,l)/max(b,l)` — **column** ✓ | `col + d` ✗ | column ✓ |
| Punching force | `qu × (L·B − cw·cb)`, peak pressure | field integral, clipped box | unchanged |
| Dev. length avail | `cant_x·1000 − cover`, per axis | `min(avail_x, avail_y)` (W17) | unchanged |

The generator gets `ks` right and the module gets it wrong — so G31's expected value can be taken from the generator rather than argued. The generator gets the perimeter wrong the same way the module does, so G30 fixes both.

**Fix the generator in the same commit as W22.** It is not production code, but it is the thing that writes the fixtures, and a regenerated fixture set produced by a perimeter with the same bug would validate the bug. Its `punch_perim` needs the W22 treatment and its `beta_c` is already correct.

The dev-length divergence is W17's, not W22's: the generator uses each axis separately, the module takes the minimum. Minimum is right — both bar sets are in the pad and the shorter one is the one that is short. Leave the generator alone there until W17 lands, then align it.

## Commit order

Correcting what W12 and W19 said about separate fixture commits: **regenerate once, at the end.** Regenerating per brief means regenerating three times, because W19 changes cover and W22 changes depth. Three code commits, then one regeneration commit.

0. **`project_basis.json`** — the depth decision. Nothing else can be sized until this is fixed. One line, plus a note in `STATE.md` naming the reconciliation.
1. **W12 + W24 together.** They are one cap. W12 without W24 leaves the growth path open and only catches caller-supplied depth; W24 without W12 has nothing to cap against. Suite goes red here and stays red.
2. **W19** — cover 50 mm minimum. Independent of the depth work; land it before regeneration so the fixtures come out at the right cover.
3. **W22 + the generator's `punch_perim`.** Land both before regeneration.
4. **Regenerate `fixtures/`, `edge_corner_summary.csv`, and the villa's binder output.** One commit. Name every pad whose depth or plan moved by more than two growth steps in the body — those are the pads that were passing on the inflated punching capacity.

## What not to do

- **Do not clamp `df_mm` to the pad depth.** The basis conflict is the finding; clamping hides it and 1800-vs-750 becomes invisible again.
- **Do not regenerate before W22.** The old perimeter will size the new pads and the numbers will look stable for the wrong reason.
- **Do not lower `MAX_DEPTH_MM` to 750 as a substitute for the basis fix.** The cap and the founding depth are different ceilings (W24); setting one to the other removes the diagnostic that tells you which bound.
- **Do not delete `reference.pad_depths_mm`.** It is the only record of what the drawing expects, and it is the thing that makes the 750 wrong rather than merely different.

## Acceptance

- `project_basis.json` reconciled: `founding_depth_mm` matches `reference.founding_depth_mm`, or a `basis_note` explains why it does not.
- After the four commits, `pytest tests/` green with no pad reporting `depth_mm` > `df_mm`.
- Every pad in `edge_corner_summary.csv` satisfies `depth ≤ founding_depth` at the basis in force.
- The generator and the module agree on `ks` and on the perimeter for a shared battery of cases.

## Open

`fixtures/rajat_villa.txt` encodes `depth=+1.800` on both footings while the revised basis says 750 — the fixture is the binder basis and the generator is not, so the two disagree about the same project. Which of them the test suite is supposed to hold is the question item 0 answers.

Next: G07's gate against `contact.PressureModel.integrate` (confirmed present), which needs `tools/gate_footing.py` read first.

`tools/gate_footing.py` does not exist at HEAD — W10 is an unapplied brief. So G07 goes in pytest, where CI already runs, and W10 later points at it instead of reimplementing. Also read `equilibrium_closure` closely: it compares against `P * eL` while `eL` is stored as `abs()`, so it cannot close a negative-eccentricity case as written.
