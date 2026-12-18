"""Automated STRUDS .std -> .bld import for Jinalaya (jinlyN.std).

Drives strudwin.exe through: STARTUP(FNEW) -> Skeleton(close) ->
File>Import>STAAD.Pro -> file dialog -> Correlate load cases (DL->DL,
LL->LL via LB_SETCURSEL=0x186) -> loading. Asserts are Ignored.

Usage:  python Jinalaya/import_jinly.py [version] [--diag]
"""
from __future__ import annotations

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ctypes
import subprocess
import sys
import time
import win32gui
import win32process

import struds_ui as s  # noqa: E402  (repo root on sys.path via caller)

BM_CLICK = 0x00F5
WM_SETTEXT = 0x000C
WM_COMMAND = 0x0111
LB_SETCURSEL = 0x186
LB_GETCOUNT = 0x18B
LB_GETTEXT = 0x189
STRUDS = r"C:\STRUDWIN\strudwin.exe"
STD = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") \
    else r"E:\Rajkumar\eccentric-footing\Jinalaya\jinly0.std"

# STRUDS' STAAD importer rejects a deck without the mandatory 'STAAD SPACE'
# analysis-type header (it drops every member -> the jinly0.err cascade), so
# repair the target deck in place before submitting it.
import jinalaya as jl  # noqa: E402  (Jinalaya/ dir on sys.path)
_p = Path(STD)
_txt = _p.read_text(encoding="utf-8", errors="replace")
_fixed = jl.ensure_staad_header(_txt)
if _fixed != _txt:
    _p.write_text(_fixed, encoding="utf-8")
    print(f"STD: prepended STAAD SPACE header to {_p.name}", flush=True)


def find(h, cid):
    r = []
    def cb(c, _):
        try:
            if win32gui.GetDlgCtrlID(c) == cid:
                r.append(c)
        except Exception:
            pass
    win32gui.EnumChildWindows(h, cb, None)
    return r[0] if r else None


def kids(h):
    out = []
    def cb(c, _):
        try:
            out.append((c, win32gui.GetDlgCtrlID(c),
                        win32gui.GetClassName(c), win32gui.GetWindowText(c)))
        except Exception:
            pass
    win32gui.EnumChildWindows(h, cb, None)
    return out


def lt(c, i):
    b = ctypes.create_unicode_buffer(300)
    win32gui.SendMessage(c, LB_GETTEXT, i, ctypes.addressof(b))
    return b.value.strip()


def sel(c, i):
    win32gui.SendMessage(c, LB_SETCURSEL, i, 0)


def launch():
    subprocess.Popen([STRUDS], cwd=r"C:\STRUDWIN")
    time.sleep(9)
    cands = []
    def cb(h, _):
        try:
            if win32gui.GetWindowText(h) == "STARTUP":
                pid, _ = win32process.GetWindowThreadProcessId(h)
                cands.append((h, pid))
        except Exception:
            pass
    win32gui.EnumWindows(cb, None)
    if not cands:
        raise RuntimeError("no STARTUP dialog")
    return cands[-1]


