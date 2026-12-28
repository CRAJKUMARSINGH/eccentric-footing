# Patch 001 — README decision + STRUDS/STAAD solver hardening

> **SUPERSEDED by `patch-002-accurate.md`**, written after the repo zip was
> reviewed. The Patch A README decision below still stands; the Patch B solver
> layer already exists in the repo in stronger form — read 002 instead.

**Repo:** github.com/CRAJKUMARSINGH/eccentric-footing
**Scope:** single concurrent user, Windows desktop automation (STRUDS / STAAD), RCC components + PEB modules.
**Principle applied:** prudence over cleverness — every change is additive, reversible, and fails toward an explicit state rather than a hang or a crash.

---

## Summary of the two decisions

| # | Problem | Decision |
|---|---------|----------|
| A | `readme.md` / `README.md` collide on Windows; the file is currently the mandated session-log mirror (AGENTS.md standing order 2), not a product README | Keep **one** file per role. Product README owns `README.md`. The session-log mirror moves to `docs/session-log-mirror.md`, and AGENTS.md order 2 is amended to name the new path. No duplicate mirror files. |
| B | STRUDS/STAAD GUI automation can hang on dialogs, hard-fail on assertions, and has no clean "solver unavailable" state | Add a pre-flight gate, a centralized dialog-wait wrapper with global deadline + hung-window detection, a watchdog, and a structured result envelope with an explicit `SOLVER_UNAVAILABLE` status that the UI can render. |

---

# Patch A — README / session-log mirror

## A.1 Decision rationale

- `README.md` is GitHub's render target; it must describe the product. It cannot double as a session log that changes on every run.
- On NTFS, `README.md` and `readme.md` are the same file — any tooling (or a collaborator) that writes `readme.md` silently overwrites the product README and vice versa.
- Moving the mirror to `docs/session-log-mirror.md` removes the collision class entirely and keeps AGENTS.md order 2 satisfied (a mirror still exists; only its path changes).

## A.2 File moves

```
git mv readme.md docs/session-log-mirror.md      # if lowercase exists
# or, if README.md is currently the mirror:
git mv README.md docs/session-log-mirror.md
```

Then author a new product `README.md` (product name, what it designs, modules: eccentric footing / stair / lift / sunshade / lintel / PEB, install, run, solver prerequisites, screenshots, license).

## A.3 Amend AGENTS.md standing order 2

```diff
 ## Standing order 2 — session-log mirror
-Every session MUST append its summary to `readme.md` so the repository
-carries a running record of agent activity.
+Every session MUST append its summary to `docs/session-log-mirror.md`.
+`README.md` is reserved exclusively for the product README and must never
+be written to by automation. On case-insensitive filesystems (Windows),
+only the exact path `docs/session-log-mirror.md` is recognized as the
+mirror; writes to any other casing/location are a policy violation.
```

## A.4 Guard against regression (optional but recommended)

Add to your pre-commit or CI script — fails fast if anything re-creates the collision:

```bash
# scripts/guards/no-readme-collision.sh
lower=$(git ls-files | grep -ix 'readme\.md' | grep -v '^README\.md$' || true)
if [ -n "$lower" ]; then
  echo "ERROR: non-canonical readme.md present (Windows collision risk): $lower" >&2
  exit 1
fi
```

---

# Patch B — Solver automation hardening (STRUDS/STAAD)

The fixes are layered; apply in order. Each layer is independently useful, so you can land them one commit at a time.

## B.0 Module layout (additive)

```
solver/
  __init__.py
  states.py          # status enum — single source of truth
  preflight.py       # runs BEFORE any GUI is touched
  guard.py           # dialog-wait wrapper, hung-window detection, watchdog
  session.py         # SolverSession — orchestrates one design job
  envelope.py        # ResultEnvelope returned to callers/UI
```

If your existing automation lives elsewhere, keep it there and treat these as a wrapper layer around the entry point — do not rewrite working code in the same commit.

## B.1 `solver/states.py` — explicit status vocabulary

```python
from enum import StrEnum

class JobStatus(StrEnum):
    OK                 = "OK"
    SOLVER_UNAVAILABLE = "SOLVER_UNAVAILABLE"   # pre-flight failure: exe/license/version
    HUNG               = "HUNG"                 # solver window stopped responding; killed
    TIMEOUT            = "TIMEOUT"              # deadline exceeded; killed
    CRASHED            = "CRASHED"              # process exited non-zero mid-run
    ERROR              = "ERROR"                # any other controlled failure
    LOCKED             = "LOCKED"               # another job holds the solver lock
```

Every automation path returns **one of these**, never raises across the boundary to the UI. The UI maps `SOLVER_UNAVAILABLE` to a clean, actionable message (e.g. "STRUDS trial expired — renew license and retry") instead of an error stack.

## B.2 `solver/preflight.py` — fail before touching the GUI

Most "hangs" are actually solver windows that never appear (missing exe, expired trial, license dialog). Detect them cheaply first:

