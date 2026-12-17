# CONVENTIONS — Rajat (rjly) package

- Revision stems are STRUDS/8.3-safe: `RAJT0` = submitted package (frozen,
  hashed, read-only), `RAJT1`, `RAJT2`, … strictly monotonic. All transitions
  go through `src/rjly/version.py`; hand renaming is a defect.
- Every frozen artefact carries a `<name>.sha256` sidecar and an entry in
  `manifest.sha256`.
- `RAJAT VILLA/` is a read-only source. Review/derivation output lives only
  under `Rajat/`.
- Naming (extension set is provisional until confirmed against the installed
  STRUDS build): `RAJT0.STD/.BLD/.FDS/.CDS` models and binaries,
  `RAJT0.FDR/.RPT.htm` reports, `RAJT0.PB.json` basis, `RAJT0.PAD/.STR.csv`
  generated schedules, `RAJT0.REV.json/.md` verdict, `RAJT1.CBR.md`
  correction brief. Corrections are recorded in this file, never silently
  deviated from.
- Verdict scale (fail-closed): `OK` / `OK-WITH-NOTES` / `REVISE` / `REJECT`.
  Unknown ⇒ treated as MAJOR, never as a pass. Every verdict cites clauses
  and blocking rule ids.
- Units: kN, kN·m, mm unless a field name says otherwise.
