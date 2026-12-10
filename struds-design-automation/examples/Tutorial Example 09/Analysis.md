# Tutorial 09 gravity benchmark

4 storeys at 3.00 m with a 12.00 × 12.00 m framing footprint. Each level has nine 4.00 × 4.00 m room bays.

Trial sections in mm are 350 × 350 columns, 250 × 450 beams and 175 slabs. Material labels are M25 and Fe500.

The initial 150 mm slab trial triggered repository span-to-depth rule S103 on all 36 panels. The revised trial uses 175 mm.

The benchmark uses 25 kN/m³ concrete, 1.50 kPa finishes and 2.00 kPa imposed load at all four levels. Each square panel shares its load over four simply supported edges. Beam weight includes only the downstand below the slab.

Per level, slab plus beam dead load is 1011.00 kN, imposed load is 288.00 kN and column self-weight is 147.00 kN.

Total base reactions balance applied gravity loads at **5,784.00 kN** (4,632.00 kN dead and 1,152.00 kN imposed).

| Grid | Dead (kN) | Imposed (kN) | Service (kN) |
| --- | ---: | ---: | ---: |
| A1 | 158.25 | 32.00 | 190.25 |
| A2 | 266.00 | 64.00 | 330.00 |
| A3 | 266.00 | 64.00 | 330.00 |
| A4 | 158.25 | 32.00 | 190.25 |
| B1 | 266.00 | 64.00 | 330.00 |
| B2 | 467.75 | 128.00 | 595.75 |
| B3 | 467.75 | 128.00 | 595.75 |
| B4 | 266.00 | 64.00 | 330.00 |
| C1 | 266.00 | 64.00 | 330.00 |
| C2 | 467.75 | 128.00 | 595.75 |
| C3 | 467.75 | 128.00 | 595.75 |
| C4 | 266.00 | 64.00 | 330.00 |
| D1 | 158.25 | 32.00 | 190.25 |
| D2 | 266.00 | 64.00 | 330.00 |
| D3 | 266.00 | 64.00 | 330.00 |
| D4 | 158.25 | 32.00 | 190.25 |

This training benchmark is a gravity load take-down with trial sections. Partition and wall loads, stair and lift openings, lateral actions, frame stiffness, member adequacy, reinforcement and foundations are outside this model.

Run `python run_tutorial.py` from this folder with ezdxf installed to regenerate the instruction model, editable DXF and analysis.
