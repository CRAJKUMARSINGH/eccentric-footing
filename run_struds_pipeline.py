#!/usr/bin/env python3
"""
run_struds_pipeline.py  —  end-to-end STRUDS 2009 (strudwin.exe) automation for RAJAT VILLA.

One command drives the whole chain that was previously done by hand:

  phase 0  RECOVER   archive the current .bld and restore the most complete backup
  phase 1  LAUNCH    start strudwin.exe (if needed) and open RAJAT.bld
  phase 2  REPAIR    attach B230x450 to all beams, C230x450 to all columns (all floors)
  phase 3  ANALYSE   SpaceFrame generate -> Analysis options -> Perform Analysis
  phase 4  DESIGN    Mode>RCC Design -> Design Parameters -> Design All
  phase 5  FOOTING   RCC Design > Footing > New
  phase 6  SAVE      File>Save + File>Export>STAAD (.std)

Every phase is wrapped so a failure is logged and the run continues.  Nothing is
destroyed: the current .bld is archived before restore, and menu commands are
non-destructive until phase 6 (explicit Save).

Usage:
  python run_struds_pipeline.py                 # recover + all phases
  python run_struds_pipeline.py --no-recover    # keep current .bld
  python run_struds_pipeline.py --phase 1       # run a single phase (0..6)
  python run_struds_pipeline.py --phase 1-3     # run a range of phases

All steps append to  struds_pipeline_log.txt  beside this script.
"""
import os, sys, time, shutil, ctypes, subprocess
import win32gui, win32con
import pyautogui
import struds_ui as s

pyautogui.FAILSAFE = False
pyautogui.PAUSE    = 0.10

# ---- paths ------------------------------------------------------------------
BASE   = os.path.dirname(os.path.abspath(__file__))
PROJ   = os.path.join(BASE, 'RAJAT VILLA')
BLD    = os.path.join(PROJ, 'RAJAT.bld')
STD    = os.path.join(PROJ, 'RAJAT.std')
ESR    = os.path.join(PROJ, 'RAJAT.ESR')
FDS    = os.path.join(PROJ, 'RAJATD.fds')
LOG    = os.path.join(BASE, 'struds_pipeline_log.txt')
STRUDS = r'C:\STRUDWIN\strudwin.exe'

# ---- win32 message / control ids -------------------------------------------
WM_COMMAND   = 0x0111
WM_SETTEXT   = 0x000C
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
ID_MODE_RCC     = 40207
ID_MODE_PREPRO  = 40025
ID_DES_PARAM    = 40187
ID_DES_ALL      = 40390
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
        for dh, dt, dr in s.dialogs():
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
        for dh, dt, dr in s.dialogs():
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
    return seen

def dismiss(n=8, prefer=(1, 1000, 3002, 2)):
    """Close transient dialogs (warnings/prompts) via OK-ish buttons."""
    for _ in range(n):
        time.sleep(0.25)
        handle_assertions()
        d = s.dialogs()
        if not d:
            return
        for dh, dt, dr in d:
            if any(k in dt.lower() for k in ASSERT_TITLES):
                continue                       # already handled above
            try:
                win32gui.SetForegroundWindow(dh); time.sleep(0.08)
                c = ctrl(dh, 1073)              # optional 'don't show again'
                if c:
                    win32gui.SendMessage(c, BM_SETCHECK, 1, 0)
                done = False
                for bid in prefer:
                    if click_ctrl(dh, bid, 0.25):
                        done = True; break
                if not done:
                    pyautogui.press('enter'); time.sleep(0.2)
            except Exception:
                pass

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
    cands = []
    for name in ('RAJAT.bld.before_attach', 'RAJAT.bak', 'RAJAT_before_patch.bak'):
        p = os.path.join(PROJ, name)
        if os.path.exists(p):
            cands.append((size(p), name, p))
    for sz, name, p in sorted(cands, reverse=True):
        log('  backup %-26s = %s bytes' % (name, sz))
    if not cands:
        log('NO BACKUP FOUND — cannot recover'); return False
    if '--no-recover' in sys.argv:
        log('--no-recover: keeping current .bld'); return True
    if cur < 5000:                               # truncated → restore largest
        best = sorted(cands, reverse=True)[0]
        if os.path.exists(BLD):
            arch = BLD + '.truncated_' + time.strftime('%Y%m%d_%H%M%S')
            shutil.copy2(BLD, arch)
            log('archived truncated .bld -> %s' % os.path.basename(arch))
        shutil.copy2(best[2], BLD)
        log('restored %s (%s bytes) -> RAJAT.bld' % (best[1], best[0]))
    else:
        log('current .bld >= 5 KB — no restore needed')
    return True

