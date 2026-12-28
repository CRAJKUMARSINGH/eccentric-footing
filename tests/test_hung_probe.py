"""Proof for Patch 002 P1: IsHungAppWindow probe discriminates alive vs wedged.

Desktop-real but solver-free: a tkinter window whose thread stops pumping is
exactly the IsHungAppWindow condition.  No STRUDS license seat consumed.
"""
from __future__ import annotations

import subprocess
import sys
import textwrap
import time

import pytest

WEDGED = textwrap.dedent("""
    import tkinter as tk, time
    r = tk.Tk(); r.title("wedged-probe"); r.geometry("220x100")
    r.update()
    time.sleep(600)
""")
ALIVE = WEDGED.replace("time.sleep(600)", "r.mainloop()")


def _hwnd_by_title(title):
    import win32gui

    out = []

    def _cb(h, _):
        try:
            if title in win32gui.GetWindowText(h):
                out.append(h)
        except Exception:
            pass
        return True

    win32gui.EnumWindows(_cb, None)
    return out[0] if out else None


@pytest.mark.parametrize("script,expected", [(WEDGED, True), (ALIVE, False)],
                         ids=["wedged", "alive"])
def test_is_hung_discriminates(script, expected):
    if sys.platform != "win32":
        pytest.skip("hung probe is win32-only")
    from struds_dialogs import is_hung

    proc = subprocess.Popen([sys.executable, "-c", script])
    try:
        hwnd = None
        for _ in range(60):                     # up to ~6 s to map the window
            hwnd = _hwnd_by_title("wedged-probe")
            if hwnd:
                break
            time.sleep(0.1)
        if not hwnd:
            pytest.skip("tkinter harness could not map a top-level window in "
                        "this session (no interactive desktop); run on the "
                        "STRUDS desktop to exercise IsHungAppWindow")
        seen = False
        deadline = time.monotonic() + 12        # IsHungAppWindow needs ~5 s idle
        while time.monotonic() < deadline:
            if is_hung(hwnd) is expected:
                seen = True
                break
            time.sleep(0.5)
        assert seen, f"is_hung should be {expected} for the {script[:12].strip()} harness"
    finally:
        proc.kill()
