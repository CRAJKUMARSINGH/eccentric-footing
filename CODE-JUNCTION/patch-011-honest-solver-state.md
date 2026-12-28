# Patch 011 — the honest solver state

**One operator, one desktop, one verdict.**

**Basis.** `main` at `70409dd`, cloned from GitHub — not `code_only_for_agents.zip`. The zip predates patches 008–010 (it has no `tools/lane_entry.py` and no `atomic_saveas`), so a patch written against it would repeat the "ADAPT-inferred, crashes on contact" problem the 008 record describes. Every finding below cites a line at `70409dd`. Every fix was applied to a clone and run. What I could not observe is in §6, not in a footnote.

**Companion file.** `patch-011-honest-solver-state.patch` is the same diff as §4, for `git apply`. 21 files, +1171 / −47. It applies cleanly to an untouched export of `70409dd`.

**What this patch is not.** It does not make STRUDS run. It makes the tool tell the truth about whether STRUDS can run, is running, or refused — which is the part of "enterprise grade for one user" that can be finished without the desktop.

---

## 1. The two flags you raised

### Flag 1 — "`readme.md` is the session-log mirror and collides with `README.md`"

**Already closed at `70409dd`. No decision is pending.**

- `git ls-files` holds one root readme path, `README.md`, and it is a product README: quickstart, layout table, solver and preflight contract, gates, contracts.
- No two of the 2,698 tracked paths differ only by case.
- The session mirrors are `creat.md` and `docs/ops/SESSION-LOG.md`, as standing order 2 says. `docs/ops/SESSION-LOG.md:2096` records the reconciliation: "README.md is the single tracked readme path, the lowercase on-disk duplicate readme.md is deleted".

The flag is stale text carried forward in `CODE-JUNCTION/ENTERPRISE GRADE.txt` and `grok.txt`. What was missing is anything that stops it coming back, since Git on Linux will happily track both spellings. This patch adds that as gate **R23**.

### Flag 2 — "the real blocker is the desktop automation: hangs, assertions, no clean solver-unavailable state"

**Confirmed, and it is narrower than "hangs".** The hang machinery is real: phase budgets, the `IsHungAppWindow` monitor, label-only button presses, atomic receipts. The deficiency is at the edges, in the state the operator is shown. Nine defects, eight of them reproduced on the unmodified tree.

---

## 2. Findings

Each row was read out of the code at `70409dd`. "Reproduced" means I ran the unmodified tree and saw it.

| # | Defect | Where | Reproduced |
|---|---|---|---|
| D1 | **Every recognised STRUDS dialog aborts the delegated lane with exit 14.** `StrudsWatcher.poll` does `kind = _dialogs.classify(title) or "unknown"` then `if kind not in {"modal","warning","info"}: kind = "unknown"`. `classify()` returns a `(pattern, labels, action)` tuple, never one of those strings, so "Generation Complete", "Save changes", "STRUDS …" all become `unknown`, and `pipeline.run_phase` raises `PhaseTimeout("unclassified dialog")`. The watcher also reads `ui.dialogs()`, which lists every `#32770` window on the desktop whichever program owns it. | `struds_driver.py:73-75`, `struds_dialogs.py:137` | Yes: `poll().kind` for "Generation Complete" is `unknown` |
| D2 | **A solver killed by the hang monitor is reported as a model-build failure.** `except PhaseError: raise` comes before the `hung.is_set()` check. `_delegate` turns the owner phase's `ERROR` into `ModelBuildFailed`, so the receipt says 13 `MODEL_BUILD_FAIL` instead of 14 with `{"hung": true}`. The existing test only covers a runner that raises a plain `RuntimeError`. | `pipeline.py:204` | Yes, by test |
| D3 | **Abort evidence never lists the dialogs.** `capture_evidence` builds a new watcher and calls `drain()` on it. A new watcher has drained nothing, so `evidence.dialogs` is always `[]` — on exactly the aborts where the dialog title is the diagnosis. | `pipeline.py:117-119` | Yes, by test |
| D4 | **The desktop lock is neither exclusive nor kept fresh, and one lane ignores it.** (a) `acquire` is read-then-write: with 4 simultaneous acquirers, more than one won in 62–79 of 200 rounds. (b) The docstring says "30 min without a refresh = stale" but no refresh exists; the desktop phase budgets sum to 2,640 s, so a legitimate long run is reclaimable mid-flight. (c) `run_struds_pipeline.py:3180` calls `acquire(block=True)` with no timeout, which never returns "not acquired", so the "locked by pid=…" message under it is unreachable. (d) `lane_entry --execute` takes no lock. (e) `POST /api/pipeline/run` spawns a process per click. | `struds_session.py:85-99`, `pipeline_state.py:28-36`, `app_server.py:1155` | (a) yes, threads; (b)–(e) by reading |
| D5 | **A refused run leaves a traceback or nothing.** (a) `select_driver` raises `SolverGone` before `pipeline.run` starts: traceback, exit 1, no receipt, state left non-terminal. (b) `--execute` without `--intake` is `SystemExit("…")`: exit 1, an empty run directory. (c) The dashboard's `delegated` chain passes `--execute` and never `--intake`, so its child always dies by (b), into `DEVNULL`, while the API answers "Pipeline trigger started". (d) The preflight-only path never calls `check_binary`: a 2-byte `strudwin.exe` is hashed and the run recorded `DONE`. (e) The typed receipts in `output/runs/<id>/receipt.json` are read by no page; `/api/solver` knows neither the pin nor the lock. | `tools/lane_entry.py:58,77,82`, `app_server.py:1149-1156`, `automation_state.py:222` | (a) (b) (d) yes |
| D6 | **`--execute` on the default lane fabricates a finished run.** With `ECC_LANE` unset, `lane_entry --execute` runs `FakeDriver` end to end: exit 0, `terminal: DONE`, and `artifacts/DRAWINGS/footing.dxf` containing `0\nSECTION`, in `output/runs/` beside real runs, with nothing marking it synthetic. | `struds_driver.py:347`, `tools/lane_entry.py:82` | Yes |
| D7 | **`test-struds` re-runs the whole suite.** The phase is `pytest tests/ -q --live-struds`. `--live-struds` only stops the 15 desktop tests being deselected; it selects 2,451 tests at `70409dd`. This is why the 008 record says the phase "did not complete inside my observation window", and why 007 saw unrelated drafting tests fail inside the desktop phase. | `tools/verify.py:42`, `.github/workflows/struds.yml:25` | Yes: 2,451 collected, 15 with `-m struds` |
| D8 | **Running the tests writes fake failures into the operator's run log.** `RunLog()` defaults to the tracked `output/pipeline_run.jsonl`, which is the file the dashboard derives its status from. After a test run it gains lines such as `PHASE_4_RCC_DESIGN fail rcc_window_not_found`: the dashboard shows a failure that never happened, and `git status` is dirty. | `struds_dialogs.py:366` | Yes: 4 lines appended by one full run |
| D9 | **Nothing prevents the README collision returning** (flag 1). | `tools/gate_repo.py` | n/a |

---

## 3. What the patch does

Nine workstreams. None adds an exit code; the stable table in `docs/PRODUCT.md` is untouched.

**E1 — dialogs are classified, and only the solver's dialogs count** (`struds_driver.py`). A `classify()` hit is `modal`, an assertion is `mfc_assert`, anything else is `unknown`. A dialog owned by a process other than `strudwin.exe` or `design.exe` is recorded as evidence (`kind: foreign`) and skipped. An owner that cannot be determined stays in scope, so the lane still fails closed. Precedent: the owner stack already filters by solver pid in `run_struds_pipeline.struds_dialogs()`. Those two image names are the only solver executables the repo mentions.

**E2 — the hang is the cause, not the consequence** (`pipeline.py`). When the monitor has killed the solver, a typed error from the unwinding runner is re-raised as `PhaseTimeout(detail={"hung": True})`, chained to the original.

**E3 — evidence lists what is on screen** (`pipeline.py`). `capture_evidence` polls its watcher (bounded at 32) before draining it.

**E4 — one driver on the desktop** (`struds_session.py`, `tools/lane_entry.py`, `run_struds_pipeline.py`, `app_server.py`).
- Lock creation is exclusive (`O_CREAT | O_EXCL`). A stale lock is replaced and then confirmed by token. A lock file that exists but is unparseable is treated as a writer mid-create for 5 s.
- `refresh()` and a `heartbeat()` context keep a live run's lock fresh.
- `lane_entry --execute` takes the same lock, without waiting. Busy is exit 19 with the holder in the receipt.
- `run_struds_pipeline.main` waits at most `STRUDS_LOCK_WAIT_S` (default 30) and runs under the heartbeat. That is the whole change to the owner stack: 6 lines.
- The server refuses a second trigger while its first child is alive (409).

**E5 — every refusal is a typed receipt, and one verdict is shown** (`solver_status.py` new, `tools/lane_entry.py`, `struds_driver.py`, `pipeline.py`, `app_server.py`, `automation_state.py`, both dashboard pages).
- `solver_status.availability()` returns `READY`, `BUSY`, `UNPINNED` or `UNAVAILABLE` with the matching code, reasons, remedy, lock holder and the newest contract receipt. It never spawns the solver and never raises. The pin check is cached on the executable's size and mtime, because the dashboard polls every 3 s.
- `lane_entry` writes a receipt for: unreadable or missing intake (21), no executable (10), executable that is not `strudwin.exe` on a live run (10), 0-byte / non-PE binary (10), unpinned on a live run (22), intake without sections (21), busy desktop (19). Preflight-only writes an OK receipt carrying the verdict.
- `StrudsDriver.launch` raises the new `SolverUnavailable` (code 10) on a machine without the desktop stack, before spawning anything.
- `/api/solver` keeps `status`, `reasons`, `struds_exe` and gains `state`, `code`, `code_name`, `remediation`, `lock`, `last_receipt`.
- `/api/pipeline/run` refuses `delegated` unless the verdict is `READY` (409, verdict in the body) and unless `intake` names a `.json` inside the repository (400). Child output goes to `output/pipeline_trigger.log`, which the diagnostics zip now includes.
- `/automation` and `/app/automation` show the verdict.

**E6 — no unmarked fake runs** (`tools/lane_entry.py`). `--execute` needs `ECC_LANE=delegated`. On any other lane it is a usage error (exit 2, nothing written) unless `--simulate` is passed, and then the run directory carries `SIMULATED.json`.

**E7 — the desktop phase runs the desktop tests** (`tools/verify.py`, `struds.yml`). `-m struds --live-struds`: 15 tests, not 2,451. The phase stays `OPTIONAL` and its skip rule is unchanged. The full suite is still the `test` phase.

**E8 — tests do not write the run log** (`struds_dialogs.py`, `tests/conftest.py`). `RunLog()` honours `STRUDS_RUNLOG`; the suite points it at the temp directory. The production default is unchanged.

**R23 — no case-colliding tracked paths** (`tools/gate_repo.py`). 23 gates.

Also: `tools/lane_entry.py` offers `tools.preflight.find_struds_exe()` to `resolve_exe` as its first candidate, so an executable the dashboard's probe can see is one the lane can see. One existing test (`tests/test_lane_entry.py`) gains 4 lines so its lock lives in `tmp_path`. `docs/PRODUCT.md` gains a "Solver verdict" section; `CHANGELOG.md` gains one bullet.

---

## 4. The diff

Apply the companion `.patch` rather than copying from here; this section is for review.

### `struds_driver.py`

