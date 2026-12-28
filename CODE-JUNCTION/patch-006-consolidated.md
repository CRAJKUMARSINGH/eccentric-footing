# Patch 006 — consolidated, written against the `code_only_for_agents` snapshot

## What this snapshot actually contains (verified line-by-line)

**Present and correct:**
- `struds_dialogs.is_hung` (line 36) + `watch_stall` in its hung-aware poll-loop form (lines 330–350) — P1's probe layer, done.
- `pipeline.capture_evidence` → `dump_diagnostics` bridge with screenshot into `screenshots[]`, and `abort` passing `phase` (lines 103–137) — P2, done.
- Budget consolidation: `pipeline.TIMEOUTS = dict(ps.PHASE_BUDGETS)`, `run_struds_pipeline.PHASE_TIMEOUTS = dict(ps.DESKTOP_PHASE_BUDGETS)` — P3, done, values consistent.
- `pipeline.py:238` FailSafe typed guard — P7, done.
- `staad_assess.main` returns typed `code 10 SOLVER_UNAVAILABLE` + receipt JSON on missing report — P8, done.
- `solve` contract relaxed to accept `analysis.esr`; `pipeline.py:65` `is_alive` hook; one-shot probe at lines 170–173 raising `detail={"hung": True}`.
- Delegation scaffold (`DELEGATIONS`, `_rsp_mod`, `_delegate`) with harvest + budget-min — the 003 state.

**Absent — this snapshot is pre-004/pre-005 in these exact spots:**

