"""Automated STRUDS .std -> .bld import for Jinalaya (jinlyN.std).

Drives strudwin.exe through: STARTUP(FNEW) -> Skeleton(close) ->
File>Import>STAAD.Pro -> file dialog -> Correlate load cases (DL->DL,
LL->LL via LB_SETCURSEL=0x186) -> loading. Asserts are Ignored.

Hardened 2026-12-19:
  - Instrumented event log: every dialog title/button/control transition is
    logged to a sidecar import_jinlyN_<pid>.log beside the target .std.
  - Correlate-load-cases dialog: now retried for BOTH appearances (once after
    the first "Building File Open" and again when a canonical deck triggers a
    second file-open/correlate cycle). The driver stays in the loop past the
    'Loading Building File' progress window so the second correlate dialog is
    not missed.
  - 'Building File Open' stage counter: stage 0 handles the primary open,
    stage 1 handles a possible second open (canonical decks can trigger an
    extra round-trip). The driver stays in the loop until either the .bld
    appears on disk or the process exits.
  - Assert dialog: label-based Ignore-first (stateful polling, not one-shot).
  - Guard: if the target .bld already exists and is non-zero, skip import and
    exit 0 immediately — idempotent re-runs are safe.
  - Canonical-deck extra wait: after sending OK on the Correlate dialog the
    driver waits up to 60 s for 'Loading Building File' to appear/clear before
    declaring END, so the second file-open round-trip is not missed.

Usage:  python Jinalaya/import_jinly.py [path_to.std | version_number] [--diag]
        python Jinalaya/import_jinly.py Jinalaya/jinly2.std
        python Jinalaya/import_jinly.py 2
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ctypes
import subprocess
import time
import win32gui
import win32process

import struds_ui as s  # noqa: E402

BM_CLICK   = 0x00F5
WM_SETTEXT = 0x000C
WM_COMMAND = 0x0111
LB_SETCURSEL = 0x186
LB_GETCOUNT  = 0x18B
LB_GETTEXT   = 0x189
STRUDS = r"C:\STRUDWIN\strudwin.exe"

# ---------------------------------------------------------------------------
# Resolve target .std path
# ---------------------------------------------------------------------------
_arg = next((a for a in sys.argv[1:] if not a.startswith("-")), None)
if _arg is None:
    STD = r"E:\Rajkumar\eccentric-footing\Jinalaya\jinly0.std"
elif _arg.isdigit():
    # version number shorthand: 2  -> Jinalaya/jinly2.std
    STD = str(Path(__file__).resolve().parent / f"jinly{_arg}.std")
else:
    STD = _arg
STD = str(Path(STD).resolve())

# ---------------------------------------------------------------------------
# Guard — idempotent: if .bld already exists and is non-zero, skip import
# ---------------------------------------------------------------------------
_bld = Path(STD).with_suffix(".bld")
if _bld.exists() and _bld.stat().st_size > 0:
    print(f"SKIP: {_bld.name} already present ({_bld.stat().st_size} B)",
          flush=True)
    sys.exit(0)

# ---------------------------------------------------------------------------
# Ensure STAAD SPACE header in target deck (repair in place before submit)
# ---------------------------------------------------------------------------
import jinalaya as jl  # noqa: E402

_p = Path(STD)
if not _p.exists():
    print(f"ERROR: {STD} does not exist", flush=True)
    sys.exit(1)
_txt = _p.read_text(encoding="utf-8", errors="replace")
_fixed = jl.ensure_staad_header(_txt)
if _fixed != _txt:
    _p.write_text(_fixed, encoding="utf-8")
    print(f"STD: prepended STAAD SPACE header to {_p.name}", flush=True)

# ---------------------------------------------------------------------------
# Logging helper — writes to both stdout and sidecar log
# ---------------------------------------------------------------------------
_LOG_PATH: Path | None = None


def _emit(msg: str) -> None:
    ts = time.strftime("%H:%M:%S")
    line = f"{ts} {msg}"
    print(line, flush=True)
    if _LOG_PATH is not None:
        with _LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


# ---------------------------------------------------------------------------
# Win32 helpers
# ---------------------------------------------------------------------------

def find(h: int, cid: int) -> int | None:
    """Return first child of h whose dialog control-id == cid."""
    r: list[int] = []

    def cb(c: int, _: object) -> None:
        try:
            if win32gui.GetDlgCtrlID(c) == cid:
                r.append(c)
        except Exception:
            pass

    win32gui.EnumChildWindows(h, cb, None)
    return r[0] if r else None


def kids(h: int) -> list[tuple[int, int, str, str]]:
    """All child (hwnd, ctrl_id, classname, text) tuples."""
    out: list[tuple[int, int, str, str]] = []

    def cb(c: int, _: object) -> None:
        try:
            out.append((c, win32gui.GetDlgCtrlID(c),
                        win32gui.GetClassName(c),
                        win32gui.GetWindowText(c)))
        except Exception:
            pass

    win32gui.EnumChildWindows(h, cb, None)
    return out


def lt(c: int, i: int) -> str:
    """LB_GETTEXT item i from listbox c."""
    b = ctypes.create_unicode_buffer(300)
    win32gui.SendMessage(c, LB_GETTEXT, i, ctypes.addressof(b))
    return b.value.strip()


def sel(c: int, i: int) -> None:
    win32gui.SendMessage(c, LB_SETCURSEL, i, 0)


def all_dialogs(pid: int) -> list[tuple[int, str, str]]:
    """All visible top-level windows belonging to pid → (hwnd, classname, title)."""
    out: list[tuple[int, str, str]] = []

    def cb(h: int, _: object) -> None:
        try:
            p, _ = win32process.GetWindowThreadProcessId(h)
            if p == pid and win32gui.IsWindowVisible(h):
                out.append((h, win32gui.GetClassName(h),
                            win32gui.GetWindowText(h)[:80]))
        except Exception:
            pass

    win32gui.EnumWindows(cb, None)
    return out


def is_alive(pid: int) -> bool:
    alive = False

    def cb(h: int, _: object) -> None:
        nonlocal alive
        try:
            p, _ = win32process.GetWindowThreadProcessId(h)
            if p == pid:
                alive = True
        except Exception:
            pass

    win32gui.EnumWindows(cb, None)
    return alive


def corr_lists(dh: int) -> tuple[int | None, int | None, int | None]:
    """Available (1246), Imported (2216), Selected (1248) listboxes."""
    m: dict[int, int] = {}
    for c, i, cl, _t in kids(dh):
        if cl == "ListBox":
            m[i] = c
    return m.get(1246), m.get(2216), m.get(1248)


# ---------------------------------------------------------------------------
# Correlate load-cases dialog handler (re-usable, called for each appearance)
# ---------------------------------------------------------------------------

def handle_correlate(dh: int) -> None:
    """Map STAAD load cases -> STRUDS DL/LL and click OK."""
    for _ in range(8):
        av, im, se = corr_lists(dh)
        if not av or not im:
            _emit("CORR: listboxes not found — retrying")
            time.sleep(0.4)
            continue
        na = win32gui.SendMessage(av, LB_GETCOUNT, 0, 0)
        if na == 0:
            break
        at = lt(av, 0)
        au = at.upper()
        want_dead = "DEAD" in au or au.strip() in ("DL", "LOAD 1 DL", "LOAD 1")
        want_live = "LIVE" in au or au.strip() in ("LL", "LOAD 2 LL", "LOAD 2")
        ni: int | None = None
        ni_count = win32gui.SendMessage(im, LB_GETCOUNT, 0, 0)
        for j in range(ni_count):
            it = lt(im, j).upper()
            if (want_dead and it.startswith("DL")) or \
               (want_live and it.startswith("LL")):
                ni = j
                break
        if ni is None:
            _emit(f"CORR: no STRUDS match for '{at[:40]}' — skipping")
            # advance available list by selecting next item so we don't loop
            if na > 1:
                sel(av, 1)
            break
        sel(av, 0)
        sel(im, ni)
        time.sleep(0.3)
        b = find(dh, 205)   # >> button
        if b:
            win32gui.PostMessage(b, BM_CLICK, 0, 0)
            time.sleep(0.5)
        _emit(f"CORR: mapped '{at[:35]}' -> STRUDS idx {ni}")
    # log what ended up selected
    av2, im2, se2 = corr_lists(dh)
    if se2:
        n = win32gui.SendMessage(se2, LB_GETCOUNT, 0, 0)
        _emit(f"CORR: Selected list = {[lt(se2, i) for i in range(n)]}")
    b = find(dh, 1)   # OK
    if b:
        win32gui.PostMessage(b, BM_CLICK, 0, 0)
        _emit("CORR OK sent")


# ---------------------------------------------------------------------------
# Launch STRUDS
# ---------------------------------------------------------------------------

def launch() -> tuple[int, int]:
    """Start strudwin.exe and return (startup_hwnd, pid)."""
    subprocess.Popen([STRUDS], cwd=r"C:\STRUDWIN")
    time.sleep(9)
    cands: list[tuple[int, int]] = []

    def cb(h: int, _: object) -> None:
        try:
            if win32gui.GetWindowText(h) == "STARTUP":
                pid2, _ = win32process.GetWindowThreadProcessId(h)
                cands.append((h, pid2))
        except Exception:
            pass

    win32gui.EnumWindows(cb, None)
    if not cands:
        raise RuntimeError("no STARTUP dialog after launch")
    return cands[-1]


# ---------------------------------------------------------------------------
# Main driver
# ---------------------------------------------------------------------------

def main() -> None:
    global _LOG_PATH
    # Set up per-run sidecar log
    stem = Path(STD).stem
    _LOG_PATH = Path(STD).parent / f"import_{stem}.log"
    with _LOG_PATH.open("w", encoding="utf-8") as fh:
        fh.write(f"# import_jinly run  target={STD}\n")
    _emit(f"START  target={STD}")

    su_h, pid = launch()

    # Find the main STRUDS 2009 window (may not exist yet during STARTUP)
    main_h: int | None = None

    def find_main(h: int, _: object) -> None:
        nonlocal main_h
        try:
            p, _ = win32process.GetWindowThreadProcessId(h)
            if p == pid and "STRUDS 2009" in win32gui.GetWindowText(h):
                main_h = h
        except Exception:
            pass

    win32gui.EnumWindows(find_main, None)
    _emit(f"PID={pid} su={hex(su_h)} main={hex(main_h or 0)}")

    # --- STARTUP -> FNEW -> name JINLY -> OK ---
    fnew = find(su_h, 2153)
    if fnew:
        win32gui.PostMessage(fnew, BM_CLICK, 0, 0)
        _emit("STARTUP: clicked FNEW")
    time.sleep(1)
    edits = [c for c, _i, cl, _t in kids(su_h) if cl == "Edit"]
    if edits:
        win32gui.SendMessage(edits[0], WM_SETTEXT, 0, "JINLY")
        _emit("STARTUP: set project name JINLY")
    ok_btn = find(su_h, 1000)
    if ok_btn:
        win32gui.PostMessage(ok_btn, BM_CLICK, 0, 0)
        _emit("STARTUP: clicked OK")
    time.sleep(2.5)

    # --- Skeleton -> Close ---
    def close_skeleton(h: int, _: object) -> None:
        try:
            if win32gui.GetWindowText(h) == "Skeleton" and \
               win32process.GetWindowThreadProcessId(h)[0] == pid:
                b = find(h, 1)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
                    _emit("SKEL: closed")
        except Exception:
            pass

    win32gui.EnumWindows(close_skeleton, None)
    time.sleep(1)

    # Re-resolve main window after STARTUP closed
    win32gui.EnumWindows(find_main, None)

    # Fire File > Import > STAAD.Pro
    if main_h:
        win32gui.PostMessage(main_h, WM_COMMAND, 40365, 0)
        _emit("IMPORT: sent WM_COMMAND 40365")

    # -------------------------------------------------------------------
    # Main event loop — 4 min deadline, polling every 300 ms
    # stage 0 = waiting for first  'Building File Open' dialog
    # stage 1 = waiting for second 'Building File Open' or Correlate/finish
    # stage 2 = done (bld appeared)
    # -------------------------------------------------------------------
    deadline = time.time() + 240
    stage = 0
    seen_titles: set[str] = set()
    corr_handled = 0          # how many Correlate dialogs we have answered
    post_corr_wait = 0.0      # timestamp after last CORR OK — wait extra 60 s

    while time.time() < deadline:
        for h, cl, t in all_dialogs(pid):
            # Log new windows
            if t not in seen_titles:
                seen_titles.add(t)
                child_text = " | ".join(
                    x[3] for x in kids(h) if x[3])[:200]
                _emit(f"WIN  {hex(h)} cls={cl!r} title={t!r}  "
                      f"children=[{child_text}]")

            # --- Assert / VC++ debug dialog -> Ignore first ---
            if "Debug" in t or "Assertion" in t or "Visual C++" in t:
                btns = [(c, _i, cl2, t2) for c, _i, cl2, t2 in kids(h)
                        if cl2 == "Button"]
                pick: int | None = None
                for c, _i, _cl2, t2 in btns:
                    if "ignore" in t2.lower():
                        pick = c
                        break
                if pick is None:
                    for c, _i, _cl2, t2 in btns:
                        if "yes" in t2.lower():
                            pick = c
                            break
                if pick is not None:
                    win32gui.PostMessage(pick, BM_CLICK, 0, 0)
                    _emit(f"ASSERT: clicked ignore-by-label  "
                          f"btns={[t2 for _, _, _, t2 in btns]}")
                else:
                    for cid in (2, 1, 5, 1000):
                        b = find(h, cid)
                        if b:
                            win32gui.PostMessage(b, BM_CLICK, 0, 0)
                            _emit(f"ASSERT: clicked fallback id={cid}")
                            break

            # --- "Proceed?" style confirmation -> Yes (id 6) ---
            kt = [x[3] for x in kids(h)]
            if any("Proceed" in x for x in kt):
                b = find(h, 6)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
                    _emit("PROCEED: clicked Yes")

            # --- Struds / info dialogs -> OK (id 2) ---
            if t.startswith("Struds") or t.startswith("Information"):
                b = find(h, 2)
                if b:
                    win32gui.PostMessage(b, BM_CLICK, 0, 0)
                    _emit(f"INFO: OK on '{t}'")

            # --- "Building File Open" file-chooser dialog ---
            if "File Open" in t and stage < 2:
                try:
                    from pywinauto import Desktop
                    w = Desktop(backend="win32").window(handle=h)
                    # Try common edit control IDs for the file name field
                    for cid in (1152, 5572, 5011):
                        try:
                            w.child_window(control_id=cid).set_edit_text(STD)
                            _emit(f"FILE: set path via cid={cid} "
                                  f"stage={stage}")
                            break
                        except Exception:
                            pass
                    # Click Open (id 1)
                    try:
                        w.child_window(control_id=1,
                                       class_name="Button").click()
                        _emit(f"FILE: clicked Open (pywinauto) stage={stage}")
                    except Exception:
                        r2 = [c for c, i2, cl2, _t2 in kids(h)
                              if i2 == 1 and cl2 == "Button"]
                        if r2:
                            win32gui.PostMessage(r2[0], BM_CLICK, 0, 0)
                            _emit(f"FILE: clicked Open (fallback) stage={stage}")
                except Exception as exc:
                    _emit(f"FILE: pywinauto error: {exc}")
                stage += 1  # advance: 0->1 or 1->2 (but 2 means file-open done)
                # Give STRUDS time to process the file and show next dialog
                time.sleep(2.0)

            # --- Correlate STAAD to STRUDS Load Cases dialog ---
            if "Correlate" in t:
                _emit(f"CORR: dialog appeared (#{corr_handled + 1})")
                handle_correlate(h)
                corr_handled += 1
                post_corr_wait = time.time()
                # Reset seen so we catch any subsequent 'Loading Building File'
                seen_titles.discard(t)
                time.sleep(1.0)

            # --- "Loading Building File" progress -> wait for it to clear ---
            if "Loading Building File" in t:
                _emit("LOADING: Building File progress visible — waiting")

            # --- Import Error dialog -> log details, dismiss ---
            if "Import Error" in t:
                r3 = [c for c, _i, cl2, _t2 in kids(h) if cl2 == "ListBox"]
                if r3:
                    n2 = win32gui.SendMessage(r3[0], LB_GETCOUNT, 0, 0)
                    for i2 in range(min(n2, 50)):
                        tt = lt(r3[0], i2)
                        if tt:
                            _emit(f"  IMPORT-ERR: {tt[:120]}")
                b2 = find(h, 1)
                if b2:
                    win32gui.PostMessage(b2, BM_CLICK, 0, 0)
                    _emit("IMPORT-ERR: dismissed")

        # Check if .bld appeared on disk
        if _bld.exists() and _bld.stat().st_size > 0:
            # STRUDS may still hold the file open briefly after writing.
            # Retry the magic read up to 3 s before reporting.
            magic_str = "unreadable"
            for _t in range(10):
                try:
                    magic_str = " ".join(f"{b2:02X}" for b2 in
                                         _bld.read_bytes()[:4])
                    break
                except PermissionError:
                    time.sleep(0.3)
            _emit(f"BLD: {_bld.name} written — {_bld.stat().st_size} B  "
                  f"magic check: {magic_str}")
            _emit("SUCCESS")
            break

        # After a Correlate OK, stay in loop for up to 60 s to catch
        # any second Building File Open or Loading progress
        if post_corr_wait and (time.time() - post_corr_wait) > 60.0:
            _emit("POST-CORR 60 s elapsed — declaring END")
            break

        # Dead process check
        if not is_alive(pid):
            _emit(f"PROCESS GONE at {time.strftime('%H:%M:%S')}")
            break

        time.sleep(0.3)

    # Final status
    if _bld.exists() and _bld.stat().st_size > 0:
        _emit(f"END SUCCESS  bld={_bld.name}  size={_bld.stat().st_size}")
    else:
        _emit(f"END NO-BLD  stage={stage}  corr_handled={corr_handled}  "
              f"see {_LOG_PATH.name} for the full event sequence")


if __name__ == "__main__":
    main()
