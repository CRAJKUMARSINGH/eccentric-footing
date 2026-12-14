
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