| # | Where | What's missing / wrong |
|---|-------|------------------------|
| A | `struds_driver._delegate` | Still `fn()` **directly** — F1's `run_phase` routing not applied; budget write still decorative |
| B | `struds_driver.DELEGATIONS` | `postprocess` still `{"design_report.txt": "ESR"}` (round-3 finding #4, still live); `draw` still `phase5_footing` + `{}` (finding #6) |
| C | `pipeline_phases.postprocess` | Still JSON-only (`check_report.json`) — F5 not applied |
| D | `StrudsDriver.__init__` | No `sections` param — F3 not applied |
| E | `pipeline.py:170` | Probe is still **one-shot before the runner** — round-3 finding #2 unresolved (no monitor thread anywhere; search confirms) |
| F | `tools/run_tests.py` | Unchanged — no delegation wiring (G1 unmet) |
| G | `tests/` | **No `test_delegation.py` exists in this snapshot** |
| H | driver | No status-vocabulary guard (G2), no `driver_from_intake`/`ECC_LANE` (G6) |
| I | `solver_pins.json` | Still `{}` — P5 unapplied; `SOLVER_UNPINNED` remains dead code |
| J | `_rsp_mod` | `rsp.configure(...)` called unconditionally — the round-4 defect you fixed is **not** in this snapshot |

**The discrepancy you must resolve first:** round 4 reported `test_delegation.py` 5/5 green, F1 proven, `postprocess`→`design.fds`, and a guarded `configure`. None of that is in this export. Either the export is stale, or those edits were lost/never committed (round 4 itself noted the `patch-*` files were untracked and nothing was committed). **Before applying 006, diff your working tree against this snapshot** — if the round-4 edits exist there, 006's table above tells you which to keep; if they don't, this patch re-delivers them against the snapshot's exact anchors. Do not apply 006 twice.

---

## D1 — `_delegate`: route through the wrapper, guard the vocabulary

Replace `_delegate` wholesale (anchors: the version in this snapshot, with `fn()  # owner fns are no-arg by design`):

```python
_RUN_PHASE_STATUSES = ("OK", "INCOMPLETE", "STALL", "ERROR")

def _delegate(self, hook, session, staging: Path, remaining):
    rsp = self._rsp_mod()
    spec = self.DELEGATIONS[hook]
    fn = getattr(rsp, spec["fn"], None)
    if fn is None:
        raise ModelBuildFailed(f"delegation target {spec['fn']!r} missing")

    # now actually read: run_phase() does PHASE_TIMEOUTS.get(phase) at rsp:~2827
    budget = min(rsp.PHASE_TIMEOUTS.get(spec["index"], rsp.PHASE_TIMEOUT_DEFAULT),
                 remaining())
    if budget <= 0:
        raise PhaseTimeout(f"{hook}: no budget remaining")
    rsp.PHASE_TIMEOUTS[spec["index"]] = budget

    args = self._phase_args(hook)          # D4 below; {} where nothing to pass
    sources = {dest: Path(getattr(rsp, var))
               for dest, var in spec["artifacts"].items()}
    started = time.monotonic()
    status, detail = rsp.run_phase(spec["index"], lambda: fn(**args),
                                   modal_pump=True)
    self.log(f"delegate {hook} -> {spec['fn']} {status} in "
             f"{time.monotonic() - started:.1f}s")

    if status not in _RUN_PHASE_STATUSES:
        raise ModelBuildFailed(
            f"{hook}: run_phase returned {status!r}, not a documented status; "
            "owner contract changed or test stub is lying")
    if status == "STALL":
        raise PhaseTimeout(f"{hook}: {detail}", detail={"stalled": True})
    if status == "ERROR":
        exc = detail if isinstance(detail, BaseException) else None
        raise ModelBuildFailed(f"{hook}: {spec['fn']} raised {exc!r}") from exc
    if status != "OK":
        raise ModelBuildFailed(f"{hook}: phase reported {status}")

    for dest, src in sources.items():
        if not src.is_file() or src.stat().st_size == 0:
            raise ModelBuildFailed(
                f"{hook}: {spec['fn']} ran but artifact {src.name} missing/empty")
        shutil.copy2(src, staging / dest)
```

The vocabulary guard subsumes the round-4 stub dispute: a raw-bool return now fails here, in production code, not in an edited test.

## D2 — `DELEGATIONS`: fix the two wrong rows, thread sections

```python
    DELEGATIONS = {
        "build_model": {"fn": "phase2_repair", "index": 2,
                        "artifacts": {"model.bld": "BLD"},
                        "wants_sections": True},
        "solve":       {"fn": "phase3_analyse", "index": 3,
                        "artifacts": {"analysis.esr": "ESR",
                                      "analysis.fds": "FDS"}},
        "postprocess": {"fn": "phase4_design", "index": 4,
                        "artifacts": {"design.fds": "FDS"}},   # phase 4 writes FDS
        # draw is NOT delegated: drafting is offline in this repo
        # (footing_dxf/footing_drafting/lift_drafting/drawings). See D5.
        "export":      {"fn": "phase6_save", "index": 6,
                        "artifacts": {"export.std": "STD"}},
    }

    def _phase_args(self, hook) -> dict:
        if self.DELEGATIONS[hook].get("wants_sections"):
            if not self.sections:
                raise ModelBuildFailed(
                    f"{hook}: no sections supplied; the delegated lane "
                    "refuses RAJAT defaults")
            return {"sections": self.sections}
        return {}
```

`__init__` gains `sections: tuple[str, str] | None = None` stored verbatim. Note the new `export` hook: phase 6 was previously unmapped while `pipeline.PHASES` has an EXPORT phase — add `def export(self, session, staging, remaining): self._delegate("export", ...)` and a matching harvest row. (If you keep EXPORT on the fake lane for now, delete the row and say so; an unwired hook that *looks* wired is worse than none.)

## D3 — `pipeline_phases.postprocess`: accept the artifact that exists

```diff
-    report = staging / "check_report.json"
-    if not report.is_file():
-        raise DesignFailed("postprocess produced no check_report.json")
-    try:
-        data = json.loads(report.read_text(encoding="utf-8"))
-    except json.JSONDecodeError as exc:
-        raise DesignFailed(f"check_report.json unparseable: {exc}") from None
-    if data.get("status") == "fail":
-        raise DesignFailed("design checks failed: "
-                           + "; ".join(data.get("failures", [])[:5]))
-    return {"check_report.json": report}
+    report = staging / "check_report.json"
+    fds = staging / "design.fds"
+    if report.is_file() and report.stat().st_size:
+        try:
+            data = json.loads(report.read_text(encoding="utf-8"))
+        except json.JSONDecodeError as exc:
+            raise DesignFailed(f"check_report.json unparseable: {exc}") from None
+        if data.get("status") == "fail":
+            raise DesignFailed("design checks failed: "
+                               + "; ".join(data.get("failures", [])[:5]))
+        return {"check_report.json": report}
+    if fds.is_file() and fds.stat().st_size:
+        return {"design.fds": fds}   # STRUDS delegation; assessment in staad_assess lane
+    raise DesignFailed("postprocess produced neither check_report.json nor design.fds")
```

## D4 — mid-phase wedge: monitor thread around the runner

The snapshot's probe (pipeline.py:170) runs once before the runner blocks. Replace that one-shot block with a monitor thread + kill-to-unblock (mechanism: killing the wedged solver makes the parked win32 calls fail fast, the phase body raises, the chain unwinds typed):

```python
    import threading as _threading
    hung = _threading.Event()
    stop = _threading.Event()

    def _monitor(poll_s: float = 2.0):
        while not stop.wait(poll_s):
            probe = getattr(driver, "is_alive", None)
            if not callable(probe) or session is None:
                return
            try:
                alive = probe(session)
            except Exception:
                continue
            if not alive:
                hung.set()
                try:
                    driver.kill(session)
                except Exception:
                    pass
                return

    monitor = _threading.Thread(target=_monitor, daemon=True, name="hang-monitor")
    monitor.start()
```

wrap the existing `while True:` loop in `try/finally: stop.set()`, and in the generic exception handler:

```python
    except PhaseError:
        raise
    except Exception as exc:
        if hung.is_set():
            raise PhaseTimeout(f"{phase}: solver window hung mid-phase; killed "
                               "to unblock", detail={"hung": True}) from exc
        raise
```

Keep the one-shot check too (cheap, catches a wedge present at phase entry). Make the 2.0 s a module constant `HANG_POLL_S` so G-tests can shrink it.

## D5 — `draw`: offline, no delegation

```python
    def draw(self, session, staging: Path, remaining):
        """Drafting is OFFLINE in this repo (footing_dxf/footing_drafting/
        lift_drafting/drawings) — driven from harvested artifacts, never the
        GUI. staging in, staging out; no solver seat."""
        import drawings
        drawings.draft_all(intake=self.intake or {}, sources=staging, out=staging)
```

`__init__` also takes `intake: dict | None = None`. ADAPT the `draft_all` signature to `drawings.py`'s real entry point; the invariant (sources=out=staging) is the tested contract. Delete the `draw` row from `DELEGATIONS`.

## D6 — `_rsp_mod` guard (the round-4 defect, re-delivered)

```diff
     def _rsp_mod(self):
         if self._rsp is None:
             import run_struds_pipeline as rsp
-            rsp.configure(project=self.project, building=self.building,
-                          version=self.version)
+            conf = getattr(rsp, "configure", None)
+            if conf is not None and any(
+                    v is not None for v in (self.project, self.building,
+                                           self.version)):
+                conf(project=self.project, building=self.building,
+                     version=self.version)
             self._rsp = rsp
         return self._rsp
```

Only-when-overridden also preserves `configure`'s documented "bare call leaves monkeypatched globals untouched" behavior for tests.

## D7 — `tests/test_delegation.py` (does not exist in this snapshot — create it)

Carry over from patch 005 verbatim: `test_hang_monitor_raises_hung_detail` (blocked runner unblocked by `kill()`, asserts `detail["hung"] is True` and `killed`), `test_postprocess_accepts_design_fds` / `..._rejects_empty_staging` (error message names both artifacts), `test_draw_offline_staging_in_out` (asserts both the driver invariant and the lane post-condition), `test_driver_from_intake_sections` / `..._refuses_defaults`, plus `test_delegate_budget_min_and_harvest` (stub rsp module via `monkeypatch.setitem(sys.modules, ...)`, assert `min(120,45)==45` reached `PHASE_TIMEOUTS`, harvest happened, and a raw-bool return from `run_phase` now raises the vocabulary error — that last assertion is D1's guard made testable).

## D8 — gate wiring (`tools/run_tests.py`, fixed list)

```diff
     "tests/test_footing_drafting.py::test_ezdxf_absent_skips_drafting_but_completes_reports",
+    "tests/test_delegation.py",
+    "tests/test_delegation.py::test_hang_monitor_raises_hung_detail",
+    "tests/test_delegation.py::test_postprocess_accepts_design_fds",
+    "tests/test_delegation.py::test_postprocess_rejects_empty_staging",
+    "tests/test_delegation.py::test_draw_offline_staging_in_out",
+    "tests/test_delegation.py::test_driver_from_intake_sections",
+    "tests/test_delegation.py::test_delegate_budget_min_and_harvest",
```

## D9 — `driver_from_intake` + explicit lane flag

Exactly as patch 005 G6 (factory resolving `member_schedule` → `(beam, column)`, `IntakeInvalid` on absence; `ECC_LANE` env default `"fake"`; the delegated lane is test-only **by record** until the live phase-by-phase proof).

## D10 — close P5 while you're in the tree

`solver_pins.json` is still `{}` in this snapshot. Run `tools/pin_solver.py` against the validated install, commit the populated file, and run production with `--require-pin`. One commit, one command, closes the last dead code path from patch 002.

---

## Apply order (this patch is self-contained; 004/005 are historical)

D0 (diff vs working tree) → D6, D3, D8, D10 (small, independent) → D1+D2+D5 (driver, one commit) → D4 (monitor) → D7+D9 (tests + lane flag). Then the three runtime facts no patch supplies: the live MFC re-drive of the pt2 hang, one full `verify --all` / `gate_repo`, and the first `ECC_LANE=delegated` live run, phase by phase.
