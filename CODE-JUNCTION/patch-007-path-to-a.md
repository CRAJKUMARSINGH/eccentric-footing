# Patch 007 — the path from B+ to A

**Basis:** the B+ self-assessment + the last snapshot I can see (`code_only_for_agents`). Where your tree has moved past that snapshot, the anchors are described by role, not by line — the round-4/6 lesson.

The three named A-conditions, in dependency order. A3 (full-suite run) is a runtime fact only you can produce; A1 and A2 are code and are specified to be provable offline.

---

## A1 — Give the delegated lane a production entry point (removes caveat 1)

"Nothing but tests constructs `StrudsDriver`" is the asterisk. The fix is not to flip the default — it's to make the lane **reachable, gated, and visible**, in three steps:

### A1.1 The factory (if `driver_from_intake` from 006 D9 isn't in yet, add it; if it is, extend it)

Extend it with a preflight gate so the lane can never start on a machine that would hang anyway:

```python
def driver_from_intake(run_dir, exe, log=None) -> "StrudsDriver":
    import struds_preflight as pf
    exe_path, searched = pf.resolve_exe(str(exe) if exe else None)
    if exe_path is None:
        raise SolverGone(
            f"PF-01: no solver executable; searched {len(searched)} candidates")
    result = pf.check_binary(exe_path, require_pin=True)   # pin now mandatory here
    if not result.ok:
        raise SolverGone(f"PF-03: {result.message}")
    payload = json.loads((run_dir / "intake.json").read_text(encoding="utf-8"))
    schedule = payload.get("member_schedule") or {}
    beam, col = schedule.get("beam_section"), schedule.get("column_section")
    if not (beam and col):
        raise IntakeInvalid("intake.json lacks member_schedule beam/column sections; "
                            "the delegated lane refuses RAJAT defaults")
    return StrudsDriver(exe_path, log=log, project=payload.get("project"),
                        building=payload.get("building"),
                        version=payload.get("version"),
                        sections=(beam, col), intake=payload)
```

Note `require_pin=True` — A1 is also where P5 finally gets teeth (see A4).

### A1.2 Three lane modes, not two

```python
LANE = os.environ.get("ECC_LANE", "fake")   # "fake" | "shadow" | "delegated"
```

- `fake` (default): today's behavior, byte-for-byte. Unchanged.
- **`shadow` (the prudent new mode):** production keeps using `FakeDriver` for execution, but the run *also* constructs `driver_from_intake(...)` — intake resolution, preflight, DELEGATIONS lookup, artifact-contract validation — and logs what the delegated lane **would** have done, without touching the GUI. This proves the intake→driver path against real intake payloads on the real machine, with zero solver risk. It is how you burn down "test-only" before the first live GUI run.
- `delegated`: real lane. Flip only after shadow has run clean on the target machine and the live phase-by-phase proof (A.3 discipline) has landed.

```python
def select_driver(run_dir, exe, log=None):
    lane = LANE
    if lane == "delegated":
        return driver_from_intake(run_dir, exe, log=log)
    fake = FakeDriver()
    if lane == "shadow":
        try:
            drv = driver_from_intake(run_dir, exe, log=log)
            log(f"LANE=shadow: delegated driver would be {drv!r}; "
                f"sections={drv.sections}, hooks={sorted(drv.DELEGATIONS)}")
        except Exception as exc:
            log(f"LANE=shadow: delegated lane would abort: {exc!r}")   # divergence log
    return fake
```

Every existing `FakeDriver()` call site becomes `select_driver(run_dir, exe)` — that's the single production seam, and it's greppable, so the "nothing constructs StrudsDriver" claim becomes mechanically checkable (`grep -rn "StrudsDriver(" --include='*.py' | grep -v tests/` in CI).

### A1.3 Make the lane visible

`automation_state.py` snapshot gains `"lane": LANE` (and `"lane_note"` for shadow divergences), so the dashboard never shows a green run whose lane was silently fake. One line, closes the "dormant in production" ambiguity at the UI level.

## A2 — Turn the two thin proofs into discriminating ones (caveats 2 and 3)

### A2.1 The monitor's negative case must prove the monitor *probed*

The weak test's runner finishes inside one heartbeat, so "not killed" and "never ran" are indistinguishable. Make the runner outlive **several** heartbeats while provably alive, and instrument the probe:

