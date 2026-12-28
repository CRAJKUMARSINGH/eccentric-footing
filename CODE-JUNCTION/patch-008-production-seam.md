# Patch 008 — B → A: the seam, the flake, the pin, the commit

**Basis:** the B self-assessment. Two of the three residuals were described as wiring jobs; the search says one of them is actually structural. Grading honestly in return: your B is right, and the reason A1 couldn't be closed by wiring is that **there is no production call site to wire**.

## B1 — the real seam: `pipeline.run` has no production caller at all

Grep of the last snapshot I can see (`code_only_for_agents`):

- `pipeline.run(run_dir, state, driver, exe)` is called **only** from `tests/test_afr_regressions.py` (three sites).
- The `pipeline.run(...)` calls in `src/struds/cli.py` and `src/struds/web/app.py` are a **different pipeline** (`struds` package, different signature) — don't touch them.
- The only production automation trigger is `POST /api/pipeline/run` (`app_server.py:~1140`), and it shells `run_aggregator.py --latest` — the **old stack**.

So "every `FakeDriver()` call site becomes `select_driver(...)`" had nothing to bite on: the contract lane's orchestrator is reachable only from tests because *the orchestrator itself is*. The fix is a production entry point for `pipeline.run`, alongside (not replacing) the owner stack.

### B1.1 `tools/lane_entry.py` — the CLI the dashboard and humans both use

```python
#!/usr/bin/env python3
"""Production entry for the contract lane (pipeline.run + select_driver).

Runs ALONGSIDE run_struds_pipeline.py until ECC_LANE=delegated is proven.
Default mode is preflight-only, mirroring run_struds_pipeline's own default:
a bare invocation must never drive the desktop.
"""
import argparse, json, os, sys
from pathlib import Path

def _intake_path(args) -> Path:
    if args.intake:
        return Path(args.intake)
    # ADAPT: default intake resolution via project_intake/project_paths for
    # --project/--building/--version; error out (IntakeInvalid-style) if the
    # project has no intake payload rather than inventing one.
    raise SystemExit("no intake payload: pass --intake or --project/--building")

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--intake"); ap.add_argument("--project")
    ap.add_argument("--building"); ap.add_argument("--version")
    ap.add_argument("--execute", action="store_true",
                    help="drive phases; without it, preflight + receipt only")
    args = ap.parse_args(argv)

    import pipeline as pl, pipeline_state as ps
    import struds_preflight as pf
    from struds_driver import select_driver

    run_dir = Path("output") / "runs" / pl.new_run_id()
    run_dir.mkdir(parents=True, exist_ok=True)
    intake = json.loads(_intake_path(args).read_text(encoding="utf-8"))
    (run_dir / "intake.json").write_text(json.dumps(intake, indent=2))

    exe, searched = pf.resolve_exe(os.environ.get("STRUDS_EXE"))
    if exe is None:
        pf.write_receipt(run_dir / "receipt.json", pf.Result(
            pf.Code.NOT_INSTALLED, "PF-01",
            f"no solver executable; searched {len(searched)} candidates"
        ).as_receipt(run_dir.name))
        return int(pf.Code.NOT_INSTALLED)

    state = ps.State(run_id=run_dir.name, phase="PREFLIGHT", phase_index=0)  # ADAPT ctor
    if not args.execute:
        ps.terminate(run_dir, state, "DONE")      # preflight-only receipt, no desktop
        return 0
    driver = select_driver(run_dir, exe)          # ECC_LANE decides: fake|shadow|delegated
    return pl.run(run_dir, state, driver, exe)
```

### B1.2 Dashboard wiring — `app_server.py` `/api/pipeline/run`

```diff
-    chain = (request.get_json(silent=True) or {}).get("chain", "dry")
-    args = [sys.executable, "-B", str(BASE / "run_aggregator.py"), "--latest"]
+    chain = (request.get_json(silent=True) or {}).get("chain", "dry")
+    if chain in ("shadow", "delegated"):
+        env = {**os.environ, "ECC_LANE": chain}
+        args = [sys.executable, "-B", str(BASE / "tools" / "lane_entry.py")]
+        if chain == "shadow":
+            args.append("--preflight-only")       # no desktop contact
+        else:
+            args.append("--execute")              # requires the elevated session
+    else:
+        args = [sys.executable, "-B", str(BASE / "run_aggregator.py"), "--latest"]
```

