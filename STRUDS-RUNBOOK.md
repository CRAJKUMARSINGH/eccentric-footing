# STRUDS-RUNBOOK.md

Runbook-Version: 1

**MANDATORY for every agent, every run, no exceptions.** Devin, Claude, Trae,
Kiro and Copilot all execute this same file. A run that skips a section is not
a run; it is an abandoned attempt. If something breaks, fix it here (§7) and
continue — do not substitute a workaround and do not stop silently.

Scope: driving STRUDWIN / STAAD desktop automation for a structural run.
The design contract itself is in `project-objective.md`. This file is *how*.

## 0. Preconditions — check before anything else

Use the [mandatory design register](docs/DESIGN-WORKFLOW.md) at /workflow. Link the attested run at G. Archive stage outputs within the run folder before recording receipts. H validates decode, draft and run evidence. U checks all six stages, including the aggregate index. A desktop run alone does not authorize issue.

```bash
python tools/preflight.py --json
```

`live_ready: true` is required for any section from §4 onward and requires an
Administrator-elevated PowerShell session. If false, read `blocking_reasons` and
satisfy them (§2). A dry run (§3) is allowed on any platform; a **live run is
not**, and a dry run never closes a live stage. When the Flask app launches a
delegated run, start Flask from the elevated PowerShell window too.

## 1. Open the run (attestation)

```bash
python tools/run_state.py open --agent "<your agent name>"
```

Writes `output/runs/<run-id>/AGENT.json` with your name, the runbook version
and the UTC open time. Prints the run id. **Export it** and pass `--run-id` to
everything after this point. A run without `AGENT.json` cannot be advanced.

```bash
python tools/run_state.py log "$RUN_ID" run opened
```

## 2. Environment (Windows box only)

**(confirmed)** The desktop chain needs Windows, STRUDS 2009 and the project
extras. Install them before launching anything:

```powershell
python -m pip install -e ".[desktop,collections]"
python tools/preflight.py --json  # live_ready must be true
```

The desktop extra uses the current PyWinRT OCR projections rather than the
legacy `winsdk` wheel. If `live_ready` is false because elevation is missing,
close this shell and reopen PowerShell with **Run as administrator**; do not
start Flask or the live lane from the unelevated shell.

**(confirmed)** `strudwin.exe` must be on `PATH`. If `preflight` still reports
it missing, add the STRUDS 2009 `BIN` directory to `PATH` for the session and
re-check. Do not proceed with a red preflight.

## 3. Dry run — confirm the wiring (any platform)

```bash
python run_struds_pipeline.py --phase 1-3 --run-id "$RUN_ID"
```

Prints the phase plan and writes receipts only. Good for a syntax or wiring
regression. **Never** report a design from a dry run.

## 4. Live run — elevated, phase by phase

**(confirmed)** The desktop driver needs an elevated console. Use the existing
launcher, which self-elevates through UAC and tees to a log:

```powershell
.\RUN_STRUDS_ROBOT_ELEVATED.bat $RUN_ID 1-3
```

After verifying phase 3, use group 4-6 with the same ID. Close unrelated RCC sessions first.

**(derived)** The launcher runs the corresponding command below. For manual execution, drive the pipeline in order, one phase group at a time, with
`--resume` so a crash costs one phase and not the run:

```bash
python run_struds_pipeline.py --phase 1-3 --execute --resume --run-id "$RUN_ID"
python run_struds_pipeline.py --phase 4-6 --execute --resume --run-id "$RUN_ID"
```

Rules that are not negotiable:

- `--execute` **without** `--run-id` is refused (§F20).
- Phases run in order. Skipping ahead invalidates later phases.
- On a mid-phase crash: fix, `--resume`, continue. Restarting from phase 1
  throws away good work and is only allowed when the decoded input changed.
- Never hand-edit a generated `*.bld`, report or schedule. Regenerate it.

### Phase 4 beam shear trials

**Beam shear redesign applies to every project in this repository (standing order, 2026-12-21).** A section or stirrup arrangement that worked on one beam can fail on another beam or project. Use this trial order independently for each affected beam. Never copy a PASS or apply changes to a whole grid.

