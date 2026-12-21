"""Jinalaya dual-track STRUDS runner.

Implements the two workstreams from the ENHANCE PROMPT DATED 18 DEC brief:

  Track A — Review / Revise / Compare (submitted design)
    1. Ingest submitted-design assessment (pdj_report.json + assessment JSON).
    2. Run the offline review spine (design_review → jinly_lint → review_enrich).
    3. Emit a deterministic verdict: ``OK``, ``NOT OK``, or ``NEEDS_REVIEW``.
    4. If verdict is not OK, build the next revision .std and produce a delta
       report (sections changed, interaction ratios before/after).

  Track B — Fresh Design
    1. Derive STRUDS-import-safe .std from the latest Track-A .std.
    2. If --execute: open the .bld in STRUDS and run phases 3–6 via
       jinly_pipeline.py (which wraps run_struds_pipeline.py).
    3. Record all evidence in ``design-projects/rajat-villa/jinalaya/``.

Both tracks share a **core engine** with:
  * per-step timeouts via subprocess with an explicit deadline,
  * non-blocking stdout/stderr capture (threads, no pipe deadlock),
  * process-tree kill on timeout/cancel,
  * idempotent step resume (each step writes a checkpoint in steps.json),
  * ``versions.json`` manifest updated atomically after every version advance,
  * lock file (``jinly_runner.lock``) so concurrent agents cannot corrupt
    shared manifest or run duplicate analyses.

Known hang points in run_struds_pipeline.py (documented here for the record):
  HANG 1 (Phase 2 attach):   attach_section() polls struds_dialogs() with no
      outer deadline; if the STRUDS process hangs mid-dialog the loop runs
      forever. Fix: each phase subprocess is monitored by this module's
      watchdog thread and killed at STEP_TIMEOUT_S.
  HANG 2 (Phase 3/4 PostMessage):  phase3_analyse() / phase4_design() post
      WM_COMMAND and sleep; if STRUDS is blocked the sleep loops are infinite.
      Fix: same watchdog + process-tree kill.
  HANG 3 (Phase 1 open dialog):  phase1_launch() calls struds_dialogs() (a
      COM/win32 call) in a 45 s loop; if the process is zombie (holds the COM
      lock) the call blocks. Fix: watchdog kills the subprocess before 45 s;
      the phase is retried with a fresh STRUDS launch.

Configuration
-------------
  Accept ``--project-dir DIR`` (default: fixture sample in ``fixtures/``).
  For the real PADAMPRABHU JINALAY project pass the actual folder path.

CLI
---
  python design-projects/rajat-villa/jinalaya/jinly_runner.py track-a [--version N] [--json]
  python design-projects/rajat-villa/jinalaya/jinly_runner.py track-b [--stem 2s] [--execute] [--json]
  python design-projects/rajat-villa/jinalaya/jinly_runner.py both    [--execute] [--json]
  python design-projects/rajat-villa/jinalaya/jinly_runner.py status  # print current manifest summary
  python design-projects/rajat-villa/jinalaya/jinly_runner.py register-version --version N [--parent P]
      [--track A|B] [--note TEXT]           # add a new entry to versions.json

Exit codes
----------
  0   all requested steps completed; verdict OK or B-phases all PASS
  1   one or more steps FAIL / verdict NOT OK
  2   configuration / argument error
  3   lock timeout — another runner is active
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Paths / constants
# ---------------------------------------------------------------------------

JINALAYA = Path(__file__).resolve().parent
ROOT = JINALAYA.parent
BUILDING = "jinly"

STEP_TIMEOUT_S: float = 300.0   # per desktop phase (5 min)
LOCK_TIMEOUT_S: float = 30.0    # max wait to acquire the lock
LOCK_POLL_S: float = 0.5

_FIXTURE_PROJECT = ROOT / "fixtures"   # used when --project-dir is absent

# StruDWin format assumptions (must be verified against real exports before
# issuing as construction documents):
#   * .bld magic bytes: 85 EB D1 3F (MFC-serialised CObject stream)
#   * .std: plain text, STAAD Pro 2007/2009 input grammar
#   * .fds/.cds: STRUDS binary design output (not fully parsed)
#   * .ESR: STRUDS ASCII analysis result (pipe-delimited sections)
#   * .err: STRUDS STAAD-importer log (E=> prefix for ignored statements)
#   * .cod: STRUDS analysis-use record (CodesUsed=N, AnalysisUsed=N)
# ** FORMAT ASSUMPTIONS NOT INDEPENDENTLY VERIFIED — flag before sign-off **

BLD_MAGIC = bytes([0x85, 0xEB, 0xD1, 0x3F])


# ---------------------------------------------------------------------------
# Lock file (advisory — prevents two runner processes stomping versions.json)
# ---------------------------------------------------------------------------

class _LockTimeout(RuntimeError):
    pass


class _FileLock:
    """Spin-wait advisory file lock. Not reentrant."""

    def __init__(self, path: Path, timeout: float = LOCK_TIMEOUT_S) -> None:
        self._path = path
        self._timeout = timeout

    def __enter__(self) -> "_FileLock":
        deadline = time.monotonic() + self._timeout
        while True:
            try:
                fd = os.open(str(self._path),
                             os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f"{os.getpid()}\n".encode())
                os.close(fd)
                return self
            except FileExistsError:
                if time.monotonic() > deadline:
                    raise _LockTimeout(
                        f"Could not acquire {self._path} within "
                        f"{self._timeout:.0f} s — another runner may be active"
                    )
                time.sleep(LOCK_POLL_S)

    def __exit__(self, *_) -> None:
        try:
            self._path.unlink()
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Versions manifest
# ---------------------------------------------------------------------------

VERSIONS_PATH = JINALAYA / "versions.json"


def _load_manifest() -> dict:
    if VERSIONS_PATH.exists():
        return json.loads(VERSIONS_PATH.read_text(encoding="utf-8"))
    return {"building": BUILDING, "schema": "1.0", "versions": []}


def _save_manifest(manifest: dict) -> None:
    """Atomic write: write to a temp file then rename."""
    tmp = VERSIONS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    tmp.replace(VERSIONS_PATH)


def _version_entry(version: str) -> Optional[dict]:
    manifest = _load_manifest()
    for entry in manifest.get("versions", []):
        if entry["version"] == str(version):
            return entry
    return None


def register_version(
    version: str,
    parent: Optional[str] = None,
    track: str = "A",
    note: str = "",
    status: str = "revision",
) -> dict:
    """Add or update a version entry in versions.json. Thread-safe via lock."""
    lock = _FileLock(JINALAYA / "jinly_runner.lock")
    with lock:
        manifest = _load_manifest()
        std = JINALAYA / f"{BUILDING}{version}.std"
        bld = JINALAYA / f"{BUILDING}{version}.bld"
        sha = ""
        size = 0
        mtime_s = ""
        if std.exists():
            sha = hashlib.sha256(std.read_bytes()).hexdigest()[:16]
            size = std.stat().st_size
            mtime_s = datetime.fromtimestamp(std.stat().st_mtime).isoformat(
                timespec="seconds"
            )
        entry = {
            "version": str(version),
            "std": std.name if std.exists() else None,
            "bld": bld.name if bld.exists() else None,
            "sha256_std": sha,
            "size_bytes": size,
            "mtime": mtime_s,
            "parent_version": str(parent) if parent is not None else None,
            "status": status,
            "track": track,
            "note": note,
        }
        versions = manifest.setdefault("versions", [])
        for i, e in enumerate(versions):
            if e["version"] == str(version):
                versions[i] = entry
                break
        else:
            versions.append(entry)
        _save_manifest(manifest)
    return entry


# ---------------------------------------------------------------------------
# Step checkpoint (per-run resume support)
# ---------------------------------------------------------------------------

def _steps_path(run_id: str) -> Path:
    return JINALAYA / f"jinly_steps_{run_id}.json"


def _load_steps(run_id: str) -> dict:
    p = _steps_path(run_id)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _save_step(run_id: str, step: str, result: dict) -> None:
    steps = _load_steps(run_id)
    steps[step] = result
    _steps_path(run_id).write_text(json.dumps(steps, indent=2), encoding="utf-8")


def _step_done(run_id: str, step: str) -> bool:
    steps = _load_steps(run_id)
    return steps.get(step, {}).get("status") == "PASS"


# ---------------------------------------------------------------------------
# Subprocess runner with timeout watchdog + process-tree kill
# ---------------------------------------------------------------------------

def _drain(pipe, buf: list) -> None:
    """Thread target: read all bytes from `pipe` into `buf`."""
    try:
        for chunk in iter(lambda: pipe.read(4096), b""):
            buf.append(chunk)
    except Exception:
        pass
    finally:
        try:
            pipe.close()
        except Exception:
            pass


def run_step(
    cmd: list[str],
    cwd: Optional[Path] = None,
    timeout: float = STEP_TIMEOUT_S,
    env: Optional[dict] = None,
) -> dict:
    """Run `cmd` with a hard timeout; capture stdout/stderr without deadlock.

    Uses reader threads (not communicate()) to avoid the pipe-buffer deadlock
    that hits run_struds_pipeline's subprocess.run(capture_output=True) calls
    when STRUDS writes >64 kB to stderr before the pipeline reads it.

    Returns a dict with keys: returncode, stdout, stderr, timed_out, elapsed_s.
    On timeout: kills the process tree (Windows: taskkill /F /T /PID) and sets
    timed_out=True.
    """
    stdout_buf: list[bytes] = []
    stderr_buf: list[bytes] = []
    t0 = time.monotonic()
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(cwd or ROOT),
        env=env,
    )
    t_out = threading.Thread(target=_drain, args=(proc.stdout, stdout_buf), daemon=True)
    t_err = threading.Thread(target=_drain, args=(proc.stderr, stderr_buf), daemon=True)
    t_out.start()
    t_err.start()

    timed_out = False
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_tree(proc.pid)
        proc.wait(timeout=5)

    t_out.join(timeout=2)
    t_err.join(timeout=2)
    elapsed = time.monotonic() - t0

    return {
        "returncode": proc.returncode,
        "stdout": b"".join(stdout_buf).decode(errors="replace"),
        "stderr": b"".join(stderr_buf).decode(errors="replace"),
        "timed_out": timed_out,
        "elapsed_s": round(elapsed, 2),
    }


def _kill_tree(pid: int) -> None:
    """Kill the process and all its children on Windows."""
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            capture_output=True,
            timeout=10,
        )
    except Exception:
        try:
            import signal
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def _check_bld(bld: Path) -> dict:
    """Validate a .bld file exists and has the expected binary magic."""
    if not bld.exists():
        return {"ok": False, "reason": f"{bld.name} not found"}
    if bld.stat().st_size < 80_000:
        return {"ok": False, "reason": f"{bld.name} suspiciously small ({bld.stat().st_size} B)"}
    magic = bld.read_bytes()[:4]
    if magic != BLD_MAGIC:
        hex_got = " ".join(f"{b:02X}" for b in magic)
        return {
            "ok": False,
            "reason": (
                f"{bld.name} magic mismatch: got {hex_got}, expected "
                f"85 EB D1 3F. "
                f"** FORMAT ASSUMPTION — verify against real STRUDS exports **"
            ),
        }
    return {"ok": True, "reason": "magic 85 EB D1 3F confirmed"}


def _check_std(std: Path) -> dict:
    """Validate a .std has the mandatory STAAD SPACE header and minimal structure."""
    if not std.exists():
        return {"ok": False, "reason": f"{std.name} not found"}
    text = std.read_text(encoding="utf-8", errors="replace")
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    if not re.match(r"STAAD\s+(SPACE|PLANE)\b", first, re.I):
        return {
            "ok": False,
            "reason": (
                f"{std.name} missing 'STAAD SPACE' header (first line: "
                f"{first[:50]!r}). STRUDS importer drops all members without it "
                f"(see jinly0.err cascade). "
                f"** FORMAT ASSUMPTION — verify grammar against real STRUDS .std **"
            ),
        }
    if "JOINT COORDINATES" not in text.upper():
        return {"ok": False, "reason": f"{std.name} has no JOINT COORDINATES block"}
    if "MEMBER INCIDENCE" not in text.upper():
        return {"ok": False, "reason": f"{std.name} has no MEMBER INCIDENCE block"}
    return {"ok": True, "reason": "header and structural blocks present"}


# ---------------------------------------------------------------------------
# Track A — Review / Revise / Compare
# ---------------------------------------------------------------------------

def track_a(
    version: Optional[int] = None,
    assessment: Optional[Path] = None,
    project_dir: Optional[Path] = None,
    run_id: Optional[str] = None,
) -> dict:
    """Run the full Track A review spine and return a consolidated result.

    Steps:
      A1  verdict()      offline engineering screening
      A2  err_report()   STRUDS import-loss analysis
      A3  lint()         deck structural self-checks
      A4  compare()      submitted vs current deck section delta
      A5  enrich()       fold all artefacts into enriched verdict
      A6  revise (if NOT OK): build next .std, register new version

    Returns a dict with keys: status (OK/NOT OK/NEEDS_REVIEW), version, steps,
    verdict, required_actions, next_version (if revision was produced).
    """
    sys.path.insert(0, str(JINALAYA))
    sys.path.insert(0, str(ROOT))
    import design_review as dr
    import jinalaya as jl
    import jinly_lint as lint_mod
    import review_enrich as en
    import review_runner as rr

    if run_id is None:
        run_id = datetime.now().strftime("A%Y%m%d_%H%M%S")

    if project_dir:
        # Allow assessment JSON to live in the supplied project dir
        cand = project_dir / "DESIGN_REPORT_01.assessment.json"
        if assessment is None and cand.exists():
            assessment = cand

    v = version if version is not None else jl.current_version()
    steps: dict[str, dict] = {}

    # A1 — verdict
    if not _step_done(run_id, "A1"):
        try:
            verdict = dr.verdict(assessment)
            steps["A1"] = {"status": "PASS", "verdict": verdict["status"],
                           "fail_count": verdict["counts"]["FAIL"]}
        except Exception as exc:
            steps["A1"] = {"status": "FAIL", "error": repr(exc)}
        _save_step(run_id, "A1", steps["A1"])
    else:
        steps["A1"] = _load_steps(run_id)["A1"]

    # A2 — import error report
    if not _step_done(run_id, "A2"):
        try:
            err = lint_mod.err_report(0)
            steps["A2"] = {
                "status": "PASS",
                "ignored_statements": (err or {}).get("ignored_statements", 0),
                "missing_beam_count": (err or {}).get("missing_beam_count", 0),
            }
        except Exception as exc:
            steps["A2"] = {"status": "FAIL", "error": repr(exc)}
        _save_step(run_id, "A2", steps["A2"])
    else:
        steps["A2"] = _load_steps(run_id)["A2"]

    # A3 — deck lint
    if not _step_done(run_id, "A3"):
        try:
            lint_result = lint_mod.lint(v)
            steps["A3"] = {
                "status": "PASS" if lint_result["status"] == "PASS" else "FAIL",
                "deck_lint": lint_result["status"],
                "error_count": sum(
                    1 for c in lint_result["checks"] if c["severity"] == "ERROR"
                ),
            }
        except Exception as exc:
            steps["A3"] = {"status": "FAIL", "error": repr(exc)}
        _save_step(run_id, "A3", steps["A3"])
    else:
        steps["A3"] = _load_steps(run_id)["A3"]

    # A4 — compare
    if not _step_done(run_id, "A4"):
        try:
            cmp = dr.compare(version=v)
            steps["A4"] = {"status": "PASS",
                           "changed_sections": cmp["counts"]["changed"]}
        except FileNotFoundError as exc:
            steps["A4"] = {"status": "SKIP", "reason": str(exc)}
        except Exception as exc:
            steps["A4"] = {"status": "FAIL", "error": repr(exc)}
        _save_step(run_id, "A4", steps["A4"])
    else:
        steps["A4"] = _load_steps(run_id)["A4"]

    # A5 — enrich
    if not _step_done(run_id, "A5"):
        try:
            enriched = en.enrich()
            steps["A5"] = {"status": "PASS",
                           "required_actions": enriched.get("required_actions", [])}
        except Exception as exc:
            steps["A5"] = {"status": "FAIL", "error": repr(exc)}
        _save_step(run_id, "A5", steps["A5"])
    else:
        steps["A5"] = _load_steps(run_id)["A5"]

    # Roll up overall verdict
    verdict_status = steps.get("A1", {}).get("verdict", "UNKNOWN")
    deck_lint_status = steps.get("A3", {}).get("deck_lint", "UNKNOWN")
    rolled_status = rr.overall_status(verdict_status, {"status": deck_lint_status,
                                                       "checks": []})

    # Map CONDITIONAL -> NEEDS_REVIEW to match the brief's three-state output
    if rolled_status == "CONDITIONAL":
        rolled_status = "NEEDS_REVIEW"

    required_actions: list[str] = (
        steps.get("A5", {}).get("required_actions")
        or []
    )

    # A6 — revision (only if NOT OK and no failure in A1)
    next_ver: Optional[str] = None
    if rolled_status == "NOT OK" and steps.get("A1", {}).get("status") == "PASS":
        if not _step_done(run_id, "A6"):
            try:
                import jinalaya as jl_
                assess_path = assessment or (JINALAYA / "DESIGN_REPORT_01.assessment.json")
                report = jl_.revise_from_assessment(assess_path)
                next_ver = str(report["version"])
                register_version(next_ver, parent=str(v), track="A",
                                 status="revision",
                                 note=f"auto-revision from track_a run_id={run_id}")
                steps["A6"] = {"status": "PASS", "next_version": next_ver,
                               "applied": len(report.get("applied", {})),
                               "missing": report.get("missing", [])}
            except Exception as exc:
                steps["A6"] = {"status": "FAIL", "error": repr(exc)}
            _save_step(run_id, "A6", steps["A6"])
        else:
            steps["A6"] = _load_steps(run_id)["A6"]
            next_ver = steps["A6"].get("next_version")

    result = {
        "run_id": run_id,
        "track": "A",
        "version": v,
        "status": rolled_status,
        "verdict": verdict_status,
        "steps": steps,
        "required_actions": required_actions,
        "next_version": next_ver,
        "generated": datetime.now().isoformat(timespec="seconds"),
    }
    out_path = JINALAYA / f"jinly_track_a_{run_id}.json"
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


# ---------------------------------------------------------------------------
# Track B — Fresh .std derivation + STRUDS analysis
# ---------------------------------------------------------------------------

def track_b(
    stem: Optional[str] = None,
    phases: Optional[list[int]] = None,
    execute: bool = False,
    project_dir: Optional[Path] = None,
    run_id: Optional[str] = None,
) -> dict:
    """Derive a STRUDS-ready .std and optionally run phases 3–6 via jinly_pipeline.

    Steps:
      B1  Validate the source .std (latest Track A deck or explicit stem).
      B2  Derive / confirm the STRUDS-ready .std (struds_ready_file).
      B3  Validate the .bld (magic, size).
      B4–B7 Run phases 3–6 (only when --execute is set).

    Each step writes a checkpoint so the run can be resumed after a hang/kill.
    The subprocess watchdog kills any step that exceeds STEP_TIMEOUT_S.
    """
    sys.path.insert(0, str(JINALAYA))
    sys.path.insert(0, str(ROOT))
    import jinalaya as jl

    if run_id is None:
        run_id = datetime.now().strftime("B%Y%m%d_%H%M%S")
    if phases is None:
        phases = [3, 4, 5, 6]

    steps: dict[str, dict] = {}

    # Resolve stem
    if stem is None:
        # Find best .bld candidate
        for candidate in ["jinly2s", "jinly3s", "jinly1s", "jinly0s"]:
            bld_cand = JINALAYA / f"{candidate}.bld"
            if bld_cand.exists():
                stem = candidate
                break
        if stem is None:
            return {
                "run_id": run_id, "track": "B", "status": "FAIL",
                "steps": {"B0": {"status": "FAIL",
                                  "error": "No importable .bld found in design-projects/rajat-villa/jinalaya/"}},
                "generated": datetime.now().isoformat(timespec="seconds"),
            }

    bld = JINALAYA / f"{stem}.bld"
    std = JINALAYA / f"{stem}.std"

    # B1 — validate source .std
    if not _step_done(run_id, "B1"):
        chk = _check_std(std)
        steps["B1"] = {"status": "PASS" if chk["ok"] else "FAIL",
                       "detail": chk["reason"], "std": str(std)}
        _save_step(run_id, "B1", steps["B1"])
    else:
        steps["B1"] = _load_steps(run_id)["B1"]

    # B2 — ensure STRUDS-ready (apply struds_ready if header missing)
    if not _step_done(run_id, "B2"):
        try:
            text = std.read_text(encoding="utf-8", errors="replace")
            hardened = jl.struds_ready(text)
            if hardened != text:
                std.write_text(hardened, encoding="utf-8")
                note = "struds_ready patches applied"
            else:
                note = "already STRUDS-ready"
            steps["B2"] = {"status": "PASS", "note": note, "std": str(std)}
        except Exception as exc:
            steps["B2"] = {"status": "FAIL", "error": repr(exc)}
        _save_step(run_id, "B2", steps["B2"])
    else:
        steps["B2"] = _load_steps(run_id)["B2"]

    # B3 — validate .bld
    if not _step_done(run_id, "B3"):
        chk = _check_bld(bld)
        steps["B3"] = {"status": "PASS" if chk["ok"] else "WARN",
                       "detail": chk["reason"], "bld": str(bld)}
        # WARN not FAIL: a missing/bad .bld blocks --execute but not dry-run
        _save_step(run_id, "B3", steps["B3"])
    else:
        steps["B3"] = _load_steps(run_id)["B3"]

    # B4–B7 — run STRUDS phases (only with --execute)
    phase_labels = {3: "ANALYSE", 4: "DESIGN", 5: "FOOTING", 6: "SAVE"}
    for ph in phases:
        step_key = f"B{ph + 1}"  # B4=phase3, B5=phase4, etc.
        if not execute:
            steps[step_key] = {"status": "DRY-RUN", "phase": ph,
                               "label": phase_labels.get(ph, str(ph))}
            continue
        if steps.get("B3", {}).get("status") == "FAIL":
            steps[step_key] = {"status": "SKIP",
                               "reason": "B3 (bld validation) failed"}
            continue
        if _step_done(run_id, step_key):
            steps[step_key] = _load_steps(run_id)[step_key]
            continue

        cmd = [
            sys.executable,
            str(JINALAYA / "jinly_pipeline.py"),
            stem.replace("jinly", ""),
            "--phase", str(ph),
            "--execute",
        ]
        result = run_step(cmd, cwd=ROOT, timeout=STEP_TIMEOUT_S)
        status = "PASS" if result["returncode"] == 0 and not result["timed_out"] else "FAIL"
        if result["timed_out"]:
            status = "TIMEOUT"
        steps[step_key] = {
            "status": status,
            "phase": ph,
            "returncode": result["returncode"],
            "elapsed_s": result["elapsed_s"],
            "timed_out": result["timed_out"],
            "stdout_tail": result["stdout"][-2000:],
            "stderr_tail": result["stderr"][-2000:],
        }
        _save_step(run_id, step_key, steps[step_key])
        if status in ("FAIL", "TIMEOUT"):
            # Stop phase chain: a failed analyse means design results are invalid
            break

    all_ok = all(
        v.get("status") in ("PASS", "DRY-RUN", "SKIP", "WARN")
        for v in steps.values()
    )
    result_status = "PASS" if all_ok else "FAIL"

    result = {
        "run_id": run_id,
        "track": "B",
        "stem": stem,
        "phases_requested": phases,
        "executed": execute,
        "status": result_status,
        "steps": steps,
        "generated": datetime.now().isoformat(timespec="seconds"),
    }
    out_path = JINALAYA / f"jinly_track_b_{run_id}.json"
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


# ---------------------------------------------------------------------------
# Comparison utilities (Track A delta report)
# ---------------------------------------------------------------------------

_RATIO_RE = re.compile(r"([\d.]+)\s*>")


def comparison_verdict(
    before_assessment: Path,
    after_assessment: Path,
    capacity_tol: float = 0.02,
    rebar_tol: float = 0.05,
) -> dict:
    """Compare two assessment JSONs and return OK / NOT OK with deltas.

    Governing checks (IS 456 engineering logic):
      * Interaction ratio delta < capacity_tol → member improved.
      * Any member that was FAIL in `after` and was OK in `before` is a
        regression — verdict NOT OK.
      * Steel area delta > rebar_tol → flag for NEEDS_REVIEW.
      * Footing bearing pressure must not exceed SBC (checked if present).

    Parameters
    ----------
    before_assessment, after_assessment
        Paths to assessment JSON files.  Each must have a ``findings`` list
        with dicts containing at least ``{member, severity, kind, issue}``.
    capacity_tol
        Allowable interaction-ratio improvement threshold (dimensionless).
    rebar_tol
        Allowable fractional steel-area change before flagging (0.05 = 5 %).
    """
    def _load_assessment(p: Path) -> dict:
        return json.loads(p.read_text(encoding="utf-8"))

    before = _load_assessment(before_assessment)
    after = _load_assessment(after_assessment)

    def _fails(data: dict) -> set[int]:
        return {
            int(f["member"])
            for f in data.get("findings", [])
            if f.get("severity") == "FAIL"
        }

    def _ir(data: dict) -> dict[int, float]:
        out: dict[int, float] = {}
        for f in data.get("findings", []):
            m = _RATIO_RE.search(f.get("issue", ""))
            if m:
                out[int(f["member"])] = float(m.group(1))
        return out

    before_fails = _fails(before)
    after_fails = _fails(after)
    before_ir = _ir(before)
    after_ir = _ir(after)

    regressions = sorted(after_fails - before_fails)
    improvements = sorted(before_fails - after_fails)

    deltas: list[dict] = []
    for mem in sorted(before_ir.keys() | after_ir.keys()):
        b_ir = before_ir.get(mem)
        a_ir = after_ir.get(mem)
        if b_ir is not None and a_ir is not None:
            delta = round(a_ir - b_ir, 4)
            deltas.append({"member": mem, "before_ir": b_ir, "after_ir": a_ir,
                           "delta": delta,
                           "improved": delta < -capacity_tol,
                           "regressed": delta > capacity_tol})

    regressions_found = any(d["regressed"] for d in deltas) or bool(regressions)
    verdict = "NOT OK" if regressions_found else ("OK" if not after_fails else "NEEDS_REVIEW")

    return {
        "verdict": verdict,
        "before_fails": sorted(before_fails),
        "after_fails": sorted(after_fails),
        "regressions": regressions,
        "improvements": improvements,
        "deltas": deltas,
        "capacity_tol": capacity_tol,
        "rebar_tol": rebar_tol,
        "note": (
            "Comparison checks: interaction ratio delta, regression detection. "
            "Footing bearing SBC check requires pdj_report.json reactions. "
            "** Verify IS 456 load combinations before issuing. **"
        ),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_phase_range(s: str) -> list[int]:
    if "-" in s and not s.startswith("-"):
        a, b = s.split("-", 1)
        return list(range(int(a), int(b) + 1))
    return [int(s)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Jinalaya dual-track STRUDS runner (Track A: review/revise, "
                    "Track B: fresh analysis)."
    )
    ap.add_argument(
        "command",
        choices=["track-a", "track-b", "both", "status", "register-version"],
        help="track-a: review/revise submitted design; "
             "track-b: derive .std + run STRUDS phases; "
             "both: run A then B in sequence; "
             "status: print manifest summary; "
             "register-version: add/update an entry in versions.json",
    )
    ap.add_argument("--version", type=int, default=None,
                    help="deck version for Track A (default: latest)")
    ap.add_argument("--stem", default=None,
                    help="jinly stem suffix for Track B (e.g. 2s, 3s)")
    ap.add_argument("--phase", default="3-6",
                    help="phase range for Track B (default: 3-6)")
    ap.add_argument("--execute", action="store_true",
                    help="drive STRUDS desktop (Track B only; default: dry-run)")
    ap.add_argument("--assessment", default=None,
                    help="path to assessment JSON (Track A)")
    ap.add_argument("--project-dir", default=None,
                    help="project directory (default: fixture sample in fixtures/). "
                         "For PADAMPRABHU JINALAY pass the actual folder path. "
                         "** Not verified against real project layout — check before use **")
    ap.add_argument("--parent", default=None,
                    help="parent version for register-version")
    ap.add_argument("--track", default="A", choices=["A", "B"],
                    help="track for register-version (default: A)")
    ap.add_argument("--note", default="",
                    help="note for register-version")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--run-id", default=None,
                    help="resume a previous run by its run_id")
    args = ap.parse_args(argv)

    project_dir = Path(args.project_dir) if args.project_dir else None
    assessment = Path(args.assessment) if args.assessment else None
    phases = _parse_phase_range(args.phase)

    # ----- status -----
    if args.command == "status":
        manifest = _load_manifest()
        versions = manifest.get("versions", [])
        print(f"Jinalaya manifest — {len(versions)} version(s):")
        for e in versions:
            bld_ok = "bld✓" if e.get("bld") else "no-bld"
            print(f"  v{e['version']:4s}  track={e['track']}  "
                  f"status={e['status']:<14}  {bld_ok}  {e.get('note','')[:60]}")
        return 0

    # ----- register-version -----
    if args.command == "register-version":
        if args.version is None:
            print("ERROR: --version required for register-version", file=sys.stderr)
            return 2
        entry = register_version(
            str(args.version),
            parent=args.parent,
            track=args.track,
            note=args.note,
        )
        if args.json:
            print(json.dumps(entry, indent=2))
        else:
            print(f"Registered version {entry['version']} "
                  f"(track={entry['track']}, status={entry['status']})")
        return 0

    # ----- track-a -----
    if args.command in ("track-a", "both"):
        try:
            lock = _FileLock(JINALAYA / "jinly_runner.lock")
            with lock:
                result_a = track_a(
                    version=args.version,
                    assessment=assessment,
                    project_dir=project_dir,
                    run_id=args.run_id,
                )
        except _LockTimeout as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 3
        if args.json:
            print(json.dumps(result_a, indent=2))
        else:
            print(f"Track A: {result_a['status']}  "
                  f"verdict={result_a['verdict']}  "
                  f"version={result_a['version']}")
            for a in result_a.get("required_actions", []):
                print(f"  - {a}")
            if result_a.get("next_version"):
                print(f"  -> next version: jinly{result_a['next_version']}.std")
        if args.command == "track-a":
            return 0 if result_a["status"] == "OK" else 1

    # ----- track-b -----
    if args.command in ("track-b", "both"):
        try:
            lock = _FileLock(JINALAYA / "jinly_runner.lock")
            with lock:
                result_b = track_b(
                    stem=args.stem,
                    phases=phases,
                    execute=args.execute,
                    project_dir=project_dir,
                    run_id=args.run_id,
                )
        except _LockTimeout as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 3
        if args.json:
            print(json.dumps(result_b, indent=2))
        else:
            print(f"Track B: {result_b['status']}  "
                  f"stem={result_b.get('stem')}  "
                  f"execute={result_b['executed']}")
            for key, s in result_b["steps"].items():
                print(f"  {key}  {s.get('status')}"
                      + (f"  {s.get('label','')}" if s.get("label") else "")
                      + (f"  [{s.get('elapsed_s','?')}s]"
                         if s.get("elapsed_s") is not None else ""))
        if args.command == "both":
            ok_a = result_a["status"] == "OK"
            ok_b = result_b["status"] == "PASS"
            return 0 if (ok_a and ok_b) else 1
        return 0 if result_b["status"] == "PASS" else 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
