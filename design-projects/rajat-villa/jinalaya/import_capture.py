"""Attach to a RUNNING strudwin.exe and capture the STAAD import error dialog.

Reuses the dialog-driving bits of import_jinly.py but targets an existing
pid and dumps every dialog's static text + listbox rows so we can see the
exact 'input file has errors' content.

Usage: python design-projects/rajat-villa/jinalaya/import_capture.py [pid] [std_path]
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ctypes
import win32gui
import win32process
from import_jinly import (BM_CLICK, WM_COMMAND, LB_GETCOUNT, LB_GETTEXT,
                          find, kids, lt, sel, STD)


def corr_lists(dh):
    m = {}
    for c, i, cl, t in kids(dh):
        if cl == "ListBox":
            m[i] = c
    return m.get(1246), m.get(2216), m.get(1248)


def allwins(pid):
    out = []
    def cb(h, _):
        try:
            _, p = win32process.GetWindowThreadProcessId(h)
            if p == pid and win32gui.IsWindowVisible(h):
                out.append((h, win32gui.GetClassName(h),
                            win32gui.GetWindowText(h)[:70]))
        except Exception:
            pass
    win32gui.EnumWindows(cb, None)
    return out


def dump_dialog(h, tag=""):
    print(f"--- DLG {hex(h)} {tag} '{win32gui.GetWindowText(h)}' ---")
    for c, i, cl, t in kids(h):
        if t:
            print(f"   [{i}] {cl}: {t[:160]}")
        elif cl == "ListBox":
            n = win32gui.SendMessage(c, LB_GETCOUNT, 0, 0)
            print(f"   [{i}] ListBox count={n}")
            for j in range(min(n, 60)):
                tt = lt(c, j)
                if tt:
                    print(f"      {j}: {tt[:150]}")


def main():
    pid = int(sys.argv[1]) if len(sys.argv) > 1 else None
    std = sys.argv[2] if len(sys.argv) > 2 else STD
    if pid is None:
        # pick the strudwin pid whose main window exists
        cands = []
        def cb(h, _):
            try:
                _, p = win32process.GetWindowThreadProcessId(h)
                if "STRUDS 2009" in win32gui.GetWindowText(h):
                    cands.append(p)
            except Exception:
                pass
        win32gui.EnumWindows(cb, None)
        pid = cands[-1]
    print("PID", pid, flush=True)

    # find main window
    main_h = None
    def cbm(h, _):
        nonlocal main_h
        try:
            _, p = win32process.GetWindowThreadProcessId(h)
            if p == pid and "STRUDS 2009" in win32gui.GetWindowText(h):
                main_h = h
        except Exception:
            pass
    win32gui.EnumWindows(cbm, None)
    print("main", hex(main_h or 0), flush=True)
    if not main_h:
        return

    win32gui.PostMessage(main_h, WM_COMMAND, 40365, 0)
    print("IMPORT posted", flush=True)

    deadline = time.time() + 300
    stage = 0
    dumped = set()
    while time.time() < deadline:
        wins = allwins(pid)
        for h, cl, t in wins:
            key = (h, t)
            if key not in dumped:
                dumped.add(key)
                print("WIN", hex(h), cl, repr(t), flush=True)
            # dump full contents of anything that looks like an error/info
            tl = t.lower()
            if any(k in tl for k in ("error", "import", "staad", "struds 2009 (")) \
               and cl == "#32770":
                dump_dialog(h, t)
            # asserts
            if "Debug" in t or "Assertion" in t or "Visual C++" in t:
                dump_dialog(h, "ASSERT?")
                for cid in (5, 2, 1, 1000):
                    b = find(h, cid)
                    if b:
                        win32gui.PostMessage(b, BM_CLICK, 0, 0)
                        print("ASSERT->", cid, flush=True)
                        break
            # proceed prompt
            kt = [x[3] for x in kids(h)]
            if any("Proceed" in x for x in kt):
                b = find(h, 6)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
                    print("PROCEED YES", flush=True)
            # generic Struds info dialog -> OK
            if t.startswith("Struds") and "Correlate" not in t \
               and "File Open" not in t:
                b = find(h, 2) or find(h, 1)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
                    print("INFO ok", flush=True)
            # file open dialog
            if "File Open" in t and stage == 0:
                from pywinauto import Desktop
                w = Desktop(backend="win32").window(handle=h)
                for cid in (1152, 5572, 5011):
                    try:
                        w.child_window(control_id=cid).set_edit_text(std)
                        break
                    except Exception:
                        pass
                try:
                    w.child_window(control_id=1, class_name="Button").click()
                except Exception:
                    r = [c for c, i, cl2, t2 in kids(h)
                         if i == 1 and cl2 == "Button"]
                    if r:
                        win32gui.PostMessage(r[0], BM_CLICK, 0, 0)
                print("STD submitted", std, flush=True)
                stage = 1
            # correlate
            if "Correlate" in t:
                for _ in range(6):
                    av, im, se = corr_lists(h)
                    if not av or not im or not se:
                        break
                    na = win32gui.SendMessage(av, LB_GETCOUNT, 0, 0)
                    if na == 0:
                        break
                    at = lt(av, 0)
                    ni = None
                    for j in range(win32gui.SendMessage(im, LB_GETCOUNT, 0, 0)):
                        it = lt(im, j)
                        if ("DEAD" in at and it == "DL") or \
                           ("LIVE" in at and it == "LL"):
                            ni = j
                            break
                    if ni is None:
                        break
                    sel(av, 0)
                    sel(im, ni)
                    time.sleep(0.3)
                    b = find(h, 205)
                    if b:
                        win32gui.PostMessage(b, BM_CLICK, 0, 0)
                        time.sleep(0.7)
                    print("mapped", at[:35], flush=True)
                b = find(h, 1)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
                    print("CORR OK", flush=True)
        # alive?
        alive = any(p == pid for p, _ in
                    [win32process.GetWindowThreadProcessId(h)
                     for h, _, _ in []])  # placeholder
        alive = False
        def cb3(h, _):
            nonlocal alive
            try:
                _, p = win32process.GetWindowThreadProcessId(h)
                if p == pid:
                    alive = True
            except Exception:
                pass
        win32gui.EnumWindows(cb3, None)
        if not alive:
            print("PROCESS GONE", time.strftime("%H:%M:%S"), flush=True)
            break
        time.sleep(0.3)
    print("END", flush=True)


if __name__ == "__main__":
    main()
