# STD_BLD_FORMAT.md — STRUDS 2009 .std and .bld file format notes

> **Status: DERIVED FROM SAMPLES — not independently verified against STRUDS 2009
> source code or vendor documentation.**  
> Where "unverified" appears, the assumption must be confirmed against a live export
> before writing a production file generator.

Derived from: `design-projects/rajat-villa/input/RAJAT.std`, `design-projects/rajat-villa/jinalaya/jinly0.std` through `jinly3s.std`,
`design-projects/rajat-villa/jinalaya/jinly0.err` (STRUDS STAAD-importer log), and pipeline code comments.

---

## .std file (STAAD Pro input, plain text)

STRUDS 2009 uses the STAAD Pro 2007/2009 input grammar. The file is plain ASCII
(or Windows-1252 for older exports). Line length ≤ 79 characters unless
`INPUT WIDTH N` is specified.

### Mandatory first line

```
STAAD SPACE <building-name>
```

The analysis-type command must be line 1. Without it the STRUDS STAAD importer
rejects `MEMBER INCIDENCES` and drops every member. This is confirmed by `jinly0.err`.

### Keyword variants observed in this repo

| Canonical STAAD keyword | Variant accepted by STRUDS importer | Notes |
|---|---|---|
| `MEMBER INCIDENCES` | `MEMBER INCIDENCE` (singular) | STRUDS 2009 importer accepts both; `jinly_lint` enforces singular |
| `UNIT METER KN` | — | `UNIT METER KNS` causes import error (observed in jinly2s.std, now fixed) |
| `LOAD COMBINATION N` | `LOAD COMB N` | STRUDS accepts both; normalise to `LOAD COMBINATION` |
| `JOINT COORDINATES` | — | Required block; absence → `FormatDrift` |
| `MEMBER PROPERTY AMERICAN` | — | Only `AMERICAN` observed; `INDIAN` unverified |
| `PRIS YD <d> ZD <b>` | `PRIS YD <d>` (ZD defaults to YD) | Rectangular section; d = depth (m), b = width (m) |
| `SUPPORTS` | — | Required block |
| `FIXED` | `PINNED`, `FIXED BUT` | Only `FIXED` confirmed in Jinalaya decks |
| `FINISH` | — | Last line; required |

### Line continuation

A line ending in ` -` (space + hyphen) continues on the next line. The STRUDS
importer requires the hyphen to be followed by a newline with no trailing space.

### Negative joint Y coordinates

STRUDS 2009 raises `"Support node should be at zero level"` for negative Y.
Fix: shift all joints +Y so the lowest Y is ≥ 0. `jinalaya.struds_ready()` applies
a configurable `y_shift` (default 3.0 m).

### Section reference in design

```
START CONCRETE DESIGN
CODE INDIAN
FC <fck_kPa> MEMB <list>
FYMAIN <fy_kPa> MEMB <list>
DESIGN BEAM <list>
DESIGN COLUMN <list>
END CONCRETE DESIGN
```

Observed gap: member lists in `FC`/`FYMAIN` did not cover members 333–335 in
`jinly0.std`. Fixed in `jinly2.std` (see `revise2.py`).

### Foundation design block

```
START FOUNDATION DESIGN
CODE INDIAN
FYMAIN <fy_kPa> MEMB <list>
FC <fck_kPa> MEMB <list>
BEARING <sbc_kPa>
DESIGN FOOTING <joint_list>
END FOUNDATION DESIGN
```

Added in `jinly3.std` by `revise3.py`. Grammar derived from STAAD Pro 2007 manual.
**Unverified:** whether STRUDS 2009 reads `START FOUNDATION DESIGN` or uses a
different keyword sequence.

---

## .bld file (STRUDS native project file, binary)

### Magic bytes

Bytes 0–3: `85 EB D1 3F` (little-endian float = `1.0` as `float`, but used as
a file-type stamp in MFC CArchive).

**Unverified** — inferred from pipeline code comments. Must be confirmed by
inspecting a known-good STRUDS 2009 export with a hex editor.

### Format

STRUDS `.bld` is an MFC CArchive serialised stream. The structure is:

| Offset | Content | Notes |
|---|---|---|
| 0 | Magic 85 EB D1 3F | 4 bytes |
| 4 | MFC schema version (uint16) | Unverified |
| 6+ | Serialised `CIndvFootInfoData`, `CFootGroup`, `CColGroup`, ... | Binary, not documented |

The file is **not hand-authorable**. It must be produced by STRUDS itself via
File → Import → STAAD Pro .std, then File → Save As.

The pipeline's `import_jinly.py` drives this GUI path. The `.bld` is verified by:
1. File exists and size > 80 000 bytes.
2. First 4 bytes = magic.
3. No 0-byte file (guarded by `struds_session.atomic_write_bytes`).

### Round-trip verification

A `.bld` can be exported back to `.std` via File → Export → STAAD Pro (.std).
The round-trip test (`tests/test_struds_pipeline.py::test_phase2_std_has_sections`)
checks that the exported `.std` contains the required section labels.

---

## .ESR file (analysis result, ASCII)

Produced by STRUDS after Perform Analysis. Plain text, pipe-delimited sections.
Used as the analysis-complete signal: `mtime(ESR) > t0` and `size(ESR) > 0`.

**Unverified:** internal format beyond the section headers.

---

## .fds / .cds files (design output, binary)

Produced by STRUDS after Design All. Binary. Partially parsed by
`parse_footings.py` and `design_data.py`. Classes include `CIndvFootInfoData`,
`CFootGroup`, `CColGroup`.

**Unverified:** byte layout beyond what the existing parsers handle.

---

## .err file (STRUDS STAAD-importer log)

Produced during File → Import → STAAD Pro. Plain text. Format:

```
E=> <line_number>: <rejected statement text>
Beam # <N> is not found in structure
```

Parsed by `jinly_lint.err_report()`.

---

## .cod file (analysis-use record)

Produced alongside `.err`. Plain text key=value:

```
CodesUsed=0
AnalysisUsed=0
```

`CodesUsed=0` and `AnalysisUsed=0` confirm that the import failed and nothing
was transferred. Parsed by `jinly_lint.err_report()`.