```diff
diff --git a/struds_driver.py b/struds_driver.py
index 12280e9..945bcc0 100644
--- a/struds_driver.py
+++ b/struds_driver.py
@@ -23,7 +23,29 @@ from types import SimpleNamespace
 
 import struds_dialogs as _dialogs
 import struds_ui as ui
-from pipeline import IntakeInvalid, ModelBuildFailed, PhaseTimeout, SolverGone
+from pipeline import (
+    IntakeInvalid,
+    ModelBuildFailed,
+    PhaseTimeout,
+    SolverGone,
+    SolverUnavailable,
+)
+
+#: Processes whose dialogs belong to the run (Patch 011 E1).  design.exe is the
+#: RCC design module STRUDS spawns for phase 4.
+SOLVER_IMAGES = frozenset({"strudwin.exe", "design.exe"})
+
+
+def _owner_image(hwnd: int) -> str | None:
+    """Lower-case image name of the process owning ``hwnd``; None if unknown."""
+    try:
+        import psutil
+        import win32process
+
+        _, pid = win32process.GetWindowThreadProcessId(hwnd)
+        return (psutil.Process(pid).name() or "").lower() or None
+    except Exception:
+        return None
 
 
 class _Dialog:
@@ -67,13 +89,24 @@ class StrudsWatcher:
         for hwnd, title, _ in wins:
             if hwnd in self._seen:
                 continue
+            self._seen.add(hwnd)
+            # Patch 011 E1.  A dialog owned by another program is recorded as
+            # evidence but is not the solver's: it must not abort the run.
+            # An owner that cannot be determined stays in scope (fail closed).
+            image = _owner_image(hwnd)
+            if image is not None and image not in SOLVER_IMAGES:
+                self._drained.append({"hwnd": hwnd, "title": title,
+                                      "kind": "foreign", "image": image})
+                continue
+            # classify() returns a (pattern, labels, action) rule or None; the
+            # old code compared that tuple to strings, so every recognised
+            # dialog fell through to "unknown" and aborted with DIALOG_HANG.
             if _dialogs.is_assertion(title):
                 kind = "mfc_assert"
+            elif _dialogs.classify(title) is not None:
+                kind = "modal"
             else:
-                kind = _dialogs.classify(title) or "unknown"
-                if kind not in {"modal", "warning", "info"}:
-                    kind = "unknown"
-            self._seen.add(hwnd)
+                kind = "unknown"
             self._drained.append({"hwnd": hwnd, "title": title, "kind": kind})
             return _Dialog(hwnd, kind, title)
         return None
@@ -104,6 +137,12 @@ class StrudsDriver:
 
     # ---------------------------------------------------------- protocol --
     def launch(self, exe):
+        # Patch 011 E5: a machine without the desktop stack gets a typed
+        # NOT_INSTALLED receipt here, before anything is spawned.
+        if not ui.WINDOWS_AUTOMATION:
+            raise SolverUnavailable(
+                "desktop automation unavailable on this machine "
+                f"({ui._IMPORT_ERROR or 'Windows + pywin32/pywinauto/pyautogui required'})")
         self.proc = subprocess.Popen([str(exe)], cwd=str(exe.parent))
         deadline = time.monotonic() + 60
         hwnd = None
```

### `pipeline.py`

```diff
diff --git a/pipeline.py b/pipeline.py
index 916b541..ee5e649 100644
--- a/pipeline.py
+++ b/pipeline.py
@@ -45,6 +45,16 @@ class SolverGone(PhaseError):
     code = Code.LAUNCH_FAIL
 
 
+class SolverUnavailable(PhaseError):
+    """This machine cannot drive the solver at all (Patch 011 E5).
+
+    Distinct from SolverGone: nothing was launched and nothing died.  The
+    receipt carries NOT_INSTALLED so the operator sees "install / wrong
+    machine", not "launch failed".
+    """
+    code = Code.NOT_INSTALLED
+
+
 class DesignFailed(PhaseError):
     code = Code.DESIGN_FAIL
 
@@ -116,6 +126,11 @@ def capture_evidence(run_dir: Path, driver: Driver, session, reason: str,
     try:
         watcher = driver.watcher() if driver else None
         if watcher is not None:
+            # A fresh watcher has drained nothing yet (Patch 011 E3): poll it
+            # so the evidence records the dialogs on screen at abort time.
+            for _ in range(32):
+                if watcher.poll() is None:
+                    break
             payload["dialogs"] = watcher.drain()
         if session is not None and getattr(session, "hwnd", None):
             payload["hwnds"].append(session.hwnd)
@@ -201,7 +216,13 @@ def run_phase(run_dir: Path, state: ps.State, phase: str, runner,
                         raise
                     settle += 1
                     session = driver.settle_reacquire(session)
-    except PhaseError:
+    except PhaseError as exc:
+        # Patch 011 E2: when the monitor killed a wedged solver, whatever the
+        # parked runner raised afterwards is a consequence, not the cause.
+        if hung.is_set() and not exc.detail.get("hung"):
+            raise PhaseTimeout(f"{phase}: solver window hung mid-phase; "
+                               f"killed to unblock ({exc})",
+                               detail={"hung": True}) from exc
         raise
     except Exception as exc:
         if hung.is_set():
```

### `struds_session.py`

```diff
diff --git a/struds_session.py b/struds_session.py
index 1e144b7..b82bb61 100644
--- a/struds_session.py
+++ b/struds_session.py
@@ -17,16 +17,21 @@ CLI
 from __future__ import annotations
 
 import argparse
+import contextlib
 import json
 import os
 import socket
 import sys
+import threading
 import time
 import uuid
 from pathlib import Path
 
 DEFAULT_LOCK = Path(__file__).resolve().parent / "struds_session.lock"
 DEFAULT_STALE_S = 1800.0        # 30 min without a refresh = stale
+#: A lock file that exists but cannot be parsed is a writer caught between
+#: create and write.  Only an unreadable file older than this is reclaimable.
+UNREADABLE_GRACE_S = 5.0
 
 
 def _pid_alive(pid: int) -> bool:
@@ -51,6 +56,7 @@ class SessionLock:
         self.path = Path(path)
         self.owner = owner
         self.stale_after = stale_after
+        self._token = uuid.uuid4().hex      # proves a lock file is ours
 
     # -- inspection --------------------------------------------------------
     def read(self) -> dict | None:
@@ -90,14 +96,101 @@ class SessionLock:
         """
         deadline = time.monotonic() + timeout_s
         while True:
+            # Patch 011 E4: creation is exclusive, so two processes started
+            # in the same instant (a double-clicked trigger) cannot both win.
+            if self._create_exclusive():
+                return {"acquired": True, "holder": self.read()}
             info = self.read()
-            if info is None or self.is_stale(info):
-                self._write()
+            if self._reclaimable(info) and self._steal():
                 return {"acquired": True, "holder": self.read()}
             if not block or (timeout_s and time.monotonic() > deadline):
                 return {"acquired": False, "holder": info}
             time.sleep(poll_s)
 
+    def _payload(self) -> bytes:
+        exe = sys.executable
+        try:
+            import psutil
+
+            exe = psutil.Process(os.getpid()).exe() or exe
+        except Exception:
+            pass
+        return json.dumps({
+            "pid": os.getpid(),
+            "owner": self.owner,
+            "host": socket.gethostname(),
+            "exe": exe,
+            "ts": time.time(),
+            "token": self._token,
+        }).encode("utf-8")
+
+    def _create_exclusive(self) -> bool:
+        try:
+            self.path.parent.mkdir(parents=True, exist_ok=True)
+            fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
+        except FileExistsError:
+            return False
+        except OSError:
+            return False
+        with os.fdopen(fd, "wb") as fh:
+            fh.write(self._payload())
+        return True
+
+    def _reclaimable(self, info: dict | None) -> bool:
+        if info is not None:
+            return self.is_stale(info)
+        try:        # exists but unparseable: a writer mid-create, or debris
+            age = time.time() - self.path.stat().st_mtime
+        except OSError:
+            return False        # vanished: the next loop turn creates it
+        return age > UNREADABLE_GRACE_S
+
+    def _steal(self) -> bool:
+        """Replace a stale lock, then confirm we are the one who kept it."""
+        try:
+            atomic_write_bytes(self.path, self._payload())
+        except OSError:         # Windows: another handle has the file open
+            return False
+        time.sleep(0.2)         # let a simultaneous stealer's replace land
+        return (self.read() or {}).get("token") == self._token
+
+    def refresh(self) -> bool:
+        """Re-stamp ``ts`` while we still hold the lock (heartbeat body)."""
+        info = self.read()
+        if not info or info.get("token") != self._token:
+            return False
+        try:
+            atomic_write_bytes(self.path, self._payload())
+        except OSError:         # a reader held it; the next beat retries
+            return False
+        return True
+
+    @contextlib.contextmanager
+    def heartbeat(self, interval_s: float | None = None):
+        """Keep the lock fresh for the life of a run (Patch 011 E4).
+
+        The desktop phase budgets sum to more than ``stale_after``; without a
+        refresh a legitimate long run is reclaimed mid-flight and a second
+        driver starts on the same desktop.
+        """
+        interval = interval_s or max(1.0, min(60.0, self.stale_after / 4))
+        stop = threading.Event()
+
+        def _beat():
+            while not stop.wait(interval):
+                try:
+                    self.refresh()
+                except Exception:
+                    pass
+
+        thread = threading.Thread(target=_beat, daemon=True, name="session-lock-heartbeat")
+        thread.start()
+        try:
+            yield self
+        finally:
+            stop.set()
+            thread.join(timeout=2.0)
+
     def release(self, force: bool = False) -> bool:
         """Drop the lock.  With ``force`` remove it regardless of owner."""
         info = self.read()
@@ -112,21 +205,7 @@ class SessionLock:
             return False
 
     def _write(self) -> None:
-        exe = sys.executable
-        try:
-            import psutil
-
-            exe = psutil.Process(os.getpid()).exe() or exe
-        except Exception:
-            pass
-        payload = {
-            "pid": os.getpid(),
-            "owner": self.owner,
-            "host": socket.gethostname(),
-            "exe": exe,
-            "ts": time.time(),
-        }
-        atomic_write_bytes(self.path, json.dumps(payload).encode("utf-8"))
+        atomic_write_bytes(self.path, self._payload())
 
     # -- context manager ---------------------------------------------------
     def __enter__(self):
```

### `solver_status.py`

```diff
diff --git a/solver_status.py b/solver_status.py
new file mode 100644
index 0000000..563ae85
--- /dev/null
+++ b/solver_status.py
@@ -0,0 +1,167 @@
+"""One verdict on "can this machine run a live solver phase right now?".
+
+Patch 011 E5.  Before this module the answer was scattered: ``tools.preflight``
+knew the platform and modules, ``struds_preflight`` knew the pin, the session
+lock knew whether a run was in flight, and the typed receipts of the contract
+lane were written to ``output/runs/<id>/receipt.json`` where no page read them.
+
+``availability()`` composes those into a single state the API, the dashboard
+and ``tools/lane_entry.py`` all read:
+
+    READY        Windows + automation modules + solver present + pinned + idle
+    BUSY         a live process holds the desktop session lock
+    UNPINNED     solver present but its hash is not (or no longer) pinned
+    UNAVAILABLE  wrong platform, missing modules, or no solver executable
+
+Read-only: never spawns the solver, never touches a window, never raises.
+"""
+from __future__ import annotations
+
+import json
+import os
+import time
+from pathlib import Path
+
+import struds_preflight as pf
+import struds_session
+
+_REPO = Path(__file__).resolve().parent
+
+STATES = ("READY", "BUSY", "UNPINNED", "UNAVAILABLE")
+
+_STATE_CODE = {
+    "READY": pf.Code.OK,
+    "BUSY": pf.Code.INSTANCE_BUSY,
+    "UNPINNED": pf.Code.SOLVER_UNPINNED,
+    "UNAVAILABLE": pf.Code.NOT_INSTALLED,
+}
+
+#: The dashboard polls every few seconds; hashing the solver binary each time
+#: would be wasteful.  Keyed on (path, size, mtime_ns, pin-file mtime_ns).
+_PIN_CACHE: dict[tuple, pf.Result] = {}
+
+
+def _pin_file(root: Path) -> Path:
+    return Path(os.environ.get("STRUDS_PIN_FILE") or root / "solver_pins.json")
+
+
+def _pin_result(exe: Path, root: Path) -> pf.Result:
+    pin_file = _pin_file(root)
+    try:
+        st = exe.stat()
+        pin_m = pin_file.stat().st_mtime_ns if pin_file.exists() else 0
+        key = (str(exe), st.st_size, st.st_mtime_ns, pin_m)
+    except OSError:
+        key = None
+    if key is not None and key in _PIN_CACHE:
+        return _PIN_CACHE[key]
+    result = pf.check_binary(exe, pin_file=pin_file, require_pin=True)
+    if key is not None:
+        _PIN_CACHE.clear()
+        _PIN_CACHE[key] = result
+    return result
+
+
+def lock_holder(lock_path: Path | None = None) -> dict | None:
+    """The live holder of the desktop session lock, or None when it is free."""
+    # DEFAULT_LOCK is read at call time so tests (and a relocated lock) apply.
+    lock = struds_session.SessionLock(lock_path or struds_session.DEFAULT_LOCK)
+    info = lock.read()
+    if not info or lock.is_stale(info):
+        return None
+    return {
+        "pid": info.get("pid"),
+        "owner": info.get("owner"),
+        "host": info.get("host"),
+        "age_s": round(max(0.0, time.time() - float(info.get("ts", 0))), 1),
+    }
+
+
+def last_receipt(root: Path | None = None, scan: int = 40) -> dict | None:
+    """Newest ``output/runs/<id>/receipt.json`` — the contract lane's verdict."""
+    runs = (root or _REPO) / "output" / "runs"
+    try:
+        dirs = sorted((d for d in runs.iterdir() if d.is_dir()),
+                      key=lambda d: d.name, reverse=True)[:scan]
+    except OSError:
+        return None
+    newest, newest_m = None, -1.0
+    for d in dirs:
+        path = d / "receipt.json"
+        try:
+            mtime = path.stat().st_mtime
+        except OSError:
+            continue
+        if mtime > newest_m:
+            newest, newest_m = path, mtime
+    if newest is None:
+        return None
+    try:
+        data = json.loads(newest.read_text(encoding="utf-8"))
+    except (OSError, ValueError):
+        return None
+    if not isinstance(data, dict):
+        return None
+    code = data.get("code")
+    return {
+        "run_id": data.get("run_id") or newest.parent.name,
+        "phase": data.get("phase"),
+        "code": code,
+        "code_name": data.get("code_name"),
+        "message": data.get("message"),
+        "ts": data.get("ts"),
+        "remediation": data.get("remediation") or _remediation(code),
+    }
+
+
+def _remediation(code) -> str:
+    try:
+        return pf.REMEDIATION.get(pf.Code(int(code)), "")
+    except (TypeError, ValueError):
+        return ""
+
+
+def availability(root: Path | None = None, lock_path: Path | None = None) -> dict:
+    """The single solver verdict.  Never raises."""
+    root = root or _REPO
+    reasons: list[str] = []
+    warnings: list[str] = []
+    exe = None
+    state = "UNAVAILABLE"
+    holder = None
+    try:
+        from tools.preflight import report
+        data = report()
+        exe = data.get("struds_exe")
+        reasons.extend(data.get("blocking_reasons") or [])
+        warnings.extend(data.get("warnings") or [])
+        holder = lock_holder(lock_path)
+        if holder is not None:
+            state = "BUSY"
+            reasons.insert(0, f"a run is in progress (pid {holder['pid']}, "
+                              f"owner {holder['owner']!r})")
+        elif data.get("live_ready"):
+            pinned = _pin_result(Path(exe), root)
+            if pinned.ok:
+                state = "READY"
+            elif pinned.code is pf.Code.SOLVER_UNPINNED:
+                state = "UNPINNED"
+                reasons.append(pinned.message)
+            else:
+                reasons.append(pinned.message)
+    except Exception as exc:        # a status probe must never take a page down
+        reasons.append(f"status probe failed: {exc!r}")
+        state = "UNAVAILABLE"
+    code = _STATE_CODE[state]
+    return {
+        "state": state,
+        "ready": state == "READY",
+        "code": int(code),
+        "code_name": code.name,
+        "reasons": reasons,
+        "warnings": warnings,
+        "remediation": "" if state == "READY" else pf.REMEDIATION.get(code, ""),
+        "struds_exe": exe,
+        "lock": holder,
+        "last_receipt": last_receipt(root),
+    }
```