def main():
    su_h, pid = launch()
    main_h = None
    def cbm(h, _):
        nonlocal main_h
        try:
            p, _ = win32process.GetWindowThreadProcessId(h)
            if p == pid and "STRUDS 2009" in win32gui.GetWindowText(h):
                main_h = h
        except Exception:
            pass
    win32gui.EnumWindows(cbm, None)
    print("PID", pid, "su", hex(su_h), "main", hex(main_h or 0), flush=True)

    def alld():
        out = []
        def cb2(h, _):
            try:
                p, _ = win32process.GetWindowThreadProcessId(h)
                if p == pid and win32gui.IsWindowVisible(h):
                    out.append((h, win32gui.GetClassName(h),
                                win32gui.GetWindowText(h)[:55]))
            except Exception:
                pass
        win32gui.EnumWindows(cb2, None)
        return out

    def corr_lists(dh):
        m = {}
        for c, i, cl, t in kids(dh):
            if cl == "ListBox":
                m[i] = c
        return m.get(1246), m.get(2216), m.get(1248)

    # STARTUP -> FNEW -> name JINLY -> OK
    win32gui.PostMessage(find(su_h, 2153), BM_CLICK, 0, 0)
    time.sleep(1)
    edits = [c for c, i, cl, t in kids(su_h) if cl == "Edit"]
    if edits:
        win32gui.SendMessage(edits[0], WM_SETTEXT, 0, "JINLY")
    win32gui.PostMessage(find(su_h, 1000), BM_CLICK, 0, 0)
    time.sleep(2.5)

    # Skeleton -> Close
    def cbsk(h, _):
        try:
            if win32gui.GetWindowText(h) == "Skeleton" and \
               win32process.GetWindowThreadProcessId(h)[0] == pid:
                b = find(h, 1)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
                    print("SKEL closed", flush=True)
        except Exception:
            pass
    win32gui.EnumWindows(cbsk, None)
    time.sleep(1)

    if main_h:
        win32gui.PostMessage(main_h, WM_COMMAND, 40365, 0)
    print("IMPORT", flush=True)

    deadline = time.time() + 240
    stage = 0
    seen = set()
    while time.time() < deadline:
        for h, cl, t in alld():
            if (h, t) not in seen:
                seen.add((h, t))
                print("WIN", hex(h), cl, repr(t), flush=True)
            if "Debug" in t or "Assertion" in t or "Visual C++" in t:
                # Prefer the button labelled Ignore/Yes; id 5 aborted the
                # process on the jinly2 import (VC++ assert dialog).
                btns = [(c, i, cl2, t2) for c, i, cl2, t2 in kids(h)
                        if cl2 == "Button"]
                pick = None
                for c, i, cl2, t2 in btns:
                    if "ignore" in t2.lower():
                        pick = c
                        break
                if pick is None:
                    for c, i, cl2, t2 in btns:
                        if "yes" in t2.lower():
                            pick = c
                            break
                if pick is not None:
                    win32gui.PostMessage(pick, BM_CLICK, 0, 0)
                    print("ASSERT-> ignore-by-text", flush=True)
                else:
                    for cid in (2, 1, 5, 1000):
                        b = find(h, cid)
                        if b:
                            win32gui.PostMessage(b, BM_CLICK, 0, 0)
                            print("ASSERT->", cid, flush=True)
                            break
                if btns:
                    print("ASSERT-BTNS:", [t2 for _, _, _, t2 in btns], flush=True)
            kt = [x[3] for x in kids(h)]
            if any("Proceed" in x for x in kt):
                b = find(h, 6)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
                    print("PROCEED YES", flush=True)
            if t.startswith("Struds"):
                dump = " | ".join(x[3] for x in kids(h) if x[3])
                print("DLG-TEXT:", dump[:300], flush=True)
                b = find(h, 2)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
                    print("INFO ok", flush=True)
            if "File Open" in t and stage == 0:
                from pywinauto import Desktop
                w = Desktop(backend="win32").window(handle=h)
                for cid in (1152, 5572, 5011):
                    try:
                        w.child_window(control_id=cid).set_edit_text(STD)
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
                print("STD submitted", flush=True)
                stage = 1
            if "Correlate" in t:
                for _ in range(6):
                    av, im, se = corr_lists(h)
                    if not av or not im or not se:
                        break
                    na = win32gui.SendMessage(av, LB_GETCOUNT, 0, 0)
                    if na == 0:
                        break
                    at = lt(av, 0)
                    au = at.upper()
                    want_dead = ("DEAD" in au) or au.strip() in ("DL", "LOAD 1 DL")
                    want_live = ("LIVE" in au) or au.strip() in ("LL", "LOAD 2 LL")
                    ni = None
                    for j in range(win32gui.SendMessage(im, LB_GETCOUNT, 0, 0)):
                        it = lt(im, j).upper()
                        if (want_dead and it.startswith("DL")) or \
                           (want_live and it.startswith("LL")):
                            ni = j
                            break
                    if ni is None:
                        print("no match", at[:40], flush=True)
                        break
                    sel(av, 0)
                    sel(im, ni)
                    time.sleep(0.3)
                    b = find(h, 205)
                    if b:
                        win32gui.PostMessage(b, BM_CLICK, 0, 0)
                        time.sleep(0.7)
                    print("mapped", at[:35], flush=True)
                av, im, se = corr_lists(h)
                if se:
                    n = win32gui.SendMessage(se, LB_GETCOUNT, 0, 0)
                    print("SEL:", [lt(se, i) for i in range(n)], flush=True)
                b = find(h, 1)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
                    print("CORR OK", flush=True)
            if "Import Error" in t:
                print("IMPORT ERROR!", hex(h), flush=True)
                r = [c for c, i, cl2, t2 in kids(h) if cl2 == "ListBox"]
                if r:
                    n = win32gui.SendMessage(r[0], LB_GETCOUNT, 0, 0)
                    for i in range(min(n, 40)):
                        tt = lt(r[0], i)
                        if tt:
                            print("  ERR:", tt[:120], flush=True)
                b = find(h, 1)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
        # alive check
        alive = False
        def cb3(h, _):
            nonlocal alive
            try:
                p, _ = win32process.GetWindowThreadProcessId(h)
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
