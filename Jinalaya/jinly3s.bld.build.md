# jinly3s.bld -- build record

Deck: jinly3s.std -> jinly3s.bld
Imported: this session
Size: 87,320 bytes | Magic: 85 EB D1 3F (valid)
Method: jinalaya_struds.convert() dialect + import_jinly.py
Load mapping: DL->DL  LL->LL

## Import notes

- Driver reached Correlate Load Cases dialog; both load cases mapped and OK sent.
- jinly3s.bld, jinly3s.CTL, jinly3s.STB all written.
- PermissionError on magic read was benign (STRUDS still held file open).
  Fixed in import_jinly.py with a 10-retry / 3s window.

## Status

SUCCESS - jinly3 (foundation-complete revision) has a valid .bld.

## Next steps

  python run_struds_pipeline.py --project Jinalaya --building jinly3s --phase 3-6 --execute

Phase map:
  3 ANALYSE  - SpaceFrame -> Perform Analysis
  4 DESIGN   - RCC Design -> Design All
  5 FOOTING  - Footing design (reads DESIGN FOOTING from the deck)
  6 SAVE     - File > Save + Export STAAD -> jinly3sD.fds
