#!/usr/bin/env python3
"""Launch run_struds_robot.py with elevated privileges via ShellExecuteEx runas.

If already elevated, runs the robot directly.
If not elevated, re-launches this script (or the robot) under UAC elevation.

Usage:
    python scripts/run_elevated.py [--phase N-M] [--dry-run]
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def is_elevated() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevate_and_run(args: list[str]) -> None:
    """Re-launch this script elevated via ShellExecuteEx runas."""
    import win32api
    import win32con
    import win32event
    import win32process
    import pywintypes

    script = str(ROOT / "scripts" / "run_struds_robot.py")
    # Pass through all args
    params = " ".join(f'"{a}"' for a in args)
    python_exe = sys.executable

    print(f"Requesting elevation to run: {python_exe} {script} {params}")
    print("A UAC prompt will appear. Click Yes to allow.")

    try:
        result = ctypes.windll.shell32.ShellExecuteW(
            None,           # hwnd
            "runas",        # verb
            python_exe,     # file
            f'"{script}" {params}',  # parameters
            str(ROOT),      # working directory
            1,              # nShowCmd (SW_SHOWNORMAL)
        )
        if result <= 32:
            print(f"ShellExecute failed with code {result}")
            sys.exit(1)
        print("Elevated process launched. Watch the console window that opens.")
        print("Results will be written to output/struds_robot_report.json")
    except Exception as exc:
        print(f"Could not elevate: {exc}")
        sys.exit(1)


def run_direct(args: list[str]) -> int:
    """Already elevated — run the robot directly."""
    script = str(ROOT / "scripts" / "run_struds_robot.py")
    cmd = [sys.executable, script] + args
    print(f"Running elevated: {' '.join(cmd)}")
    r = subprocess.run(cmd, cwd=ROOT)
    return r.returncode


def main():
    # Pass through all arguments to run_struds_robot.py
    args = sys.argv[1:]

    if is_elevated():
        print("Already elevated.")
        sys.exit(run_direct(args))
    else:
        print("Not elevated — requesting UAC elevation...")
        elevate_and_run(args)
        sys.exit(0)


if __name__ == "__main__":
    main()
