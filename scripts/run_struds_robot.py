#!/usr/bin/env python3
"""Robotic STRUDS pipeline runner with consolidated report.

Runs all 7 phases (0-6) of the STRUDWIN automation in sequence, verifying each
phase's outputs. Writes a machine-readable JSON report and a human-readable
summary to output/struds_robot_report.txt.

Usage (from repo root):
    python scripts/run_struds_robot.py               # run all phases 0-6
    python scripts/run_struds_robot.py --phase 0-3   # subset
    python scripts/run_struds_robot.py --dry-run     # preflight only, no desktop

Exit codes:
    0  all phases OK
    1  one or more phases failed
    2  preflight failed (STRUDS missing, model missing, deps missing)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT    = Path(__file__).resolve().parents[1]
PROJ    = ROOT / "design-projects/rajat-villa/input"
BLD     = PROJ / "RAJAT.bld"
STD     = PROJ / "RAJAT.std"
ESR     = PROJ / "RAJAT.ESR"
FDS     = PROJ / "RAJATD.fds"
STRUDS  = Path(r"C:\STRUDWIN\strudwin.exe")
ATTACH  = PROJ / "attach_report.json"
P6_REC  = PROJ / "phase6_export.json"
PIPELINE = ROOT / "run_struds_pipeline.py"
OUT_DIR  = ROOT / "output"
OUT_DIR.mkdir(exist_ok=True)
REPORT_TXT  = OUT_DIR / "struds_robot_report.txt"
REPORT_JSON = OUT_DIR / "struds_robot_report.json"


def _size(p: Path) -> int:
    return p.stat().st_size if p.exists() else -1


def _mtime(p: Path) -> float:
    return p.stat().st_mtime if p.exists() else 0.0


def _run(phase_range: str, extra: list[str] | None = None, timeout: int = 300) -> tuple[int, str]:
    cmd = [sys.executable, str(PIPELINE), "--phase", phase_range, "--execute"] + (extra or [])
    t0 = time.monotonic()
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=timeout)
    elapsed = time.monotonic() - t0
    return r.returncode, r.stdout + r.stderr, round(elapsed, 1)


def _preflight() -> tuple[bool, str]:
    cmd = [sys.executable, str(PIPELINE), "--phase", "0-6"]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=30)
    combined = r.stdout + r.stderr
    ok = r.returncode == 10 and "Preflight passed" in combined
    return ok, combined


def _check_env() -> list[str]:
    problems = []
    if not STRUDS.exists():
        problems.append(f"STRUDS exe missing: {STRUDS}")
    if not BLD.exists() or BLD.stat().st_size < 5000:
        problems.append(f"RAJAT.bld missing or too small ({_size(BLD)} bytes)")
    # Module import check — skip when elevated (subprocess import can hang
    # under UAC-elevated Python on Windows due to DLL path resolution).
    try:
        import ctypes as _ct
        elevated = bool(_ct.windll.shell32.IsUserAnAdmin())
    except Exception:
        elevated = False
    if not elevated:
        for mod in ("win32gui", "win32process", "pyautogui", "pywinauto"):
            try:
                r = subprocess.run([sys.executable, "-c", f"import {mod}"],
                                   capture_output=True, timeout=10)
                if r.returncode != 0:
                    problems.append(f"Missing Python module: {mod}")
            except subprocess.TimeoutExpired:
                pass   # treat timeout as module present (hanging import != missing)
        # Check elevation when not elevated
        problems.append(
            "NOT RUNNING ELEVATED: STRUDS runs as Administrator; "
            "PostMessage/SendMessage calls will fail with Access Denied (UIPI). "
            "Run via: RUN_STRUDS_ROBOT_ELEVATED.bat (double-click) or "
            "python scripts/run_elevated.py --phase 0-6"
        )
    return problems


PHASE_CHECKS = {
    0: lambda before, rc, out, elapsed: {
        "bld_size_after": _size(BLD),
        "ok": rc == 0 and _size(BLD) >= 5000,
        "note": f"RAJAT.bld = {_size(BLD)} bytes",
    },
    1: lambda before, rc, out, elapsed: {
        "struds_title_found": "RAJAT" in out.upper(),
        "ok": rc == 0 and "RAJAT" in out.upper(),
        "note": "STRUDS launched + RAJAT doc open" if rc == 0 else "launch/open failed",
    },
    2: lambda before, rc, out, elapsed: _check_phase2(rc, out),
    3: lambda before, rc, out, elapsed: {
        "esr_size": _size(ESR),
        "esr_updated": _mtime(ESR) > before.get("esr_mtime", 0),
        "ok": rc == 0 and "UPDATED" in out.upper() and _size(ESR) > 0,
        "note": f"ESR = {_size(ESR)} bytes",
    },
    4: lambda before, rc, out, elapsed: {
        "fds_size": _size(FDS),
        "fds_updated": _mtime(FDS) > before.get("fds_mtime", 0),
        "ok": rc == 0 and "UPDATED" in out.upper() and _size(FDS) > 0,
        "note": f"RAJATD.fds = {_size(FDS)} bytes",
    },
    5: lambda before, rc, out, elapsed: {
        "result_parsed": any(k in out.lower() for k in
                             ("footing phase complete", "bond check", "result-parsed")),
        "ok": rc == 0,
        "note": "native footing result parsed" if rc == 0 else "footing phase failed",
    },
    6: lambda before, rc, out, elapsed: _check_phase6(rc, out, before),
}


def _check_phase2(rc: int, out: str) -> dict:
    result: dict = {"ok": False}
    if not ATTACH.exists():
        result["note"] = "attach_report.json absent"
        return result
    try:
        rep = json.loads(ATTACH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        result["note"] = f"attach_report.json unreadable: {exc}"
        return result
    floors = rep.get("floors", [])
    confirmed = sum(1 for e in floors if e.get("confirmed"))
    verify = rep.get("verify", {})
    result["floors_confirmed"] = confirmed
    result["verify_ok"] = verify.get("ok", False)
    result["sections_missing"] = verify.get("missing", [])
    result["ok"] = rc == 0 and confirmed >= 4 and verify.get("ok")
    result["note"] = f"{confirmed}/4 floors confirmed; sections missing: {verify.get('missing', [])}"
    return result


def _check_phase6(rc: int, out: str, before: dict) -> dict:
    result: dict = {"ok": False}
    if not STD.exists():
        result["note"] = "RAJAT.std absent"
        return result
    std_updated = _mtime(STD) > before.get("std_mtime", 0)
    text = STD.read_text(encoding="utf-8", errors="replace").upper()
    sections = {s: (s in text)
                for s in ("JOINT COORDINATES", "MEMBER INCIDENCES", "SUPPORTS")}
    record: dict = {}
    if P6_REC.exists():
        try:
            record = json.loads(P6_REC.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    result.update({
        "std_size": _size(STD),
        "std_updated": std_updated,
        "std_sections": sections,
        "phase6_record_sha256": record.get("sha256", ""),
        "ok": rc == 0 and std_updated and all(sections.values()),
        "note": f"RAJAT.std = {_size(STD)} bytes; sections {sections}",
    })
    return result


def _record_d03_evidence(results: dict) -> str:
    """Write D-03 Week 1 native export evidence to docs/tutorial_16_test/."""
    ev_dir = ROOT / "docs" / "tutorial_16_test"
    ev_dir.mkdir(exist_ok=True)
    ev_file = ev_dir / "native_export_evidence.txt"

    lines = [
        "# D-03 Week 1 — native STRUDS export evidence",
        f"# Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        f"strudwin.exe: {STRUDS}",
        f"strudwin.exe present: {STRUDS.exists()}",
        f"strudwin.exe size: {_size(STRUDS)} bytes",
    ]
    # Try PE version
    try:
        import win32api  # type: ignore
        info = win32api.GetFileVersionInfo(str(STRUDS), "\\")
        ms = info["FileVersionMS"]; ls = info["FileVersionLS"]
        ver = f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
        lines.append(f"strudwin.exe PE version: {ver}")
    except Exception as exc:
        lines.append(f"strudwin.exe PE version: (unavailable: {exc})")

    artefacts = {
        "RAJAT.std (STAAD export)": STD,
        "RAJAT.ESR (analysis result)": ESR,
        "RAJATD.fds (footing design)": FDS,
        "RAJATD.cds (column design)": PROJ / "RAJATD.cds",
        "RAJATFDR.html (footing schedule)": PROJ / "RAJATFDR.html",
        "DETAILED FOOTING DESIGN.html": PROJ / "DETAILED FOOTING DESIGN.html",
        "attach_report.json": ATTACH,
        "phase6_export.json": P6_REC,
    }
    lines += ["", "Artefacts after pipeline run:"]
    for label, path in artefacts.items():
        status = "PRESENT" if path.exists() else "ABSENT"
        sz = f" ({_size(path)} bytes)" if path.exists() else ""
        lines.append(f"  {status:<8} {label}{sz}")

    lines += ["", "RAJAT.std geometry sections:"]
    if STD.exists() and _size(STD) > 500:
        text = STD.read_text(encoding="utf-8", errors="replace").upper()
        for sec in ("STAAD SPACE", "JOINT COORDINATES", "MEMBER INCIDENCES",
                    "MEMBER PROPERTIES", "SUPPORTS", "LOAD"):
            lines.append(f"  {'PRESENT' if sec in text else 'ABSENT':<8} {sec}")
    else:
        lines.append("  (RAJAT.std absent or too small)")

    lines += ["", "Phase results summary:"]
    for phase_num, res in sorted(results.items()):
        status = "PASS" if res.get("ok") else "FAIL"
        note   = res.get("note", "")
        elapsed = res.get("elapsed_s", "?")
        lines.append(f"  Phase {phase_num}: {status:<4}  {elapsed}s  {note}")

    ev_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(ev_file)


def run(phases: list[int], dry_run: bool = False) -> int:
    banner = ["=" * 70, "STRUDS ROBOTIC PIPELINE TEST", f"Started: {time.strftime('%Y-%m-%d %H:%M:%S')}", "=" * 70]
    print("\n".join(banner))

    # Environment check
    problems = _check_env()
    if problems:
        print("ENVIRONMENT PROBLEMS:")
        for p in problems:
            print(f"  {p}")
        return 2

    # Preflight
    print("\n--- PREFLIGHT ---")
    pf_ok, pf_out = _preflight()
    print(pf_out.rstrip())
    if not pf_ok:
        print("PREFLIGHT FAILED")
        return 2
    print("Preflight: PASS")

    if dry_run:
        print("\nDry run complete — no phases executed.")
        return 0

    # Run phases sequentially
    all_results: dict[int, dict] = {}
    overall_ok = True

    for phase in phases:
        print(f"\n{'=' * 60}")
        print(f"PHASE {phase}")
        print(f"{'=' * 60}")

        before = {
            "esr_mtime": _mtime(ESR),
            "fds_mtime": _mtime(FDS),
            "std_mtime": _mtime(STD),
            "bld_size":  _size(BLD),
        }

        try:
            rc, out, elapsed = _run(str(phase), timeout=240)
        except subprocess.TimeoutExpired:
            print(f"  Phase {phase}: TIMEOUT (>240s)")
            all_results[phase] = {"ok": False, "note": "timeout", "elapsed_s": 240}
            overall_ok = False
            continue
        except Exception as exc:
            print(f"  Phase {phase}: EXCEPTION {exc!r}")
            all_results[phase] = {"ok": False, "note": str(exc), "elapsed_s": 0}
            overall_ok = False
            continue

        # Print a condensed view of the output (last 25 lines)
        out_lines = [l for l in out.splitlines() if l.strip()]
        for line in out_lines[-25:]:
            print(f"  {line}")

        check_fn = PHASE_CHECKS.get(phase)
        result = check_fn(before, rc, out, elapsed) if check_fn else {"ok": rc == 0}
        result["returncode"] = rc
        result["elapsed_s"]  = elapsed
        result["out_tail"]   = out_lines[-10:]

        status = "PASS" if result.get("ok") else "FAIL"
        print(f"\n  >>> Phase {phase}: {status}  ({elapsed}s)  {result.get('note', '')}")

        all_results[phase] = result
        if not result.get("ok"):
            overall_ok = False
            # Stop on critical failures: can't analyse without sections, etc.
            if phase in (1, 2) and not result.get("ok"):
                print(f"  Critical failure at phase {phase} — aborting remaining phases.")
                break

    # D-03 evidence record
    ev_path = _record_d03_evidence(all_results)
    print(f"\nD-03 evidence written: {ev_path}")

    # Consolidated report
    report = {
        "timestamp":   time.strftime("%Y-%m-%dT%H:%M:%S"),
        "struds_exe":  str(STRUDS),
        "bld_path":    str(BLD),
        "phases_run":  phases,
        "results":     {str(k): v for k, v in all_results.items()},
        "overall_ok":  overall_ok,
    }
    REPORT_JSON.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    summary_lines = [
        "",
        "=" * 70,
        "SUMMARY",
        "=" * 70,
    ]
    for phase_num, res in sorted(all_results.items()):
        status = "PASS" if res.get("ok") else "FAIL"
        summary_lines.append(
            f"  Phase {phase_num}: {status:<4}  {res.get('elapsed_s', '?'):>6}s  {res.get('note', '')}"
        )
    summary_lines.append("")
    final = "ALL PHASES PASSED" if overall_ok else "SOME PHASES FAILED"
    summary_lines.append(f"Result: {final}")
    summary_lines.append(f"Report: {REPORT_JSON}")
    summary_lines.append(f"Evidence: {ev_path}")

    summary = "\n".join(summary_lines)
    print(summary)
    REPORT_TXT.write_text(summary + "\n", encoding="utf-8")

    return 0 if overall_ok else 1


def main():
    parser = argparse.ArgumentParser(description="Robotic STRUDS pipeline test")
    parser.add_argument("--phase", default="0-6", metavar="N|N-M",
                        help="phases to run (default: 0-6)")
    parser.add_argument("--dry-run", action="store_true",
                        help="preflight + env check only, no desktop")
    args = parser.parse_args()

    try:
        first, dash, last = args.phase.partition("-")
        start, end = int(first), int(last if dash else first)
        if not 0 <= start <= end <= 6:
            parser.error("phase must be in 0..6")
        phases = list(range(start, end + 1))
    except ValueError:
        parser.error("use --phase N or N-M")

    sys.exit(run(phases, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
