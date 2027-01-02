# Tutorial roadmap — eccentric-footing

Status: **draft for review.** This is a planning document. It is not committed
to the repository and does not, by itself, add or change any tutorial.

Purpose: plan a per-purpose tutorial set that helps a user choose the right
workflow and complete it end to end, grounded in what the code actually does.

Made for: whoever will write the guides. Audience of the guides themselves: a
working structural engineer who is new to this repository.

---

## 1. How this roadmap was built

Every row in section 3 was traced to a real entry point in this working tree
(CLI modules, component registry, sample data, tests, runbooks). A capability
is called **supported** only when its entry point, an example input and at
least one validation artefact (a test or a checked-in run record) exist.

Evidence used:

- `README.md`, `AGENTS.md`, `docs/PRODUCT.md`, `docs/API.md`
- `docs/DESIGN-WORKFLOW.md` (A–Z register), `docs/RCC-MEMBER-REVISION.md`,
  `docs/BEAM-GROUPING.md`, `docs/FINDINGS.md`, `docs/HOLDS.md`
- `docs/tutorial_16_strap_analysis.md` (the one existing worked record)
- `docs/PEB_INTEGRATION.md`, `docs/SAMPLE_PORTFOLIO.md`
- `src/struds/cli.py`, `src/struds/components/__init__.py`,
  `src/struds/staad_generators.py`
- `design-projects/rajat-villa/` inputs, outputs and the `jinalaya/` engine
- `tests/` (the offline suite)
- Live commands run for this roadmap (verified 2027-01-02), see section 2.

Two things this roadmap does **not** do: it does not invent design values, and
it does not present a path as supported before the path was confirmed.

---

## 2. Prerequisite facts a guide must state up front

These were confirmed by running the commands; they change every instruction.

1. **Two `struds` packages exist and the default import is the wrong one for
   component work.** A bare `python -m struds.cli` resolves to the packaged
   copy under `struds-design-automation/src/struds` and exposes only
   `parse | group | apply | undo | check | review | binder | build | draw-dxf`.
   The engine copy under `src/struds` is the one with `component`, `gen`,
   `staad` and `version`. Put `src/` first:

   ```powershell
   $env:PYTHONPATH='src'      # engine CLI: struds component|gen|staad|version
   ```

   `pip install -e .` from the repository root is the cleaner equivalent.
   *(Verified: `python -m struds.cli --help` lists nine verbs; with
   `PYTHONPATH=src` it lists fourteen.)*

2. **The engine CLI verb set is**
   `parse | check | staad | component | gen | version | group | apply | undo |
   review | binder | build | draw-dxf` (verified output).

3. **Component registry (9 names)** — `struds component <name>`:
   `combined_footing`, `strap_footing`, `staircase`, `lift_well`,
   `shear_wall`, `eccentric_footing`, `lintel`, `sunshade`, `plinth_beam`
   (verified output). **There is no `column` and no `beam` component.**

4. **STAAD deck generators (6 types)** — `struds gen <type>`:
   `shear-wall`, `lift-core`, `stair`, `sunshade`, `lintel`, `plinth-beam`
   (verified output). No beam/column/footing generator.

5. **Desktop-only vs offline.** Component design, the new-building driver, the
   review engine and the PEB engine run on any platform with no solver.
   Building the STRUDWIN model, the live design pass and STAAD confirmation
   need Windows + STRUDS 2009 (`strudwin.exe`) + STAAD.Pro
   (`docs/PRODUCT.md`, `STRUDS-RUNBOOK.md`). Guides must mark those steps.

6. **PEB is screening-only.** `python -m peb.run` reports `issue=SCREENING-ONLY`
   while five holds stay open (`staad_verification`, `code_checks`,
   `connection_checks`, `anchor_layout`, `soil_foundation`).

