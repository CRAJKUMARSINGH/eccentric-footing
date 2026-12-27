"""Hang-reproduction script — runs the pipeline with faulthandler instrumentation,
logging every phase start/end and all dialogs seen.  If a phase shows no progress
for N seconds, dumps diagnostics and raises StallError.  Run from the repo root
with --execute to drive the live desktop.
"""
from __future__ import annotations

import argparse
import faulthandler
import json
import logging
import os
import subprocess
import sys
import threading
import time

# Ensure the repo root is on the path so run_struds_pipeline can be imported
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

_LOG_DIR = os.path.join(_REPO_ROOT, "logs")
os.makedirs(_LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger("repro_hang")


# ---------------------------------------------------------------------------
# StallError
# ---------------------------------------------------------------------------

class StallError(RuntimeError):
    """Raised when a PipelineStage has not received a heartbeat within timeout."""

    def __init__(self, stage: str, elapsed_s: float) -> None:
        super().__init__(
            f"Stage '{stage}' stalled after {elapsed_s:.1f} s with no heartbeat"
        )
        self.stage = stage
        self.elapsed_s = elapsed_s


# ---------------------------------------------------------------------------
# PipelineStage context manager
# ---------------------------------------------------------------------------

class PipelineStage:
    """Context manager that enforces a liveness heartbeat on each pipeline phase.

    Usage::

        with PipelineStage("phase_3", timeout_s=300) as stage:
            for step in long_operation():
                stage.heartbeat(f"processed step {step}")

    If ``heartbeat()`` is not called within ``timeout_s`` seconds the watchdog
    thread records a stall JSON file in ``logs/`` and raises ``StallError``
    inside the context body (via re-raising in ``__exit__``).
    """

    def __init__(
        self,
        name: str,
        timeout_s: float = 300.0,
        logger: logging.Logger | None = None,
    ) -> None:
        self.name = name
        self.timeout_s = timeout_s
        self._logger = logger or logging.getLogger("repro_hang.stage")
        self._start_time: float = 0.0
        self._last_beat: float = 0.0
        self._stall_error: StallError | None = None
        self._done = threading.Event()
        self._watchdog: threading.Thread | None = None

    # ------------------------------------------------------------------
    # Heartbeat
    # ------------------------------------------------------------------

    def heartbeat(self, note: str = "") -> None:
        """Signal that the stage is still alive.  Call regularly from inside
        the stage body to prevent the watchdog from declaring a stall."""
        self._last_beat = time.monotonic()
        if note:
            self._logger.info("[%s] heartbeat: %s", self.name, note)

    # ------------------------------------------------------------------
    # Watchdog thread
    # ------------------------------------------------------------------

    def _watchdog_fn(self) -> None:
        while not self._done.wait(timeout=0.25):
            elapsed = time.monotonic() - self._last_beat
            if elapsed >= self.timeout_s:
                total_elapsed = time.monotonic() - self._start_time
                self._logger.error(
                    "[%s] STALL DETECTED — no heartbeat for %.1f s (total %.1f s)",
                    self.name,
                    elapsed,
                    total_elapsed,
                )
                err = StallError(self.name, total_elapsed)
                self._stall_error = err
                self._write_stall_record(total_elapsed, elapsed)
                # Signal the done event so the watchdog exits; the error will
                # be raised in __exit__ when the context body next yields.
                self._done.set()
                return

    def _write_stall_record(self, total_s: float, since_beat_s: float) -> None:
        ts = time.strftime("%Y%m%dT%H%M%S")
        path = os.path.join(_LOG_DIR, f"stall_{self.name}_{ts}.json")
        record = {
            "stage": self.name,
            "total_elapsed_s": round(total_s, 2),
            "seconds_since_last_heartbeat": round(since_beat_s, 2),
            "timeout_s": self.timeout_s,
            "timestamp": ts,
        }
        try:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(record, fh, indent=2)
            self._logger.info("[%s] stall record written to %s", self.name, path)
        except OSError as exc:
            self._logger.warning(
                "[%s] could not write stall record: %s", self.name, exc
            )

    # ------------------------------------------------------------------
    # Context manager
    # ------------------------------------------------------------------

    def __enter__(self) -> "PipelineStage":
        self._start_time = time.monotonic()
        self._last_beat = self._start_time
        self._done.clear()
        self._stall_error = None
        self._watchdog = threading.Thread(
            target=self._watchdog_fn, daemon=True, name=f"watchdog-{self.name}"
        )
        self._watchdog.start()
        self._logger.info("[%s] started", self.name)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        self._done.set()
        if self._watchdog is not None:
            self._watchdog.join(timeout=2.0)

        elapsed = time.monotonic() - self._start_time
        if exc_type is None and self._stall_error is not None:
            # Body completed but watchdog detected stall (edge case: body
            # finished at the same instant as timeout); raise the stall error.
            self._logger.info("[%s] finished in %.2f s", self.name, elapsed)
            raise self._stall_error

        if exc_type is not None:
            self._logger.error(
                "[%s] failed after %.2f s: %s", self.name, elapsed, exc_val
            )
            return False  # propagate

        self._logger.info("[%s] finished in %.2f s", self.name, elapsed)
        return False


# ---------------------------------------------------------------------------
# Phase runner
# ---------------------------------------------------------------------------

def _run_phase(
    phase_n: int,
    args: argparse.Namespace,
) -> dict:
    """Run a single pipeline phase and return a summary dict."""
    t0 = time.monotonic()
    cmd = [sys.executable, "run_struds_pipeline.py", "--phase", str(phase_n)]
    if args.execute:
        cmd.append("--execute")
    if hasattr(args, "building") and args.building:
        cmd += ["--building", args.building]
    if hasattr(args, "version") and args.version:
        cmd += ["--version", str(args.version)]
    if hasattr(args, "project") and args.project:
        cmd += ["--project", args.project]

    summary = {
        "phase": phase_n,
        "status": "UNKNOWN",
        "elapsed_s": 0.0,
        "returncode": None,
        "stdout_tail": "",
        "stderr_tail": "",
    }

    stage_timeout = getattr(args, "timeout", 300)
    with PipelineStage(f"phase_{phase_n}", timeout_s=float(stage_timeout)) as stage:
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=_REPO_ROOT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            # Poll and emit heartbeats so the watchdog sees progress
            stdout_chunks: list[str] = []
            stderr_chunks: list[str] = []

            while True:
                try:
                    out, err = proc.communicate(timeout=5.0)
                    stdout_chunks.append(out)
                    stderr_chunks.append(err)
                    stage.heartbeat(f"phase {phase_n} communicate() returned")
                    break
                except subprocess.TimeoutExpired:
                    stage.heartbeat(f"phase {phase_n} still running")
                    # Check if watchdog has flagged a stall
                    if stage._stall_error is not None:
                        proc.kill()
                        raise stage._stall_error

            stdout = "".join(stdout_chunks)
            stderr = "".join(stderr_chunks)
            elapsed = time.monotonic() - t0
            rc = proc.returncode

            summary["returncode"] = rc
            summary["status"] = "OK" if rc == 0 else "FAIL"
            summary["elapsed_s"] = round(elapsed, 2)
            summary["stdout_tail"] = stdout[-500:]
            summary["stderr_tail"] = stderr[-500:]

        except StallError as exc:
            elapsed = time.monotonic() - t0
            summary["status"] = "STALL"
            summary["elapsed_s"] = round(elapsed, 2)
            summary["stderr_tail"] = str(exc)
            raise

        except subprocess.CalledProcessError as exc:
            elapsed = time.monotonic() - t0
            summary["status"] = "FAIL"
            summary["elapsed_s"] = round(elapsed, 2)
            summary["returncode"] = exc.returncode

    return summary


# ---------------------------------------------------------------------------
# Session-lock pre-check (AFR OPEN-02)
# ---------------------------------------------------------------------------

# Exit code when the STRUDWIN session is already locked by another driver;
# mirrors run_struds_pipeline's EXIT_PREFLIGHT_FAIL (nothing was executed).
EXIT_SESSION_LOCKED = 11


def active_session_holder(lock_path: str | None = None) -> dict | None:
    """Return the live holder of the STRUDWIN session lock, or ``None``.

    Non-destructive: this only reads and staleness-checks
    ``struds_session.lock``; it never writes the lock.  ``repro_hang`` spawns
    ``run_struds_pipeline.py``, which acquires the lock itself, so holding it
    here would deadlock the child.  A stale lock (dead PID or older than the
    stale window) is treated as free.
    """
    try:
        from struds_session import SessionLock
    except Exception:  # struds_session unavailable — cannot check the lock
        return None
    lock = SessionLock(path=lock_path) if lock_path else SessionLock()
    info = lock.read()
    if info is None or lock.is_stale(info):
        return None
    return info


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Hang-reproduction harness for the STRUDS pipeline.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--phase",
        default="0-6",
        metavar="N|N-M",
        help="Phase number or range to run (default: 0-6)",
    )
    parser.add_argument(
        "--building",
        default="RAJAT",
        metavar="NAME",
        help="STRUDS building name (default: RAJAT)",
    )
    parser.add_argument(
        "--version",
        default="",
        metavar="V",
        help="STRUDS revision version suffix (e.g. '0' for jinly0)",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Drive the live STRUDS desktop (default: dry-run preflight only)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=300.0,
        metavar="N",
        help="Stall timeout in seconds per phase (default: 300)",
    )
    parser.add_argument(
        "--project",
        default=None,
        metavar="DIR",
        help="Override project directory",
    )

    args = parser.parse_args()

    # Install faulthandler dump when actually driving the desktop
    if args.execute:
        # Fail fast if another driver already holds the STRUDWIN session: the
        # per-phase children below acquire the lock themselves and would
        # otherwise block forever waiting for it, surfacing as a stall instead
        # of a clear message (AFR OPEN-02).
        holder = active_session_holder()
        if holder is not None:
            print(
                f"STRUDWIN session is locked by pid={holder.get('pid')} "
                f"owner={holder.get('owner')!r}; wait, or release with "
                f"`python struds_session.py release --force`",
                file=sys.stderr,
            )
            raise SystemExit(EXIT_SESSION_LOCKED)
        faulthandler.dump_traceback_later(30, exit=True)
        logger.info("faulthandler dump_traceback_later(30s) armed")

    # Parse phase range
    phase_spec = args.phase.strip()
    if "-" in phase_spec:
        parts = phase_spec.split("-", 1)
        try:
            phase_start = int(parts[0])
            phase_end = int(parts[1])
        except ValueError:
            parser.error(f"Invalid --phase range: {args.phase}")
    else:
        try:
            phase_start = phase_end = int(phase_spec)
        except ValueError:
            parser.error(f"Invalid --phase value: {args.phase}")

    phases = list(range(phase_start, phase_end + 1))
    logger.info(
        "Hang-repro harness: phases %s, execute=%s, timeout=%.0fs",
        phases, args.execute, args.timeout,
    )

    all_summaries: list[dict] = []
    for n in phases:
        logger.info("--- Phase %d ---", n)
        try:
            summary = _run_phase(n, args)
        except StallError as exc:
            summary = {
                "phase": n,
                "status": "STALL",
                "elapsed_s": exc.elapsed_s,
                "returncode": None,
                "stdout_tail": "",
                "stderr_tail": str(exc),
            }
            logger.error("Phase %d stalled: %s", n, exc)
        except Exception as exc:  # noqa: BLE001
            summary = {
                "phase": n,
                "status": "ERROR",
                "elapsed_s": 0.0,
                "returncode": None,
                "stdout_tail": "",
                "stderr_tail": str(exc),
            }
            logger.error("Phase %d error: %s", n, exc)

        all_summaries.append(summary)
        if summary["status"] in ("STALL", "ERROR", "FAIL"):
            logger.warning("Phase %d did not complete cleanly; stopping.", n)
            break

    # Write summary JSON
    ts = time.strftime("%Y%m%dT%H%M%S")
    report_path = os.path.join(
        _REPO_ROOT, "docs", f"HANG_REPORT_live_{ts}.json"
    )
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as fh:
        json.dump({"phases": all_summaries, "generated": ts}, fh, indent=2)
    logger.info("Summary written to %s", report_path)

    # Print summary table
    print("\n" + "=" * 60)
    print(f"{'Phase':>6}  {'Status':<10}  {'Elapsed (s)':>11}  {'RC':>4}")
    print("-" * 60)
    for s in all_summaries:
        rc_str = str(s["returncode"]) if s["returncode"] is not None else "—"
        print(
            f"{s['phase']:>6}  {s['status']:<10}  "
            f"{s['elapsed_s']:>11.2f}  {rc_str:>4}"
        )
    print("=" * 60)
    print(f"Report: {report_path}")


if __name__ == "__main__":
    main()
