# Tutorial Example 01

Seven-storey, one-bay reinforced concrete frame for training. The model uses a 5.00 m square grid, 3.00 m storey heights, M25 concrete and Fe500 reinforcement. F4 is the eccentric footing case.

| File | Use |
| --- | --- |
| Instructions.txt | 67 one-line STRUDS instructions with individual marks, support references, section sizes, grades and group assignments |
| Tutorial Example 01 - Draft.pdf | Typical floor and slab plan, full elevation, footing diagram and grouped member schedule |
| Tutorial Example 01 - Design.pdf | Gravity equilibrium, flexural trial demands, base reaction and service bearing calculations |
| Analysis.json | Numerical loads and footing pressures |
| Rule check.txt | STRUDS rule findings for project P-701, revision R1 |
| run_tutorial.py | Rebuilds the analysis and PDFs from the instruction file |

## Repeat the run

From the repository root with the nested package dependencies and ReportLab installed:

```powershell
$env:PYTHONPATH = (Resolve-Path 'struds-design-automation/src').Path
$example = (Resolve-Path 'struds-design-automation/examples/Tutorial Example 01').Path
python (Join-Path $example 'run_tutorial.py')
```

For a database apply/check demonstration, change into a fresh scratch directory and use the absolute example path. This keeps the tutorial out of any working STRUDS database.

```powershell
python -m struds.cli apply (Join-Path $example 'Instructions.txt') --note 'Tutorial Example 01'
python -m struds.cli check (Join-Path $example 'Instructions.txt') --project P-701 --rev R1
```

The applied model contains 28 column segments, 28 beams, seven two-way slab panels and four footings. There are two column groups, one beam group, one slab group and two footing groups.

The calculation is a symmetric gravity load take-down with equivalent beam UDLs and a full-contact bearing trial. It uses gross allowable bearing of 200 kPa assumed for the example. The 200 mm load offset is added in the tutorial analysis because the footing DSL has no offset field. The result remains preliminary and excludes frame stiffness, wind and seismic analysis, full reinforced-concrete detailing and geotechnical verification. This ran through the repo CLI and tutorial runner, without a live STRUDWIN desktop analysis.

## Build the indexed collections

Run the tutorial before exporting its schedules. From the repository root, set
`PYTHONPATH` to `struds-design-automation/src` as above and install the root
package with its `collections` extra. Chrome or Edge is required for printing
the original HTML as received.

```powershell
$example = 'struds-design-automation/examples/Tutorial Example 01'
python (Join-Path $example 'export_html.py')
python (Join-Path $example 'export_dxf.py')
python collect_struds_binders.py --html-dir 'design-projects/rajat-villa/input' --html-dir (Join-Path $example 'Tutorial 01 HTML') --dxf-dir (Join-Path $example 'DXF') --output 'output/STRUDS Collections'
```

Use `--dxf-dir` with the folder where STRUDS downloads its DXF exports when
those are available. The raw folder and ZIP preserve the editable originals.
The print binder fits each nonempty DXF layout to A4 landscape in monochrome.
It has no common physical drawing scale.