```python
def test_monitor_probes_and_does_not_kill_healthy_run(monkeypatch):
    driver = CountingDriver()          # is_alive returns True forever, counts calls
    monkeypatch.setattr("pipeline.HANG_POLL_S", 0.1)
    def runner(*a):
        time.sleep(0.5)                # ~5 heartbeats at 0.1 s
        return {}
    ...run to completion...
    assert driver.alive_calls >= 3     # the monitor PROBED during execution
    assert driver.kill_calls == 0      # and correctly did not kill
    assert status is OK                # and the run completed
```

`alive_calls >= 3` is the discriminating assertion: the monitor demonstrably polled mid-run, found it alive, and left it alone. With the old 2 s constant and a fast runner this test would have been vacuous — which is why `HANG_POLL_S` as a module constant (006 D4) matters; if it isn't a constant yet, that's the prerequisite edit.

### A2.2 ezdxf absence: proven typed, not skipped green

Caveat 3's skip-green is real, but note your repo *intends* graceful absence (`test_ezdxf_absent_skips_drafting_but_completes_reports` — drafting holds, reports complete). So the fix is not "hard-require ezdxf"; it's "absence must produce a **typed hold artifact**, never silence":

```python
def test_draw_without_ezdxf_is_typed_hold(tmp_path, monkeypatch):
    # hide ezdxf from the drafting module
    monkeypatch.setitem(sys.modules, "ezdxf", None)
    drv = StrudsDriver(Path("unused.exe"), intake={"kind": "ecc_footing"})
    staging = tmp_path / "staging"; staging.mkdir()
    drv.draw(session=None, staging=staging, remaining=lambda: 60.0)
    hold = staging / "draft_hold.json"
    assert hold.is_file(), "ezdxf absent: no DXF and no hold record = silent skip"
    payload = json.loads(hold.read_text())
    assert payload.get("reason"), "hold record must say WHY"
```

which requires the corresponding driver change:

```python
    def draw(self, session, staging: Path, remaining):
        try:
            import drawings
            drawings.draft_all(intake=self.intake or {}, sources=staging,
                               out=staging)
        except Exception as exc:
            if _ezdxf_missing(exc):
                (staging / "draft_hold.json").write_text(json.dumps({
                    "hold": True, "reason": f"ezdxf unavailable: {exc}",
                }))
                return                    # typed hold, not silence
            raise
```

…and one relax in `pipeline_phases.drawings`: accept a non-empty `draft_hold.json` alongside the DXF set *only when* the intake declares drafting optional (`payload.get("drafting", {}).get("required") is False`); otherwise `DesignFailed("drafting required but produced no DXF/SVG/PDF")`. Default stays fail-closed — an eccentric-footing deliverable without drawings should fail loudly unless the intake explicitly said otherwise.

## A3 — The full-suite run: protocol, since I can't run it for you

One session, recorded in creat.md + SESSION-LOG.md as a single entry:

1. `python tools/verify.py --all` — record rc and per-phase lines (you already have lint/docs/codes-doc/docs-links/prose/runbook green; the delta is whatever `--all` adds beyond those).
2. `python tools/gate_repo.py` — record rc; any `problems:` line is a task, not a note.
3. Full pytest once: `python -m pytest tests/ -x -q --timeout=90` — the `-x` matters: your first whole-repo run should stop at the first cross-file break, because you specifically suspect one exists (your own caveat 5). Then re-run without `-x` to count the full casualty list.
4. Record all three outcomes verbatim (rc + tail), plus `git status` showing the `patch-*` files finally tracked.

If all three are green, the "touched paths" qualifier disappears from your grade and the residual is purely A1's live proof.

## A4 — Two hygiene closes that belong to this round

- **P5, finally:** `tools/pin_solver.py` on the validated install → commit the populated `solver_pins.json`. A1's `require_pin=True` makes this load-bearing the moment `delegated` is enabled — pin first, flip second.
- **The confirmation habit:** the recurring "I assumed which patch to apply" flag. Each patch file ends with an application checklist; from 007 on, a patch is "applied" only when its checklist is filled in and committed. Draft:

```markdown
## Application record
- [ ] Applied against commit: ________
- [ ] Divergences from stated anchors: ________
- [ ] Gate result (run_tests + verify --all + gate_repo): ________
- [ ] Committed as: ________
```

The untracked-files problem and the assumption problem have the same fix: the record is part of the patch, not an afterthought in the session log.

---

## After 007, what "A" still requires (unchanged, runtime-only)

