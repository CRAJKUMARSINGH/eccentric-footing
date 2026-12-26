## CRITICAL — blocks export and drawings
| Hold | Clause |
|---|---|
| `bolt_shear`, `bolt_bearing`, `block_shear`, `edge_distance` | IS800 10.3.3–12.8.3.3 |
| `base_bearing`, `anchor_interaction`, `anchor_edge` | IS456 34.4 / IS800 10.2.4.2 |
| `one_way_shear`, `punch_ok`, `flexure_x`, `flexure_y` | IS456 34.2.4 / 31.6.3 / 38.1 |
| `section-unverified` | project library — designation has no source row |

## MAJOR — blocks issue, allows draft
| Hold | Why MAJOR |
|---|---|
| `dev_ok` | ADR 0001: straight-bar embedment is the conservative reading |
| `plate_bending`, `weld`, `haunch_depth`, `stiffener`, `apex_plate_t` | the plate or weld deflects and redistributes before it fails |
| `section-unverified-legacy` | data is approximate; the number still exists |

## MINOR — advisory
| Hold | Note |
|---|---|
| `grout_pocket` | construction instruction, not a capacity |