### `tools/lane_entry.py`

```diff
diff --git a/tools/lane_entry.py b/tools/lane_entry.py
index 15e2f54..f90719a 100644
--- a/tools/lane_entry.py
+++ b/tools/lane_entry.py
@@ -7,11 +7,17 @@ on a solver machine.  Default mode is preflight-only, mirroring
 desktop.
 
 Exit codes follow :class:`struds_preflight.Code` (0 OK, 10 NOT_INSTALLED, ...).
+
+Patch 011: every refusal is a typed receipt in the run directory, never a
+traceback or a bare message — the dashboard reads the receipt.  ``--execute``
+drives the real solver only when ``ECC_LANE=delegated``; the offline fake lane
+needs an explicit ``--simulate`` and stamps its run ``SIMULATED.json``.
 """
 from __future__ import annotations
 
 import argparse
 import hashlib
+import json
 import os
 import sys
 from pathlib import Path
@@ -39,8 +45,20 @@ def main(argv=None) -> int:
                     help="drive phases; without it, preflight + receipt only")
     ap.add_argument("--preflight-only", action="store_true",
                     help="explicit form of the default (no desktop contact)")
+    ap.add_argument("--simulate", action="store_true",
+                    help="allow --execute on the offline fake lane; the run is "
+                         "stamped SIMULATED and its artifacts are not deliverables")
     args = ap.parse_args(argv)
 
+    lane = os.environ.get("ECC_LANE", "fake")
+    execute = args.execute and not args.preflight_only
+    live = execute and lane == "delegated"
+    if execute and not live and not args.simulate:
+        # Before patch 011 this ran FakeDriver end to end and reported DONE
+        # beside real runs, with nothing saying the artifacts were synthetic.
+        ap.error(f"--execute drives the real solver only when ECC_LANE=delegated "
+                 f"(lane is {lane!r}); pass --simulate to run the offline fake lane")
+
     import pipeline as pl
     import pipeline_state as ps
     import struds_preflight as pf
@@ -48,38 +66,105 @@ def main(argv=None) -> int:
     run_dir = Path("output") / "runs" / pl.new_run_id()
     run_dir.mkdir(parents=True, exist_ok=True)
 
+    def refuse(result: pf.Result, state=None) -> int:
+        """Typed, receipted refusal.  The desktop has not been touched."""
+        pf.write_receipt(run_dir / "receipt.json", result.as_receipt(run_dir.name))
+        if state is not None:
+            ps.terminate(run_dir, state, "FAILED")
+        return int(result.code)
+
     # Intake is optional for a preflight-only record, mandatory to drive phases:
     # never invent a payload (no RAJAT defaults fall back in).
     intake_bytes: bytes | None = None
     if args.intake:
-        intake_bytes = Path(args.intake).read_bytes()
+        try:
+            intake_bytes = Path(args.intake).read_bytes()
+        except OSError as exc:
+            return refuse(pf.Result(pf.Code.INTAKE_INVALID, "IN-01",
+                                    f"cannot read intake {args.intake}: {exc}"))
         (run_dir / "intake.json").write_bytes(intake_bytes)
-    elif args.execute:
-        raise SystemExit(
+    elif execute:
+        return refuse(pf.Result(
+            pf.Code.INTAKE_INVALID, "IN-01",
             "no intake payload: pass --intake to --execute "
-            "(project/building resolution is not inferred here)")
+            "(project/building resolution is not inferred here)"))
 
-    exe, searched = pf.resolve_exe(os.environ.get("STRUDS_EXE"))
+    # Whatever the dashboard's probe (tools.preflight) can find, the lane must
+    # find too: its answer goes in as the first candidate.
+    from tools.preflight import find_struds_exe
+    exe, searched = pf.resolve_exe(os.environ.get("STRUDS_EXE") or find_struds_exe())
     if exe is None:
-        pf.write_receipt(run_dir / "receipt.json", pf.Result(
+        return refuse(pf.Result(
             pf.Code.NOT_INSTALLED, "PF-01",
             f"no solver executable; searched {len(searched)} candidates",
-            searched=searched,
-        ).as_receipt(run_dir.name))
-        return int(pf.Code.NOT_INSTALLED)
+            searched=searched))
+    if live and exe.name.lower() != "strudwin.exe":
+        # resolve_exe also knows design.exe and STAAD; the delegated lane
+        # drives the STRUDWIN main frame and nothing else.
+        return refuse(pf.Result(
+            pf.Code.NOT_INSTALLED, "PF-01",
+            f"resolved {exe.name}, not strudwin.exe; set STRUDS_EXE",
+            searched=searched))
+
+    # PF-02/03: a 0-byte or non-PE file is not a solver; a live run also
+    # requires the pinned build.  Typed here so it is a receipt, not the
+    # traceback select_driver() used to raise before pipeline.run began.
+    binary = pf.check_binary(exe, require_pin=live)
+    if not binary.ok:
+        binary.searched = searched
+        return refuse(binary)
 
     state = ps.State(run_id=run_dir.name,
                      input_hash=hashlib.sha256(intake_bytes or b"").hexdigest(),
                      solver={"path": str(exe), "sha256": _sha256(exe)})
     ps.save(run_dir, state)
 
-    if args.preflight_only or not args.execute:
+    if not execute:
+        verdict = pf.Result(
+            pf.Code.OK, "PF-03",
+            "preflight only: solver binary present; the desktop was not driven",
+            searched=searched)
+        try:
+            import solver_status
+            verdict.evidence = {"availability": solver_status.availability()}
+        except Exception as exc:        # the receipt is still worth writing
+            verdict.warnings.append(f"availability probe failed: {exc!r}")
+        pf.write_receipt(run_dir / "receipt.json", verdict.as_receipt(run_dir.name))
         ps.terminate(run_dir, state, "DONE")
         return 0
 
-    # Imported late: a preflight-only invocation must never pull in the GUI stack.
-    from struds_driver import select_driver
-    return pl.run(run_dir, state, select_driver(run_dir, exe), exe)
+    # One driver on the desktop at a time: the same lock the owner stack
+    # (run_struds_pipeline.main) takes.  Never blocks — a busy desktop is an
+    # answer, not something to wait on silently.
+    import struds_session
+    lock = struds_session.SessionLock(struds_session.DEFAULT_LOCK,
+                                      owner=f"lane_entry:{lane}:{run_dir.name}")
+    got = lock.acquire(block=False)
+    if not got["acquired"]:
+        holder = got["holder"] or {}
+        return refuse(pf.Result(
+            pf.Code.INSTANCE_BUSY, "PF-04",
+            f"desktop session held by pid={holder.get('pid')} "
+            f"owner={holder.get('owner')!r}; wait for it to finish, or "
+            "`python struds_session.py release --force` if it is dead",
+            evidence={"holder": holder}), state)
+    try:
+        with lock.heartbeat():
+            if not live:
+                (run_dir / "SIMULATED.json").write_text(json.dumps({
+                    "simulated": True, "lane": lane,
+                    "note": "offline fake driver; artifacts are not "
+                            "engineering deliverables"}), encoding="utf-8")
+            # Imported late: a preflight-only invocation must never pull in
+            # the GUI stack.
+            from struds_driver import select_driver
+            try:
+                driver = select_driver(run_dir, exe)
+            except pl.PhaseError as exc:
+                return pl.abort(run_dir, state, state.phase, exc.code, str(exc))
+            return pl.run(run_dir, state, driver, exe)
+    finally:
+        lock.release()
 
 
 if __name__ == "__main__":
```

### `app_server.py`

```diff
diff --git a/app_server.py b/app_server.py
index 0aacdb7..6f12496 100644
--- a/app_server.py
+++ b/app_server.py
@@ -978,9 +978,18 @@ def healthz():
 def api_solver():
     """Can this PC run a live STRUDS phase? Read-only; never touches the desktop."""
     from tools.preflight import report
+    import solver_status
     data = report()
+    # Patch 011 E5: ``status``/``reasons`` keep their meaning (platform,
+    # modules, executable).  ``state`` is the full verdict a live run needs:
+    # READY | BUSY | UNPINNED | UNAVAILABLE, with the typed code and remedy.
+    verdict = solver_status.availability()
     return jsonify(status="ready" if data["live_ready"] else "unavailable",
-                   reasons=data["blocking_reasons"], struds_exe=data["struds_exe"])
+                   reasons=data["blocking_reasons"], struds_exe=data["struds_exe"],
+                   state=verdict["state"], code=verdict["code"],
+                   code_name=verdict["code_name"],
+                   remediation=verdict["remediation"], lock=verdict["lock"],
+                   last_receipt=verdict["last_receipt"])
 
 
 # ── Offline deploy pack ────────────────────────────────────────────────────────
@@ -1135,12 +1144,36 @@ def api_runs():
 
 
 # ── ECC Console API: pipeline trigger ─────────────────────────────────────────
+#: The one trigger process this server started (Patch 011 E4).  The tool has a
+#: single operator; a second click while the first is still running is refused
+#: rather than queued or raced.
+_TRIGGER = {"proc": None}
+
+
+def _intake_path(raw):
+    """A ``.json`` intake inside the repository, or None.  No path escapes."""
+    if not isinstance(raw, str) or not raw.strip():
+        return None
+    try:
+        path = (BASE / raw).resolve()
+        path.relative_to(BASE.resolve())
+    except (OSError, ValueError):
+        return None
+    return path if path.suffix.lower() == ".json" and path.is_file() else None
+
+
 @app.post("/api/pipeline/run")
 def api_pipeline_run():
     """Non-blocking pipeline trigger. Opens a run record; actual STRUDS phases
     require the elevated desktop session and are gated by tools/run_state.py."""
     import subprocess as _sp
-    chain = (request.get_json(silent=True) or {}).get("chain", "dry")
+    body = request.get_json(silent=True) or {}
+    chain = body.get("chain", "dry")
+    running = _TRIGGER["proc"]
+    if running is not None and running.poll() is None:
+        return jsonify({"error": f"a pipeline trigger is still running "
+                                 f"(pid {running.pid}); wait for it to finish",
+                        "busy": True, "chain": chain}), 409
     if chain in ("shadow", "delegated"):
         # The contract lane (pipeline.run + select_driver). "shadow" is
         # preflight-only (no desktop contact); "delegated" drives phases and
@@ -1148,12 +1181,37 @@ def api_pipeline_run():
         env = {**os.environ, "ECC_LANE": chain}
         flag = "--preflight-only" if chain == "shadow" else "--execute"
         args = [sys.executable, "-B", str(BASE / "tools" / "lane_entry.py"), flag]
+        if chain == "delegated":
+            # Refuse here, with the reason, instead of spawning a child that
+            # exits unseen (its output used to go to DEVNULL).
+            import solver_status
+            verdict = solver_status.availability()
+            if not verdict["ready"]:
+                return jsonify({"error": f"solver not ready: {verdict['state']}",
+                                "solver": verdict, "chain": chain}), 409
+            intake = _intake_path(body.get("intake"))
+            if intake is None:
+                return jsonify({"error": "the delegated lane needs \"intake\": a "
+                                         ".json payload path inside the repository",
+                                "chain": chain}), 400
+            args += ["--intake", str(intake)]
     else:
         env = None
         args = [sys.executable, "-B", str(BASE / "run_aggregator.py"), "--latest"]
     try:
-        proc = _sp.Popen(args, cwd=str(BASE), env=env,
-                         stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
+        try:        # keep the child's own words; DEVNULL hid every refusal
+            (BASE / "output").mkdir(parents=True, exist_ok=True)
+            sink = (BASE / "output" / "pipeline_trigger.log").open("ab")
+        except OSError:
+            sink = None
+        try:
+            proc = _sp.Popen(args, cwd=str(BASE), env=env,
+                             stdout=sink or _sp.DEVNULL,
+                             stderr=_sp.STDOUT if sink else _sp.DEVNULL)
+        finally:
+            if sink is not None:
+                sink.close()
+        _TRIGGER["proc"] = proc
         return jsonify({
             "message": f"Pipeline trigger started (pid {proc.pid}, lane {chain}). "
                        "Refresh Pipeline tab in a few seconds.",
```