- For a stirrup spacing warning, try the next larger diameter from 10, 12, 16 mm, then the next higher leg count from 4, 6, 8. Select the appropriate active control and verify the value. Stop once the warning clears. Record any unresolved warning.
- For a maximum shear capacity error on a rectangular beam, keep materials unchanged. Increase widths below 300 mm to 300 mm at the existing depth. Never narrow a wider beam. If the same beam still fails, increase depth by 150 mm, then width by 50 mm, then depth in 100 mm increments. Recheck after each individual change. For a 230 × 450 mm beam the trials are 300 × 450, 300 × 600, 350 × 600, 350 × 700, 350 × 800 mm and so on.
- Respect project geometry and clearance limits. Stop on unsupported sections, uncertain beam identity, conflicting dimensions, exhausted options or unresolved errors. Never use Ignore for shear failure. Record each trial, update the analysis model for changed sections, rerun analysis and verify all relevant checks before sign-off. A cleared dialog alone establishes no design approval.

### Member revisions

**Standing beam and column revision order for every project.** Follow [RCC member revision standard](docs/RCC-MEMBER-REVISION.md). Column longitudinal steel has a project ceiling of 4.0% or the stricter applicable limit. Check biaxial interaction independently. For rectangular column resizing use the shared width and depth trial order subject to local axes, seismic requirements and project limits. Never transfer a PASS across groups. Record every trial, reanalyse changed sections and require independent review before issue.

## 4b. Wall marks — propose, confirm, then extract actions

Walls have no flag in a deck. Two steps, one human decision:

```bash
python wall_marks.py propose --deck "design-projects/rajat-villa/jinalaya/jinly2.std" -o "output/runs/$RUN_ID/design"
```

Read `output/runs/$RUN_ID/design/WALL-MARKS.md`. High-confidence rows are
contiguous meshed runs; medium and low rows are guesses. Then confirm:

```bash
python wall_marks.py review -o "output/runs/$RUN_ID/design" --accept W-01 --accept W-03 --reject W-07 --rename W-03=SW-1
python staad_actions.py --out "design-projects/rajat-villa/jinalaya/jinly2.out" \
    --map output/runs/$RUN_ID/design/wall_marks.confirmed.json --check-layout
```

`--check-layout` prints three sampled rows. Read them. If the layout is wrong,
declare it with `--columns` before writing anything. `staad_actions.py` refuses
an unconfirmed map, so this step cannot be skipped silently. `--govern auto`
picks shear / axial / moment per mark from the lever arm and the axial ratio,
and writes the choice into `ACTIONS.md`. Prefer it over guessing; use an
explicit `--govern` only when you can say why. An unconfirmed map is refused:
pass `--allow-proposed` for a first look, never for an issued sheet. If the
map was hand-edited after confirmation the hash mismatch is refused too;
`--allow-edited` records that provenance is broken, and the sheet says so.

## 5. Verify — evidence, not impressions

```bash
python tools/run_state.py status "$RUN_ID"
```

For each of `decode draft run list design aggregate`: `CLOSED` needs a receipt
*and* an artefact whose mtime is no later than that receipt. `OPEN` or `STALE`
fails the command. `STALE` means the artefact was regenerated after the
receipt — re-run the stage, do not re-touch the receipt.

Then run the screens the contract requires:

```bash
python staad_assess.py "design-projects/rajat-villa/input" -o output/runs/$RUN_ID/assess
python -m tools.verify --phase lint --phase test
```

## 6. Close and report

```bash
python run_struds_pipeline.py --stage aggregate --run-id "$RUN_ID"
```

Paste into your report: the run id, your `AGENT.json` contents, the
`run_state.py status` output, and the absolute path of `index.html`. A report
missing any of the four is not a completed run.

## 7. Failure playbook

| Symptom | Action |
|---|---|
| `ModuleNotFoundError: win32gui` | §2 install, re-run preflight. Do not add a try/except workaround. |
| `--execute` exits 2 | You are not on the Windows box, or deps are missing. Preflight tells you which. |
| STRUDS window not found | Confirm STRUDS 2009 is installed and the console is elevated; re-run the `.bat`. |
| Phase hangs | Let it hit its timeout; capture the log tail into the receipt; resume from the next phase. |
| `STALE` artefact | Re-run the stage that owns it. |
| `design_ok: false` | Not a blocker for closing the run — carry the FAIL list into the review. |
| Wall marks unconfirmed | Re-run the review with --accept/--reject. Do not pass --allow-proposed. |

## HARD RULES

1. No `AGENT.json` → no run.
2. No preflight → no live phase.
3. Dry run never closes a live stage.
4. No hand-edits to generated artefacts.
5. `status` must be green before you report.
6. If you stop, write a `blocked` row with the reason in `--note` — a stop
   without a log row did not happen. Silence is the failure mode this file
   exists to kill.
