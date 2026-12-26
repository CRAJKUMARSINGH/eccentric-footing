# Plan of record

Weeks 9–26. Phase exits at 9 (P3), 13 (P4), 20 (P5), 24 (P6), 26 (P7).
A week does not start until its exit review is signed.

## Gate order

Gates run in this order. The order is cheapest-first and each step assumes the
one above passed; running out of order reports a symptom of a lower gate as a
defect of a higher one.

1. `docs-check` — structure, links, ADR symmetry. Seconds. Fast job, first.
2. `gate_units` — AST scan. Seconds.
3. `prose` — line length, headings. Seconds.
4. `gate_peb` — `P01`–`P10`, section and CSV integrity, severities.
5. `gate_api` — snapshot and version bump, needs `origin/main`.
6. `pytest -q` — fast suite, `pinned` excluded.
7. `pytest -m pinned` — boundary pair.
8. `gate_mutation` — `contact.py`, `eccentric_footing.py`. Minutes.

`make verify` runs 1–8. CI runs 1–3 on every push, 4–7 on every PR, 8 nightly.

## Phase table

| Phase | Weeks | Exit | Blocks |
|---|---|---|---|
| P3 units | 9 | `gate_units` green, `UNITS.md` | all numerics |
| P4 solver | 10–13 | properties green, three outcomes handled | connections |
| P5 connections | 14–20 | twelve goldens, `P09`/`P10` green | envelope |
| P6 documents | 21–24 | envelope refuses, ADRs indexed, README split | release |
| P7 release | 25–26 | mutation ratchet, clean-clone verify | tag |

## Standing rules

- A red gate stops the week. Fix forward, never skip.
- `CodeViolation` is a hard refusal everywhere; `DRAFT` is for holds only.
- New hold → row in `HOLDS.md` in the same PR, or `P09` fails.
- New ADR → index entry in the same PR, or `docs-check` fails.
- `column_base` stays optional until v1.1.
- `dev_ok` stays `MAJOR` (ADR 0001) and ships in limitations.

## Known red at v1.0

`dev_ok` on every recorded pad; concrete anchor cone unmodelled; biaxial contact
refused; `0003`'s caps unverified against the code until the release re-read.
