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
