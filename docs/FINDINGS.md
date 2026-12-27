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

## F-02 — τbd tension value: RESOLVED as M25-consistent; grade conflict open

**Status: RE-ASSESSED 2026-12-26 — revert is NOT correct under current basis; needs grade confirmation.**

**File:** `scripts/generate_edge_footing_designs.py`
**Code:** development-length check, τbd parameter

`scripts/generate_edge_footing_designs.py` now designs in **M25** (`FCK = 25`,
"aligned to fieldReady inputs", lines 22, 57). For M25/Fe415 the IS 456
Table 26.2.1.1 design bond stress in tension is 2.24 N/mm² — the value in the
code is correct for the grade actually used, and the in-code comment (lines
74–80) documents the M20→M25 scaling explicitly. Reverting to 1.92 would
under-state capacity for an M25 design.

**Open conflict:** `AGENTS.md` "Design constants currently used" still says
**M20**/Fe415. Either AGENTS.md is stale (footing design moved to M25) or the
script's grade is wrong. `project_basis.json` does not record a footing
concrete grade, so this cannot be resolved from the repo alone.

**Fix needed:** Confirm the footing concrete grade (M20 vs M25) with the
design engineer / fieldReady basis, then align `AGENTS.md`,
`generate_edge_footing_designs.py`, and `project_basis.json`. The anchorage
test `test_anchorage_hook_note_and_failure_at_shallow_pad` passes under M25.

**Engineer sign-off required:** Yes — confirm grade and tension/compression
context at each call site.

---

## F-03 — STRUDS .bld binary format unverified

**Status: PARTIALLY ADDRESSED 2026-12-26 — format notes exist; live-export verification still open.**

`docs/STD_BLD_FORMAT.md` now documents the `.std` grammar variants and `.bld`
status ("DERIVED FROM SAMPLES — not independently verified"). It still lacks a
CRC/length sanity check on `.bld` imports.

**Risk:** Medium — a corrupted or wrong-version `.bld` could pass validation.

**Fix needed:** Confirm `.bld` findings against a known-good STRUDS 2009 export;
add a CRC or length sanity check in `run_struds_pipeline.py` /
`struds_session.py` import verification.

**Engineer sign-off required:** No (software verification task).

---

## F-04 — SBC net vs gross: inconsistency between design basis and historical drawings

**File:** `design-projects/rajat-villa/input/project_basis.json`, `scripts/generate_edge_footing_designs.py`

**Finding:** The current design basis uses SBC = 250 kN/m² net (confirmed by user
per AGENTS.md). The historical drawing RV-SD-01-R1 uses 300 kN/m² gross with 1800 mm
founding depth. Using net SBC without subtracting soil/concrete overburden from
the gross bearing capacity under-states the available capacity.

**Risk:** Conservative (safe) if net SBC is genuine; non-conservative if 250 is
actually gross from a presumptive table and the gross/net distinction was not applied.

**Fix needed:** Confirm with the geotechnical source whether 250 kN/m² is net or gross.
Document in `project_basis.json`.

**Engineer sign-off required:** Yes.
