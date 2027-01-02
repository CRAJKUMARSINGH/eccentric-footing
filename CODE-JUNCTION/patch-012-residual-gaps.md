> Integration record, 2027-01-02: this uploaded note describes the earlier
> ea9798c proposal. The integrated implementation targets cc253e3, preserves
> its PEB and engineering changes, and leaves accepted ADR 0009 unchanged.
> React freeze is ADR 0010. Current verification is recorded separately in
> CODE-JUNCTION/integrated-patch-012-verification.md. Historical counts and
> proposed verification statements below are not results of this integration.

# Patch 012 — the residual gaps from the patch-011 §9 list

- **Base commit:** `ea9798c` (patch 011, "the honest solver state", 2026-12-28)
- **Status:** design + applied diff (`patch-012-residual-gaps.patch`)
- **Scope:** the offline-fixable set, §9.2–§9.8, plus the two policy items
  §9.9 (untrack generated output) and §9.10 (freeze the React cutover).

Patch 011 ended with an honest list of what still stood between the repo and
"enterprise grade, one operator" (`CODE-JUNCTION/patch-011-honest-solver-state.md`
§9, lines 1971–1985). This patch closes everything on that list that can be
closed offline, plus §9.2's test-data noise. The one item it cannot close —
§9.1, proving the delegated lane on real hardware — stays open on purpose: it
needs a STRUDS machine, not more code.

---

## §9.3 — one solver resolver

**The gap.** `tools.preflight.find_struds_exe` (env, PATH, `C:\STRUDWIN`,
Program Files) and `struds_preflight.resolve_exe` (env, five roots, registry,
four executable names) were two resolvers that could disagree. Patch 011 only
made the lane *accept* what the dashboard found; the reverse case — the lane
could run but the dashboard said `UNAVAILABLE` — remained.

**The fix.** `tools/preflight.py` now delegates:

- `DEFAULT_INSTALL_PATHS` / `DEFAULT_DESIGN_PATHS` are gone.
- `_resolve_usable(names)` calls the single `struds_preflight.resolve_exe(None,
  names=names)` and filters its result through the local `usable_exe` predicate.
- `find_struds_exe()` keeps its one distinctive behaviour — an explicit
  `STRUDS_EXE` that is missing or empty fails **loudly** rather than silently
  falling through — then delegates for everything else.
- `find_design_exe()` checks beside `strudwin.exe`, then delegates with
  `names=("design.exe",)`.

`struds_preflight.resolve_exe` grew a `names: tuple[str, ...] = EXE_NAMES`
parameter so one resolver serves both the launcher and the design executable
(env-filtered by basename, then PATH via `shutil.which`, then the known roots,
then the registry). There is now exactly one search order.

**Ripple.** The tests that stubbed `resolve_exe` with `lambda override=None`
broke once the call gained a `names` kwarg
(`tests/test_lane_entry.py`, `tests/test_patch011_solver_state.py`,
`tests/test_preflight_solver_gate.py`); each stub now accepts `**kw`.

---

## §9.4 — STAAD in the same verdict

**The gap.** `peb.run` exits 3 without `STAAD_CMD`, and `/staad` ran its own
`struds.staad_openstaad.preflight`; neither fed `solver_status`. The operator
had to look in three places for "can this machine run a live solver phase?".

**The fix.** `solver_status.staad_availability(root=None)` composes the install
probe (`struds.staad_openstaad.detect`) and the batch-executable resolution
(`STAAD_CMD`, mirroring `peb.run._resolve_staad`) into one read-only block:

```
{"state": "READY"|"UNAVAILABLE", "ready", "installed", "transport",
 "exe", "model", "reasons", "warnings"}
```

`availability()` now returns it under `"staad"`; `/api/solver` exposes it; and
`/staad` folds the *same* block into its report as `"readiness"`, so the page
and the verdict can never disagree. It never opens a COM session and never
raises — a probe failure is a reason string, never a 500.

---

## §9.5 — the dashboard reads run state, not log words

**The gap.** `automation_state` inferred RUNNING / FAILED / COMPLETED by
matching words in `pipeline_run.jsonl` ("state_source: runlog"). The contract
lane already writes a durable `output/runs/<id>/pipeline_state.json`.

**The fix.** `snapshot()` reads the newest contract run's state file. When one
exists it is authoritative and the snapshot says so:

- `state_source: "run_state"` (falls back to `"runlog"` with no contract run).
- `status` from `terminal`: `DONE → COMPLETED`, `FAILED`/`ABORTED → FAILED`,
  otherwise RUNNING — unless the recorded phase is past its `PHASE_BUDGETS`
  wall-clock budget, which reports `RECOVERY REQUIRED` (a crash that left the
  process without a failure line still shows as stalled).
- `phase` / `stage` from the recorded `pipeline_state.PHASES` name via
  `_CONTRACT_PHASE_STAGE`, not from a substring of the run-log label.
- A compact `"contract"` block (run_id, phase, index, phase_state, terminal,
  updated_at) for the operator.

The dashboard (`automation.html`) already renders `s.state_source`, so it now
shows `run_state` with no HTML change.

---

## §9.6 — the fake driver leaves `tests/`

**The gap.** `select_driver` imported `tests.fakes.fake_solver`. A packaged
tree without `tests/` could not run the default lane at all.

**The fix.** The driver body moved verbatim to `struds_fake_driver.py` at the
repo root; `tests/fakes/fake_solver.py` is now a compatibility shim that
re-exports `FakeDriver`/`FakeSession`/`FakeWatcher`/`FakeWindow` from it (the
AFR regressions still import from `tests.fakes`). `select_driver` imports
`from struds_fake_driver import FakeDriver`. Same class object either way.