7. **Existing draft material (this working tree only, uncommitted):**
   `docs/tutorials/` already holds a draft index plus eleven purpose guides
   written against these same commands. Reconcile with it rather than starting
   cold, or treat it as first draft. It is not committed.

---

## 3. Verified capability map (claim → entry point → evidence → status)

| Requested job | Entry point | Example / evidence | Status |
|---|---|---|---|
| New RCC building (frame, schedules, footings, report) | `scripts/generate_building_design.py` wiring `building.py`, `loads.py`, `foundation.py`, `schedules.py`, `report.py`, `drawings.py` | `tests/test_building.py`, `test_loads.py`, `test_foundation.py`, `test_schedules.py`, `test_report.py`, `test_drawings.py`, `test_generate_design.py` | Supported (offline deck); solver run is desktop |
| Revision of an existing design | `struds group` / `apply` / `undo` (`src/struds/grouping.py`); `jinalaya/` revise engine | `docs/RCC-MEMBER-REVISION.md`, `docs/BEAM-GROUPING.md`, `tests/test_beam_grouping.py`, `test_grouping_engine.py`, `test_cli_txn.py` | Supported offline; reanalysis is desktop |
| Independent proof check / review | `design-projects/rajat-villa/jinalaya/review_runner.py` | `jinly_review.{json,md}`, `tests/test_jinalaya_review.py`, `test_review_cycle_guards.py` | Supported (offline spine) |
| Eccentric / strap / combined footing | `struds component eccentric_footing\|strap_footing\|combined_footing`; typed `struds.api` (`DesignRequest`/`design`/`check`) | `docs/API.md`, `tests/test_eccentric_footing_golden.py`, `test_strap_check.py`, `test_generator_strap.py`, `tests/oracles/` | Supported |
| Column design + biaxial check | No `struds component`; column design in the building driver + `COLUMN BIAXIAL CHECK` outputs; revision per `RCC-MEMBER-REVISION.md` | `tests/test_column_biaxial.py`, `test_biaxial_column.py`, `design-projects/.../COLUMN BIAXIAL CHECK/` | **Partial — verify before writing** (no guide-able standalone verb) |
| Beam design, grouping, shear redesign | No `struds component`; beams in the building driver; grouping via `struds group`; standing revision order | `docs/BEAM-GROUPING.md`, `tests/test_beam_shear.py`, `test_beam_grouping.py`, `test_beam_steel.py` | **Partial — verify before writing** (no standalone verb) |
| Staircase | `struds component staircase`; `struds gen stair` | `tests/test_component_modules.py`, `test_staad_generators.py` | Supported |
| Shear wall | `struds component shear_wall`; `struds gen shear-wall` | `tests/test_component_modules.py`, `test_staad_generators.py` | Supported |
| Sunshade | `struds component sunshade`; `struds gen sunshade` | `tests/test_component_modules.py`, `test_staad_generators.py` | Supported |
| Lintel | `struds component lintel`; `struds gen lintel` | `tests/test_component_modules.py`, `test_staad_generators.py` | Supported |
| Plinth beam | `struds component plinth_beam`; `struds gen plinth-beam` | `tests/test_component_modules.py`, `test_staad_generators.py` | Supported |
| Lift | `struds component lift_well`; `struds gen lift-core`; `lift_design.py`, `lift_drafting.py` | `tests/test_component_modules.py` | Supported |
| PEB design | `python -m peb.run` (and `-m peb.staad_inputs`) | `docs/PEB_INTEGRATION.md`, `docs/SAMPLE_PORTFOLIO.md`, `tests/test_peb*.py` | Supported (screening-only; STAAD confirm desktop) |
| Desktop pipeline / runs | `run_struds_pipeline.py`, `python tools/run_task.py struds`, `STRUDS-RUNBOOK.md` | `docs/PRODUCT.md` exit codes, `tests/test_struds_pipeline.py` | Supported (Windows + STRUDS 2009 only) |

---

## 4. Tutorial catalog, grouped by user intent

