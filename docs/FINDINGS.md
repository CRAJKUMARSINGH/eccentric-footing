# FINDINGS.md — engineering and formula findings

Findings that need a separate commit or engineer sign-off before fixing.
Do not apply these inline while fixing hangs (per the meta-instruction).

---

## F-01 — Partial contact iteration convergence not guaranteed for e > B/3 in both axes

**File:** `src/calculate.js`, `src/main.jsx`  
**Code:** biaxial contact-pressure kernel, partial-contact branch (`e_x > B/6` and `e_y > L/6`)

**Finding:** The effective-area iteration for simultaneous biaxial eccentricity > B/6 in
both plan directions converges in all tested cases but has no formal proof of convergence
and no max-iteration cap in the JavaScript implementation. A pathological load combination
(very large moment, small axial) could produce an oscillating area that never settles.

**Risk:** Medium — the footing calculator could hang in a browser tab on extreme inputs.

**Fix needed:** Add `max_iter = 50` and a divergence check (`|A_new - A_old| > |A_old|`)
in `src/calculate.js`. Record "no convergence" in the result instead of looping.

**Engineer sign-off required:** Yes — confirm that the iteration formula matches
IS 456 Annex B / Hetenyi rigid footing theory before tightening the tolerance.

---

## F-02 — `generate_edge_footing_designs.py` τbd value change

**File:** `scripts/generate_edge_footing_designs.py`  
**Code:** development-length check, τbd parameter

**Finding:** An uncommitted change on another agent's branch changed τbd from
1.92 to 2.24 N/mm². This lowered Ld, so the D = 0.70 m pad no longer fails the
hook check. The test `test_anchorage_hook_note_and_failure_at_shallow_pad` caught this.

**Risk:** High if used in construction — IS 456 Table 26.2.1 gives τbd = 1.92 N/mm²
for Fe415 tension development. 2.24 is the compression value (IS 456 Cl 26.2.1.1).

**Fix needed:** Revert τbd to 1.92 for tension development checks. Use 2.40 for
compression development (project_basis.json already states both correctly).

**Engineer sign-off required:** Yes — confirm tension vs compression context at
each call site.

---

## F-03 — STRUDS .bld binary format unverified

**File:** `run_struds_pipeline.py`, `design-projects/rajat-villa/jinalaya/jinly_runner.py`, `struds_session.py`

**Finding:** The magic bytes `85 EB D1 3F` for STRUDS 2009 `.bld` files were
inferred from pipeline code comments, not from an independent binary inspection.
The file format beyond the magic is entirely opaque (MFC-serialised `CObject`
stream). The pipeline uses only file-existence and size checks to verify import
success.

**Risk:** Medium — a corrupted or wrong-version `.bld` could pass validation.

**Fix needed:** Document the format in `docs/STD_BLD_FORMAT.md` after inspecting
a known-good export. Add a CRC or length sanity check.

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
