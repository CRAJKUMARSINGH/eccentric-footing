#!/usr/bin/env python3
"""Platform and dependency preflight for the STRUDS automation chain.

One place that answers "can this machine run a live phase?". Used by the
pipeline before --execute and by agents before they attempt anything, so the
answer is a single actionable message instead of a stack trace.
"""
from __future__ import annotations

import argparse
import ctypes
import importlib.util
import json
import os
import platform
import shutil
import sys
from pathlib import Path

WINDOWS_MODULES = ("win32gui", "win32con", "win32process", "pyautogui", "pywinauto")
STRUDS_EXE = "strudwin.exe"
DEFAULT_INSTALL_PATHS = (
    Path(r"C:\STRUDWIN\strudwin.exe"),
    Path(r"C:\Program Files (x86)\STRUDWIN\strudwin.exe"),
    Path(r"C:\Program Files\STRUDWIN\strudwin.exe"),
)


def missing_modules() -> list[str]:
    return [m for m in WINDOWS_MODULES if importlib.util.find_spec(m) is None]


def find_struds_exe() -> str | None:
    """Locate strudwin.exe via STRUDS_EXE, PATH, or standard install dirs."""
    env = os.environ.get("STRUDS_EXE")
    if env:
        return env if Path(env).is_file() else None
    found = shutil.which(STRUDS_EXE)
    if found:
        return found
    if platform.system() == "Windows":
        for candidate in DEFAULT_INSTALL_PATHS:
            if candidate.is_file():
                return str(candidate)
    return None


def is_elevated() -> bool | None:
    """Return True/False on Windows for Administrator/High integrity, else None."""
    if platform.system() != "Windows":
        return None
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return None


def report() -> dict:
    """Machine-readable readiness report. Never raises."""
    missing = missing_modules()
    is_windows = platform.system() == "Windows"
    exe = find_struds_exe()
    elevated = is_elevated()
    live_ready = is_windows and not missing and bool(exe)
    reasons = []
    if not is_windows:
        reasons.append(f"platform is {platform.system()}, not Windows")
    if missing:
        reasons.append("missing modules: " + ", ".join(missing))
    if not exe:
        reasons.append(f"{STRUDS_EXE} not found (set STRUDS_EXE or add to PATH)")
    if is_windows and exe and elevated is False:
        reasons.append("shell is not elevated (UIPI may block High-integrity design.exe)")
    return {
        "platform": platform.system(),
        "python": platform.python_version(),
        "missing_modules": missing,
        "struds_exe": exe,
        "elevated": elevated,
        "dry_run_ok": True,
        "live_ready": live_ready,
        "blocking_reasons": reasons,
    }


def require_live() -> dict:
    """Return the report, or exit 2 with the actionable reason."""
    data = report()
    if data["live_ready"]:
        return data
    print(
        "live STRUDS phase requires Windows + STRUDS 2009 (strudwin.exe) + "
        "pywin32/pywinauto/pyautogui.\n  blocked by: "
        + "; ".join(data["blocking_reasons"])
        + "\n  dry-run mode works on any platform. See AGENTS.md quickstart.",
        file=sys.stderr,
    )
    raise SystemExit(2)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--require-live", action="store_true",
                    help="exit 2 when this machine cannot run a live phase")
    args = ap.parse_args(argv)
    if args.require_live:
        require_live()
    data = report()
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print(f"platform        : {data['platform']}")
        print(f"live-ready      : {data['live_ready']}")
        print(f"strudwin.exe    : {data['struds_exe'] or 'not found'}")
        print(f"elevated        : {data['elevated']}")
        print(f"missing modules : {', '.join(data['missing_modules']) or 'none'}")
        for reason in data["blocking_reasons"]:
            print(f"  blocked: {reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