### `automation_state.py`

```diff
diff --git a/automation_state.py b/automation_state.py
index aa1b5d8..3109279 100644
--- a/automation_state.py
+++ b/automation_state.py
@@ -216,6 +216,19 @@ def _revisions(root: Path) -> list[dict]:
     return data.get("versions", []) if isinstance(data, dict) else []
 
 
+def _solver(root: Path) -> dict:
+    """The single solver verdict (Patch 011 E5); a probe failure is a state."""
+    try:
+        import solver_status
+        return solver_status.availability(root)
+    except Exception as exc:
+        return {"state": "UNAVAILABLE", "ready": False, "code": 10,
+                "code_name": "NOT_INSTALLED",
+                "reasons": [f"status probe failed: {exc!r}"], "warnings": [],
+                "remediation": "", "struds_exe": None, "lock": None,
+                "last_receipt": None}
+
+
 def snapshot(repo_root: str | Path | None = None) -> dict:
     """One dashboard snapshot. Never raises."""
     root = Path(repo_root) if repo_root else _REPO
@@ -250,6 +263,7 @@ def snapshot(repo_root: str | Path | None = None) -> dict:
         "phase": phase,
         "lane": LANE,
         "lane_note": _LANE_NOTE.get(LANE, f"lane={LANE}"),
+        "solver": _solver(root),
         "stage": stage,
         "stage_index": index,
         "stages": list(STAGES),
@@ -273,7 +287,8 @@ def diagnostics_zip(repo_root: str | Path | None = None) -> bytes:
     root = Path(repo_root) if repo_root else _REPO
     buf = io.BytesIO()
     with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
-        for rel in ("output/pipeline_run.jsonl", "struds_pipeline_log.txt",
+        for rel in ("output/pipeline_run.jsonl", "output/pipeline_trigger.log",
+                    "struds_pipeline_log.txt",
                     "design-projects/rajat-villa/jinalaya/versions.json"):
             p = root / rel
             if p.is_file():
```

### `run_struds_pipeline.py`

```diff
diff --git a/run_struds_pipeline.py b/run_struds_pipeline.py
index 8e6e3dd..d232cb0 100644
--- a/run_struds_pipeline.py
+++ b/run_struds_pipeline.py
@@ -3177,13 +3177,18 @@ def main(argv=None):
     # the same strudwin.exe session / .bld file concurrently (struds_session.py).
     from struds_session import SessionLock
     _lock = SessionLock(owner=f"run_struds_pipeline:{BUILDING}")
-    _held = _lock.acquire(block=True)
+    # Patch 011 E4: block=True with no timeout waited forever on a live
+    # holder, so the "locked by pid=..." message below was unreachable.
+    _held = _lock.acquire(block=True, timeout_s=float(
+        os.environ.get("STRUDS_LOCK_WAIT_S", "30")))
     if not _held["acquired"]:
         h = _held["holder"] or {}
         print(f"STRUDWIN session is locked by pid={h.get('pid')} "
               f"owner={h.get('owner')!r}; wait, or release with "
               f"`python struds_session.py release --force`", file=sys.stderr)
         return EXIT_PREFLIGHT_FAIL
+    _beat = _lock.heartbeat()      # phase budgets outlast the lock's stale age
+    _beat.__enter__()
     try:
         for phase in phases:
             def _body(phase=phase):
@@ -3213,6 +3218,7 @@ def main(argv=None):
             _dump_phase(phase)
             return EXIT_PHASE_FAIL
     finally:
+        _beat.__exit__(None, None, None)
         _lock.release()
     sep('SUMMARY')
     log(f'phases executed OK: {phases}')
```

### `struds_dialogs.py`

```diff
diff --git a/struds_dialogs.py b/struds_dialogs.py
index a8449f0..98e6d76 100644
--- a/struds_dialogs.py
+++ b/struds_dialogs.py
@@ -362,7 +362,12 @@ class RunLog:
     """
 
     def __init__(self, path=None):
-        self.path = Path(path) if path else (
+        # Patch 011 E8: STRUDS_RUNLOG redirects the default log.  The test
+        # suite sets it, so a test run no longer appends synthetic "fail"
+        # events to the tracked log the dashboard derives its status from.
+        import os
+        override = os.environ.get("STRUDS_RUNLOG")
+        self.path = Path(path) if path else Path(override) if override else (
             Path(__file__).resolve().parent / "output" / "pipeline_run.jsonl")
 
     def event(self, phase, action, **fields) -> dict:
```

### `src/api.js`

```diff
diff --git a/src/api.js b/src/api.js
index f67a167..bbe5b67 100644
--- a/src/api.js
+++ b/src/api.js
@@ -30,8 +30,15 @@ export const api = {
   automationState: () => fetch('/api/automation/state', { cache: 'no-store' }).then(j),
   // diagnostics is a zip file, not JSON: it is an anchor target, like download.
   automationDiag: () => '/api/automation/diagnostics',
-  pipelineRun: (chain) =>
-    fetch('/api/pipeline/run', json({ chain })).then(j),
+  // Patch 011: a refusal (409 busy / not ready, 400 no intake) carries the
+  // server's reason in its JSON body; surface that, not just "409 CONFLICT".
+  pipelineRun: (chain, intake) =>
+    fetch('/api/pipeline/run', json(intake ? { chain, intake } : { chain }))
+      .then(async (r) => {
+        const body = await r.json().catch(() => ({}))
+        if (!r.ok) throw new Error(body.error || `${r.status} ${r.statusText}`)
+        return body
+      }),
   // downloads are anchors, not XHR: the browser's download manager streams
   // large PDF binders natively (patch 010 C3).
   download: (name) => `/download/${encodeURIComponent(name)}`,
```

### `src/pages/Automation.jsx`

```diff
diff --git a/src/pages/Automation.jsx b/src/pages/Automation.jsx
index 7686613..89c8ecd 100644
--- a/src/pages/Automation.jsx
+++ b/src/pages/Automation.jsx
@@ -20,6 +20,10 @@ const dash = (v) => (v === null || v === undefined || v === '') ? '—' : String
 const Badge = ({ status }) => (
   <span className={`badge ${STATUS_CLASS[status] || 'b-waiting'}`}>{status || 'WAITING'}</span>
 )
+// Patch 011 E5 — the solver verdict maps onto the existing badge classes.
+const SOLVER_BADGE = {
+  READY: 'b-completed', BUSY: 'b-running', UNPINNED: 'b-blocked', UNAVAILABLE: 'b-failed',
+}
 
 export default function Automation() {
   const [state, setState] = useState(null)
@@ -82,6 +86,37 @@ export default function Automation() {
 
       <hr className="rule" />
 
+      <h2>Solver</h2>
+      <div className="panel">
+        <div className="row">
+          <span className={`badge ${SOLVER_BADGE[s?.solver?.state] || 'b-waiting'}`}>
+            {s?.solver?.state || 'UNKNOWN'}
+          </span>
+          <span className="muted">code</span>
+          <strong>{dash(s?.solver?.code)} {dash(s?.solver?.code_name)}</strong>
+          <span className="muted">executable</span>
+          <span className="muted">{dash(s?.solver?.struds_exe)}</span>
+        </div>
+        {(s?.solver?.reasons || []).map((r, i) => <p key={i} className="crash">{r}</p>)}
+        {s?.solver?.remediation && <p className="muted">What to do: {s.solver.remediation}</p>}
+        {(s?.solver?.warnings || []).map((w, i) => <p key={i} className="muted">warning: {w}</p>)}
+        {s?.solver?.lock && (
+          <p className="muted">
+            Desktop held by pid {dash(s.solver.lock.pid)} ({dash(s.solver.lock.owner)}),
+            last heartbeat {dash(s.solver.lock.age_s)} s ago.
+          </p>
+        )}
+        {s?.solver?.last_receipt && (
+          <p className="muted">
+            Last receipt: run {dash(s.solver.last_receipt.run_id)} — {dash(s.solver.last_receipt.code)}{' '}
+            {dash(s.solver.last_receipt.code_name)} at {dash(s.solver.last_receipt.phase)}:{' '}
+            {dash(s.solver.last_receipt.message)}
+          </p>
+        )}
+      </div>
+
+      <hr className="rule" />
+
       <h2>Stage pipeline</h2>
       <table>
         <thead><tr><th style={{ width: 48 }}>#</th><th>state</th><th style={{ width: 200 }}>status</th></tr></thead>
```

### `automation.html`

```diff
diff --git a/automation.html b/automation.html
index 0ea636c..9d3be1b 100644
--- a/automation.html
+++ b/automation.html
@@ -97,6 +97,7 @@
     </div>
     <div class="legend" id="legend"></div>
     <p class="muted" id="blocknote"></p>
+    <p class="muted" id="solvernote"></p>
   </div>
 
   <hr class="rule">
@@ -179,6 +180,12 @@
     text("elapsed", s.elapsed_s);
     text("eventcount", (s.events || []).length);
     text("debugcount", (s.debug_dirs || []).length);
+    var sv = s.solver || {};
+    el("solvernote").textContent = "solver: " + (sv.state || "UNKNOWN") +
+      (sv.code_name ? " (" + sv.code + " " + sv.code_name + ")" : "") +
+      ((sv.reasons || []).length ? " — " + sv.reasons.join("; ") : "") +
+      (sv.remediation ? " — " + sv.remediation : "");
+    el("solvernote").className = sv.ready ? "muted" : "crash";
 
     var legend = el("legend"); legend.textContent = "";
     (s.statuses || []).forEach(function (st) {
```

### `tools/verify.py`

```diff
diff --git a/tools/verify.py b/tools/verify.py
index 49ba6eb..a86620e 100644
--- a/tools/verify.py
+++ b/tools/verify.py
@@ -39,7 +39,10 @@ PHASES = [
     ("nav", [sys.executable, "-m", "pytest", "tests/test_nav_contract.py", "-q"], ROOT),
     ("test", [sys.executable, "-m", "pytest", "tests/", "-q"], ROOT),
     ("test-slow", [sys.executable, "-m", "pytest", "tests/", "-m", "slow", "--slow", "-q"], ROOT),
-    ("test-struds", [sys.executable, "-m", "pytest", "tests/", "-q", "--live-struds"], ROOT),
+    # Patch 011 E7: ``-m struds`` — without it this phase re-ran the entire
+    # suite (the ``test`` phase, ~12-17 min) with the desktop tests appended.
+    ("test-struds", [sys.executable, "-m", "pytest", "tests/", "-q",
+                     "-m", "struds", "--live-struds"], ROOT),
     ("harness", [sys.executable, "-m", "pytest", "tests/test_harness_contract.py", "-q"], ROOT),
     ("packaged-test", [sys.executable, "-m", "pytest", "tests/", "-q"], PACKAGED),
     ("gate", [sys.executable, "-m", "tools.gate_repo"], ROOT),
```