---

## §9.7 — anchor `lane_entry` to the repository

**The gap.** `output/runs/` and `solver_pins.json` resolved against the current
directory. The server passes `cwd=BASE` so the dashboard was fine, but a human
running the tool from elsewhere got runs the dashboard could not see and a
false `SOLVER_UNPINNED`.

**The fix.** `tools/lane_entry.py` computes
`repo_root = Path(os.environ.get("ECC_REPO_ROOT") or Path(__file__).resolve().parents[1])`
and resolves the run directory and the pin file against it.
`tools/pin_solver.py` anchors `PINS` the same way, and `struds_preflight._load_pin`
defaults to `STRUDS_PIN_FILE` or the repo-root `solver_pins.json`. The env
override keeps tests hermetic.

---

## §9.8 — resume for the contract lane

**The gap.** `pipeline.run` is resume-aware and `validate_resume` exists, but
`lane_entry` always opened a new run and had no `--resume`.

**The fix.** `lane_entry` gains `--resume RUN_DIR` (a directory) and a coupling
check: `--resume` requires `--execute` (it continues a run). On resume:

- The run's own frozen `intake.json` is read (intake is not re-validated
  against new input).
- Run state loads via `pipeline_state.load`, then `validate_resume` runs rules
  R1–R6 against the frozen intake hash and the solver hash.
- A resume refusal is written to `resume_refusal.json` (**not** `receipt.json`)
  and never terminates the run — the operator can fix the input and retry.
- A mismatched resume exits 17 (`RESUME_MISMATCH`) with the violated rules in
  the evidence.

Two tests pin it: `test_lane_entry_resume_continues_recorded_phase` (the
recorded phase index is carried, no `receipt.json`) and
`test_lane_entry_resume_refuses_on_input_change` (rc 17, `RS-02`, state
untouched).

---

## §9.2 — stop the suite rewriting tracked project data

**The gap.** A full `pytest tests/` on unmodified `70409dd` rewrote
`Rajat/02_ir/RAJT0.json`, `Rajat/04_review/RAJT0.REV.json` and
`design-projects/rajat-villa/jinalaya/import_ledger.json`. Because the
generators that write them are the test's subject, the honest fix is to point
the tests at a tmp directory:

- `tests/test_rajat_review.py` — `monkeypatch.setattr(cli, "BASE", tmp_path)`;
  assertions read `tmp_path`.
- `tests/test_file_first_import.py` — `monkeypatch.setattr(ffi, "LEDGER",
  tmp_path / "import_ledger.json")`.

Both files now pass and leave `git status` clean of project-data noise.

---

## §9.9 — untrack generated output

**The gap.** 614 of 2,698 tracked files (34 MB) are under `output/`; that set
doubles as backup-by-git, which makes `git status` noisy and hides real diffs
under regenerable bytes.

**The fix.** A retention rule instead of an accident:

- `docs/OUTPUT-RETENTION.md` states what is generated, what to keep (small
  receipts, newest 20 runs), what to prune (staging artefacts older than 30
  days) and how to back up (out of git).
- `.gitignore` now ignores the generated paths.
- The one-time untrack (`git rm -r --cached output/`) is documented as its own
  deliberate commit, **not** in this patch: a text patch cannot carry 34 MB of
  binary deletions.

---

## §9.10 — freeze the React cutover

**The gap.** Patch 010 carried five gaps forward. Finishing them (porting
`/components`, `/intake`, `/console`, a `/preview` renderer, Vitest) changes
how pages look, not whether a design run can be trusted — the item patch 011
itself ranked least urgent.

**The fix.** Finish **or** freeze — so freeze, explicitly:

- `docs/migration-parity.md` is the C5.1 parity checklist (its gap 3) and
  records which surfaces are React and which stay legacy.
- `docs/adr/0009-react-cutover-freeze.md` records the decision (accepted),
  including the C4 resolution: **offline distribution stays Flask-served**
  (`file://` breaks same-origin fetches).
- The C5.2 route gate is deliberately not added; it must land with the C5.3
  deletion, or it fails while legacy pages are intentionally served.

---

## Verification

- `python tools/gate_repo.py` — **23/23**, R01–R23 pass (R23: no case-colliding
  tracked paths).
- Offline tests touched or added, all green:
  `tests/test_patch012_gaps.py` (10), `tests/test_lane_entry.py`,
  `tests/test_patch011_solver_state.py`, `tests/test_automation_dashboard.py`,
  `tests/test_struds_preflight.py`, `tests/test_preflight_solver_gate.py`,
  `tests/test_rajat_review.py`, `tests/test_file_first_import.py`,
  `tests/test_nav_contract.py`, `tests/test_pipeline_hangs.py`,
  `tests/test_afr_regressions.py`.
- **Pre-existing, not this patch** (verified against a `git stash` baseline of
  `ea9798c`): three Windows-only failures in
  `tests/test_preflight_solver_gate.py` (the report gates `live_ready` on
  `platform.system() == "Windows"`), `test_afr_regressions.py::test_terminal_state_is_read_only`
  (running as root bypasses the `chmod 0444` guard), and any test importing the
  absent `lark`/`reportlab` in this sandbox.

## What still stands

1. **Prove the delegated lane on hardware** (§9.1). Unchanged: until a receipt
   from the STRUDS machine shows `MODEL_BUILD` done under `ECC_LANE=delegated`,
   the contract lane is a tested design. This patch does not move it, and no
   patch can.
2. **Ownership of §9.2's generators.** The tests no longer write tracked data,
   but the generators themselves still can when run by hand; that fix belongs
   to whoever owns them.