```python
import os, subprocess
from pathlib import Path
from .states import JobStatus

def preflight(exe_path: str, min_version: str | None = None) -> tuple[JobStatus, str]:
    """Return (OK, '') or (SOLVER_UNAVAILABLE, reason). No GUI side effects."""
    exe = Path(exe_path)
    if not exe.is_file():
        return JobStatus.SOLVER_UNAVAILABLE, f"Executable not found: {exe_path}"
    if not os.access(exe_path, os.X_OK):
        return JobStatus.SOLVER_UNAVAILABLE, f"Executable not executable: {exe_path}"

    # Optional: version probe via `--version`-style CLI or file version info
    if min_version:
        info = exe.stat()
        # Replace with real version check per solver (file version resource,
        # registry key, or a one-shot CLI flag). Keep it fast and side-effect free.
    return JobStatus.OK, ""
```

Call this at job submit time, not inside the automation run. The user gets feedback in milliseconds.

## B.3 `solver/guard.py` — deadline + hung-window detection + watchdog

This replaces every scattered `wait("visible", timeout=N)` and every hard `assert` in the automation with one governed entry point.

```python
import ctypes, time, threading
from dataclasses import dataclass, field

u32 = ctypes.windll.user32

@dataclass
class StepResult:
    ok: bool
    reason: str = ""
    evidence_dir: str | None = None   # screenshot + control dump on failure

@dataclass
class Guard:
    global_deadline: float            # absolute time.time() by which the whole job must finish
    step_timeout: float = 20.0        # per-dialog default
    evidence_dir: str | None = None
    hung: bool = field(default=False, init=False)
    _stop: threading.Event = field(default_factory=threading.Event, init=False)

    # ---- hung-window probe (Windows) ------------------------------------
    @staticmethod
    def _hwnd_hung(hwnd: int) -> bool:
        return bool(u32.IsHungAppWindow(hwnd)) if hwnd else False

    def start_watchdog(self, get_hwnd, on_hung, interval=2.0):
        def loop():
            while not self._stop.wait(interval):
                if time.time() > self.global_deadline:
                    on_hung("global_deadline")
                    return
                hwnd = get_hwnd()
                if hwnd and self._hwnd_hung(hwnd):
                    self.hung = True
                    on_hung("app_window_hung")
                    return
        threading.Thread(target=loop, daemon=True, name="solver-watchdog").start()

    def stop_watchdog(self):
        self._stop.set()

    # ---- THE one dialog wait everyone must use --------------------------
    def wait_dialog(self, spec, timeout: float | None = None) -> StepResult:
        """spec: pywinauto window spec. Returns StepResult; never raises."""
        deadline = min(time.time() + (timeout or self.step_timeout), self.global_deadline)
        while time.time() < deadline:
            try:
                if spec.exists():
                    try:
                        if spec.is_visible():
                            return StepResult(True)
                    except Exception:
                        pass  # exists-but-not-ready; keep polling
            except Exception:
                pass
            if self.hung:
                return StepResult(False, reason="watchdog flagged hung window")
            time.sleep(0.25)
        remaining = self.global_deadline - time.time()
        if remaining <= 0:
            return StepResult(False, reason="global job deadline exceeded")
        return StepResult(False, reason=f"dialog not visible within timeout")

    # ---- assertions become recorded checks -------------------------------
    def check(self, condition: bool, what: str) -> StepResult:
        if condition:
            return StepResult(True)
        self.capture_evidence(what)
        return StepResult(False, reason=f"check failed: {what}")

    def capture_evidence(self, label: str):
        """Screenshot + control dump. Best-effort; never raises."""
        try:
            import datetime
            d = self.evidence_dir or "evidence"
            from pathlib import Path
            Path(d).mkdir(parents=True, exist_ok=True)
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            # Screenshot via pywinauto's Desktop or PIL ImageGrab — pick what you use.
            # Dump: print_control_identifiers() to f"{d}/{stamp}_{label}.txt"
        except Exception:
            pass
```

**Migration rule for existing code:** grep your automation for `\.wait\(` and `assert ` on solver dialogs and route each through `guard.wait_dialog(...)` / `guard.check(...)`. One commit, mechanical change, big reliability win.

## B.4 Kill strategy — never leave an orphaned solver

```python
import subprocess

def kill_tree(pid: int):
    # /T kills child windows/dialogs too; /F forces. Use only on jobs we own.
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                   capture_output=True, check=False)
```

On any of `HUNG` / `TIMEOUT` / `CRASHED`, call `kill_tree(pid)` before returning, then mark the lock released (B.6). A killed solver is a **retriable** condition; a hung-forever desktop is not.

## B.5 Retry policy — one clean restart, then stop

```python
def run_with_one_restart(job) -> "ResultEnvelope":
    first = job.run()
    if first.status in (JobStatus.HUNG, JobStatus.CRASHED, JobStatus.TIMEOUT):
        job.cleanup()                      # kill tree, delete lock, clear temp files
        second = job.run()
        if second.status != JobStatus.OK:
            second.warnings.append("one automatic restart already attempted; not retrying")
            return second
        return second
    return first
```