### `.github/workflows/struds.yml`

```diff
diff --git a/.github/workflows/struds.yml b/.github/workflows/struds.yml
index f32bf9a..deb8893 100644
--- a/.github/workflows/struds.yml
+++ b/.github/workflows/struds.yml
@@ -22,4 +22,4 @@ jobs:
       - name: desktop lane
         env:
           STRUDS_EXE: ${{ vars.STRUDS_EXE }}
-        run: python -m pytest tests -q --live-struds --durations=25
+        run: python -m pytest tests -q -m struds --live-struds --durations=25
```

### `tools/gate_repo.py`

```diff
diff --git a/tools/gate_repo.py b/tools/gate_repo.py
index 58a2fce..2c922c7 100644
--- a/tools/gate_repo.py
+++ b/tools/gate_repo.py
@@ -346,6 +346,29 @@ def r22():
     return _p(not problems, "; ".join(problems) or "phase write scopes declared")
 
 
+def r23():
+    """R23: no two tracked paths differ only by case (README.md / readme.md).
+
+    Git on Linux tracks both; a Windows or macOS checkout keeps one and the
+    other shows as permanently modified.  The repo was bitten once already.
+    """
+    import subprocess
+    try:
+        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
+                             capture_output=True, text=True, encoding="utf-8",
+                             errors="replace", timeout=60).stdout
+    except (OSError, subprocess.SubprocessError) as exc:
+        return "skip", f"git unavailable ({type(exc).__name__})"
+    seen: dict[str, str] = {}
+    clashes = []
+    for path in filter(None, out.split("\0")):
+        key = path.casefold()
+        if key in seen and seen[key] != path:
+            clashes.append(f"{seen[key]} ~ {path}")
+        seen.setdefault(key, path)
+    return _p(not clashes, "; ".join(clashes[:5]) or "no case-colliding paths")
+
+
 GATES = (
     Gate("R01", "a workflow exists at the repository root", r01),
     Gate("R02", "every pyproject parses", r02),
@@ -369,6 +392,7 @@ GATES = (
     Gate("R20", "demoted code stays quarantined", r20),
     Gate("R21", "oracles are independent of the engine", r21),
     Gate("R22", "phases write only under ARTEFACT_PREFIX", r22),
+    Gate("R23", "no tracked paths collide by case", r23),
 )
 
 
```

### `tools/run_tests.py`

```diff
diff --git a/tools/run_tests.py b/tools/run_tests.py
index 0084212..2e8ec3d 100644
--- a/tools/run_tests.py
+++ b/tools/run_tests.py
@@ -20,6 +20,10 @@ TESTS = [
     # Patch 008 B2 — DXF saves are atomic (temp + replace + bounded retry),
     # so a held destination no longer loses a deliverable.
     "tests/test_atomic_saveas.py",
+    # Patch 011 — the honest solver state: dialog classification, hang
+    # attribution, exclusive + heart-beaten session lock, typed refusals,
+    # the single solver verdict, no unmarked fake runs.
+    "tests/test_patch011_solver_state.py",
 ]
 
 
```

### `tests/conftest.py`

```diff
diff --git a/tests/conftest.py b/tests/conftest.py
index 2a347ca..15863c3 100644
--- a/tests/conftest.py
+++ b/tests/conftest.py
@@ -40,6 +40,10 @@ def pytest_configure(config):
     the numbered scheme entirely, so repeated or concurrent runs cannot
     collide.
     """
+    # Patch 011 E8: tests must not write the operator's run log (the tracked
+    # output/pipeline_run.jsonl the automation dashboard reads its status from).
+    os.environ.setdefault("STRUDS_RUNLOG", os.path.join(
+        tempfile.gettempdir(), f"pytest-struds-runlog-{os.getpid()}.jsonl"))
     if not getattr(config.option, "basetemp", None):
         base = os.path.join(
             tempfile.gettempdir(),
```

### `tests/test_lane_entry.py`

```diff
diff --git a/tests/test_lane_entry.py b/tests/test_lane_entry.py
index 460da84..01ce036 100644
--- a/tests/test_lane_entry.py
+++ b/tests/test_lane_entry.py
@@ -23,6 +23,10 @@ from tools import lane_entry  # noqa: E402
 def _fake_solver(monkeypatch, tmp_path):
     """Stub PF-01/PF-03 so the lane runs with no STRUDWIN install."""
     import struds_preflight as pf
+    import struds_session
+    # Patch 011 E4: --execute takes the desktop session lock; keep the test's
+    # lock out of the repo root (and away from a real run on a solver box).
+    monkeypatch.setattr(struds_session, "DEFAULT_LOCK", tmp_path / "session.lock")
     exe = tmp_path / "strudwin.exe"
     exe.write_bytes(b"MZ" + b"\x00" * 62)
     monkeypatch.setattr(pf, "resolve_exe", lambda override=None: (exe, [str(exe)]))
```

### `tests/test_patch011_solver_state.py`

