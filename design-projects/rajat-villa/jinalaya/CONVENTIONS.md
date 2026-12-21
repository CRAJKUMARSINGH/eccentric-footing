# CONVENTIONS — Jinalaya (JINLY) review / revise / derive system

Implements the instruction set in `CODE-JUNCTION/VEN.txt` (v1.0). Where the spec
and the observed vendor behaviour differ, the deviation is recorded **here**, not
improvised silently. This file is owned by the integrator only (VEN.txt Part G).

## Root

- Spec root is `F:\Jinalaya`. This repo roots the same tree at
  `E:\Rajkumar\eccentric-footing\Jinalaya` because the workspace is the
  eccentric-footing repo. Same folder law, different drive letter.

## Naming law (VEN.txt Part B.1)

| Purpose | Spec pattern | Observed here | Note |
|---|---|---|---|
| Frozen original, geometry | `JINLY0.STD` | `jinly0.std` | **deviation**: lower-case stem |
| Frozen original, building | `JINLY0.BLD` | `jinly0s.bld`, `jinly0.bld` | STRUDS writes lower-case |
| Derived revision N | `JINLY<N>.STD` | `jinly<N>.std` | |
| Verdict | `JINLY<N>.REV.json` | `jinly<N>.REV.json` | |
| Run listing | `JINLY<N>.LST/.RES` | `jinly<N>.LST` | |

**Deviation recorded:** the spec shows upper-case 8.3 names. STRUDS 2009 on this
machine writes and reads lower-case short names (`jinly0.std`, `jinly0s.bld`).
The version matcher in `src/jinly/version.py` is **case-insensitive** so both
resolve; new files are written lower-case to match the tool that must open them.

- `0` is reserved for the submitted design. `1,2,3...` are strictly monotonic.
  `version.next_rev()` returns `max(seen)+1`; `version.stem(0)` refuses to
  overwrite a read-only `0`.

## Determinism (VEN.txt Part H)

- `src/jinly` uses no wall-clock in artifacts except an explicit `generated_at`.
- Seeded RNG per job: `seed = crc32(job_id + revision)` (WS-2 generator only).
- Fingerprint and IR records are emitted sorted by id so two runs are
  byte-identical on the mapped fields. `tests/test_fingerprint.py` guards it.

## Vendor correction (VEN.txt INPUT REGISTER)

The source is **STAAD.Pro V8i** (not STRUDS input syntax). `.STD` remains the
structure file; `.BLD` is the STRUDS binary project sidecar (magic `85 EB D1 3F`)
built by importing the `.std` in `strudwin.exe`. The `io/reader.py` dialect is
the STAAD round-trip deck, not the STRUDS `.bld`.

## Extension set

`SEC / LOD / DEF / RES / LST / JNL` are the spec's set. Unverified against this
STRUDS build; treated as `UNVERIFIED` until a specimen is produced. No writer may
certify a record whose map is `UNVERIFIED` (VEN.txt Part A.2).

## Jinalaya version history (2026-12-19)

| Version | Key file         | Size (B) | Status     | Notes                                         |
|---------|------------------|----------|------------|-----------------------------------------------|
| 0       | jinly0.bld       | 86,865   | IMPORTED   | Submitted design; magic 85 EB D1 3F           |
| 0s      | jinly0s.bld      | 86,865   | IMPORTED   | STRUDS-dialect of jinly0                      |
| 1       | jinly1.bld       | 87,320   | IMPORTED   | 9 FAIL columns upsized (raw ×1.1 factor)      |
| 1s      | jinly1s.bld      | 87,320   | IMPORTED   | STRUDS-dialect of jinly1                      |
| 2       | jinly2.bld       | —        | GAP        | Canonical import stalls; jinly2s is the proof |
| 2s      | jinly2s.bld      | 87,320   | IMPORTED   | STRUDS-dialect of jinly2 (practical sizes)    |
| 3       | jinly3.std       | 12,351   | READY      | Foundation-complete; START/END FOUNDATION DESIGN block added; lint PASS |
| 3s      | jinly3s.bld      | 87,320   | IMPORTED   | STRUDS-dialect of jinly3; phases 3–6 pending  |

Canonical tree decision (confirmed 2026-12-19): `src/struds/` is canonical
(`__layer__ = "canonical"`, v0.1.1). `struds-design-automation/src/struds/` is
legacy (`__layer__ = "legacy"`, v0.1.0) and serves only the port-8000 console.

## Revision history

| Rev | File | Generator | Key change | Date |
|-----|------|-----------|------------|------|
| 0 | `jinly0.std` | `jinalaya.py` | Submitted design as-found | 2026-12-16 |
| 0s | `jinly0s.std` | `jinalaya_struds.py` | STRUDS-dialect; proved import path | 2026-12-17 |
| 1 | `jinly1.std` | `jinalaya.py` `revise_from_assessment()` | 9 FAIL columns upsized ~10-18 % (raw) | 2026-12-17 |
| 1s | `jinly1s.std` | `jinalaya_struds.py` | STRUDS-dialect of rev 1 | 2026-12-17 |
| 2 | `jinly2.std` | `revise2.py` | Practical 25 mm-rounded column sizes; MEMBER INCIDENCE, FLOOR GROUP, LOAD COMBINATION, service reaction print hardening | 2026-12-17 |
| 2s | `jinly2s.std` | `revise2.py` + unit fix | STRUDS-dialect of rev 2 (KNS→KN fixed this session) | 2026-12-17/G.TXT |
| 3 | `jinly3.std` | `revise3.py` | Foundation-complete: START FOUNDATION DESIGN block, 28 supports, M25/Fe500/BEARING 174 kPa, DESIGN FOOTING (G.TXT WS-1 step 4) | G.TXT session |
| 3s | `jinly3s.std` | `revise3.py` | STRUDS-dialect of rev 3; y-shift 0.0 (supports already at y=0) | G.TXT session |

## G.TXT session changes (applied this session)

- `revise3.py` written: generates jinly3.std + jinly3s.std.
- `jinly3.std`: foundation block added after `END CONCRETE DESIGN`.
- `jinly3.lint.json/md`: PASS (0 errors).
- `jinly3_compare.json/md`: 9 section deltas vs jinly0.
- `jinly3.bld.build.json/md`: STRUDS import build plan.
- `jinly3_revision.json`: provenance + open items.
- `jinly2s.std`: corrected `UNIT METER KNS` → `UNIT METER KN`.
- `IMPORT_RUNBOOK.md`: jinly3 section appended.
- `agents/board.md`: F-10 (missing foundation) resolved; session update appended.
