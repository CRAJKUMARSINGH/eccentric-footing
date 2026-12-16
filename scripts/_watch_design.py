#!/usr/bin/env python3
"""Watch design.exe dialogs and answer them via run_struds_pipeline helpers.

Keeps an orphaned Design All run moving after the phase-4 runner has exited:
clicks OK on Stirrup Detailing notices, answers overwrite / load-combination /
Excel-ODBC prompts, and exits when RAJATD.fds is rewritten or design.exe exits.
"""
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.dirname(_HERE))  # repo root for struds_ui / libs

import win32gui  # noqa: E402
import win32process  # noqa: E402
import pyautogui  # noqa: E402
import struds_ui as s  # noqa: E402

import run_struds_pipeline as p  # noqa: E402

p.win32gui = win32gui
p.win32process = win32process
p.pyautogui = pyautogui
p.s = s

FDS = p.FDS
t0 = os.path.getmtime(FDS) if os.path.exists(FDS) else 0.0
deadline = time.monotonic() + 45 * 60
answered = 0

print(f"[watch] start fds_mtime={t0} pid watch design.exe", flush=True)
while time.monotonic() < deadline:
    pids = p.design_exde_pids() if hasattr(p, "design_exde_pids") else p.design_exe_pids()
    if not pids:
        print("[watch] design.exe gone - exit", flush=True)
        break
    for d, _, _ in s.dialogs():
        try:
            if win32process.GetWindowThreadProcessId(d)[1] in pids and p.answer_design_dialog(d):
                answered += 1
        except Exception:
            pass
    if os.path.exists(FDS) and os.path.getmtime(FDS) > t0:
        print(f"[watch] FDS updated after {answered} answers - exit", flush=True)
        break
    time.sleep(0.5)
else:
    print("[watch] deadline reached", flush=True)
print(f"[watch] done answers={answered}", flush=True)