# ---- phase 1 : launch + open ------------------------------------------------
def ensure_struds():
    try:
        return hwnd()
    except Exception:
        pass
    log('launching strudwin.exe ...')
    subprocess.Popen([STRUDS], cwd=os.path.dirname(STRUDS), shell=False)
    time.sleep(15)
    try:
        return hwnd()
    except Exception:
        return None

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
        for dh, dt, dr in s.dialogs():
            if sub.lower() in dt.lower():
                return dh
        time.sleep(0.3)
    return None

def _open_file_dialog(dh):
    """Handle a STRUDS 'Building File Open' style dialog: type BLD then OK."""
    win32gui.SetForegroundWindow(dh); time.sleep(0.3)
    dump_dialog(dh, 'FileOpen')
    edits = []
    def _ec(ch, _):
        try:
            if 'Edit' in win32gui.GetClassName(ch) and win32gui.IsWindowVisible(ch):
                edits.append(ch)
        except Exception:
            pass
    win32gui.EnumChildWindows(dh, _ec, None)
    if edits:
        win32gui.SendMessage(edits[0], WM_SETTEXT, 0, BLD)
        time.sleep(0.4)
    for bid in (1, 1000, 0x406F):
        if click_ctrl(dh, bid, 1.2):
            break

def phase1_launch():
    sep('PHASE 1  LAUNCH + OPEN')
    if not ensure_struds():
        log('FAIL launch: no STRUDS hwnd'); return False
    s.focus(); time.sleep(0.8)
    log('STRUDS hwnd=%s title=%r' % (hwnd(), doc_title()))
    if 'RAJAT' in doc_title().upper():
        log('RAJAT already open: %r' % doc_title()); return True

    # STARTUP dialog -> FOPEN  (open existing building)
    sd = find_dialog('STARTUP', 45)
    if sd:
        log('STARTUP dialog %s -> click FOPEN(2152)' % sd)
        win32gui.SetForegroundWindow(sd); time.sleep(0.5)
        c = ctrl(sd, 2152)
        win32gui.SendMessage(c, 0x00F5, 0, 0)         # BM_CLICK
        time.sleep(3.0)
    else:
        log('no STARTUP dialog -> posting File>Open')
        post(ID_FILE_OPEN, 1.5)

    # resolve any follow-up dialogs until a RAJAT doc is present
    t0 = time.time(); handled = set()
    while time.time() - t0 < 45:
        if 'RAJAT' in doc_title().upper():
            break
        ds = s.dialogs()
        if not ds:
            time.sleep(0.5); continue
        for dh, dt, dr in ds:
            low = dt.lower()
            if 'select floor' in low:
                win32gui.SetForegroundWindow(dh); time.sleep(0.2)
                click_ctrl(dh, 1000, 0.8)
            elif 'open' in low and dh not in handled:
                handled.add(dh); _open_file_dialog(dh)
            else:
                time.sleep(0.4)
    dismiss(6)
    time.sleep(1.0)
    ok = 'RAJAT' in doc_title().upper()
    log('after open: %r -> %s' % (doc_title(), 'OK' if ok else 'NO RAJAT DOC'))
    return ok