Response JSON gains `"lane": chain` so the console tab shows which lane a trigger used. `delegated` from the dashboard must stay behind the same gate the comment already names (elevated desktop session); if `tools/run_state` exposes that gate, call it before Popen and return 409 with the preflight receipt when it says no.

### B1.3 Reachability test — the greppable check becomes a proven invariant

```python
def test_lane_entry_constructs_real_driver_in_shadow(tmp_path, monkeypatch):
    monkeypatch.setenv("ECC_LANE", "shadow")
    captured = {}
    monkeypatch.setattr("pipeline.run",
                        lambda rd, st, drv, exe: captured.update(drv=drv) or 0)
    rc = lane_entry.main(["--intake", str(tmp_path / "intake.json")])
    assert rc == 0 and isinstance(captured["drv"], StrudsDriver)
    assert captured["drv"].sections == ("B300x450", "C230x450")   # from intake

def test_lane_entry_preflight_only_never_imports_gui(tmp_path, monkeypatch):
    monkeypatch.setattr("pipeline.run", lambda *a: (_ for _ in ()).throw(
        AssertionError("preflight-only must not reach pipeline.run")))
    assert lane_entry.main(["--intake", str(tmp_path / "intake.json")]) == 0
```

After B1, the claim changes shape: "the delegated lane is reachable from production via the dashboard and CLI, defaulting to shadow, and that reachability is gate-tested." That is A1 closed — `delegated` actually *doing something* when flipped is then the runtime proof.

## B2 — the flake: direct `saveas` to final paths, fixed structurally

