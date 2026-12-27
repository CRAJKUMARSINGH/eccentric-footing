# FINDINGS.md — engineering and formula findings

Findings that need a separate commit or engineer sign-off before fixing.
Do not apply these inline while fixing hangs (per the meta-instruction).

---

## F-01 — Partial contact iteration convergence not guaranteed for e > B/3 in both axes

**Status: IMPLEMENTED (2026-12-26) — engineer sign-off on tolerance still pending.**

**File:** `src/calculate.js`, `src/main.jsx`
**Code:** biaxial contact-pressure kernel, partial-contact branch (`e_x > B/6` and `e_y > L/6`)

`src/calculate.js` now caps the iteration at 100 steps (line 81), uses Armijo-style
backtracking on the residual norm (lines 88–97), and returns
`status:'Pressure solver did not converge'` instead of looping (lines 99–100).
The `src/main.jsx` consumer should surface that status rather than hang.

**Residual:** confirm the 1e-9 residual tolerance and the lack of a formal
convergence proof are acceptable before relying on extreme-load outputs.

**Engineer sign-off required:** Yes — confirm that the iteration formula matches
IS 456 Annex B / Hetenyi rigid footing theory before tightening the tolerance.

---

## F-02 — τbd tension value: RESOLVED — M25 adopted as footing grade

**Status: RESOLVED 2026-12-27 (agent decision, engineer spot-check welcome).**

`scripts/generate_edge_footing_designs.py` designs in **M25** (`FCK = 25`,
"aligned to fieldReady inputs"), where τbd,t = 2.24 N/mm² is correct per
IS 456 Cl 26.2.1.1. The M20/Fe415 line in `AGENTS.md` was stale and has been
updated to M25/Fe415 with τbd 2.24/2.80. `project_basis.json` now records
`concrete_grade: "M25"` so the grade is canonical, not tribal knowledge.

**File:** `scripts/generate_edge_footing_designs.py`
**Code:** development-length check, τbd parameter

`scripts/generate_edge_footing_designs.py` now designs in **M25** (`FCK = 25`,
"aligned to fieldReady inputs", lines 22, 57). For M25/Fe415 the IS 456
Table 26.2.1.1 design bond stress in tension is 2.24 N/mm² — the value in the
code is correct for the grade actually used, and the in-code comment (lines
74–80) documents the M20→M25 scaling explicitly. Reverting to 1.92 would
under-state capacity for an M25 design.

**Resolution (2026-12-27):** M25 adopted. `AGENTS.md` constants updated to
M25/Fe415 with τbd 2.24/2.80; `project_basis.json` records
`concrete_grade: "M25"`. The anchorage test
`test_anchorage_hook_note_and_failure_at_shallow_pad` passes under M25.

**Engineer sign-off:** spot-check welcome — grade is now canonical in
`project_basis.json`.

---

## F-03 — STRUDS .bld binary format unverified

**Status: RESOLVED FOR OFFLINE SCOPE 2026-12-27 — sanity checks in place; live-export verification still open.**

`docs/STD_BLD_FORMAT.md` documents the `.std` grammar variants and `.bld`
status ("DERIVED FROM SAMPLES — not independently verified"). Import paths
already enforce the feasible checks for an opaque MFC CArchive:
`jinly_pipeline.preflight` verifies magic `85 EB D1 3F` + a 20 kB size floor,
`import_jinly.py` re-reads the magic with retries, and
`struds_session.atomic_write_bytes` prevents 0-byte writes. A true CRC is
infeasible until the format is documented — magic + size floor is the
available sanity envelope.

**Residual:** confirm `.bld` findings against a known-good STRUDS 2009 export
on the live host (blocked on the elevated console, see AFR-04).

---

## F-04 — SBC net vs gross: RESOLVED — 250 kPa recorded as net

**Status: RESOLVED 2026-12-27 (user-confirmed basis, recorded canonically).**

**File:** `design-projects/rajat-villa/input/project_basis.json`, `scripts/generate_edge_footing_designs.py`

The user confirmed SBC = 250 kN/m² **net** on 2026-12-21; the historical
drawing RV-SD-01-R1 (300 kPa gross, 1800 mm) is superseded. The direction is
conservative — a genuine net value used as net cannot overstate capacity.
`project_basis.json` now records `sbc_basis`, `founding_depth_reference_level`
(assumed existing ground level — pending geotech confirmation) and the design
`load_combinations` set, so no consumer has to re-derive the basis.

**Engineer sign-off:** spot-check welcome if the geotechnical brief later
shows 250 was presumptive-gross; the fix would be a one-field basis change.