Legend: **P** = writing priority (P0 first). **Depends** = guide that must
exist first. Paths are repository-relative.

### Group A — first run and setup

| # | Title | Audience / prerequisites | Verified paths | P | Depends | Open verification questions |
|---|---|---|---|---|---|---|
| T00 | Start here: install, `PYTHONPATH=src`, first successful run | Any new user; Python 3.11+; repo cloned | `app_server.py`, `install.ps1`, `python -m struds.cli component`, `docs/tutorials/README.md` | P0 | — | Confirm the supported Python version and the exact `pip install -e .` target (`src` vs packaged). |
| T01 | Repo map + shared intake and result review | After T00 | `design-projects/rajat-villa/input/project_basis.json`, `tools/project_paths.py`, `docs/DESIGN-WORKFLOW.md` | P0 | T00 | Confirm which intake artefacts are mandatory vs optional for a fresh project. |

### Group B — whole-building workflows

| # | Title | Audience / prerequisites | Verified paths | P | Depends | Open verification questions |
|---|---|---|---|---|---|---|
| T02 | New RCC building design (frame, schedules, footings, report) | Engineer; T00–T01 | `scripts/generate_building_design.py`, `building.py`, `loads.py`, `foundation.py`, `schedules.py`, `report.py`, `drawings.py` | P1 | T01 | Confirm the brief JSON schema and the `--reactions` hand-off from an analysed model. |
| T03 | Revision of an existing design | Engineer with a frozen prior issue; T01 | `src/struds/cli.py` (`group`/`apply`/`undo`), `src/struds/grouping.py`, `docs/RCC-MEMBER-REVISION.md`, `docs/BEAM-GROUPING.md` | P2 | T01 | Show a full group→apply→undo cycle on checked-in data; confirm `--column-loads` format. |
| T04 | Independent proof check / review | Checker; T01 | `design-projects/rajat-villa/jinalaya/review_runner.py`, `jinly_review.{json,md}` | P2 | T01 | Confirm the spine stage order and how a NOT OK verdict maps to rework. |

### Group C — RCC component workflows

| # | Title | Audience / prerequisites | Verified paths | P | Depends | Open verification questions |
|---|---|---|---|---|---|---|
| T05 | Eccentric, strap and combined footings | Engineer; T00 | `struds component eccentric_footing\|strap_footing\|combined_footing`, `docs/API.md`, `docs/tutorial_16_strap_analysis.md` | P2 | T00 | Reconcile the CLI path with the typed `struds.api` path; confirm `Constraints.max_iterations` guidance. |
| T06 | Column design and biaxial check | Engineer; T01 | building driver; `docs/RCC-MEMBER-REVISION.md`; `COLUMN BIAXIAL CHECK/` outputs; `tests/test_column_biaxial.py` | P3 | T02, T03 | **Verify before writing:** is there a repeatable non-GUI entry point, or only the building driver + register? |
| T07 | Beam design, grouping and shear redesign | Engineer; T01 | `docs/BEAM-GROUPING.md`; `struds group`; standing beam-shear order in `AGENTS.md`; `tests/test_beam_shear.py` | P3 | T02, T03 | **Verify before writing:** confirm the beam design path and whether a standalone command exists. |
| T08 | Staircase | Engineer; T00 | `struds component staircase`, `struds gen stair` | P3 | T00 | Confirm which inputs are required vs defaulted. |
| T09 | Shear wall | Engineer; T00 | `struds component shear_wall`, `struds gen shear-wall` | P3 | T00 | Confirm boundary-element trigger reporting. |
| T10 | Sunshade | Engineer; T00 | `struds component sunshade`, `struds gen sunshade` | P3 | T00 | Confirm the beam-torsion note and the STAAD deck fields. |
| T11 | Lintel | Engineer; T00 | `struds component lintel`, `struds gen lintel` | P3 | T00 | Confirm the effective-span and load-height conventions. |
| T12 | Plinth beam | Engineer; T00 | `struds component plinth_beam`, `struds gen plinth-beam` | P3 | T00 | Confirm the shear-check verdict fields. |
| T13 | Lift well | Engineer; T00 | `struds component lift_well`, `struds gen lift-core`, `lift_design.py`, `lift_drafting.py` | P3 | T00 | Confirm the pit-depth and base-thickness defaults against a real shaft. |