Traced cause (yours + the code): `PermissionError` on `doc.saveas(path)` means the *destination* was open — a concurrent suite, an indexer, or your own verification pass (`ezdxf.readfile` in the same run). Five direct-to-final writes found: `drawings.py:100`, `footing_drafting.py:621`, `footing_sheet.py:263`, `footing_sheet_a4p.py:395`, `lift_drafting.py:149` (`footing_drafting`'s own header comment at :562 describes staging→rename, but the writer still saves to the final path).

The fix belongs in production code, not in the test, because the same lock can eat a **real deliverable** on a real machine:

```python
# struds_session.py — it already owns atomic writes; this belongs beside them
import os, time, uuid
from pathlib import Path

def atomic_saveas(doc, path, attempts: int = 4, backoff: float = 0.25) -> None:
    """Save an ezdxf doc to a unique temp file, then replace into place.

    os.replace can raise PermissionError on Windows while another handle
    (reader, indexer, AV) holds the destination; bounded exponential retry
    covers the sub-second cases without masking real failures.
    """
    path = Path(path)
    tmp = path.with_name(f".{path.stem}.{os.getpid()}.{uuid.uuid4().hex[:8]}"
                         f".tmp{path.suffix}")
    try:
        doc.saveas(str(tmp))
        for i in range(attempts):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if i == attempts - 1:
                    raise
                time.sleep(backoff * (2 ** i))
    finally:
        Path(tmp).unlink(missing_ok=True)
```

Mechanical migration of the five sites: `doc.saveas(X)` → `atomic_saveas(doc, X)`. Then `test_idempotent_regeneration` becomes load-safe for the reason the repo already trusts elsewhere (`atomic_write_bytes` for `.bld` — same pattern, same rationale).

Test: `test_atomic_saveas_survives_destination_lock` — save to `p`, open `p` for read in another handle, regenerate and assert success within the retry budget; and a negative case asserting the PermissionError surfaces after `attempts` exhausted. Add both to `run_tests.py`'s list.

Then re-run `verify.py --all`. If `test-struds` still goes red under contention after B2, the remaining suspect is a reader in the test itself holding the file; instrument before touching the gate. **Do not** "fix" this by making the phase non-OPTIONAL or by widening timeouts — the flake was I/O contention, and contention is what atomic writes solve.

## B3 — P5: pin at install time, not on the dev box

"No strudwin.exe here" is the correct reason P5 stayed open — which means pinning was placed on the wrong machine. Move it into `install.ps1`:

```powershell
# install.ps1 — append after the solver path is confirmed
$exe = $null
foreach ($cand in @("$env:STRUDS_EXE", "C:\STRUDWIN\strudwin.exe")) {
    if ($cand -and (Test-Path $cand)) { $exe = $cand; break }
}
if ($exe) {
    $hash = (Get-FileHash -Algorithm SHA256 $exe).Hash.ToLower()
    $pinsPath = Join-Path $PSScriptRoot "solver_pins.json"
    $pins = if (Test-Path $pinsPath) { Get-Content $pinsPath -Raw | ConvertFrom-Json } else { [pscustomobject]@{} }
    $name = Split-Path $exe -Leaf
    $entry = [pscustomobject]@{ sha256 = $hash
                                pinned_at = (Get-Date).ToUniversalTime().ToString("o")
                                machine = $env:COMPUTERNAME }
    if ($pins.PSObject.Properties[$name]) { $pins.$name = $entry } else { $pins | Add-Member -NotePropertyName $name -NotePropertyValue $entry }
    $pins | ConvertTo-Json -Depth 4 | Set-Content $pinsPath -Encoding UTF8
    Write-Host "Pinned $name ($($hash.Substring(0,12))...)"
} else {
    Write-Warning "Solver not found — solver_pins.json left unpopulated; delegated lane stays gated"
}
```

P5 then closes *by construction*: every machine that has a solver gets pinned during install, and every machine without one is correctly unpinned — which is exactly the state `require_pin=True` wants. Record in the application record that the pin is machine-scoped (reinstall/pin after any solver update — that's `SOLVER_UNPINNED` doing its job, not a bug).

## B4 — the commit series (finally closes "nothing committed")

Six small commits, in this order, each referencing its patch application record:

```
1  docs: split rulebook from README; gate reads docs/RULEBOOK.md          [002-A]
2  solver: hung probe + evidence bridge + typed STAAD/FAILSAFE paths      [002-P1,P2,P7,P8]
3  state: single budget table in pipeline_state                           [002-P3]
4  lane: delegation via run_phase + sections + offline draw + contracts   [006 D1-D5]
5  lane-entry: lane_entry.py + select_driver wiring + dashboard lane param [007-A1, 008-B1]
6  drafting: atomic_saveas at five write sites; pin-at-install            [008-B2,B3]
```

`git add` per commit; the `CODE-JUNCTION/patch-*.md` files go in commit 1's group or their own docs commit. After commit 6, `git status` clean is the artifact the A3 checklist asked for.

---

## What each residual becomes after 008

| Residual | Status |
|---|---|
| A1 seam unwired | B1: real production entry (CLI + dashboard), default `shadow`, reachability gate-tested |
| A3 `test-struds` red | B2: atomic saves remove the lock class; re-run `verify --all` — a green full-suite is then a *stable* claim, not a lucky one |
| A4 P5 | B3: pin-at-install; `require_pin` stays load-bearing |
| A4 commit/tracking | B4: six commits, records referenced |
| Run-only items (unchanged) | `ECC_LANE=shadow` clean on the STRUDS machine → `delegated` phase-by-phase; live MFC re-drive of the pt2 hang |

One process note, same spirit as your disclosure: I inferred the `ps.State` constructor and intake resolution inside `lane_entry.py` from the snapshot's shapes — both are marked ADAPT, and B1.3's tests are what turn those ADAPTs into verified code rather than trusted code.

---

# Application record — patch-008 (applied 2026-12-28)

Agent run against `main` at `6fd7f4d`. Each workstream is graded **DONE**
(code present and gate-checked), **DONE-ADAPTED** (the patch's literal
instruction was wrong and was corrected), **ALREADY DONE** (the patch's
diagnosis was stale) or **NOT DONE**.

## B2 — atomic DXF saves — DONE

- `struds_session.py`: added `import uuid` and `atomic_saveas(doc, path,
  attempts=4, backoff=0.25)`. Saves to `.<stem>.<pid>.<uuid8>.tmp<ext>`, then
  `os.replace` with bounded exponential backoff, `unlink(missing_ok=True)` in a
  `finally` so no temp survives a failure. This is exactly the shape the patch
  specified; the Windows `PermissionError` (winerror 32) retry is the whole
  point and is exercised by a test.
- Five `doc.saveas(X)` sites migrated, each with the import added:
  - `drawings.py` — `_save_doc`
  - `footing_drafting.py` — `_save_doc`
  - `footing_sheet.py` — `_DxfBackend.save`
  - `footing_sheet_a4p.py` — `_save_dxf`
  - `lift_drafting.py` — `write_dxf`
- Test `tests/test_atomic_saveas.py` (3 tests: temp-replace, destination-lock
  survival with a reader released on a thread, retry-exhaustion leaves no
  destination and no temp). Registered in `tools/run_tests.py`.

## B1 — production seam — DONE-ADAPTED

- `tools/lane_entry.py` created. **Two literal instructions in the patch were
  wrong and were corrected**, not merely reported:
  1. The patch's `lane_entry.py` diff builds `ps.State(run_id=..., phase=
     "PREFLIGHT", phase_index=0)`. `pipeline_state.State.__init__` accepts
     `run_id, input_hash, solver` only (`phase` is a derived property and
     `phase_index` is not a ctor arg), so the literal call raises `TypeError`.
     The real code builds `State(run_id, input_hash, solver)` and `ps.save`s it
     before either terminating (preflight-only) or handing to `pl.run`.
  2. The patch's dashboard diff passes `--preflight-only`, but its own
     `lane_entry.py` defines no such flag. The flag was added and the default
     (no `--execute`) is the preflight-only path.
- `--execute` is gated: it needs an intake, requires the pinned solver, and is
  the only path that late-imports `select_driver` and calls `pl.run`. The
  default path writes a PF-01 receipt and terminates `DONE` — it never drives
  the desktop. This is the "default shadow, opt-in delegated" contract the patch
  asked for.
- `app_server.py` `/api/pipeline/run`: `chain in ("shadow","delegated")` now
  spawns `python -B tools/lane_entry.py {--preflight-only|--execute}` with
  `ECC_LANE=chain` in the env and reports `"lane": chain`. Every other chain
  keeps the legacy `run_aggregator.py --latest` path unchanged.
- Tests `tests/test_lane_entry.py` (2 tests): the delegated path is asserted to
  construct a **real** `StrudsDriver` with the expected sections; the default
  path is asserted to be preflight-only with `select_driver` monkeypatched to
  raise if reached. These tests are what turn the two ADAPTs into verified code.

## B3 — pin-at-install — ALREADY DONE (no change)

The patch claims `install.ps1` does not pin the solver. `install.ps1` lines
15-19 **already** run `python tools/pin_solver.py --all`. The diagnosis was
stale; nothing was changed, and no duplicate was added.

## B4 — the six-commit series — NOT DONE

No commit was made. Committing is an action the user has not requested in this
round; the working tree keeps the changes uncommitted. This is recorded rather
than silently skipped.

## Gate results (this run)

| Gate | Command | Result |
|---|---|---|
| Unit/regression lane | `python tools/run_tests.py` | **38 passed (was 33), rc 0** |
| Repo rules | `python tools/gate_repo.py` | **22/22 PASS, rc 0** |
| Lint the new module | `python -m ruff check tools/lane_entry.py` | clean |
| Full suite | `python tools/verify.py --all` → `test` phase | **rc 0 (1031.9 s)** |
| Slow suite | `python tools/verify.py --all` → `test-slow` phase | **rc 0 (19.3 s)** |

**`verify --all` notes (honest):** the `--all` run's `prose` phase reported
`rc=1`. That was **not** caused by patch-008 code: `tools/prose.py` flagged
`docs/ops/SESSION-LOG.md: mixed-ending: mixed line endings` — a pre-existing
mixed line-ending in the session-log mirror (the committed blob is all-CRLF; a
prior rewrite left the working tree almost all-LF with a couple of CRLF lines).
Standing order 2 requires refreshing that mirror every session, so it was
normalised to CRLF as part of the sync; `python tools/verify.py --phase prose`
then returned rc 0 on its own.

The `--all` run's `test-struds` phase (the live-desktop, `OPTIONAL` phase) did
**not complete** within the observation window on this box and was stopped. It
is the one phase the patch cannot close from here: `test` and `test-slow` are
green, but the live `ECC_LANE=shadow`→`delegated` drive needs the STRUDS
machine, and that is exactly the residual the "Reachability claim" section below
leaves open.

## Reachability claim — what is proven, what is not

- **Proven offline:** the seam *exists and is reachable in-process* — the tests
  build a real driver through `lane_entry` and assert the default never touches
  `select_driver`. B2's lock-survival test actually exercises the Windows
  `os.replace` retry through ezdxf 1.3.4. `gate_repo` 22/22 and `run_tests` 38
  green are real.
- **NOT proven offline (runtime-only, unchanged by this patch):** that a
  `shadow` then `delegated` run drives the live MFC desktop cleanly, and that
  the pre-fix `test-struds` flake is *gone* under contention on the STRUDS
  machine. B2 removes the *mechanism* (the locked-destination save) that the
  flake was traced to, but removing a mechanism is not the same as observing the
  green result on hardware this environment does not have. A green
  `verify --all` on the STRUDS box is what converts that from "should" to
  "is".

