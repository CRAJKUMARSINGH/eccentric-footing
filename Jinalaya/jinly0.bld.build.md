# jinly0.bld — build plan

Deck: `jinly0.std` → target `jinly0.bld`  
Deck staged: Y-shift 0.0 m, units kN, results printable.
Existing .bld: none yet

> .bld is STRUDWIN's binary native project; it is built by importing the .std, not authored by hand.

## STRUDWIN steps

1. open strudwin.exe
2. File > Import > STAAD.Pro (*.std) File  ->  E:\Rajkumar\eccentric-footing\Jinalaya\jinly0.std
3. verify model (Inquire > Count), attach B230x450 / C230x450
4. File > Save As  ->  E:\Rajkumar\eccentric-footing\Jinalaya\jinly0.bld
5. Analysis > Perform Analysis  ->  Mode > RCC Design  ->  Design All

## Automated path

`python run_struds_pipeline.py --project "E:\Rajkumar\eccentric-footing\Jinalaya" --building jinly --version 0`

