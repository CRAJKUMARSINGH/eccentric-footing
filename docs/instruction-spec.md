# STRUDS Instruction Specification — v1.0

STRUDS is a local, single-line-driven engine. Every line in an
`instruction.txt` is parsed by the Lark grammar
(`src/struds/grammar/instruction.lark`), lifted into a typed IR
(`src/struds/ir.py`), and applied as one atomic, reversible, logged
operation against a SQLite WAL design database.

## The single-line law

**One line = one intent = one atomic, reversible, logged operation.**

Every line follows `VERB TARGET key=value …`. All keys are required
unless marked optional. Any line may carry one of the global flags:

| Flag | Meaning |
|---|---|
| `--dry-run` | parse and validate, apply nothing |
| `--explain` | emit a human explanation of the intent |
| `--diff` | emit the diff the line would produce |
| `--note="…"` | attach a free-text note to the transaction |

Every applied line returns a transaction id (`TX-xxxxxxxx`);
`@UNDO TX-xxxxxxxx` reverts it.

## Element verbs

Five authoring verbs (all keys required in bold sense; see grammar for
exact token forms):

### `COLUMN <mark>`
`size=<DIM2>` (b x d, mm), `grade=<M20..M50>`, `steel=<Fe415..Fe600>`,
`from=<LEVEL>`, `to=<LEVEL>`, `grid=<GRIDREF>`, `group=<GROUPID>`,
`zone=<Z1..Z5>`.

Example:
```
COLUMN C1 size=300x450 grade=M30 steel=Fe500 from=+0.000 to=+10.500 grid=A1 group=CG-2 zone=Z3
```

### `BEAM <mark>`
`size=<DIM2>`, `grade=`, `steel=`, `from=<GRIDREF>`, `to=<GRIDREF>`,
`load=UDL<n>` (kN/m), `support=<mark,(mark…)>`, `group=`.

### `SLAB <mark>`
`type=1WAY|2WAY`, `span=<SPAN>` (mm), `thick=<INT>` (mm),
`grade=`, `steel=`, `support=<mark,+>`,
`load=DL<d>,LL<d>` (kN/m²), `group=`.

### `FOOTING <mark>`
`size=<DIM3>` (L x W x D, mm), `grade=`, `steel=`, `under=<column mark>`,
`sbc=<INT>` (kN/m²), `depth=<LEVEL>` (founding level), `group=`.

## Directive verbs

### `@GROUP`
```
@GROUP COLUMNS auto tiers=3 by=load_band drift=0.05 group=CG-*
@GROUP SLABS   auto tol=150 maxspan=4500 group=SG-*
@GROUP FOOTINGS auto sbc_band=25 group=FG-*
```
Clusters like elements for formwork economy. Keys per kind: `tol`,
`maxspan`, `tiers` (2–5), `by` (load_band|span|sbc), `drift`,
`sbc_band`, `group=<XX-*>`.

### `@OPTIMISE`
```
@OPTIMISE SLABS group=SG-1 objective=min_steel constraint=IS456:23.2,gap,splice,deflection allow_thick_var=25
@OPTIMISE COLUMNS group=CG-2 objective=min_types constraint=IS456:25,min_bars,max_ratio allow_grade_up=true
@OPTIMISE FOOTING F1 objective=min_plan constraint=punching,one_way_shear,IS456:34
```
Runs code-constrained optimisation (scipy MILP, later weeks).
Objectives: `min_steel`, `min_types`, `min_plan`. Constraints:
`IS456:23.2`, `IS456:25`, `IS456:26.5`, `IS456:34`, `gap`, `splice`,
`deflection`, `punching`, `one_way_shear`, `min_bars`, `max_ratio`.
Keys `allow_thick_var`, `allow_grade_up`, `seed` optional.

### `@SHEET`
`@SHEET ADD|ORDER|DROP` with keys `type=<SHEETTYPE>`, `scope`
(ALL, FLOOR:xx, GROUPID or mark), `project=<PROJID>`, `include_in=A,B`,
`scale=1:n`, `after=<SHEETTYPE>`. 20 sheet types exist across
schedules, plans, sections and details (see grammar `SHEETTYPE`).

### `@BINDER`
`@BINDER BUILD|MANIFEST A|B` with `project=`, `rev=Rn`,
`title="…"`, `pdfa=2b|off`, `sign=true|false`, `sha256=true|false`.
Binder A = Design & Detailing Set (calcs + all sheets); Binder B =
Construction Issue Set (sheets only, no calcs).

### `@CHECK`
`@CHECK RUN project=P-1042 ruleset=IS456:25,gap fail_on=ERROR|WARN` —
runs the semantic ruleset; gate before binder build.

### `@REVIEW`
`@REVIEW GATE project=… required=PE_1 status=HOLD|CLEAR` —
professional-engineer sign-off gate.

### `@ISSUE`
`@ISSUE project=… rev=Rn approver="…" stamp=true|false` — freezes a
revision and stamps the binders.

### `@UNDO`
`@UNDO TX-1a2b3c4d` — reverts one applied transaction by id.

## Error codes

| Code | Severity | Meaning |
|---|---|---|
| `E_DIM_ORDER` | ERROR | column b > d (convention b ≤ d) |
| `E_DIM_RANGE` | ERROR | dimension outside code range |
| `E_COVER` | ERROR | cover below IS 456 minimum |
| `E_LEVEL_ORDER` | ERROR | element `from` level ≥ `to` level |
| `E_SLENDERNESS` | ERROR | column slenderness > IS 456 limit |
| `E_SPAN_RATIO` | ERROR | slab span/thickness > limit (Cl 23.2.1) |
| `E_DUP_MARK` | ERROR | duplicate element mark |
| `E_UNRESOLVED` | ERROR | reference to missing mark |
| `E_WRONG_TYPE` | ERROR | reference of the wrong element kind |
| `E_SBC` | ERROR | SBC value implausible (>500 kN/m²) |
| `E_PUNCHING` | ERROR | punching shear failure (Cl 31.6) |
| `E_DEPTH_ORDER` | ERROR | footing depth below founding level |
| `W_GRADE_LOW` | WARN | concrete grade below recommended |
| `W_THICK_LOW` | WARN | slab thickness below minimum |

(Warning-severity variants of the E_* codes demote to WARN where the
rule allows a pass with annotation.)

## Full example

```
# P-1042 — RAJAT VILLA
COLUMN C1  size=230x300 grade=M25 steel=Fe415 from=+0.000 to=+10.500 grid=A1 group=CG-A zone=Z3
BEAM B1    size=230x450 grade=M25 steel=Fe415 from=A1 to=B1 load=UDL18 support=C1,C2 group=BG-1
SLAB S1    type=2WAY span=4200x3810 thick=125 grade=M25 steel=Fe415 support=B1,B2,B3,B1 load=DL1.5,LL2.0 group=SG-1
FOOTING F1 size=1400x1300x775 grade=M25 steel=Fe415 under=C1 sbc=300 depth=+1.800 group=FG-A
@GROUP COLUMNS auto tiers=2 by=load_band drift=0.05 group=CG-*
@SHEET ADD type=COL_SCHEDULE scope=ALL project=P-1042 include_in=A,B
@BINDER BUILD A project=P-1042 rev=R1 title="Design and Detailing Set" pdfa=2b sign=false
@BINDER BUILD B project=P-1042 rev=R1 title="Construction Issue Set" sign=false
```

See `fixtures/rajat_villa.txt` for the complete RAJAT VILLA fixture.
