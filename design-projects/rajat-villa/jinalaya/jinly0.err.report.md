# jinly0 — STRUDS import error analysis

Source: `jinly0.err` (truncated at the message limit)

- Ignored statements (E=>): **25**
- Distinct beam ids reported not found: 59
- Members losing their PRIS section: 113
- .cod: codes used 0, analysis used 0

The STRUDS STAAD translator could not resolve any beam id in the MEMBER PROPERTY statements — every statement was IGNORED, so the imported building would carry zero sections; .cod reports codes used=0, analysis used=0 (nothing transferred). The first E=> line names MEMBER INCIDENCES as an invalid command: without the mandatory 'STAAD SPACE <name>' analysis-type header the importer never enters the structural context, so it creates no members and every subsequent group/section statement collapses to 'Beam # N is not found'. Fix the header (jinalaya.ensure_staad_header) and reimport.