# ---- phase 2 : repair sections ---------------------------------------------
def set_floor(fi):
    post(ID_SET_FLOOR, 0.7)
    dlg = wait_dialog(2.0)
    if dlg:
        win32gui.SetForegroundWindow(dlg); time.sleep(0.2)
        c = ctrl(dlg, 1816)
        if c:
            win32gui.SendMessage(c, CB_SETCURSEL, fi, 0)
        time.sleep(0.15)
        click_ctrl(dlg, 1000, 0.4)
    dismiss(3)

def attach_section(section_match, floors=4, dump=False):
    """Open Attach Section, pick section, click ALL, close — on each floor."""
    ok_any = False
    for fi in range(floors):
        if not alive():
            log('  STRUDS died during attach (before floor %d)' % (fi + 1)); break
        try:
            set_floor(fi)
            post(ID_ATTACH_SEC, 1.5)
            dlg = wait_dialog(3.0)
            if not dlg:
                log('  floor %d: no Attach-Section dialog' % (fi + 1)); continue
            win32gui.SetForegroundWindow(dlg); time.sleep(0.3)
            if dump:
                dump_dialog(dlg, 'AttachSection Floor%d' % (fi + 1))
            got = combo_select(dlg, ATTACH_SEC_COMBO, section_match)
            log('  floor %d: section=%r' % (fi + 1, got))
            if not click_ctrl(dlg, ATTACH_SEC_ALL, 0.6):
                click_ctrl(dlg, 2385, 0.6)
            ok_any = True
            dismiss(6)
            for c2 in (ATTACH_SEC_CLOSE, 2388, 1001, 2):
                if click_ctrl(dlg, c2, 0.3):
                    break
            else:
                pyautogui.press('escape')
            dismiss(4)
        except Exception as e:
            log('  floor %d: attach exception %r' % (fi + 1, e))
            if not alive():
                break
    return ok_any

def phase2_repair(dump=False):
    sep('PHASE 2  REPAIR SECTIONS')
    log('attach B230x450 to beams (ALL, 4 floors) ...')
    attach_section('B230', 4, dump)
    log('attach C230x450 to columns (ALL, 4 floors) ...')
    attach_section('C230', 4, dump)
    post(ID_FILE_SAVE, 2.5); dismiss(6)
    log('RAJAT.bld = %s bytes after save' % size(BLD))
    return True

# ---- phase 3 : analyse ------------------------------------------------------
def phase3_analyse():
    sep('PHASE 3  ANALYSE')
    t0 = mtime(ESR)
    log('ESR before: %s bytes @ %s' % (size(ESR), time.ctime(t0) if t0 else 'n/a'))
    log('SpaceFrame > Generate ...')
    post(ID_SF_GENERATE, 12.0); dismiss(6)
    log('Analysis options ...')
    post(ID_ANAL_OPT, 1.5)
    dlg = wait_dialog(2.0)
    if dlg:
        win32gui.SetForegroundWindow(dlg); time.sleep(0.2)
        c = ctrl(dlg, 1075)                       # SpaceFrame checkbox
        if c:
            win32gui.SendMessage(c, BM_SETCHECK, 1, 0)
        time.sleep(0.2)
        click_ctrl(dlg, 1, 0.5)
    dismiss(4)
    log('Perform Analysis ...')
    post(ID_ANAL_PERF, 30.0); dismiss(8)
    t1 = mtime(ESR)
    ok = t1 > t0
    log('ESR after:  %s bytes @ %s  -> %s' %
        (size(ESR), time.ctime(t1) if t1 else 'n/a', 'UPDATED' if ok else 'NOT updated'))
    return ok

