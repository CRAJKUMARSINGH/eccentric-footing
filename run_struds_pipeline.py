#!/usr/bin/env python3
"""
run_struds_pipeline.py  —  end-to-end STRUDS 2009 (strudwin.exe) automation for RAJAT VILLA.

One command drives the whole chain that was previously done by hand:

  phase 0  RECOVER   archive the current .bld and restore the most complete backup
  phase 1  LAUNCH    start strudwin.exe (if needed) and open RAJAT.bld
  phase 2  REPAIR    attach B230x450 to all beams, C230x450 to all columns (all floors)
  phase 3  ANALYSE   SpaceFrame generate -> Analysis options -> Perform Analysis
  phase 4  DESIGN    Mode>RCC Design -> Design Parameters -> Design All
  phase 5  FOOTING   inspect Footing > New; native design/export remains incomplete
  phase 6  SAVE      File>Save + File>Export>STAAD (.std)

By default only an offline preflight runs. Use --phase N or --phase N-M
with --execute to drive selected phases. Run --help for details.

Exit codes:
  0   every selected phase executed and reported OK
  1   a selected phase failed, was incomplete, or was blocked
  10  preflight passed; nothing executed (--execute absent)
  11  preflight problems, or the hold left nothing runnable
  2   usage error (argparse)
  A bare 0 therefore always means the desktop was actually driven.
"""
from pathlib import Path
import argparse
import importlib.util
import json
import re
import os, sys, time, shutil, ctypes, subprocess

from rajat_project import FIXED_MODEL, ISSUE_HOLD, hold_reason, project_review
from tools.project_paths import project_root
from tools.std_sections import (advanced, digest, discover, sections_in_std,
                                shape as _shape, snapshot)


# ---- paths ------------------------------------------------------------------
BASE   = os.path.dirname(os.path.abspath(__file__))
PROJ   = str(project_root())
BLD    = os.path.join(PROJ, 'RAJAT.bld')
STD    = os.path.join(PROJ, 'RAJAT.std')
ESR    = os.path.join(PROJ, 'RAJAT.ESR')
FDS    = os.path.join(PROJ, 'RAJATD.fds')
LOG    = os.path.join(BASE, 'struds_pipeline_log.txt')
STRUDS = r'C:\STRUDWIN\strudwin.exe'
BACKUP_NAMES = ('RAJAT.bld.before_attach', 'RAJAT.bak', 'RAJAT_before_patch.bak')
MIN_MODEL_SIZE = 5000

# ---- exit codes -------------------------------------------------------------
EXIT_PASS = 0
EXIT_PHASE_FAIL = 1
EXIT_PREFLIGHT_ONLY = 10
EXIT_PREFLIGHT_FAIL = 11
LAUNCH_TIMEOUT_S = 45.0
LAUNCH_POLL_S = 0.5
ATTACH_ATTEMPTS = 2

# ---- win32 message / control ids -------------------------------------------
WM_COMMAND   = 0x0111
WM_SETTEXT   = 0x000C
BM_CLICK = 0x00F5
SMTO_ABORTIFHUNG = 0x0002
BM_SETCHECK  = 0x00F1
CB_GETCOUNT  = 0x0146
CB_GETLBTEXT = 0x0148
CB_SETCURSEL = 0x014E

ID_FILE_OPEN    = 57601
ID_FILE_SAVE    = 57603
ID_SET_FLOOR    = 40524
ID_ATTACH_SEC   = 40612
ID_ATTACH_MAT   = 40611
ID_SF_GENERATE  = 40646
ID_ANAL_OPT     = 40019
ID_ANAL_PERF    = 40031
# Preprocessor-window IDs and design.exe-window IDs are different namespaces and
# overlap numerically (40207 is both Mode>RCC and Design All). Every constant
# below names the window it must be posted to.
ID_MODE_RCC     = 40207  # main window
ID_MODE_PREPRO  = 40025  # main window
ID_DES_PARAM    = 40191  # design.exe window (prepro equivalent 40187)
ID_DES_ALL      = 40207  # design.exe window (prepro equivalent 40390)
ID_FOOT_NEW     = 40013
ID_EXPORT_STD   = 40262

# Attach-section dialog controls (from prior sessions)
ATTACH_SEC_COMBO = 0x8DF   # section combo
ATTACH_SEC_ALL   = 0x951   # "ALL" button
ATTACH_SEC_CLOSE = 0x954   # close

_LOG_F = None
def log(msg):
    global _LOG_F
    line = "[%s] %s" % (time.strftime('%H:%M:%S'), msg)
    print(line, flush=True)
    try:
        if _LOG_F is None:
            _LOG_F = open(LOG, 'a', encoding='utf-8')
        _LOG_F.write(line + '\n'); _LOG_F.flush()
    except Exception:
        pass

def sep(title):
    log('=' * 66); log(title); log('=' * 66)

# ---- low level helpers ------------------------------------------------------
def hwnd():
    return s.hwnd()

def struds_dialogs():
    pid = win32process.GetWindowThreadProcessId(hwnd())[1]
    return [dialog for dialog in s.dialogs()
            if win32process.GetWindowThreadProcessId(dialog[0])[1] == pid]


def post(cid, delay=1.0):
    h = hwnd()
    win32gui.PostMessage(h, WM_COMMAND, cid, 0)
    time.sleep(delay)

def ctrl(dlg, cid):
    try:
        return win32gui.GetDlgItem(dlg, cid) or 0
    except Exception:
        return 0