Exactly one automatic restart. More than that turns a deterministic problem into an infinite loop holding your single user slot.

## B.6 `solver/session.py` — single-user lock

Even at one concurrent user, the guard is cheap and removes a whole class of "two browser tabs, two solver runs, deadlock" bugs:

```python
import msvcrt, os
from contextlib import contextmanager
from .states import JobStatus

LOCK = os.path.join(os.environ.get("TEMP", "."), "eccfooting_solver.lock")

@contextmanager
def solver_lock():
    fd = os.open(LOCK, os.O_CREAT | os.O_RDWR)
    try:
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError:
            raise BlockingError  # caller maps to JobStatus.LOCKED
        yield
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
        # note: msvcrt locks release on process exit too — stale-lock safe
```

## B.7 `solver/envelope.py` — the contract with the UI

```python
from dataclasses import dataclass, field
from .states import JobStatus

@dataclass
class ResultEnvelope:
    status: JobStatus
    solver: str                      # "struds" | "staad"
    message: str = ""                # human-readable, UI-ready
    artifacts: list[str] = field(default_factory=list)   # drawings, reports, output files
    warnings: list[str] = field(default_factory=list)
    evidence_dir: str | None = None
    log_ref: str | None = None       # session-log-mirror entry id / timestamp
```

Rules:
- The UI never sees an exception from the solver layer — only envelopes.
- `SOLVER_UNAVAILABLE` messages must name the fix ("license expired", "STAAD not installed at configured path").
- `artifacts` must still list whatever partial output was produced before failure — designers need their drawings.

## B.8 Configuration — solver paths and mode via config, not code

```python
# config.py (new keys)
SOLVERS = {
    "struds": {"exe": r"C:\Struds\Struds.exe", "mode": "required"},   # or "optional"
    "staad":  {"exe": r"C:\SPro\STAAD\STAADPro.exe", "mode": "optional"},
}
JOB_DEADLINE_SECONDS = 900        # whole-job budget; tune per module
STEP_TIMEOUT_SECONDS = 20
```

`mode: "optional"` is what makes the clean-degrade state real: a PEB job that needs STAAD but finds it absent returns `SOLVER_UNAVAILABLE` with message "STAAD unavailable — results shown are analysis-free geometry and detailing only", and the UI grays the affected outputs rather than dying.

---

# Patch C — operational guards (small, high value)

1. **Artifact hygiene:** every run writes into `runs/<job_id>/` and never into the repo tree or solver install dirs. `job_id = UTC timestamp + module name`. This makes evidence, drawings, and logs trivially attributable.
2. **Audit line per job:** append one JSON line to the session log mirror target: `{ts, module, solver, status, duration_s, artifacts[]}`. This is the enterprise audit trail you will want later, and it costs one `append`.
3. **Smoke job:** a 20-line "open STRUDS, create empty model, close, report status" job runnable from CI or a button. This is your earliest-warning system for license/trial expiry and Windows updates breaking automation — run it daily.

---

# Patch D — deficiency-removal path to enterprise grade

Prioritized; each row is a shippable increment, not a project.

| P | Deficiency | Increment |
|---|-----------|-----------|
| P0 | Solver automation brittleness | Patches B.1–B.8 above |
| P0 | No clean degrade when solver absent/expired | `mode: optional` + `SOLVER_UNAVAILABLE` UI state |
| P1 | Silent wrong results risk | Golden-sample regression: for each module, one known input whose drawing/report outputs are checked against a stored baseline (dimensions, member count, code clause echo). Any solver-upgrade or code-edit run diffs against it. |
| P1 | Design-code currency | Pin IS-code edition per module in config; stamp every output drawing/report with the edition used. |
| P1 | Crash forensics | Evidence dir per failed job (screenshot + control dump + last 50 log lines) referenced in the envelope. |
| P2 | Single-user integrity | Solver lock (B.6) + "job in progress" banner; reject concurrent submit with `LOCKED`. |
| P2 | Packaging | One-installer or one-command setup that verifies solver paths (runs preflight at install time, stores result). |
| P3 | Multi-user later | The lock and envelope already form the seam; a queue replaces the lock when user #2 arrives. Do not build now. |

---

## How to apply

1. Land Patch A alone (move + AGENTS.md diff + new README) — zero code risk.
2. Land B.1, B.2, B.7 (states, preflight, envelope) — pure additions; wire the UI to read envelopes.
3. Land B.3–B.6 by migrating existing `wait`/`assert` calls mechanically.
4. Add C.3 smoke job; schedule it daily.
5. Work Patch D top-down as normal feature work.

**What I could not verify from here:** your exact automation library, file layout, and how the UI currently consumes solver output. Symbol names above (`spec`, `job.run`) are seams — adapt them to your real entry points rather than importing this layer wholesale.