```diff
diff --git a/tests/test_patch011_solver_state.py b/tests/test_patch011_solver_state.py
new file mode 100644
index 0000000..e838325
--- /dev/null
+++ b/tests/test_patch011_solver_state.py
@@ -0,0 +1,523 @@
+"""Patch 011 — the honest solver state.
+
+Every test here runs offline (no STRUDWIN, no desktop).  Each one pins a
+defect that was read out of the code at ``70409dd`` and is named for the
+workstream that fixes it:
+
+E1  StrudsWatcher classified every recognised dialog as "unknown"
+E2  a solver killed by the hang monitor was reported as a model-build failure
+E3  abort evidence never listed the dialogs on screen
+E4  the desktop session lock was neither exclusive nor kept fresh
+E5  a refused run left a traceback or nothing, never a typed receipt
+E6  ``--execute`` on the fake lane produced synthetic artifacts marked DONE
+E7  the ``test-struds`` verify phase re-ran the whole suite
+E8  running the tests appended fake failures to the operator's run log
+R23 tracked paths must not collide by case
+"""
+from __future__ import annotations
+
+import json
+import os
+import sys
+import threading
+import time
+import types
+from pathlib import Path
+
+import pytest
+
+ROOT = Path(__file__).resolve().parent.parent
+for _p in (str(ROOT), str(ROOT / "tools")):
+    if _p not in sys.path:
+        sys.path.insert(0, _p)
+
+import pipeline  # noqa: E402
+import pipeline_state as ps  # noqa: E402
+import solver_status  # noqa: E402
+import struds_driver  # noqa: E402
+import struds_preflight as pf  # noqa: E402
+import struds_session as ss  # noqa: E402
+from tools import gate_repo, lane_entry, verify  # noqa: E402
+
+pytestmark = pytest.mark.offline
+
+
+# ------------------------------------------------------------------ helpers
+
+def _dialogs(monkeypatch, wins, image="strudwin.exe"):
+    monkeypatch.setattr(struds_driver.ui, "dialogs", lambda: list(wins))
+    monkeypatch.setattr(struds_driver, "_owner_image", lambda hwnd: image)
+
+
+def _solver(monkeypatch, tmp_path, binary=None):
+    """A resolvable strudwin.exe and a private session lock."""
+    monkeypatch.chdir(tmp_path)
+    monkeypatch.setattr(ss, "DEFAULT_LOCK", tmp_path / "session.lock")
+    exe = tmp_path / "strudwin.exe"
+    exe.write_bytes(b"MZ" + b"\x00" * 62)
+    monkeypatch.setattr(pf, "resolve_exe", lambda override=None: (exe, [str(exe)]))
+    monkeypatch.setattr(pf, "check_binary", lambda path, **kw: binary or pf.Result(
+        pf.Code.OK, "PF-03", "pinned"))
+    return exe
+
+
+def _delegated(monkeypatch):
+    monkeypatch.setenv("ECC_LANE", "delegated")
+    monkeypatch.setattr(struds_driver, "LANE", "delegated")
+
+
+def _intake(tmp_path, payload=None):
+    path = tmp_path / "intake.json"
+    path.write_text(json.dumps(payload or {"member_schedule": {
+        "beam_section": "B300x450", "column_section": "C230x450"}}),
+        encoding="utf-8")
+    return path
+
+
+def _only_run(tmp_path) -> Path:
+    runs = [d for d in (tmp_path / "output" / "runs").iterdir() if d.is_dir()]
+    assert len(runs) == 1, runs
+    return runs[0]
+
+
+def _receipt(run_dir: Path) -> dict:
+    return json.loads((run_dir / "receipt.json").read_text(encoding="utf-8"))
+
+
+def _no_desktop(*a, **k):
+    raise AssertionError("the desktop must not be reached")
+
+
+# ----------------------------------------------------------------------- E1
+
+@pytest.mark.parametrize("title", [
+    "Generation Complete", "STRUDS", "Save changes to model?", "Sharing Violation"])
+def test_e1_recognised_dialog_is_modal_not_unknown(monkeypatch, title):
+    _dialogs(monkeypatch, [(101, title, None)])
+    dialog = struds_driver.StrudsWatcher(pid=1).poll()
+    assert dialog is not None and dialog.kind == "modal"
+
+
+def test_e1_assertion_stays_mfc_assert(monkeypatch):
+    _dialogs(monkeypatch, [(102, "Microsoft Visual C++ Debug Library", None)])
+    assert struds_driver.StrudsWatcher(pid=1).poll().kind == "mfc_assert"
+
+
+def test_e1_unrecognised_solver_dialog_is_unknown(monkeypatch):
+    _dialogs(monkeypatch, [(103, "Something nobody classified", None)], image="design.exe")
+    assert struds_driver.StrudsWatcher(pid=1).poll().kind == "unknown"
+
+
+def test_e1_foreign_dialog_is_evidence_not_an_abort(monkeypatch):
+    _dialogs(monkeypatch, [(104, "Notepad", None)], image="notepad.exe")
+    watcher = struds_driver.StrudsWatcher(pid=1)
+    assert watcher.poll() is None
+    assert watcher.drain() == [{"hwnd": 104, "title": "Notepad",
+                                "kind": "foreign", "image": "notepad.exe"}]
+
+
+def test_e1_unknown_owner_fails_closed(monkeypatch):
+    _dialogs(monkeypatch, [(105, "Mystery", None)], image=None)
+    assert struds_driver.StrudsWatcher(pid=1).poll().kind == "unknown"
+
+
+def test_e1_benign_dialog_no_longer_aborts_the_phase(tmp_path, monkeypatch):
+    """End to end through pipeline.run_phase with the real watcher class."""
+    _dialogs(monkeypatch, [(106, "Generation Complete", None)])
+    answered = []
+    monkeypatch.setattr(struds_driver._dialogs, "handle_dialogs",
+                        lambda pid=None, log=print: answered.append(pid) or 1)
+    run_dir = tmp_path / "run"
+    run_dir.mkdir()
+    state = ps.State(run_id="e1", input_hash="h", solver={"sha256": "x"},
+                     phase_index=ps.PHASES.index("MODEL_BUILD"))
+    ps.save(run_dir, state)
+    watcher = struds_driver.StrudsWatcher(pid=77)
+    driver = types.SimpleNamespace(watcher=lambda: watcher,
+                                   is_alive=lambda s: True, kill=lambda s: None)
+    ran = []
+
+    def runner(run_dir, state, driver, session, staging, remaining):
+        ran.append(True)
+        (staging / "model.bld").write_bytes(b"ok")
+
+    pipeline.run_phase(run_dir, state, "MODEL_BUILD", runner, driver,
+                       types.SimpleNamespace(hwnd=1), timeout_s=10.0)
+    assert ran and answered == [77]
+
+
+# ----------------------------------------------------------------------- E2
+
+def test_e2_typed_error_after_hang_kill_is_reported_as_the_hang(tmp_path, monkeypatch):
+    monkeypatch.setattr(pipeline, "HANG_POLL_S", 0.05)
+    killed = threading.Event()
+    run_dir = tmp_path / "run"
+    run_dir.mkdir()
+    state = ps.State(run_id="e2", input_hash="h", solver={"sha256": "x"},
+                     phase_index=ps.PHASES.index("MODEL_BUILD"))
+    ps.save(run_dir, state)
+    quiet = types.SimpleNamespace(poll=lambda: None, dismiss=lambda d: None,
+                                  drain=lambda: [])
+    driver = types.SimpleNamespace(watcher=lambda: quiet,
+                                   is_alive=lambda s: False,
+                                   kill=lambda s: killed.set())
+
+    def runner(run_dir, state, driver, session, staging, remaining):
+        killed.wait(10)
+        # what struds_driver._delegate raises when the owner phase errors out
+        raise pipeline.ModelBuildFailed("build_model: phase2_repair raised ProcessGone()")
+
+    with pytest.raises(pipeline.PhaseTimeout) as caught:
+        pipeline.run_phase(run_dir, state, "MODEL_BUILD", runner, driver,
+                           types.SimpleNamespace(hwnd=1), timeout_s=10.0)
+    assert caught.value.detail == {"hung": True}
+    assert caught.value.code is pf.Code.DIALOG_HANG
+
+
+# ----------------------------------------------------------------------- E3
+
+def test_e3_abort_evidence_lists_the_dialog_on_screen(tmp_path):
+    from tests.fakes.fake_solver import FakeDriver
+    run_dir = tmp_path / "run"
+    run_dir.mkdir()
+    (run_dir / "intake.json").write_text('{"k": 1}', encoding="utf-8")
+    state = ps.State(run_id="e3", input_hash="h", solver={"sha256": "x"})
+    ps.save(run_dir, state)
+    code = pipeline.run(run_dir, state, FakeDriver("mfc_assert_floor2"),
+                        tmp_path / "strudwin.exe")
+    assert code == int(pf.Code.MFC_ASSERT)
+    dialogs = _receipt(run_dir)["evidence"]["dialogs"]
+    assert dialogs and dialogs[0]["kind"] == "mfc_assert"
+
+
+# ----------------------------------------------------------------------- E4
+
+def test_e4_simultaneous_acquire_has_exactly_one_winner(tmp_path):
+    for round_no in range(25):
+        path = tmp_path / f"race{round_no}.lock"
+        gate = threading.Barrier(4)
+        wins = []
+
+        def contend(path=path, gate=gate, wins=wins):
+            lock = ss.SessionLock(path, owner="racer")
+            gate.wait()
+            wins.append(lock.acquire(block=False)["acquired"])
+
+        threads = [threading.Thread(target=contend) for _ in range(4)]
+        for t in threads:
+            t.start()
+        for t in threads:
+            t.join()
+        assert wins.count(True) == 1, (round_no, wins)
+
+
+def test_e4_half_written_lock_is_not_stolen_but_old_debris_is(tmp_path):
+    path = tmp_path / "s.lock"
+    path.write_bytes(b"")                       # a writer between create and write
+    assert ss.SessionLock(path, owner="b").acquire(block=False)["acquired"] is False
+    old = time.time() - ss.UNREADABLE_GRACE_S - 5
+    os.utime(path, (old, old))
+    assert ss.SessionLock(path, owner="b").acquire(block=False)["acquired"] is True
+
+
+def test_e4_heartbeat_keeps_a_long_run_from_going_stale(tmp_path):
+    path = tmp_path / "s.lock"
+    holder = ss.SessionLock(path, owner="long-run", stale_after=0.6)
+    assert holder.acquire()["acquired"]
+    with holder.heartbeat(interval_s=0.1):
+        time.sleep(1.2)                         # twice the stale age
+        intruder = ss.SessionLock(path, owner="second", stale_after=0.6)
+        assert intruder.acquire(block=False)["acquired"] is False
+    time.sleep(0.9)                             # heartbeat stopped: now stale
+    assert ss.SessionLock(path, owner="second",
+                          stale_after=0.6).acquire(block=False)["acquired"] is True
+    assert holder.refresh() is False            # and the old holder knows it lost
+
+
+def test_e4_blocking_acquire_gives_up_at_its_timeout(tmp_path):
+    path = tmp_path / "s.lock"
+    assert ss.SessionLock(path, owner="a").acquire()["acquired"]
+    started = time.monotonic()
+    res = ss.SessionLock(path, owner="b").acquire(block=True, poll_s=0.05, timeout_s=0.3)
+    assert res["acquired"] is False and res["holder"]["owner"] == "a"
+    assert time.monotonic() - started < 5
+
+
+def test_e4_lane_entry_refuses_a_busy_desktop_with_a_receipt(tmp_path, monkeypatch):
+    _solver(monkeypatch, tmp_path)
+    _delegated(monkeypatch)
+    monkeypatch.setattr("pipeline.run", _no_desktop)
+    assert ss.SessionLock(ss.DEFAULT_LOCK, owner="other-run").acquire()["acquired"]
+
+    rc = lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute"])
+
+    assert rc == int(pf.Code.INSTANCE_BUSY)
+    run_dir = _only_run(tmp_path)
+    receipt = _receipt(run_dir)
+    assert receipt["code_name"] == "INSTANCE_BUSY" and "other-run" in receipt["message"]
+    assert json.loads((run_dir / "pipeline_state.json").read_text())["terminal"] == "FAILED"
+    assert ss.SessionLock(ss.DEFAULT_LOCK).read()["owner"] == "other-run"   # untouched
+
+
+def test_e4_lane_entry_releases_the_lock_when_the_run_ends(tmp_path, monkeypatch):
+    _solver(monkeypatch, tmp_path)
+    _delegated(monkeypatch)
+    held = {}
+    monkeypatch.setattr("pipeline.run", lambda rd, st, drv, exe: held.update(
+        owner=ss.SessionLock(ss.DEFAULT_LOCK).read()["owner"]) or 0)
+    assert lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute"]) == 0
+    assert held["owner"].startswith("lane_entry:delegated:")
+    assert not ss.DEFAULT_LOCK.exists()
+
+
+# ----------------------------------------------------------------------- E5
+
+def test_e5_unpinned_solver_is_a_receipt_not_a_traceback(tmp_path, monkeypatch):
+    _solver(monkeypatch, tmp_path, binary=pf.Result(
+        pf.Code.SOLVER_UNPINNED, "PF-03", "no pin for strudwin.exe"))
+    _delegated(monkeypatch)
+    monkeypatch.setattr("pipeline.run", _no_desktop)
+    monkeypatch.setattr(struds_driver, "select_driver", _no_desktop)
+
+    rc = lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute"])
+
+    assert rc == int(pf.Code.SOLVER_UNPINNED)
+    receipt = _receipt(_only_run(tmp_path))
+    assert receipt["code_name"] == "SOLVER_UNPINNED" and receipt["remediation"]
+    assert not ss.DEFAULT_LOCK.exists()
+
+
+def test_e5_execute_without_intake_is_a_receipt(tmp_path, monkeypatch):
+    _solver(monkeypatch, tmp_path)
+    _delegated(monkeypatch)
+    monkeypatch.setattr("pipeline.run", _no_desktop)
+    assert lane_entry.main(["--execute"]) == int(pf.Code.INTAKE_INVALID)
+    assert _receipt(_only_run(tmp_path))["code_name"] == "INTAKE_INVALID"
+
+
+def test_e5_intake_without_sections_is_a_receipt(tmp_path, monkeypatch):
+    _solver(monkeypatch, tmp_path)
+    _delegated(monkeypatch)
+    monkeypatch.setattr("pipeline.run", _no_desktop)
+    rc = lane_entry.main(["--intake", str(_intake(tmp_path, {"project": "p"})), "--execute"])
+    assert rc == int(pf.Code.INTAKE_INVALID)
+    run_dir = _only_run(tmp_path)
+    assert _receipt(run_dir)["code_name"] == "INTAKE_INVALID"
+    assert json.loads((run_dir / "pipeline_state.json").read_text())["terminal"] == "FAILED"
+    assert not ss.DEFAULT_LOCK.exists()
+
+
+def test_e5_wrong_executable_is_not_driven_as_struds(tmp_path, monkeypatch):
+    _solver(monkeypatch, tmp_path)
+    staad = tmp_path / "STAAD.Pro.exe"
+    staad.write_bytes(b"MZ" + b"\x00" * 62)
+    monkeypatch.setattr(pf, "resolve_exe", lambda override=None: (staad, [str(staad)]))
+    _delegated(monkeypatch)
+    monkeypatch.setattr("pipeline.run", _no_desktop)
+    rc = lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute"])
+    assert rc == int(pf.Code.NOT_INSTALLED)
+    assert "not strudwin.exe" in _receipt(_only_run(tmp_path))["message"]
+
+
+def test_e5_preflight_only_writes_an_ok_receipt_with_the_verdict(tmp_path, monkeypatch):
+    _solver(monkeypatch, tmp_path)
+    monkeypatch.setattr("pipeline.run", _no_desktop)
+    assert lane_entry.main([]) == 0
+    receipt = _receipt(_only_run(tmp_path))
+    assert receipt["code"] == 0
+    assert receipt["evidence"]["availability"]["state"] in solver_status.STATES
+
+
+def test_e5_machine_without_the_desktop_stack_is_not_installed(tmp_path, monkeypatch):
+    monkeypatch.setattr(struds_driver.ui, "WINDOWS_AUTOMATION", False)
+    monkeypatch.setattr(struds_driver.subprocess, "Popen", _no_desktop)
+    exe = tmp_path / "strudwin.exe"
+    exe.write_bytes(b"MZ")
+    run_dir = tmp_path / "run"
+    run_dir.mkdir()
+    state = ps.State(run_id="e5", input_hash="h", solver={"sha256": "x"})
+    ps.save(run_dir, state)
+    monkeypatch.setattr(pipeline, "capture_evidence", lambda *a, **k: {})
+
+    code = pipeline.run(run_dir, state, struds_driver.StrudsDriver(exe), exe)
+
+    assert code == int(pf.Code.NOT_INSTALLED)
+    assert _receipt(run_dir)["code_name"] == "NOT_INSTALLED"
+    assert ps.load(run_dir).terminal == "FAILED"
+
+
+def _report(live=True, exe="C:/STRUDWIN/strudwin.exe"):
+    return {"struds_exe": exe if live else None, "live_ready": live,
+            "blocking_reasons": [] if live else ["strudwin.exe not found"],
+            "warnings": []}
+
+
+def test_e5_availability_states(tmp_path, monkeypatch):
+    lock = tmp_path / "s.lock"
+    monkeypatch.setattr("tools.preflight.report", lambda: _report(live=False))
+    verdict = solver_status.availability(tmp_path, lock)
+    assert (verdict["state"], verdict["code_name"]) == ("UNAVAILABLE", "NOT_INSTALLED")
+    assert verdict["reasons"] and verdict["remediation"]
+
+    monkeypatch.setattr("tools.preflight.report", lambda: _report(live=True))
+    monkeypatch.setattr(solver_status, "_pin_result", lambda exe, root: pf.Result(
+        pf.Code.SOLVER_UNPINNED, "PF-03", "no pin for strudwin.exe"))
+    verdict = solver_status.availability(tmp_path, lock)
+    assert (verdict["state"], verdict["code"]) == ("UNPINNED", 22)
+
+    monkeypatch.setattr(solver_status, "_pin_result", lambda exe, root: pf.Result(
+        pf.Code.OK, "PF-03", "binary present and pinned"))
+    verdict = solver_status.availability(tmp_path, lock)
+    assert verdict["state"] == "READY" and verdict["ready"] and not verdict["remediation"]
+
+    assert ss.SessionLock(lock, owner="live-run").acquire()["acquired"]
+    verdict = solver_status.availability(tmp_path, lock)
+    assert (verdict["state"], verdict["code_name"]) == ("BUSY", "INSTANCE_BUSY")
+    assert verdict["lock"]["owner"] == "live-run"
+
+
+def test_e5_availability_never_raises(tmp_path, monkeypatch):
+    def boom():
+        raise RuntimeError("probe exploded")
+    monkeypatch.setattr("tools.preflight.report", boom)
+    verdict = solver_status.availability(tmp_path, tmp_path / "s.lock")
+    assert verdict["state"] == "UNAVAILABLE" and "probe exploded" in verdict["reasons"][0]
+
+
+def test_e5_last_receipt_is_the_newest_contract_receipt(tmp_path):
+    for name, code, age in (("20261201T000000Z-aaaaaa", 14, 100), ("20261202T000000Z-bbbbbb", 22, 0)):
+        d = tmp_path / "output" / "runs" / name
+        d.mkdir(parents=True)
+        (d / "receipt.json").write_text(json.dumps({
+            "run_id": name, "phase": "preflight", "code": code,
+            "code_name": pf.Code(code).name, "message": "m"}), encoding="utf-8")
+        stamp = time.time() - age
+        os.utime(d / "receipt.json", (stamp, stamp))
+    latest = solver_status.last_receipt(tmp_path)
+    assert latest["code_name"] == "SOLVER_UNPINNED" and latest["remediation"]
+
+
+def test_e5_snapshot_carries_the_solver_verdict(tmp_path, monkeypatch):
+    import automation_state
+    snap = automation_state.snapshot(tmp_path)
+    assert snap["solver"]["state"] in solver_status.STATES
+
+    def boom(root=None, lock_path=None):
+        raise RuntimeError("probe exploded")
+    monkeypatch.setattr(solver_status, "availability", boom)
+    snap = automation_state.snapshot(tmp_path)
+    assert snap["solver"]["state"] == "UNAVAILABLE" and snap["available"] is True
+
+
+class _Proc:
+    pid = 4242
+
+    def __init__(self, *a, **k):
+        _Proc.spawned.append(a[0])
+
+    def poll(self):
+        return None
+
+
+@pytest.fixture
+def trigger(monkeypatch):
+    import subprocess
+
+    import app_server
+    _Proc.spawned = []
+    monkeypatch.setattr(subprocess, "Popen", _Proc)
+    monkeypatch.setitem(app_server._TRIGGER, "proc", None)
+    return app_server.app.test_client()
+
+
+def test_e5_api_solver_reports_the_state(trigger, monkeypatch):
+    monkeypatch.setattr("tools.preflight.find_struds_exe", lambda: None)
+    body = trigger.get("/api/solver").get_json()
+    assert body["status"] == "unavailable" and body["state"] == "UNAVAILABLE"
+    assert body["code_name"] == "NOT_INSTALLED" and body["remediation"]
+
+
+def test_e5_delegated_trigger_is_refused_with_the_reason(trigger, monkeypatch):
+    monkeypatch.setattr(solver_status, "availability", lambda *a, **k: {
+        "ready": False, "state": "UNPINNED", "reasons": ["no pin"]})
+    resp = trigger.post("/api/pipeline/run", json={"chain": "delegated"})
+    assert resp.status_code == 409
+    assert resp.get_json()["solver"]["state"] == "UNPINNED" and not _Proc.spawned
+
+
+def test_e5_delegated_trigger_needs_an_intake_inside_the_repo(trigger, monkeypatch):
+    monkeypatch.setattr(solver_status, "availability", lambda *a, **k: {
+        "ready": True, "state": "READY"})
+    assert trigger.post("/api/pipeline/run", json={"chain": "delegated"}).status_code == 400
+    escape = trigger.post("/api/pipeline/run",
+                          json={"chain": "delegated", "intake": "../outside.json"})
+    assert escape.status_code == 400 and not _Proc.spawned
+    ok = trigger.post("/api/pipeline/run",
+                      json={"chain": "delegated", "intake": "peb/example_input.json"})
+    assert ok.status_code == 200
+    assert _Proc.spawned[0][-2] == "--intake" and "--execute" in _Proc.spawned[0]
+
+
+def test_e4_second_trigger_while_one_runs_is_refused(trigger):
+    assert trigger.post("/api/pipeline/run", json={"chain": "shadow"}).status_code == 200
+    again = trigger.post("/api/pipeline/run", json={"chain": "shadow"})
+    assert again.status_code == 409 and again.get_json()["busy"] is True
+    assert len(_Proc.spawned) == 1
+
+
+# ----------------------------------------------------------------------- E6
+
+def test_e6_execute_on_the_fake_lane_is_refused_without_simulate(tmp_path, monkeypatch, capsys):
+    _solver(monkeypatch, tmp_path)
+    monkeypatch.setenv("ECC_LANE", "fake")
+    monkeypatch.setattr("pipeline.run", _no_desktop)
+    with pytest.raises(SystemExit) as caught:
+        lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute"])
+    assert caught.value.code == 2 and "--simulate" in capsys.readouterr().err
+    assert not (tmp_path / "output").exists()       # nothing recorded as a run
+
+
+def test_e6_simulated_run_is_stamped(tmp_path, monkeypatch):
+    _solver(monkeypatch, tmp_path)
+    monkeypatch.setenv("ECC_LANE", "fake")
+    monkeypatch.setattr(struds_driver, "LANE", "fake")
+    rc = lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute", "--simulate"])
+    assert rc == 0
+    marker = json.loads((_only_run(tmp_path) / "SIMULATED.json").read_text())
+    assert marker["simulated"] is True and marker["lane"] == "fake"
+
+
+# ----------------------------------------------------------------------- E7
+
+def test_e7_desktop_phase_selects_only_desktop_tests():
+    cmd = next(cmd for name, cmd, _ in verify.PHASES if name == "test-struds")
+    assert cmd[cmd.index("-m") + 1:cmd.index("-m") + 3] == ["pytest", "tests/"]
+    marker = cmd[len(cmd) - 1 - cmd[::-1].index("-m") + 1]
+    assert marker == "struds" and "--live-struds" in cmd
+
+
+# ----------------------------------------------------------------------- E8
+
+def test_e8_tests_do_not_write_the_operators_run_log(tmp_path, monkeypatch):
+    import struds_dialogs
+    tracked = ROOT / "output" / "pipeline_run.jsonl"
+    assert struds_dialogs.RunLog().path != tracked          # conftest redirected it
+    monkeypatch.setenv("STRUDS_RUNLOG", str(tmp_path / "run.jsonl"))
+    assert struds_dialogs.RunLog().path == tmp_path / "run.jsonl"
+    monkeypatch.delenv("STRUDS_RUNLOG")
+    assert struds_dialogs.RunLog().path == tracked          # production default kept
+    assert struds_dialogs.RunLog(tmp_path / "x.jsonl").path == tmp_path / "x.jsonl"
+
+
+# ---------------------------------------------------------------------- R23
+
+def test_r23_flags_paths_that_differ_only_by_case(monkeypatch):
+    import subprocess
+    monkeypatch.setattr(subprocess, "run", lambda *a, **k: types.SimpleNamespace(
+        stdout="README.md\0docs/a.md\0readme.md\0"))
+    status, detail = gate_repo.r23()
+    assert status == "fail" and "README.md ~ readme.md" in detail
+
+
+def test_r23_passes_on_this_repository():
+    assert gate_repo.r23()[0] in ("pass", "skip")
```