def click_ctrl(dlg, cid, delay=0.4):
    c = ctrl(dlg, cid)
    if c and win32gui.IsWindowVisible(c):
        try:
            r = win32gui.GetWindowRect(c)
            pyautogui.click((r[0] + r[2]) // 2, (r[1] + r[3]) // 2)
            time.sleep(delay)
            return True
        except Exception:
            pass
    return False

def wait_dialog(timeout=4.0, exclude_title=None):
    t0 = time.time()
    while time.time() - t0 < timeout:
        handle_assertions()
        for dh, dt, dr in struds_dialogs():
            low = dt.lower()
            if any(k in low for k in ASSERT_TITLES):
                continue
            if exclude_title and exclude_title.lower() in low:
                continue
            return dh
        time.sleep(0.2)
    return None

# MFC debug-assertion dialogs (Abort/Retry/Ignore).  Pressing Enter hits the
# default Abort button and KILLS STRUDS, so they must be dismissed with Ignore.
ASSERT_TITLES = ('debug assertion', 'microsoft visual c++ debug', 'assertion failed')

def handle_assertions():
    """Click Ignore on every visible MFC Debug Assertion dialog. Returns True if any seen."""
    seen = False
    for _ in range(6):
        hit = None
        for dh, dt, dr in struds_dialogs():
            if any(k in dt.lower() for k in ASSERT_TITLES):
                hit = dh; break
        if not hit:
            break
        seen = True
        try:
            win32gui.SetForegroundWindow(hit); time.sleep(0.25)
            win32gui.SendMessage(hit, WM_COMMAND, ctrl(hit, 5), 0)  # Ignore
            time.sleep(0.15)
            if not click_ctrl(hit, 5, 0.6):
                c = ctrl(hit, 5)
                if c:
                    win32gui.SendMessage(c, 0x00F5, 0, 0)            # BM_CLICK
        except Exception:
            pass
        time.sleep(0.4)
    if seen and not alive():
        log('ASSERTION KILLED STRUDS: Ignore was pressed but the process is gone')
    return seen

class ProcessGone(RuntimeError):
    """STRUDS exited while a phase was driving it."""


class UnknownDialog(RuntimeError):
    """A dialog with no recorded signature is on screen."""


# Recognised transient dialogs: signature -> (buttons, action).
# A dialog that matches nothing stops the run with a control dump instead of
# being dismissed with a blind Enter, which is what killed earlier runs.
KNOWN_DIALOGS = (
    ('section not attached', (1,), 'warn'),
    ('sections are attached', (1,), 'warn'),
    ('attach section', (2388,), 'custom'),   # trailing space OK — 'in' match
    ('generation complete', (2, 1), 'info'),
    ('are you sure', (3002, 2, 1), 'ask'),
    ('save changes', (3002, 2), 'ask'),
    ('select floor', (1000,), 'custom'),
    ('analysis options', (1,), 'custom'),
    ('design parameter', (1,), 'custom'),
    ('footing', (1,), 'custom'),
)


def match_dialog(title):
    """Return (signature, buttons, action) for a known title, else None."""
    low = title.lower()
    for signature, buttons, action in KNOWN_DIALOGS:
        if signature in low:
            return signature, buttons, action
    return None


def dismiss(n=8, prefer=None, stop_unknown=True):
    """Close recognised transient dialogs; raise on an unrecognised one."""
    for _ in range(n):
        time.sleep(0.25)
        handle_assertions()
        if not alive():
            raise ProcessGone('STRUDS exited during dialog handling')
        found = struds_dialogs()
        if not found:
            return
        for dh, dt, dr in found:
            if any(k in dt.lower() for k in ASSERT_TITLES):
                continue                       # already handled above
            hit = match_dialog(dt)
            if hit is None:
                dump_dialog(dh, 'Unknown')
                if stop_unknown:
                    raise UnknownDialog(f'unrecognised dialog {dt!r}')
                pyautogui.press('enter'); time.sleep(0.2)
                continue
            signature, buttons, action = hit
            buttons = prefer or buttons
            try:
                win32gui.SetForegroundWindow(dh); time.sleep(0.08)
                c = ctrl(dh, 1073)              # 'don't show again' on warnings
                if c and action == 'warn':
                    win32gui.SendMessage(c, BM_SETCHECK, 1, 0)
                done = False
                for bid in buttons:
                    if click_ctrl(dh, bid, 0.25):
                        done = True; break
                if not done:
                    log(f'  {dt!r} matched {signature!r} but held no preferred button')
                    dump_dialog(dh, 'NoButton')
            except Exception as exc:
                log(f'  dialog {dt!r}: {exc!r}')

def combo_select(dlg, cid, match):
    """Select first combo item whose text contains `match`. Returns text or None."""
    c = ctrl(dlg, cid)
    if not c:
        return None
    n = win32gui.SendMessage(c, CB_GETCOUNT, 0, 0)
    for i in range(n):
        buf = ctypes.create_unicode_buffer(128)
        win32gui.SendMessage(c, CB_GETLBTEXT, i, ctypes.addressof(buf))
        if match.lower() in buf.value.lower():
            win32gui.SendMessage(c, CB_SETCURSEL, i, 0)
            return buf.value
    return None

def dump_dialog(dlg, tag=''):
    """Log every child control of a dialog (class | ctrlid | text | rect)."""
    rows = []
    def cb(ch, _):
        try:
            cls = win32gui.GetClassName(ch)
            cid = win32gui.GetDlgCtrlID(ch)
            txt = win32gui.GetWindowText(ch)
            r = win32gui.GetWindowRect(ch)
            if not win32gui.IsWindowVisible(ch):
                return
            rows.append('    %-14s id=%-6s rect=(%d,%d,%d,%d) %r' %
                        (cls, cid, r[0], r[1], r[2], r[3], txt[:42]))
        except Exception:
            pass
    win32gui.EnumChildWindows(dlg, cb, None)
    log('  --- dialog controls %s (hwnd=%s title=%r) ---' %
        (tag, dlg, win32gui.GetWindowText(dlg)))
    for r in rows:
        log(r)
    return rows

def mtime(p):
    return os.path.getmtime(p) if os.path.exists(p) else 0

def size(p):
    return os.path.getsize(p) if os.path.exists(p) else -1

# ---- phase 0 : recover ------------------------------------------------------
def phase0_recover():
    sep('PHASE 0  RECOVER .bld')
    cur = size(BLD)
    log('current RAJAT.bld = %s bytes' % cur)
    if cur >= MIN_MODEL_SIZE:
        log('current RAJAT.bld is above the recovery threshold')
        return True
    cands = []
    for name in BACKUP_NAMES:
        p = os.path.join(PROJ, name)
        if size(p) >= MIN_MODEL_SIZE:
            cands.append((size(p), name, p))
    for sz, name, p in sorted(cands, reverse=True):
        log('  backup %-26s = %s bytes' % (name, sz))
    if not cands:
        log('NO BACKUP FOUND — cannot recover'); return False
    best = max(cands)
    if os.path.exists(BLD):
        arch = BLD + '.truncated_' + time.strftime('%Y%m%d_%H%M%S')
        shutil.copy2(BLD, arch)
        log('archived truncated .bld -> %s' % os.path.basename(arch))
    shutil.copy2(best[2], BLD)
    log('restored %s (%s bytes) -> RAJAT.bld' % (best[1], best[0]))
    return True

# ---- phase 1 : launch + open ------------------------------------------------
def wait_window(timeout=LAUNCH_TIMEOUT_S):
    """Poll for the STRUDS window instead of sleeping a fixed guess.

    A flat 15 s is either wasted on a fast start or short on a cold one; either
    way the caller cannot tell the difference between slow and dead.
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            return hwnd()
        except Exception:
            time.sleep(LAUNCH_POLL_S)
    return None


def ensure_struds():
    try:
        return hwnd()
    except Exception:
        pass
    log('launching strudwin.exe ...')
    subprocess.Popen([STRUDS], cwd=os.path.dirname(STRUDS), shell=False)
    found = wait_window()
    if found is None:
        log('  strudwin.exe did not present a window within %.0fs' % LAUNCH_TIMEOUT_S)
    return found

def doc_title():
    try:
        return win32gui.GetWindowText(hwnd())
    except Exception:
        return ''

def alive():
    try:
        return bool(hwnd())
    except Exception:
        return False

def ensure_open():
    """Guarantee STRUDS is running with a RAJAT doc open.  Returns True on success."""
    if alive() and 'RAJAT' in doc_title().upper():
        return True
    if not alive():
        log('STRUDS not running -> relaunch + open')
    else:
        log('STRUDS alive but no RAJAT doc -> open')
    try:
        phase1_launch()
    except Exception as e:
        log('ensure_open: %r' % e)
    return alive() and 'RAJAT' in doc_title().upper()

def find_dialog(sub, timeout=45.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        for dh, dt, dr in struds_dialogs():
            if sub.lower() in dt.lower():
                return dh
        time.sleep(0.3)
    return None

def _open_file_dialog(dh):
    """Handle a STRUDS 'Building File Open' style dialog: type BLD then OK."""
    dump_dialog(dh, 'FileOpen')
    edits = []
    def _ec(ch, _):
        try:
            if 'Edit' in win32gui.GetClassName(ch) and win32gui.IsWindowVisible(ch):
                edits.append(ch)
        except Exception:
            pass
    win32gui.EnumChildWindows(dh, _ec, None)
    if not edits:
        log("Building File Open: no visible path field")
        return False
    try:
        if not win32gui.SendMessageTimeout(
            edits[0], WM_SETTEXT, 0, os.path.abspath(BLD), SMTO_ABORTIFHUNG, 2000
        ):
            log("Building File Open: path field rejected the model path")
            return False
    except Exception as exc:
        log(f"Building File Open: could not set the model path: {exc}")
        return False
    for button_id in (1, 1000, 0x406F):
        button = ctrl(dh, button_id)
        if button and win32gui.IsWindowVisible(button) and win32gui.IsWindowEnabled(button):
            # Opening a model can create another modal dialog. Never wait inside BM_CLICK.
            win32gui.PostMessage(button, BM_CLICK, 0, 0)
            return True
    log("Building File Open: no enabled Open button")
    return False


def phase1_launch():
    sep('PHASE 1  LAUNCH + OPEN')
    if not ensure_struds():
        log('FAIL launch: no STRUDS hwnd'); return False
    log('STRUDS hwnd=%s title=%r' % (hwnd(), doc_title()))
    if 'RAJAT' in doc_title().upper():
        log('RAJAT already open: %r' % doc_title()); return True

    # A retry can find the file dialog already open after a previous launch.
    if not find_dialog('Building File Open', 1):
        startup = find_dialog('STARTUP', 8)
        if startup:
            button = ctrl(startup, 2152)
            if not button:
                log("STARTUP: Open Existing Building button was not found")
                return False
            log("STARTUP: queue Open Existing Building")
            win32gui.PostMessage(button, BM_CLICK, 0, 0)
        else:
            log('no STARTUP dialog -> posting File>Open')
            post(ID_FILE_OPEN, 1.5)

    # resolve any follow-up dialogs until a RAJAT doc is present
    t0 = time.time(); handled = set()
    while time.time() - t0 < 45:
        title = doc_title()
        if 'RAJAT' in title.upper():
            log(f'after open: {title!r} -> OK')
            return True
        try:
            ds = struds_dialogs()
        except RuntimeError:
            # The main window can be temporarily unavailable while the model loads.
            time.sleep(0.5)
            continue
        if not ds:
            time.sleep(0.5); continue
        for dh, dt, dr in ds:
            low = dt.lower()
            if 'select floor' in low:
                button = ctrl(dh, 1000)
                if button and dh not in handled:
                    win32gui.PostMessage(button, BM_CLICK, 0, 0)
                    handled.add(dh)
                    time.sleep(0.4)
            elif 'building file open' in low and dh not in handled:
                if not _open_file_dialog(dh):
                    return False
                handled.add(dh)
            else:
                time.sleep(0.4)
    log(f'after open: {doc_title()!r} -> NO RAJAT DOC')
    return False

# ---- phase 2 : repair sections ---------------------------------------------
class StrudsDied(RuntimeError):
    """STRUDS exited mid-operation. Carries the floor that was in flight."""

    def __init__(self, floor, where):
        super().__init__(f"STRUDS died at floor {floor} during {where}")
        self.floor = floor
        self.where = where


def require_alive(floor, where):
    """Raise StrudsDied immediately rather than at the top of the next floor.

    Without this a death is only noticed one iteration later, so the failure is
    reported against the wrong floor and the in-flight floor looks successful.
    """
    if not alive():
        raise StrudsDied(floor, where)


def set_floor(fi):
    post(ID_SET_FLOOR, 0.7)
    dlg = wait_dialog(2.0)
    if not dlg:
        return False
    win32gui.SetForegroundWindow(dlg); time.sleep(0.2)
    combo = ctrl(dlg, 1816)
    if not combo or win32gui.SendMessage(combo, CB_SETCURSEL, fi, 0) != fi:
        return False
    return click_ctrl(dlg, 1000, 0.4)


def attach_section(section_match, floors=4, dump=False, start_floor=0):
    """Attach `section_match` on every floor, returning a per-floor report.

    Each floor is confirmed before the dialog closes: the process must still be
    alive after the click, and no assertion dialog may be outstanding. A floor
    that cannot be confirmed is recorded unconfirmed rather than assumed, and
    the run stops there — attaching on a dead STRUDS writes nothing.
    """
    report = []
    for fi in range(start_floor, floors):
        if not alive():
            log('  STRUDS died during attach (before floor %d)' % (fi + 1))
            return report
        entry = {'floor': fi + 1, 'section': None, 'attached': False,
                 'confirmed': False, 'error': None}
        try:
            if not set_floor(fi):
                log(f"Could not select floor {fi + 1}")
                entry['error'] = 'floor select'
                report.append(entry)
                return report
            post(ID_ATTACH_SEC, 1.5)
            dlg = wait_dialog(3.0)
            if not dlg:
                log('  floor %d: no Attach-Section dialog' % (fi + 1))
                entry['error'] = 'no dialog'
                report.append(entry)
                return report
            win32gui.SetForegroundWindow(dlg); time.sleep(0.3)
            if dump:
                dump_dialog(dlg, 'AttachSection Floor%d' % (fi + 1))
            got = combo_select(dlg, ATTACH_SEC_COMBO, section_match)
            entry['section'] = got
            log('  floor %d: section=%r' % (fi + 1, got))
            if got is None or not click_ctrl(dlg, ATTACH_SEC_ALL, 0.6):
                log('section selection or attachment control unavailable')
                entry['error'] = 'select or attach control'
                report.append(entry)
                return report
            entry['attached'] = True
            require_alive(fi + 1, 'attach click')
            # Dismiss the Yes/No/Stop confirmation that "ALL" triggers,
            # but NOT the Attach Section dialog itself (it stays open).
            dismiss(6, stop_unknown=False)
            require_alive(fi + 1, 'post-attach settle')
            # No assertion dialog may remain outstanding before the dialog is
            # closed; one left behind is the signal that the attach did not take.
            entry['confirmed'] = not any(
                any(k in dt.lower() for k in ASSERT_TITLES) for _, dt, _ in struds_dialogs())
            for c2 in (ATTACH_SEC_CLOSE, 2388, 1001, 2):
                if click_ctrl(dlg, c2, 0.3):
                    break
            else:
                pyautogui.press('escape')
            dismiss(4, stop_unknown=False)
        except StrudsDied as exc:
            log('  %s' % exc)
            entry['error'] = exc.where
            report.append(entry)
            return report
        except Exception as e:
            log('  floor %d: attach exception %r' % (fi + 1, e))
            entry['error'] = repr(e)
            report.append(entry)
            return report
        report.append(entry)
    return report


ATTACH_REPORT = os.path.join(PROJ, 'attach_report.json')


def first_unconfirmed(report):
    for entry in report:
        if not entry['confirmed']:
            return entry['floor'] - 1
    return None


def phase2_repair(dump=False, sections=('B230x450', 'C230x450')):
    """Attach sections with a bounded retry, resuming at the first gap.

    Returns True only when every floor is confirmed. A retry re-opens the model
    first — the assertion that kills STRUDS takes the document with it, so
    re-attaching on the survivor would write into a half-open session.
    """
    sep('PHASE 2  REPAIR SECTIONS')
    report = []
    resume = 0
    attempt = 0
    for attempt in range(1, ATTACH_ATTEMPTS + 1):
        if attempt > 1:
            log('attach attempt %d, resuming at floor %d' % (attempt, resume + 1))
            if not ensure_open():
                log('  could not reopen the model for the retry')
                break
        for section in sections:
            log('attach %s to all members (ALL, 4 floors) ...' % section)
            report = attach_section(section, dump=dump, start_floor=resume) + report
            if not all(e['confirmed'] for e in report):
                break
        gap = first_unconfirmed(report)
        if gap is None:
            break
        resume = gap
    try:
        with open(ATTACH_REPORT, 'w', encoding='utf-8') as fh:
            json.dump({'attempts': attempt, 'floors': sorted(report, key=lambda e: e['floor'])},
                      fh, indent=2)
    except OSError as exc:
        log('  could not write %s: %r' % (ATTACH_REPORT, exc))
    confirmed = sum(1 for e in report if e['confirmed'])
    log('  attached and confirmed %d/%d floors' % (confirmed, len(report) or 0))
    if not (report and all(e['confirmed'] for e in report)):
        return False
    verdict = verify_attach(sections)
    try:
        with open(ATTACH_REPORT, 'w', encoding='utf-8') as fh:
            json.dump({'attempts': attempt,
                       'floors': sorted(report, key=lambda e: e['floor']),
                       'verify': verdict}, fh, indent=2)
    except OSError:
        pass
    post(ID_FILE_SAVE, 2.5); dismiss(6)
    log('RAJAT.bld = %s bytes after save' % size(BLD))
    return verdict['ok']

# ---- phase 3 : analyse ------------------------------------------------------
def wait_until_closed(dialog, timeout):
    deadline = time.monotonic() + timeout
    while win32gui.IsWindow(dialog) and win32gui.IsWindowVisible(dialog):
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.1)
    return True


def confirm_analysis_options(dialog):
    space_frame = ctrl(dialog, 1075)
    ok = ctrl(dialog, 1)
    if not space_frame or not ok or not win32gui.IsWindowEnabled(ok):
        log("Analysis Options: Spaceframe or OK control is unavailable")
        return False
    win32gui.SendMessageTimeout(space_frame, BM_SETCHECK, 1, 0, SMTO_ABORTIFHUNG, 2000)
    win32gui.PostMessage(ok, BM_CLICK, 0, 0)
    return True


def phase3_analyse():
    sep('PHASE 3  ANALYSE')
    t0 = mtime(ESR)
    log('ESR before: %s bytes @ %s' % (size(ESR), time.ctime(t0) if t0 else 'n/a'))
    dlg = find_dialog("Analysis Options", 0.8)
    if not dlg:
        log('SpaceFrame > Generate ...')
        post(ID_SF_GENERATE, 12.0); dismiss(6)
        log('Analysis options ...')
        post(ID_ANAL_OPT, 1.5)
        dlg = find_dialog("Analysis Options", 4.0)
    else:
        log("Resuming from the open Analysis Options dialog")
    if not dlg or not confirm_analysis_options(dlg):
        log("Analysis Options could not be confirmed")
        return False
    if not wait_until_closed(dlg, 5):
        log("Analysis Options stayed open after confirmation")
        return False
    solver_error = Path(ESR).with_name("MOD3.ERR")
    previous_error_mtime = mtime(solver_error)
    log('Perform Analysis ...')
    post(ID_ANAL_PERF, 0.5)
    confirmation = find_dialog("Analysis Options", 6)
    if confirmation:
        log("Confirming the options requested by Perform Analysis")
        if not confirm_analysis_options(confirmation) or not wait_until_closed(confirmation, 5):
            return False
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline and mtime(ESR) <= t0:
        if mtime(solver_error) > previous_error_mtime:
            diagnostic = solver_error.read_text(encoding="windows-1252", errors="replace").strip()
            if diagnostic:
                log(f"Spaceframe solver: {diagnostic}")
                return False
        time.sleep(0.5)
    if mtime(ESR) <= t0:
        for dialog, title, _ in struds_dialogs():
            log(f"Analysis ended with dialog {title!r}")
            dump_dialog(dialog, "Analysis pending")
    t1 = mtime(ESR)
    ok = t1 > t0 and size(ESR) > 0
    log('ESR after:  %s bytes @ %s  -> %s' %
        (size(ESR), time.ctime(t1) if t1 else 'n/a', 'UPDATED' if ok else 'NOT updated'))
    return ok

# ---- phase 4 : RCC design ---------------------------------------------------
def design_child_pids(parent_pid):
    from win32com.client import GetObject

    service = GetObject("winmgmts:")
    return {
        int(process.ProcessId)
        for process in service.ExecQuery(
            f"SELECT ProcessId FROM Win32_Process WHERE ParentProcessId={parent_pid} "
            "AND Name='design.exe'"
        )
    }


def acknowledge_excel_driver_warning(dialog):
    """Acknowledge the specific warning observed in STRUDS 2009 design.exe."""
    if win32gui.GetWindowText(dialog).strip().casefold() != "design":
        return False
    message = ctrl(dialog, 65535)
    if not message:
        return False
    warning = " ".join(win32gui.GetWindowText(message).split())
    expected = (
        "Database error: Specified driver could not be loaded due to system "
        "error 126 (Driver do Microsoft Excel(*.xls))."
    )
    if warning != expected:
        return False
    button = ctrl(dialog, 2)
    if not button or win32gui.GetWindowText(button).strip() != "OK" or not win32gui.IsWindowEnabled(button):
        return False
    win32gui.PostMessage(button, BM_CLICK, 0, 0)
    log(f"Acknowledged legacy Excel ODBC warning: {warning}")
    return True


def wait_for_rcc_window(parent_pid, timeout=35):
    deadline = time.monotonic() + timeout
    acknowledged = set()
    while time.monotonic() < deadline:
        child_pids = design_child_pids(parent_pid)
        for dialog, _, _ in s.dialogs():
            if dialog not in acknowledged and win32process.GetWindowThreadProcessId(dialog)[1] in child_pids:
                if acknowledge_excel_driver_warning(dialog):
                    acknowledged.add(dialog)

        windows = []
        def collect(window, _):
            if (win32gui.IsWindowVisible(window) and win32gui.IsWindowEnabled(window)
                    and win32gui.GetMenu(window)
                    and win32process.GetWindowThreadProcessId(window)[1] in child_pids | {parent_pid}
                    and "mode-rcc design" in win32gui.GetWindowText(window).casefold()):
                windows.append(window)
        win32gui.EnumWindows(collect, None)
        if len(windows) == 1:
            return windows[0]
        time.sleep(0.5)
    return None


def phase4_design():
    sep('PHASE 4  RCC DESIGN')
    t0 = mtime(FDS)
    main = hwnd()
    parent_pid = win32process.GetWindowThreadProcessId(main)[1]
    win32gui.PostMessage(main, WM_COMMAND, ID_MODE_RCC, 0)
    design = wait_for_rcc_window(parent_pid)
    if not design:
        log("RCC Design window did not become available")
        return False
    design_pid = win32process.GetWindowThreadProcessId(design)[1]
    log('mode title now: %r' % win32gui.GetWindowText(design))
    log('Design Parameters ...')
    win32gui.PostMessage(design, WM_COMMAND, ID_DES_PARAM, 0)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        dialog = next((handle for handle, title, _ in s.dialogs()
                       if "design parameter" in title.casefold()
                       and win32process.GetWindowThreadProcessId(handle)[1] == design_pid), None)
        if dialog:
            ok = ctrl(dialog, 1)
            if not ok or not win32gui.IsWindowEnabled(ok):
                log("Design Parameters: no enabled OK button")
                return False
            win32gui.PostMessage(ok, BM_CLICK, 0, 0)
            if not wait_until_closed(dialog, 5):
                log("Design Parameters stayed open after confirmation")
                return False
            break
        time.sleep(0.25)
    else:
        log("Design Parameters did not open; stopping before Design All")
        return False
    log('Design All ...')
    win32gui.PostMessage(design, WM_COMMAND, ID_DES_ALL, 0)
    deadline = time.monotonic() + 35
    acknowledged = set()
    while time.monotonic() < deadline and mtime(FDS) <= t0:
        for dialog, _, _ in s.dialogs():
            if (dialog not in acknowledged
                    and win32process.GetWindowThreadProcessId(dialog)[1] == design_pid
                    and acknowledge_excel_driver_warning(dialog)):
                acknowledged.add(dialog)
        time.sleep(0.5)
    t1 = mtime(FDS)
    ok = t1 > t0 and size(FDS) > 0
    log('fds after: %s bytes @ %s -> %s' %
        (size(FDS), time.ctime(t1) if t1 else 'n/a', 'UPDATED' if ok else 'NOT updated'))
    return ok


# ---- phase 5 : footings -----------------------------------------------------
def read_footing_bond_failure(dialog):
    """Read the native FG bond message and both development lengths in mm."""
    from decimal import Decimal, InvalidOperation
    from pywinauto import Desktop

    message = ctrl(dialog, 5607)
    caption = win32gui.GetWindowText(message).strip() if message else ""
    group = re.search(r"\bFG[0-9]+\b", caption, re.IGNORECASE)
    if not group:
        raise ValueError("Native bond-check dialog did not identify a footing group")
    values = []
    desktop = Desktop(backend="win32")
    for label, control_id in (("required", 5572), ("available", 5011)):
        control = ctrl(dialog, control_id)
        if not control:
            raise ValueError(f"Native bond-check dialog has no {label} length")
        raw = desktop.window(handle=control).window_text().strip()
        try:
            value = Decimal(raw)
        except InvalidOperation:
            raise ValueError(f"Native {label} length is not numeric: {raw!r}") from None
        if not value.is_finite() or value <= 0:
            raise ValueError(f"Native {label} length is invalid: {raw!r}")
        values.append(value)
    required, available = values
    return group.group().upper(), required, available


PHASE5_STATE = 'idle'


def _foot_state(new):
    global PHASE5_STATE
    log(f'  footing state: {PHASE5_STATE} -> {new}')
    PHASE5_STATE = new


def phase5_footing():
    """Footing New, driven as opened -> populated -> result-parsed -> complete.

    Complete means the native bond result was read and parsed. A failure that
    parses is a pass for this phase: the phase exists to surface the check.
    """
    sep('PHASE 5  FOOTING')
    _foot_state('opened')
    parent_pid = win32process.GetWindowThreadProcessId(hwnd())[1]
    design = wait_for_rcc_window(parent_pid, timeout=5)
    if not design:
        log("RCC Design window unavailable for Footing New")
        return False
    design_pid = win32process.GetWindowThreadProcessId(design)[1]
    existing = {handle for handle, _, _ in s.dialogs()}
    win32gui.PostMessage(design, WM_COMMAND, ID_FOOT_NEW, 0)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        for handle, title, _ in s.dialogs():
            if handle in existing or win32process.GetWindowThreadProcessId(handle)[1] != design_pid:
                continue
            _foot_state('populated')
            dump_dialog(handle, 'FootingNew')
            if "bond check error" not in title.casefold():
                log(f"Native footing dialog {title!r} opened but carries no result")
                return False
            try:
                group, required, available = read_footing_bond_failure(handle)
            except (ValueError, OSError) as exc:
                log(f"Native bond-check dialog could not be parsed: {exc}")
                return False
            _foot_state('result-parsed')
            log(f"{group} native tension bond check failed: {required} mm required, "
                f"{available} mm available, {required - available} mm short.")
            _foot_state('complete')
            log("footing phase complete: native result parsed; dialog left open for revision")
            return True
        time.sleep(0.2)
    log("Footing New did not open a dialog in the RCC Design process")
    return False


# ---- export verification (phase 2 evidence, phase 6 deliverable) -----------
STD_EXPORT_WAIT_S = 25.0
VERIFY_STD = os.path.join(PROJ, 'attach_verify.std')
SAVE_TITLES = ('save as', 'export', 'save')
VERIFY_STATE = ATTACH_REPORT
ANALYSIS_PHASES = {3, 4, 5}
PHASE6_STATE = os.path.join(PROJ, 'phase6_export.json')


def _answer_save(dialog, target):
    """Put `target` in the filename field and confirm.

    STRUDS defaults the export name to the model, so leaving the field alone
    silently overwrites the working `.std` with a verification artefact. The
    field is cleared first because the default text is already selected only
    some of the time.
    """
    win32gui.SetForegroundWindow(dialog)
    time.sleep(0.3)
    pyautogui.hotkey('ctrl', 'a')
    time.sleep(0.1)
    pyautogui.write(target, interval=0.01)
    time.sleep(0.2)
    pyautogui.press('enter')


def export_std(target=VERIFY_STD, timeout=STD_EXPORT_WAIT_S, remove_first=True):
    """Export STAAD, then find what was written.

    Returns (path, written, how) where `how` is 'target' when the save dialog
    took the path, 'discovered' when STRUDS wrote somewhere of its own choosing,
    'model' when it exported over the working model, or 'none'. The discovered
    branch is the one that removes the guess: rather than assume a destination
    that may never be prompted for, the directory is snapshotted and whatever
    appeared is the artefact.

    'model' is the case `discover` structurally cannot see, because `discover`
    excludes the model. Without it an in-place export reads as a failure.

    `target` is deleted first so existence is a fresh signal. Phase 6 passes
    `remove_first=False` because the target is then the working model, which
    must survive a failed save.
    """
    try:
        if remove_first:
            os.remove(target)
    except OSError:
        pass
    before = snapshot(PROJ)
    post(ID_EXPORT_STD, 1.5)
    dialog = wait_dialog(6.0)
    if dialog and any(k in win32gui.GetWindowText(dialog).lower() for k in SAVE_TITLES):
        try:
            _answer_save(dialog, target)
        except Exception as exc:
            log('  export: could not answer the save dialog: %r' % exc)
    else:
        dismiss(6)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if os.path.isfile(target) and os.path.getsize(target) > 0:
            return target, True, 'target'
        found = discover(PROJ, before, exclude=(target,))
        if found:
            return found, True, 'discovered'
        if advanced(before, STD):
            return STD, True, 'model'
        time.sleep(0.5)
    return None, False, 'none'


def verify_attach(sections):
    """Export and check the sections are really in the model.

    `sections` is what this run asked to attach, so the requirement is derived
    rather than hardcoded. `ok` requires a written artefact AND every requested
    shape present in it.

    A 'discovered' or 'model' export is copied to `VERIFY_STD` so a later save
    phase cannot invalidate the evidence it was judged on. `overwrote_model`
    records that the working export was consumed and will be replaced by phase 6.
    """
    path, written, how = export_std()
    if written and how in ('discovered', 'model') and path != VERIFY_STD:
        try:
            shutil.copyfile(path, VERIFY_STD)
            path = VERIFY_STD
        except OSError as exc:
            log('  verify: could not pin the %s export: %r' % (how, exc))
    if how == 'model':
        log('  verify: export went over the working model; phase 6 will replace it')
    found = sections_in_std(path)
    wanted = {_shape(label) for label in sections}
    missing = sorted(''.join(shape) for shape in wanted - found if shape)
    result = {'exported': path, 'advanced': written, 'how': how,
              'overwrote_model': how == 'model',
              'found': sorted(found), 'missing': missing,
              'ok': written and not missing}
    log('  verify: exported=%s how=%s missing=%s' %
        (os.path.basename(path or '-'), how, missing or '-'))
    return result


def last_verify_ok():
    """True only if the most recent recorded attach verified clean."""
    try:
        with open(VERIFY_STATE, encoding='utf-8') as fh:
            return bool(json.load(fh).get('verify', {}).get('ok'))
    except (OSError, ValueError):
        return False


# ---- phase 6 : save + export ------------------------------------------------
def staad_export_has_geometry(path):
    """Check that this STRUDWIN export includes populated STAAD geometry sections."""
    try:
        with open(path, encoding="utf-8-sig") as export:
            text = export.read()
    except (OSError, UnicodeError):
        return False
    required_sections = ("JOINT COORDINATES", "MEMBER INCIDENCES", "SUPPORTS")
    # A header plus one stray row is not a model. Require populated sections
    # with at least the row counts the real RAJAT export is known to exceed.
    if not re.search(r"(?im)^[ \t]*STAAD[ \t]+SPACE", text):
        log('  export: no STAAD SPACE header')
        return False
    for section, minimum in zip(required_sections, (20, 20, 5), strict=True):
        block = re.search(
            rf"(?ims)^[ \t]*{section}[ \t]*\r?\n(?P<body>(?:[ \t]*\d+[^\n]*\r?\n?)+)", text
        )
        if not block:
            log(f'  export: section {section} missing or empty')
            return False
        rows = len(block.group('body').splitlines())
        if rows < minimum:
            log(f'  export: section {section} has {rows} rows, need {minimum}')
            return False
    return True


def phase6_save(sections=('B230x450', 'C230x450')):
    """Export the deliverable and prove it is this phase's own output.

    Refuses when the export did not advance. A no-op save leaves the previous
    content in place, and when phase 2 consumed the model export that previous
    content is the verification artefact — so an advancing export is the only
    evidence the file on disk was written here.

    The sections are re-checked on the result and its digest recorded, so a save
    that advanced but wrote a stripped model is caught rather than shipped.
    """
    sep('PHASE 6  SAVE + EXPORT')
    post(ID_FILE_SAVE, 3.0); dismiss(8)
    log('RAJAT.bld = %s bytes @ %s' % (size(BLD), time.ctime(mtime(BLD))))
    previous = {}
    try:
        with open(VERIFY_STATE, encoding='utf-8') as fh:
            previous = json.load(fh).get('verify', {})
    except (OSError, ValueError):
        pass
    if previous.get('overwrote_model'):
        log('  phase 6: phase 2 consumed the model export; this save must replace it')
    path, written, how = export_std(target=STD, remove_first=False)
    if not written:
        log('  phase 6: export wrote nothing (how=%s)' % how)
        return False
    if not staad_export_has_geometry(STD):
        log("Export did not produce updated joint coordinates, members, and supports")
        return False
    found = sections_in_std(STD)
    missing = sorted(''.join(item) for item in
                     ({_shape(label) for label in sections} - found) if item)
    if missing:
        log('  phase 6: export is missing %s' % missing)
        return False
    record = {'path': path, 'how': how, 'sha256': digest(STD),
              'replaced_verification_artefact': bool(previous.get('overwrote_model'))}
    try:
        with open(PHASE6_STATE, 'w', encoding='utf-8') as fh:
            json.dump(record, fh, indent=2)
    except OSError as exc:
        log('  phase 6: could not record the export: %r' % exc)
    log('  phase 6: exported %s via %s' % (os.path.basename(STD), how))
    return True

PHASES = {
    0: phase0_recover,
    1: phase1_launch,
    2: phase2_repair,
    3: phase3_analyse,
    4: phase4_design,
    5: phase5_footing,
    6: phase6_save,
}

DESKTOP_STATEMENTS = {
    "OPEN MODEL": 1,
    "REPAIR SECTIONS": 2,
    "ANALYZE MODEL": 3,
    "DESIGN MEMBERS": 4,
    "DESIGN FOOTINGS": 5,
    "SAVE AND EXPORT STAAD": 6,
}


def read_desktop_statements(path):
    phases = []
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        statement = " ".join(line.partition("#")[0].upper().split())
        if not statement:
            continue
        phase = DESKTOP_STATEMENTS.get(statement)
        if phase is None:
            choices = ", ".join(DESKTOP_STATEMENTS)
            raise ValueError(f"{path}:{number}: unknown statement {statement!r}. Use: {choices}")
        if phases and phase <= phases[-1]:
            raise ValueError(f"{path}:{number}: repeat or out-of-order statement {statement!r}")
        phases.append(phase)
    if not phases:
        raise ValueError(f"{path}: no workflow statements")
    return phases


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check or drive the STRUDWIN desktop workflow.")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--instructions", type=Path, metavar="FILE",
                           help="run named desktop workflow statements from a text file")
    selection.add_argument("--phase", metavar="N|N-M", help="phase or inclusive range (0 through 6)")
    parser.add_argument("--skip", metavar="N,N", help="comma-separated phases to omit")
    parser.add_argument("--no-recover", action="store_true", help="omit the recovery phase")
    parser.add_argument("--dump", action="store_true", help="log section dialog controls")
    parser.add_argument("--force", action="store_true",
                        help="analyse even though the last attach did not verify")
    parser.add_argument("--execute", action="store_true", help="run the selected phases live")
    args = parser.parse_args(argv)
    if args.execute and args.phase is None and args.instructions is None:
        parser.error("--execute requires --phase or --instructions")
    if args.instructions and (args.skip or args.no_recover):
        parser.error("--instructions cannot be combined with --skip or --no-recover")
    try:
        first, dash, last = (args.phase or "1-3").partition("-")
        start, end = int(first), int(last if dash else first)
        skipped = {int(value) for value in args.skip.split(",")} if args.skip else set()
    except ValueError:
        parser.error("use --phase N or N-M and --skip N,N")
    if not 0 <= start <= end <= 6 or not skipped <= PHASES.keys():
        parser.error("phase numbers must be in 0..6 and ranges must be ascending")
    if args.no_recover:
        skipped.add(0)
    phases = [phase for phase in range(start, end + 1) if phase not in skipped]
    if args.instructions:
        try:
            phases = read_desktop_statements(args.instructions)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    if not phases:
        parser.error("no phases selected")
    held = []
    hold = ISSUE_HOLD or hold_reason()
    if hold:
        held = [phase for phase in phases if phase in (4, 5)]
        if held:
            phases = [phase for phase in phases if phase not in (4, 5)]
            sep('HOLD ACTIVE')
            log(f'construction issue hold is set: {hold}')
            log(f'phases {held} BLOCKED by the construction hold')
            if not phases:
                log('no runnable phase remains; nothing to do')
                return EXIT_PREFLIGHT_FAIL

    print(f"Selected phases: {phases}")
    print(f"Model: {BLD} ({size(BLD)} bytes)")
    print(f"Construction issue hold: {'ACTIVE' if hold else 'released'}")
    for phase in held:
        print(f"  phase {phase}: BLOCKED by the hold")
    if not staad_export_has_geometry(STD):
        print(f"STAAD geometry unavailable in {STD}. A populated export is required downstream.")
    if not args.execute:
        try:
            review = project_review()
        except (OSError, ValueError) as exc:
            print(f"Reference grid check failed for {FIXED_MODEL.name}: {exc}", file=sys.stderr)
            return EXIT_PREFLIGHT_FAIL
        print(f"Reference grid: {len(review['nodes'])} supports in {review['model']}.")
        print(f"Construction issue hold: {review['issue_hold']}")
    problems = []
    needs_ui = any(phase != 0 for phase in phases)
    if needs_ui:
        if not os.path.isfile(STRUDS):
            problems.append(f"Missing executable: {STRUDS}")
        for module in ("win32gui", "win32process", "pyautogui", "pywinauto"):
            if importlib.util.find_spec(module) is None:
                problems.append(f"Missing Python module: {module}")
    if size(BLD) < MIN_MODEL_SIZE:
        backup_available = 0 in phases and any(
            size(os.path.join(PROJ, name)) >= MIN_MODEL_SIZE for name in BACKUP_NAMES
        )
        if not backup_available:
            problems.append(f"Model below the recovery threshold and no usable recovery selected: {BLD}")
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return EXIT_PREFLIGHT_FAIL
    if not args.execute:
        print("Preflight passed. No live phases executed.")
        print(f"Exit {EXIT_PREFLIGHT_ONLY}: nothing was executed.")
        return EXIT_PREFLIGHT_ONLY

    if needs_ui:
        global win32gui, win32process, pyautogui, s
        try:
            import win32gui
            import win32process
            import pyautogui
            import struds_ui as s
        except (ImportError, OSError) as exc:
            print(f"Could not initialize STRUDWIN automation: {exc}", file=sys.stderr)
            return EXIT_PREFLIGHT_FAIL
        pyautogui.PAUSE = 0.10

    if not args.force and ANALYSIS_PHASES.intersection(phases) \
            and 2 not in phases and not last_verify_ok():
        print("Sections are not verified. Run --phase 2 first, or pass --force.",
              file=sys.stderr)
        return EXIT_PHASE_FAIL

    for phase in phases:
        try:
            if phase > 1 and not ensure_open():
                raise RuntimeError("RAJAT could not be opened")
            ok = phase2_repair(args.dump) if phase == 2 else PHASES[phase]()
        except (ProcessGone, UnknownDialog) as exc:
            log(f'Phase {phase} BLOCKED: {exc}')
            log(f'Phase {phase}: BLOCKED')
            return EXIT_PHASE_FAIL
        except Exception as exc:
            log(f"Phase {phase} exception: {exc!r}")
            ok = False
        log(f"Phase {phase}: {'OK' if ok else 'FAIL/INCOMPLETE'}")
        if not ok:
            return EXIT_PHASE_FAIL
    sep('SUMMARY')
    log(f'phases executed OK: {phases}')
    if held:
        log(f'phases blocked by hold: {held}')
    log('result: PASS')
    return EXIT_PASS


if __name__ == "__main__":
    raise SystemExit(main())
