# jinly2.std — deck lint: **PASS**

Deck: `jinly2.std` · 171 joints / 308 members / 308 sectioned · 2 load cases

| Sev | Check | Detail |
|-----|-------|--------|
| OK | staad-space-header | header present: 'STAAD SPACE JINLY' |
| OK | member-without-section | all 308 members carry a PRIS section |
| OK | support-node-missing | 28 supported joints all exist (171 joints total) |
| OK | floor-group-missing | 6 referenced floor group(s) all defined (6 groups) |
| OK | design-not-covered-by-fc-fymain | all 308 designed members covered by FC and FYMAIN |
| OK | service-reaction-print | unfactored (LOAD LIST 1 2) support reactions are printed |
| WARN | no-lateral-load-case | load types present: ['dead', 'live'] — no seismic/wind case; confirm IS 1893 applicability (zone) with the designer |
| INFO | pin-pin-members | members released for MZ at BOTH ends (axial/shear links): [311, 314, 315, 316, 319, 321, 326, 327, 331, 332] |
| OK | input-width-exceeded | longest line 78 <= INPUT WIDTH 79 |