### `docs/PRODUCT.md`

```diff
diff --git a/docs/PRODUCT.md b/docs/PRODUCT.md
index c75e130..d028f95 100644
--- a/docs/PRODUCT.md
+++ b/docs/PRODUCT.md
@@ -54,6 +54,34 @@ Remediation strings live in `struds_preflight.REMEDIATION` and are embedded in
 receipts. Machine-readable copy: `docs/EXIT_CODES.json` is **retired** — this
 table and the enum are canonical (guarded by `tests/test_doc_contract.py`).
 
+## Solver verdict
+
+One answer to "can this machine run a live phase now?", from
+`solver_status.availability()`. `GET /api/solver` returns it as `state`, the
+automation dashboard shows it, and `tools/lane_entry.py` records it in the
+preflight receipt. It is read-only: it never starts the solver.
+
+| state | code | meaning |
+|---|---|---|
+| READY | 0 | Windows, automation modules, `strudwin.exe` present and pinned, desktop idle |
+| BUSY | 19 | a live process holds `struds_session.lock` |
+| UNPINNED | 22 | solver present, hash absent from or different to `solver_pins.json` |
+| UNAVAILABLE | 10 | wrong platform, missing modules, or no solver executable |
+
+The tool has one operator. `POST /api/pipeline/run` refuses a second trigger
+while the first is running (409), refuses the delegated lane unless the state
+is READY (409, with the verdict) and unless the body names an `intake` file
+inside the repository (400). The child process output is appended to
+`output/pipeline_trigger.log`.
+
+`python tools/lane_entry.py --execute` drives the solver only when
+`ECC_LANE=delegated`. On any other lane it needs `--simulate`, and the run
+directory is stamped `SIMULATED.json`: those artefacts are not deliverables.
+
+Environment: `STRUDS_LOCK_WAIT_S` (default 30) bounds how long
+`run_struds_pipeline.py` waits for a busy desktop; `STRUDS_RUNLOG` redirects
+`output/pipeline_run.jsonl` (the test suite sets it).
+
 ## CI lanes
 
 - `offline` — deterministic, no GUI/network (`pytest -m offline`).
```

### `CHANGELOG.md`

```diff
diff --git a/CHANGELOG.md b/CHANGELOG.md
index 1b48a89..af3f49d 100644
--- a/CHANGELOG.md
+++ b/CHANGELOG.md
@@ -14,6 +14,16 @@
 
 ### Added
 
+- **Patch 011 — the honest solver state.** `solver_status.py` gives one
+  verdict (READY / BUSY / UNPINNED / UNAVAILABLE) to `/api/solver`, the
+  automation dashboard and `tools/lane_entry.py`. The desktop session lock is
+  exclusive and heart-beaten; a refused run always leaves a typed receipt;
+  recognised STRUDS dialogs no longer abort the delegated lane as
+  `DIALOG_HANG`; `--execute` on the fake lane needs `--simulate`; the
+  `test-struds` phase selects `-m struds`; `tools/gate_repo` gains R23
+  (no case-colliding tracked paths). Tests:
+  `tests/test_patch011_solver_state.py`.
+
 - **gw.txt hardening patch set.** Phase-0 solver probe
   (`struds_preflight.py`, exit codes 10–22, atomic receipts, solver pinning
   via `solver_pins.json`/`tools/pin_solver.py`), resumable pipeline state
```


---

## 5. Verification — what I ran, and where

All of this ran on **Linux, Python 3.13, no STRUDWIN, no pywin32**. That is the honest frame for every number below.

| Check | Result |
|---|---|
| New tests, `tests/test_patch011_solver_state.py` | **37 passed** on the patched tree |
| The same file against unmodified `70409dd` | cannot even import (`solver_status` absent); the D1, D4a, D5a/b/d, D6 behaviours were reproduced by hand instead (§2) |
| `python tools/run_tests.py` (quick lane, now includes the new file) | **exit 0** |
| Targeted set: lane entry, session lock, pipeline hangs, dialogs, delegation, dashboard, verify, doc contract, nav, pack-sync, changelog | **75 passed**, rest are Windows-only skips |
| Full `pytest tests/` — patched vs unmodified, same machine | patched **2,290 passed**, unmodified **2,253 passed** (+37 = the new file). **The 49 failing test ids are identical in both runs.** |
| `python -m tools.gate_repo` | **23/23** (R23 included) |
| `ruff check src/struds tools solver_status.py` | clean |
| `tools.prose`, `tools.docs --check`, `tools.design_lint --check`, `tools.runbook_gate`, `gate_session`, `gate_session_matrix`, `gate_pragma` | exit 0 each |
| `pnpm build` of the SPA with the edited `api.js` / `Automation.jsx` | builds |
| Inline script of `automation.html` | `node --check` passes |
| `patch -p1` of the companion file onto a fresh export of `70409dd` | applies clean; new tests pass there |

**The 49 failures are my sandbox, not the patch, and I did not fix them:** 32 golden-sheet comparisons (pinned `matplotlib`/`pymupdf` versions not installed), 9 `test_struds_replay` digests, 5 `test_preflight_solver_gate` and 1 `test_evidence_bridge` (need Windows paths / `win32gui`), 1 `test_gate_api` (shallow clone has no merge-base), 1 `test_afr_regressions::test_terminal_state_is_read_only` (I ran as root, so `chmod 0444` does not bind). `tests/test_failsafe_typed.py` was excluded: it imports `pyautogui` at module level, which needs a display.

**Two gates I could not evaluate:** `tools.changelog check` (reports "no tag for 0.1.1" — my clone has no tags) and `tools.gate_api --check` (no merge-base). The patch touches nothing under `src/struds/`, so the API surface is unchanged.

---

## 6. What is NOT proven

1. **Nothing here was run on Windows.** `os.O_EXCL` creation, `os.replace` onto a lock file another process is reading, `psutil.Process(pid).name()` for an elevated `design.exe` from a non-elevated runner — all are written defensively (an `OSError` on refresh is retried on the next beat; an unreadable owner keeps the dialog in scope) but none was observed on the target OS. Your `verify --phase test` on the Windows box is the first real check.
2. **The lock race was shown with threads, not processes.** The read-then-write is the same code either way, and exclusive creation is an OS guarantee, but I did not run two real processes.
3. **Stale-lock stealing still has a narrow window**: two processes that both find the same stale lock in the same ~200 ms. Exclusive creation closes the common case (a double-clicked start with no lock present); this rarer one is narrowed by the token check, not eliminated.
4. **E1's ownership filter is a policy choice I cannot watch in action.** If STRUDS ever raises a dialog from a third executable, it will be recorded as `foreign` and not acted on. The repo names only `strudwin.exe` and `design.exe`; `evidence.dialogs` (E3) will show the image name if that assumption is wrong. To revert the policy alone, delete the four-line `image` block in `StrudsWatcher.poll`.
5. **The two dashboard pages were built and syntax-checked, not looked at in a browser.**
6. **The delegated lane is still unproven on hardware**, exactly as the 008 record left it. This patch does not change that. §7 says what I expect to happen on the first attempt.