### Group D — PEB and cross-workflow

| # | Title | Audience / prerequisites | Verified paths | P | Depends | Open verification questions |
|---|---|---|---|---|---|---|
| T14 | PEB portal-frame design | Engineer; T00 | `python -m peb.run`, `peb/example_input.json`, `docs/PEB_INTEGRATION.md`, `docs/SAMPLE_PORTFOLIO.md` | P4 | T00 | Confirm which holds close only with STAAD and how `--optimize` changes output. |
| T15 | Troubleshooting: exit codes, holds, receipts, simulated vs live | Anyone; all groups | `docs/PRODUCT.md`, `docs/HOLDS.md`, `docs/FINDINGS.md`, `STRUDS-RUNBOOK.md` | P4 | T02, T14 | Confirm the current state of each hold so the guide does not go stale. |

---

## 5. Consistent guide template (apply to every tutorial)

1. **Purpose** — the one job the guide completes.
2. **Prerequisites** — OS, Python, `PYTHONPATH=src`, which app/port, and the
   source documents or inputs to collect, each with units.
3. **Entry point** — the exact command or file, and whether it is offline or
   desktop-only.
4. **Steps** — ordered, one action per step.
5. **Expected output** — the real output captured at writing time.
6. **Independent review checks** — how a checker confirms the result.
7. **Failure and hold meanings** — exit codes, holds and warnings that apply.
8. **Worked example** — drawn only from repository data with traceable
   provenance.
9. **Related** — links to the reference docs above, not a copy of them.

---

## 6. Prioritised writing order

1. **P0 — T00, T01.** A user cannot run anything until setup, intake and
   result review are clear. Write and test these first.
2. **P1 — T02.** The whole-building path is the broadest entry into the repo.
3. **P2 — T05, T03, T04.** The most-used design (footings), then revision and
   independent check.
4. **P3 — T06–T13.** The remaining RCC components; T06/T07 after their
   capability question is answered.
5. **P4 — T14, T15.** PEB, then cross-workflow troubleshooting last, once the
   earlier guides exist to reference.

The order may change if section 3 marks a path partial and the audit cannot
confirm a safe, repeatable example.

---

## 7. Verification and safety rules (binding on every guide)

- Check each command against the current CLI output before publishing; do not
  copy a command that has not been run.
- Use only repository examples with traceable provenance.
- Distinguish clearly between a simulated run and a live solver run; a
  `SIMULATED.json` stamp or a dry run is never a deliverable.
- Preserve receipts, holds and warnings; never present a cleared dialog, an
  empty receipt or a dry run as a completed design.
- Require qualified structural-engineer review before any construction use.
- Do not invent design values, and never claim a result was validated without
  running the relevant check.

---

## 8. Open questions to resolve before writing

1. **Column and beam paths** — confirm whether either has a repeatable,
   non-GUI entry point, or whether both belong to the building/revision guides
   only. Until answered, T06 and T07 stay "verify before writing".
2. **Typed API vs CLI** — decide how T05 presents `struds.api` (`DesignRequest`)
   alongside `struds component eccentric_footing`.
3. **Python and install** — confirm the supported Python version and whether
   `pip install -e .` should be the documented default over `PYTHONPATH=src`.
4. **Hold inventory** — confirm the current open holds (PEB and desktop) so
   T14/T15 do not state a stale list.
5. **Existing draft set** — decide whether the uncommitted `docs/tutorials/`
   drafts become the base of this programme or are set aside.