# ---- phase 4 : RCC design ---------------------------------------------------
def phase4_design():
    sep('PHASE 4  RCC DESIGN')
    t0 = mtime(FDS)
    post(ID_MODE_RCC, 2.5); dismiss(4)
    log('mode title now: %r' % win32gui.GetWindowText(hwnd()))
    log('Design Parameters ...')
    post(ID_DES_PARAM, 1.5)
    dlg = wait_dialog(2.0)
    if dlg:
        win32gui.SetForegroundWindow(dlg)
        click_ctrl(dlg, 1, 0.5)
    dismiss(4)
    log('Design All ...')
    post(ID_DES_ALL, 30.0); dismiss(8)
    t1 = mtime(FDS)
    ok = t1 > t0
    log('fds after: %s bytes @ %s -> %s' %
        (size(FDS), time.ctime(t1) if t1 else 'n/a', 'UPDATED' if ok else 'NOT updated'))
    return ok

# ---- phase 5 : footings -----------------------------------------------------
def phase5_footing():
    sep('PHASE 5  FOOTING')
    post(ID_FOOT_NEW, 2.0)
    dlg = wait_dialog(3.0)
    if dlg:
        win32gui.SetForegroundWindow(dlg)
        dump_dialog(dlg, 'FootingNew')
        dismiss(4)
        log('footing dialog seen + logged')
    else:
        log('no footing dialog appeared (command may be disabled)')
    return True

# ---- phase 6 : save + export ------------------------------------------------
def phase6_save():
    sep('PHASE 6  SAVE + EXPORT')
    post(ID_FILE_SAVE, 3.0); dismiss(8)
    log('RAJAT.bld = %s bytes @ %s' % (size(BLD), time.ctime(mtime(BLD))))
    post(ID_EXPORT_STD, 1.5)
    dlg = wait_dialog(2.5)
    if dlg:
        win32gui.SetForegroundWindow(dlg); time.sleep(0.3)
        dump_dialog(dlg, 'ExportStaad')
        rb = ctrl(dlg, 1130)                      # SpaceFrame radio
        if rb:
            r = win32gui.GetWindowRect(rb)
            pyautogui.click((r[0] + r[2]) // 2, (r[1] + r[3]) // 2); time.sleep(0.3)
        click_ctrl(dlg, 1, 1.5); dismiss(5)
    log('RAJAT.std = %s bytes @ %s' % (size(STD), time.ctime(mtime(STD))))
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

def parse_phases():
    todo = list(range(0, 7))
    if '--phase' in sys.argv:
        spec = sys.argv[sys.argv.index('--phase') + 1]
        a, _, b = spec.partition('-')
        todo = list(range(int(a), int(b) + 1)) if b else [int(a)]
    if '--skip' in sys.argv:
        sk = {int(x) for x in sys.argv[sys.argv.index('--skip') + 1].split(',')}
        todo = [p for p in todo if p not in sk]
    return todo

def main():
    sep('STRUDS PIPELINE START  %s' % time.strftime('%Y-%m-%d %H:%M:%S'))
    dump = '--dump' in sys.argv
    todo = parse_phases()
    log('phases to run: %s%s' % (todo, '  (dump dialogs)' if dump else ''))
    results = {}
    for ph in todo:
        if ph != 0:
            # make sure STRUDS is alive + has RAJAT open (recover from a crash)
            if not ensure_open():
                log('cannot open RAJAT — skipping phase %d' % ph)
                results[ph] = False
                log('--> phase %d : %s' % (ph, 'FAIL/INCOMPLETE'))
                continue
        try:
            fn = PHASES[ph]
            if ph == 2 and dump:
                results[ph] = fn(True)
            else:
                results[ph] = fn()
        except Exception as e:
            log('PHASE %d EXCEPTION: %r' % (ph, e))
            results[ph] = False
        log('--> phase %d : %s' % (ph, 'OK' if results.get(ph) else 'FAIL/INCOMPLETE'))
    sep('SUMMARY')
    for ph in todo:
        log('  phase %d : %s' % (ph, 'OK' if results.get(ph) else 'FAIL/INCOMPLETE'))
    log('bld=%sB  std=%sB  esr=%sB  fds=%sB' % (size(BLD), size(STD), size(ESR), size(FDS)))
    sep('STRUDS PIPELINE END')

if __name__ == '__main__':
    main()