---

## 7. The first live session: two predictions

These come from reading `run_struds_pipeline.py` against `struds_driver.py`. I cannot observe either, so **neither is in the `.patch`**. They are here so the first `ECC_LANE=delegated` run is a test of a prediction rather than a surprise.

**L1 — the STARTUP dialog will abort the run at INTAKE with exit 14.**
`StrudsDriver.launch` starts a bare `strudwin.exe`. The owner stack's `phase1_launch` expects a dialog whose title contains `STARTUP` at that point and clicks "Open Existing Building" on it. Nothing in `RULE_TABLE` matches that title, so the contract watcher's first `poll()` sees a solver-owned, unclassified dialog and `run_phase` raises. After E3 the receipt will say so: look for `{"title": "…STARTUP…", "kind": "unknown"}` in `evidence.dialogs`.

**L2 — if L1 is passed, `build_model` will run against a STRUDS with no building open.**
`_delegate` calls `rsp.run_phase(2, phase2_repair)` directly. `run_struds_pipeline.main` never does that bare: its `_body` first requires `ensure_open()` (which runs phase 1, launch + open) for every phase above 1. The delegation skips phases 0 and 1 and that guard.

Candidate fix for both, **unverified, apply on the STRUDS machine only after seeing L1 in a receipt**:

```python
# struds_driver.py — StrudsDriver._phase_callable: mirror main()'s _body guard
def _phase_callable(self, rsp, spec):
    fn = getattr(rsp, spec["fn"], None)
    if fn is None:
        raise ModelBuildFailed(f"delegation target {spec['fn']!r} missing")
    if spec["fn"] == "phase2_repair" and self.sections:
        beam, col = self.sections
        inner = lambda: fn(sections=(beam, col))
    else:
        inner = fn
    ensure = getattr(rsp, "ensure_open", None)     # absent on test doubles

    def body():
        if callable(ensure):
            rcc = getattr(rsp, "find_rcc_window", None)
            in_rcc = spec["index"] in (4, 5, 6) and callable(rcc) and rcc()
            if not in_rcc and not ensure():
                raise RuntimeError(f"{getattr(rsp, 'BUILDING', 'model')} could not be opened")
        return inner()
    return body

# struds_driver.py — StrudsWatcher.poll, before classification:
# dialogs the owner stack's phase 1 drives itself are not the watcher's to judge
if re.search(r"startup|building file open", title, re.I):
    self._drained.append({"hwnd": hwnd, "title": title, "kind": "expected"})
    continue
```

Confirm the exact STARTUP title from the receipt before writing that regex.

---

## 8. Applying it

```bash
git status                     # expect clean at 70409dd
git apply --3way CODE-JUNCTION/patch-011-honest-solver-state.patch
python tools/run_tests.py                       # quick lane, includes the new file
python tools/gate_repo.py                       # expect 23/23
python -m ruff check src/struds tools solver_status.py
python tools/verify.py --phase test             # full offline suite
python tools/verify.py --phase test-struds      # on the STRUDS box: now 15 tests
pnpm build                                      # dist/ for /app/automation
```

Notes for whoever applies it:

- The index is LF. If the working tree is CRLF and `git apply` complains, add `--ignore-whitespace`.
- Commit the `CHANGELOG.md` bullet in the same commit as the code: `tools.changelog check` matches an unreleased bullet's first code span against paths in the commit log.
- Standing order 2 still applies: refresh `creat.md` and `docs/ops/SESSION-LOG.md` (CRLF). I did not touch either mirror.
- `struds_session.lock` is not in `.gitignore`. A crashed run can leave it as an untracked file at the repo root; consider ignoring it.
- Anything that scripted `tools/lane_entry.py --execute` with `ECC_LANE` unset now gets exit 2. Add `--simulate` if a synthetic run is really what is wanted.

Then, on the STRUDS machine, the acceptance run that converts "should" into "is":

| Step | Expected |
|---|---|
| Open `/automation` with STRUDS installed, pinned, idle | `solver: READY` |
| Rename `solver_pins.json` away, reload | `UNPINNED (22 SOLVER_UNPINNED)` with the remedy; restore it |
| `python tools/lane_entry.py` | exit 0; `receipt.json` with `code 0` and `evidence.availability.state: READY` |
| Start `python run_struds_pipeline.py --execute …`; while it runs reload the page | `BUSY`, with pid, owner, heartbeat age under 60 s |
| While it runs: `set ECC_LANE=delegated` then `python tools/lane_entry.py --intake <file> --execute` | exit 19; receipt names the holder; the running STRUDS is undisturbed |
| While it runs: a second `python run_struds_pipeline.py --execute …` | waits 30 s, prints "STRUDWIN session is locked by pid=…", exits |
| Let a run exceed 30 minutes | the lock is still held by the same pid at the end |
| `python tools/verify.py --phase test`, then `git status` | `output/pipeline_run.jsonl` not modified |
| `set ECC_LANE=delegated`, `lane_entry --intake <file> --execute` on an idle desktop | this is L1/L2 (§7): record the receipt verbatim |

### Application record — filled by the applying agent (2026-12-28)

Basis: `main` at `70409dd` — the patch's stated base, so it applied with
`git apply --ignore-whitespace` (the working tree is CRLF), rc 0, no fuzz.
21 files, matching the companion `.patch`'s file list exactly.

| Item | Grade | Evidence |
|---|---|---|
| E1 dialog classification + ownership | **DONE** | `_owner_image` + `SOLVER_IMAGES` + `classify() is not None → "modal"` applied verbatim; `tests/test_patch011_solver_state.py` exercises classify→modal/unknown and the foreign-owner skip. Not seen against a live dialog (§6.4 stands). |
| E2 hang attribution | **DONE** | `pipeline.py` re-raises the unwinding runner's typed error as `PhaseTimeout(detail={"hung": True})`; new tests assert `{"hung": true}`. |
| E3 evidence dialogs | **DONE** | `capture_evidence` polls (`poll`, bounded 32) before `drain()`; new test asserts a non-empty `evidence.dialogs`. |
| E4 lock: exclusive, heartbeat, bounded wait, lane, server | **DONE (Windows)** | `O_CREAT|O_EXCL` creation, `refresh()`/`heartbeat()`, `STRUDS_LOCK_WAIT_S`; `lane_entry --execute` takes the lock non-blocking (exit 19); server returns 409 on a second alive child. New lock tests pass on Windows. §6.2 (threads, not processes) and §6.3 (narrow steal window) remain. |
| E5 typed refusals + verdict (API, both pages) | **DONE (Windows, live)** | `solver_status.availability()` → `state UNPINNED`, `code 22 SOLVER_UNPINNED`, `struds_exe C:\STRUDWIN\strudwin.exe`. `python tools/lane_entry.py` → **exit 0**, receipt `code 0`, check `PF-03`, `evidence.availability.state UNPINNED`. Pages build (`pnpm build` rc 0); not opened in a browser (§6.5). |
| E6 `--simulate` | **DONE** | `--execute` without `ECC_LANE=delegated` now `ap.error(...)` (exit 2, nothing written) unless `--simulate`, which writes `SIMULATED.json`. New tests cover both. |
| E7 `-m struds` | **DONE** | `pytest tests/ -m struds --live-struds --collect-only` → **15 tests** (`test_harness_contract.py` 1 + `test_struds_pipeline.py` 14), not 2,451. |
| E8 run-log isolation | **DONE (Windows)** | After the full suite, `output/pipeline_run.jsonl` is **absent** from `git status`; `tests/conftest.py` points `STRUDS_RUNLOG` at `tmp_path`. |
| R23 | **DONE** | `tools/gate_repo.py` → **23/23**, "R23 PASS no tracked paths collide by case". |
| Windows `verify --phase test` | **DONE** | rc 0 (**770.1 s**); `test-slow` rc 0 (12.2 s). This is the §6.1 "first real check". |
| Acceptance table above | **PARTIAL — 5 of 9 rows** | Verified on this box: `lane_entry` exit 0 + receipt `code 0` + `UNPINNED` verdict; `output/pipeline_run.jsonl` unmodified after `verify`. Not verifiable without driving a run: the `BUSY`/lock-holder rows, the second-trigger 409, the 30-minute retention row, and the `ECC_LANE=delegated` row. |
| L1 / L2 observed? | **NO** | Neither predicted failure could be observed — a delegated run was not performed (needs the solver pinned and an intake; this box has an unpinned `strudwin.exe`). §7 stands unchanged. |

**Gates.** `tools/run_tests.py` 75 passed (was 38; +37 new). `tools/gate_repo.py`
23/23. `ruff check src/struds tools solver_status.py` clean. `verify --phase`
lint / docs / codes-doc / docs-links / prose / repo / runbook / design /
gate-api / gate-units / gate-golden / gate-tolerance / pragma / session /
matrix / pack-sync / nav / gate-footing / test / test-slow → **rc 0 each**.

**One gate red before commit, by design.** `tools/changelog check` reports
"1 unreleased entry(ies) predate the newest tag": the new bullet's first code
span is `solver_status.py`, which is not yet in any commit since `v0.1.1`. The
patch says to commit the bullet with the code; it went green on the commit.

**Two honest exclusions from the commit.** Running the full suite rewrote
`Rajat/04_review/RAJT0.REV.json` and
`design-projects/rajat-villa/jinalaya/import_ledger.json` — the §9.2 test-data
noise, **not** the patch. Both were left out of the commit; so was the probe's
`output/runs/20261228T125843Z-5ae5d2/` run directory. The patch does not fix
§9.2, so this noise recurs on every suite run.

---

## 9. What still stands between this and "enterprise grade, one operator"

In the order I would do them. None is in this patch.

1. **Prove the delegated lane on hardware, one phase at a time** (§7). Until a receipt from the STRUDS machine shows `MODEL_BUILD` done under `ECC_LANE=delegated`, the contract lane is a tested design, not a working path. Everything else on this list is secondary to it.
2. **Stop the test suite rewriting tracked project data.** A full `pytest tests/` on unmodified `70409dd` changes `Rajat/02_ir/RAJT0.json`, `Rajat/04_review/RAJT0.REV.json` and `design-projects/rajat-villa/jinalaya/import_ledger.json` (timestamps and ledger rows). I observed it and did not patch it: the fix belongs to whoever owns those generators. Until then `git status` is never clean after `verify`, and a careless "commit everything" lands test noise as project data — which is how the `ATTACHED ASSETS/` deletions got into `70409dd`.
3. **One solver resolver.** `tools.preflight.find_struds_exe` (env, PATH, `C:\STRUDWIN`, Program Files) and `struds_preflight.resolve_exe` (env, five roots, registry, four executable names) still disagree. This patch only makes the lane accept what the dashboard finds. The reverse case — the lane could run but the dashboard says `UNAVAILABLE` — remains, on the safe side.
4. **Put STAAD in the same verdict.** `peb.run` exits 3 without `STAAD_CMD` and `/staad` has its own preflight; neither feeds `solver_status`. The operator should see STRUDS and STAAD readiness in one place.
5. **Make the dashboard status come from run state, not log heuristics.** `automation_state` still infers RUNNING / FAILED by matching words in `pipeline_run.jsonl` ("state_source: runlog"). The contract lane writes `pipeline_state.json` per run; the page should read that for contract runs.
6. **Take `tests.fakes` out of the production import path.** `select_driver` imports `tests.fakes.fake_solver`. A packaged install without `tests/` cannot run the default lane at all.
7. **Anchor `lane_entry` to the repository.** `output/runs/` and `solver_pins.json` resolve against the current directory. The server passes `cwd=BASE`, so the dashboard is fine; a human running it from elsewhere gets runs the dashboard cannot see and a false `SOLVER_UNPINNED`.
8. **Resume for the contract lane.** `pipeline.run` is resume-aware and `validate_resume` exists, but `lane_entry` always opens a new run and has no `--resume`.
9. **Untrack generated output.** 614 of 2,698 tracked files (34 MB) are under `output/`. For a single operator this is backup-by-git; it should be an explicit retention rule instead.
10. **Finish or freeze the React cutover** (the five gaps carried from the 010 record). It is the least urgent item here: it changes how pages look, not whether a design run can be trusted.

