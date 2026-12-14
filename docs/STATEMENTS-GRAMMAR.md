# Statements grammar — statemental instructions, Excel node sheets, centre-line derivation

**Spec.** Three related intakes. Section 1 is the structured statement grammar
and its correction loop (code lands in Week 1 of `docs/5-WEEK-PLAN.md`). Section 2
freezes the Excel node-sheet schema for Week 1. Section 3 specifies centre-line
derivation (Zone C). The full line grammar lives in
`src/struds/grammar/instruction.lark` and is documented in
`docs/instruction-spec.md`.

## The single-line law

**One line = one intent = one atomic, reversible, logged operation.** Every line
is `VERB TARGET key=value …`, parsed by the Lark grammar, lifted into a typed IR
(`src/struds/ir.py`) and applied against the SQLite WAL database. Any line may
carry `--dry-run`, `--explain`, `--diff` or `--note="…"`. Every applied line
returns a transaction id (`TX-xxxxxxxx`); `@UNDO TX-xxxxxxxx` reverts it.

## 1. Statement grammar + correction loop

**Grammar.** 40 verbs, frozen at v1.0. Element verbs (`COLUMN`, `BEAM`, `SLAB`,
`FOOTING`) and directive verbs (`@GROUP`, `@OPTIMISE`, `@SHEET`, `@BINDER`,
`@CHECK`, `@REVIEW`, `@ISSUE`, `@UNDO`).

**Correction loop.** Statements are validated *before* they are applied, and a
rejected statement must return a named error code plus a suggested fix:

```
parse ──► validate ──► (errors?) ──► correct ──► re-validate ──► apply
             │                          ▲
             └────────── diagnose ──────┘   (max 3 passes, then HOLD)
```

**Error codes** (from `docs/instruction-spec.md`): `E_DIM_ORDER`, `E_DIM_RANGE`,
`E_COVER`, `E_LEVEL_ORDER`, `E_SLENDERNESS`, `E_SPAN_RATIO`, `E_DUP_MARK`,
`E_UNRESOLVED`, `E_WRONG_TYPE`, `E_SBC`, `E_PUNCHING`, `E_DEPTH_ORDER`; warnings
`W_GRADE_LOW`, `W_THICK_LOW`.

**Contract.**

- A statement that fails validation is **never** applied — it returns the error
  code, the offending line and a one-line correction hint.
- The correction loop converges in at most 3 passes; after that the line is put
  on **HOLD** for the engineer rather than silently changed.
- `--dry-run` runs the whole loop and applies nothing.

**Starter.** `scripts/statements_grammar.py` is the runnable seed: `parse`,
`validate` (with the error codes above), `correct` and a `Statement` dataclass.

## 2. Excel node-sheet ingestion (schema frozen for Week 1)

Two sheets, STAAD / Bentley style, ingested from an Excel range paste or a
CSV/TSV file. Units are **metres** for coordinates.

### 2.1 Node sheet

| Column | Header | Type | Notes |
| --- | --- | --- | --- |
| 1 | `node` | int | unique id (header optional) |
| 2 | `x` | float | metres |
| 3 | `y` | float | metres |
| 4 | `z` | float | optional, default 0 |

```
node,x,y
1,0,0
2,5,0
3,5,4
4,0,4
```

Accepted delimiters: comma, semicolon, tab (direct Excel paste) or whitespace.
The **unique X and Y ordinates** form the plate grid; nodes on grid intersections
become slab supports (`PINNED` or `FIXED`).

### 2.2 Rectangular-slab sheet

| Column | Header | Type | Notes |
| --- | --- | --- | --- |
| 1 | `id` | string | slab mark |
| 2 | `node1..node4` | int | corner nodes, in plan order (anticlockwise) |
| 3 | `thick` | int | mm |
| 4 | `finish` | float | kN/m² (floor finish) |
| 5 | `live` | float | kN/m² (IS 875 Table 1) |
| 6 | `fck` | float | MPa |

```
id,n1,n2,n3,n4,thick,finish,live,fck
S1,1,2,3,4,125,1.5,2.0,25
```

**Output.** A STAAD `.STD` plate model with self-weight + finish (DL), live (LL)
and the IS 875 combinations — the same payload the node-table path already
produces (`scripts/excel_nodes.py`, and `struds.staad_generators.generate_slab`).

**Frozen.** Column order, units and required columns above are frozen for
Week 1; new columns are additive only.

## 3. Centre-line derivation (Zone C)

The derivation of centre lines from a sample project PDF, a hand sketch or an
uploaded image. This is the **Week 5 review workflow** — the derivation proposes
a centre-line set, and an engineer reviews it before it is used.

- **Intake zones on the landing page:** Zone A = statement text, Zone B = Excel
  node sheet (§2), **Zone C = PDF / sketch / image upload**.
- **Pipeline:** source image/PDF → detected grid lines and intersections →
  candidate centre-line set with provenance (page, layer/region, confidence) →
  **review gate** (`@REVIEW GATE … status=HOLD|CLEAR`) → accepted grid.
- **Rule.** A derived centre line enters the model only after the review gate is
  `CLEAR`. Unreviewed derivations are shown, never applied.
- **Output.** A centre-line set that can seed `@GROUP` / grid references for the
  element verbs, and a provenance record bundled with the review evidence.

## Related inputs

Grammar: `src/struds/grammar/instruction.lark` · Spec:
`docs/instruction-spec.md` · IR: `src/struds/ir.py` · Fixture:
`fixtures/rajat_villa.txt` · Slab generator: `src/struds/staad_generators.py` ·
Bridge: `docs/STRUDS-INPUT-BRIDGE.md`.