1. `ECC_LANE=shadow` clean on the STRUDS machine → then `delegated`, phase-by-phase live, pt2 goldens as baseline.
2. The live MFC re-drive of the pt2 hang with the monitor in place (P1 E2E).
3. The A3 record above.

The honest framing stays: 007 removes every *code* asterisk; the remaining asterisks are runs, and runs can't be written in a markdown file.

---

## Application record

- [x] Applied against commit: **6fd7f4d** (`fix(reliability): apply eccentric-footing-patch.md Part A, reconcile Part B`), working tree dirty; `patch-0*.md` still **untracked**.
- [x] Divergences from stated anchors:
  - **A1.1 factory added standalone.** `driver_from_intake` from 006 D9 was *not* in the tree (only patch-004 had been applied; 005/006 were never applied). Wrote it from scratch against the real `struds_preflight` API (`resolve_exe` → `(Path|None, list)`, `check_binary(exe, require_pin=True)` → `Result` with `.ok`/`.message`, `Code.OK`). Same shape as the patch, `require_pin=True` honoured.
  - **A1.2 `select_driver` lives in `struds_driver.py`**, not a new module; module constant `LANE = os.environ.get("ECC_LANE", "fake")`. `shadow` builds `driver_from_intake` and logs, still returns `FakeDriver`; `delegated` returns the real driver; `fake` unchanged.
  - **A2.2 anchor did not exist.** The patch's driver sketch calls `drawings.draft_all(intake=…, sources=…, out=…)`; there is **no `draft_all`** in `drawings.py` (it exposes `ga_frame_plan` / `foundation_plan` / `foundation_section`). Kept the driver's existing per-sheet drafting calls and wrapped them in try/except: `_ezdxf_missing(exc)` → write `staging/draft_hold.json` (`{"hold": true, "reason": …}`) and return; other exceptions → `ModelBuildFailed`. `pipeline_phases.drawings` relaxed exactly as specified — accept the hold only when `intake.json` declares `drafting.required is False`, else `DesignFailed` (fail-closed default).
  - **A2.2 test needed a real brief.** `StrudsDriver.draw` validates the drawing grid *before* importing `ezdxf`, so the test writes `building.default_brief()` to `staging/design_brief.json` to let drafting reach the import.
  - **A2.1** replaced the vacuous `test_prompt_phase_is_not_false_flagged` with `test_monitor_probes_and_does_not_kill_healthy_run` (asserts `alive_calls >= 3`, `kill_calls == 0`, artifact present) using `monkeypatch.setattr(pipeline, "HANG_POLL_S", 0.1)`. `HANG_POLL_S = 2.0` added to `pipeline.py` as the prerequisite module constant (006 D4).
- [x] Gate result:
  - `python tools/run_tests.py` → **33 passed, rc 0**.
  - `python tools/verify.py --all` → **rc 1**: 24/25 phases pass; the single failure is the **OPTIONAL** `test-struds` phase (`pytest tests/ -q --live-struds`), rc=1. Root cause is a load-sensitive flake, not a 007 regression: `test_footing_drafting_props.py::test_idempotent_regeneration` raised `PermissionError(13, 'Access is denied')` on a DXF `.saveas`, which then cascaded into a `FileNotFoundError` temp-dir explosion for ~hundreds of unrelated tests. Re-run of that file **in isolation → 9 passed, rc 0**.
  - `python tools/gate_repo.py` → **22/22 PASS, rc 0**.
  - `python -m pytest tests/ -q --timeout=90` (full repo, once, uncontended) → **rc 0, green**. A second *concurrent* run tripped the same drafting timeout (contention), discarded as environmental.
  - `ruff check` on the edited modules (`struds_driver.py`, `pipeline.py`, `pipeline_phases.py`) → clean. One residual `E501` at `automation_state.py:213` is pre-existing and outside the gate scope (`CODE = ["src/struds", "tools"]`).
- [ ] **P5 not closed.** `tools/pin_solver.py` was not run — no validated STRUDS/`strudwin.exe` install is present here; `solver_pins.json` is still `{}`. `require_pin=True` therefore keeps `delegated` correctly unreachable until the pin lands on the target machine (pin first, flip second).
- [ ] Committed as: **not committed** — `patch-0*.md`, `tests/test_delegation.py` and the other new files remain untracked (the untracked-files problem this checklist was meant to fix).

**Residual asterisks after this record (all runtime-only):** `ECC_LANE=shadow` → `delegated` on the STRUDS machine; the live MFC re-drive of the pt2 hang; a clean `verify --all` on an uncontended host.
