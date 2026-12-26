# Golden hand-check sheet

For the reviewer of any PR touching `tests/golden/footing/`. Fill the row for
each affected footing before approving. Two numbers, a calculator, a minute.

## The two numbers
- **q_max (kPa)** = `P_total / (L × B)`, where
  `P_total = P + 25·L·B·D + 24·(L+0.3)·(B+0.3)·0.1 + 18·L·B·(1.8 − D)` (all metres).
- **dev_avail (mm)** = `min(free-side cantilever) − 50 + 96`, where 96 = `8φ`.

Pass = `q_max ≤ 263.5` (net 250 + 18 × 1.8 − correction) and
`dev_avail ≥ 1081` (T12, M25, Fe415).

## Predicted first capture
`_check` uses full `Ld` and no hook factor, so every recorded pad is expected to
govern on `dev_ok`. A row that comes back `feasible: true` is the interesting
one — investigate it, do not just accept it.

| FG | Pad | q_max hand | dev_avail hand | Predicted governing |
|---|---|---|---|---|
| FG1 | 1225×1600×1025 | 279 | 991 | `dev_ok` |
| FG2 | 1600×2900×850 | 216 | 696 | `dev_ok` |
| FG3 | 1225×1600×1025 | 291 | 991 | `dev_ok` |
| FG4 | 1650×2125×950 | 233 | 809 | `dev_ok` |
| FG5 | 1650×2125×950 | 249 | 809 | `dev_ok` |
| FG6 | 1550×2325×950 | 247 | 769 | `dev_ok` |
| FG7 | 1550×2325×950 | 240 | 769 | `dev_ok` |
| FG8 | 875×1375×800 | 261 | 641 | `dev_ok` |
| FG9 | 1475×2500×800 | 252 | 669 | `dev_ok` |
| FG10 | 875×1375×800 | 265 | 641 | `dev_ok` |

## Worked row — FG1
`P = 462.82`, `L = 1.225`, `B = 1.600`, `D = 1.025`.
Self-weight 50.2 + pcc 7.0 + soil 27.3 = 84.5 kN. `P_total = 547.3`.
`q_max = 547.3 / 1.96 = 279.2 kPa` — within 1.2 of the captured 280.4.
Cantilevers: `xr = 1225 − 50 − 230 = 945`, `yt = 1600 − 50 − 450 = 1100`.
`dev_avail = 945 − 50 + 96 = 991` < 1081 → `dev_ok` false, and it governs.

## Sign-off

| FG | q_max hand | matches? | dev_avail hand | matches? | Initials |
|---|---|---|---|---|---|
| | | | | | |

## If a row disagrees by more than tolerance
Do not approve. Post the hand figure in the PR. A fixture that disagrees with
arithmetic is either a captured bug or a fixture whose request drifted from the
record.
