# struds — design automation

Single-line instruction files in, two issue binders out. Every element kind
(footing, column, beam, slab) gets the same four-sheet family —
**SCHEDULE / PLAN / SECTION / DETAIL** — assembled into:

- **BINDER-A** — design issue: general notes, design basis, all schedules,
  plans, sections, details, BBS summary.
- **BINDER-B** — construction issue: schedules + drawings only, no calcs
  (enforced by the sheet registry).

## Install

```powershell
pip install -e .
```

## CLI

```bash
struds parse design.txt                      # syntax + semantic diagnostics
struds check design.txt --project P-101 --rev R1   # IS456 rules -> verdict
struds build design.txt --project P-101 --rev R1 \
       --title "PROJECT NAME" --approver "A. Singh"   # sheets + both binders
```

`struds build` runs the IS456 check first and is **gated**: it refuses to
issue binders on a FAIL verdict or a stale check (use `--no-gate` only for
dry runs). Outputs land in `out/`:

```
out/BINDER-A.pdf  out/BINDER-B.pdf  out/*.manifest.json   # SHA-256 manifests
out/sheets/*.pdf                               # every sheet individually
out/checks/                                    # rule reports
```

## Web console / landing page

```bash
python -m struds.web.app        # serves http://127.0.0.1:8000
```

Paste or upload an instruction file, run checks, then **Generate both
binders** — the page polls the job and offers PDF + manifest downloads.

## Instruction format

One line = one intent = one atomic, reversible, logged operation.

```
COLUMN C1 size=300x450 grade=M25 steel=Fe500 from=+0.000 to=+3.000 grid=A1 group=CG-1
BEAM   B1 size=230x450 grade=M25 steel=Fe500 from=A1 to=B1 load=UDL20.0 support=C1,C2
SLAB   S1 type=2WAY span=3600x3600 thick=200 grade=M25 steel=Fe500 support=B1 load=DL4.0,LL3.0
FOOTING F1 size=1500x1500x600 grade=M25 steel=Fe500 under=C1 sbc=200 depth=-1.500
```

See `fixtures/demo.txt` (passes checks) and `fixtures/valid.txt`
(RAJAT VILLA acceptance set — intentionally exercises warnings).

## Tests

```bash
pytest                      # 53 tests: parser, IR, diff, explain, adapter,
                            # rules, binder, dispatch, golden PDFs
STRUDS_GOLDEN=update pytest tests/golden   # regenerate golden PDFs
```

## Editable individual drawings

```powershell
struds draw-dxf fixtures/demo.txt --sheet SLAB_SECTION --scope S1 --project P-701 --rev R1 --out out/dxf/S1-section.dxf
```

The DXF contains editable geometry from the repository sheet renderer in paper
millimetres. Use an individual element mark for sections. For DXFs exported
directly by STRUDWIN, preserve the source files and pass their folder to the
root `collect_struds_binders.py --dxf-dir` collector for the indexed archive and
print binder.

## Justified component grouping

Run the following from this package after installation.

    struds group "examples/Rajat Villa Column Grouping/Reported sections.txt" --column-loads "examples/Rajat Villa Column Grouping/Column loads.json"

The report reviews declared beam, column, slab and footing groups and proposes
groups for unassigned components. Optional --evidence JSON supplies a source
and member records with condition, detail and named checks. Each check has a
utilization and case. The report identifies governing members and incomplete
checks.

The column-load input adds whole-storey grid reflection and per-case load
matching. The RAJAT VILLA example uses one working-load record per column,
reported moment magnitudes and an assumed storey height. Supply signed,
concurrent actions about common global axes for signed-moment comparison.
The report is read-only and does not approve common reinforcement.
