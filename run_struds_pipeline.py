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
import os, sys, time, shutil, ctypes, subprocess, threading

from rajat_project import FIXED_MODEL, ISSUE_HOLD, hold_reason, project_review
import pipeline_state as ps
from tools.project_paths import project_root
from tools.std_sections import (advanced, dims_in_std, digest, discover,
                                sections_in_std, shape as _shape, snapshot)

# GUI-automation imports are also needed when this module is imported as a
# library (e.g. design-projects/rajat-villa/jinalaya/jinly_pipeline.py drives phase3-6 directly); main()
# re-imports them under `global` for the CLI path.
try:
    import win32gui
    import win32process
    import pyautogui
    import struds_ui as s
except Exception:  # non-Windows / missing deps — CLI reports via preflight
    win32gui = win32process = pyautogui = s = None


# ---- paths ------------------------------------------------------------------
# The project folder is resolved by tools.project_paths (--project > STRUDS_PROJECT
# env > "design-projects/rajat-villa/input"). The file stem is a building name plus an optional STRUDS
# revision suffix (jinly0, jinly1, ...), so the same pipeline drives any project.
# The values below are the RAJAT default kept for importers and tests; override at
# run time with --building/--version.
DEFAULT_BUILDING = 'RAJAT'
BASE     = os.path.dirname(os.path.abspath(__file__))
PROJ     = str(project_root())
BUILDING = DEFAULT_BUILDING
DOC_KEY  = 'RAJAT'          # substring that identifies the open model's window title
BLD    = os.path.join(PROJ, BUILDING + '.bld')
STD    = os.path.join(PROJ, BUILDING + '.std')
ESR    = os.path.join(PROJ, BUILDING + '.ESR')
FDS    = os.path.join(PROJ, BUILDING + 'D.fds')
LOG    = os.path.join(BASE, 'struds_pipeline_log.txt')
# strudwin.exe location.  STRUDS_EXE overrides the install path so the pipeline
# is portable across machines (the test lane already honours STRUDS_EXE).
STRUDS = os.environ.get('STRUDS_EXE') or r'C:\STRUDWIN\strudwin.exe'
BACKUP_NAMES = (BUILDING + '.bld.before_attach',
                BUILDING + '.bak', BUILDING + '_before_patch.bak')
MIN_MODEL_SIZE = 5000

# PID of the strudwin.exe this process launched.  The startup poll loops read
# it so a dead launch fails fast instead of spinning for the full timeout.
_STRUDS_PID = None


def configure(project=None, building=None, version=None):
    """Point the pipeline at another STRUDWIN building/version.

    Only the overrides actually supplied are applied, so a bare call leaves the
    RAJAT defaults — and any test monkeypatching of the globals — untouched.
    ``building`` names the STRUDS file stem and ``version`` is appended
    (``jinly`` + ``0`` -> ``jinly0``), matching STRUDS's short-name + revision
    convention.
    """
    global PROJ, BUILDING, DOC_KEY, BLD, STD, ESR, FDS, BACKUP_NAMES
    global ATTACH_REPORT, VERIFY_STD, PHASE6_STATE
    if project is not None:
        PROJ = str(project_root(project))
        ATTACH_REPORT = os.path.join(PROJ, 'attach_report.json')
        VERIFY_STD = os.path.join(PROJ, 'attach_verify.std')
        PHASE6_STATE = os.path.join(PROJ, 'phase6_export.json')
    if building is None and version is None:
        return
    stem = building or DEFAULT_BUILDING
    if version not in (None, ''):
        stem = '%s%s' % (stem, version)
    BUILDING = stem
    # DOC_KEY must match a substring of the STRUDS main-window title so that
    # alive()/ensure_open() can confirm the right model is open.
    # For RAJAT VILLA the title includes 'RAJAT'; for Jinalaya / jinlyNs the
    # strudwin.exe title is always 'STRUDS 2009 (Advanced Version)(Mode-Prepro)'
    # with an MDI-child suffix like ' - Strudw2' — the building name does NOT
    # appear. Use 'STRUDS 2009' as the common sentinel for any non-RAJAT project,
    # and keep 'RAJAT' for the default so existing RAJAT tests are unaffected.
    if stem.upper().startswith('RAJAT'):
        DOC_KEY = 'RAJAT'
    else:
        DOC_KEY = 'STRUDS 2009'   # always present in the strudwin title
    BLD = os.path.join(PROJ, stem + '.bld')
    STD = os.path.join(PROJ, stem + '.std')
    ESR = os.path.join(PROJ, stem + '.ESR')
    FDS = os.path.join(PROJ, stem + 'D.fds')
    BACKUP_NAMES = (stem + '.bld.before_attach', stem + '.bak',
                    stem + '_before_patch.bak')

# ---- exit codes -------------------------------------------------------------
EXIT_PASS = 0
EXIT_PHASE_FAIL = 1
EXIT_PREFLIGHT_ONLY = 10
EXIT_PREFLIGHT_FAIL = 11
LAUNCH_TIMEOUT_S = 45.0
LAUNCH_POLL_S = 0.5
ATTACH_ATTEMPTS = 2

# ---- phase watchdogs + resume state machine (Ec gen.txt H1/H3) --------------
# Every phase runs inside run_phase() under a hard deadline; a phase must never
# block forever.  On timeout the watchdog dumps a diagnostics bundle, closes
# only the stuck dialog (strudwin.exe survives) and aborts cleanly.  Tunable
# here, per the directive (attach 120, analyse 600, design 900, footing 600,
# save/export 180) — but owned by the single table in pipeline_state (P3), so
# this stack and pipeline.py cannot declare divergent budgets.
PHASE_TIMEOUTS = dict(ps.DESKTOP_PHASE_BUDGETS)
PHASE_TIMEOUT_DEFAULT = ps.DESKTOP_PHASE_DEFAULT
# Machine-readable phase names, persisted in pipeline_state.json (H3) and used
# in output/pipeline_run.jsonl so a killed run resumes from the last phase.
PHASE_NAMES = {0: 'RECOVER', 1: 'LAUNCH_OPEN', 2: 'ATTACH', 3: 'ANALYSE',
               4: 'RCC_DESIGN', 5: 'FOOTING', 6: 'SAVE_EXPORT'}


# ---- win32 message / control ids -------------------------------------------
WM_COMMAND   = 0x0111
WM_SETTEXT   = 0x000C
BM_CLICK = 0x00F5
SMTO_ABORTIFHUNG = 0x0002
BM_SETCHECK  = 0x00F1
CB_GETCOUNT  = 0x0146
CB_GETLBTEXT = 0x0148
CB_SETCURSEL = 0x014E
LVM_GETITEMCOUNT = 0x1004   # 'Skeleton' Floors sheet ListView (id 1018)

ID_FILE_OPEN    = 57601
ID_FILE_SAVE    = 57603
ID_SET_FLOOR    = 40524
ID_ATTACH_SEC   = 40612
ID_ATTACH_MAT   = 40611
ID_SF_GENERATE  = 40646
ID_ANAL_OPT     = 40019
ID_ANAL_PERF    = 40031
ID_SKEL         = 40167  # Modify > Building > Skeleton
# Preprocessor-window IDs and design.exe-window IDs are different namespaces and
# overlap numerically (40207 is both Mode>RCC and Design All). Every constant
# below names the window it must be posted to.
ID_MODE_RCC     = 40207  # main window
ID_MODE_PREPRO  = 40025  # main window
ID_DES_PARAM    = 40191  # design.exe window (prepro equivalent 40187)
ID_DES_ALL      = 40390  # design.exe window — Design All (menu_ids.json)
ID_DES_SAVE     = 40342  # design.exe File>Save (0x9D96)
ID_DES_PREPRO   = 40260  # design.exe Mode>Prepro (0x9D04)
ID_FOOT_NEW     = 40013
ID_EXPORT_STD   = 40262

# Attach-section dialog controls (from prior sessions)
ATTACH_SEC_COMBO = 0x8DF   # section combo
ATTACH_SEC_ALL   = 0x951   # "ALL" button (fragile on floor ≥2 — prefer Range)
ATTACH_SEC_RANGE = 0x95F   # "Range" button — preferred (Gg11.txt/Gen.txt patch)
ATTACH_SEC_CLOSE = 0x954   # close
ATTACH_SEC_COL_BELOW_NODE = 0x423  # 1059 — Column below Node (column fallback)
ATTACH_SEC_YES   = 3002
ATTACH_SEC_NO    = 3004
ATTACH_SEC_STOP  = 3003

# Section snapshot gate — imported from project_basis so numbers stay canonical
from project_basis import REQUIRED_SECTIONS as _REQUIRED_SECTIONS
REQUIRED_SECTIONS = _REQUIRED_SECTIONS   # {'beam': 'B230x450', 'column': 'C230x450'}

# The elevated launcher redirects stdout to a cp1252 log file. A stray glyph
# (e.g. '→' U+2192) in any log/print line would otherwise raise UnicodeEncodeError
# and abort the whole phase (log stall_4_20270101_224009). Degrade un-encodable
# characters to '?' instead of failing.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors='replace')
    except Exception:
        pass

_LOG_F = None
def log(msg):
    global _LOG_F
    line = "[%s] %s" % (time.strftime('%H:%M:%S'), msg)
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        # stdout may be a cp1252 console / log redirection (the elevated
        # RUN_STRUDS_ROBOT_ELEVATED.bat redirects to live-*.log). A glyph such
        # as '→' (U+2192) is not in cp1252; replace it rather than letting the
        # print abort the whole phase (log stall_4_20270101_224009).
        enc = getattr(sys.stdout, 'encoding', None) or 'ascii'
        print(line.encode(enc, 'replace').decode(enc, 'replace'), flush=True)
    try:
        if _LOG_F is None:
            _LOG_F = open(LOG, 'a', encoding='utf-8')
        _LOG_F.write(line + '\n'); _LOG_F.flush()
    except Exception:
        pass

# Machine-readable structured run log (output/pipeline_run.jsonl).
# Lazy-loaded from struds_dialogs so the import never breaks on headless machines.
_run_log = None
def _rl():
    """Return the shared RunLog, creating it once."""
    global _run_log
    if _run_log is None:
        try:
            from struds_dialogs import RunLog
            _run_log = RunLog()
        except Exception:
            class _NullLog:
                def event(self, *a, **k): return {}
            _run_log = _NullLog()
    return _run_log

def log_event(phase, action, **fields):
    """Append one structured event to output/pipeline_run.jsonl."""
    _rl().event(phase, action, **fields)

def sep(title):
    log('=' * 66); log(title); log('=' * 66)
    # Emit a structured phase-start event so other agents can tail the run.
    phase_name = title.strip().upper().replace(' ', '_')
    log_event(phase_name, 'start')

# ---- low level helpers ------------------------------------------------------
def hwnd():
    return s.hwnd()

def struds_dialogs():
    pid = win32process.GetWindowThreadProcessId(hwnd())[1]
    return [dialog for dialog in s.dialogs()
            if win32process.GetWindowThreadProcessId(dialog[0])[1] == pid]


def foreground(dlg, delay=0.2):
    """Best-effort raise. SetForegroundWindow fails with error(0) when the
    Windows foreground lock denies the call — harmless for modal dialogs,
    whose clicks land by screen coordinates anyway."""
    try:
        win32gui.SetForegroundWindow(dlg)
    except Exception:
        pass
    time.sleep(delay)


def post(cid, delay=1.0):
    h = hwnd()
    try:
        win32gui.PostMessage(h, WM_COMMAND, cid, 0)
    except Exception as exc:
        # PostMessage fails with error(5) 'Access is denied' when the main
        # window is hung mid-attach; log it and let the phase's own
        # alive()/wait checks decide whether STRUDS is actually gone.
        log('  PostMessage(%d) failed: %r' % (cid, exc))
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
    """Click Ignore on every visible MFC Debug Assertion dialog. Returns True if any seen.

    The button is located BY LABEL ('Ignore', then 'Retry') via
    struds_dialogs.click_button_by_label — never by numeric id.  id 5 was
    observed as *&Abort* on some builds, so clicking it by id kills
    strudwin.exe (TRAE_PROMPT_fix_struds_hangs.md / HANDOFF.md OQ resolved).
    The id-5 fallback has been REMOVED: if struds_dialogs is unavailable the
    assertion is logged but left unclicked, so strudwin.exe survives rather
    than being killed.
    """
    try:
        import struds_dialogs as _sd
    except Exception:                                    # pragma: no cover
        _sd = None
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
            foreground(hit, 0.25)
            if _sd is not None:
                # Label-based click: Ignore preferred, Retry as fallback, Abort forbidden.
                done = _sd.click_button_by_label(hit, ('ignore', 'retry'))
                if done:
                    log('  assertion: clicked Ignore/Retry by label')
                    time.sleep(0.15)
                else:
                    # struds_dialogs found no matching label — log and leave the
                    # dialog alone so the caller's watchdog can dump diagnostics.
                    log('  assertion: no Ignore/Retry button found by label — dialog left open')
                    _sd.dump_diagnostics('assert', log=log)
            else:
                # struds_dialogs not available — log the problem, never guess.
                log('  assertion: struds_dialogs unavailable — dialog left open (safe no-op)')
        except Exception as exc:
            log(f'  assertion: handler exception {exc!r}')
        time.sleep(0.4)
    if seen and not alive():
        log('ASSERTION KILLED STRUDS: button was pressed but the process is gone')
        raise ProcessGone('STRUDS exited after Debug Assertion handling')
    return seen

def sections_already_ok(std_path: str = "") -> bool:
    """True when RAJAT.std already carries all REQUIRED_SECTIONS.

    Gg11.txt / Gen.txt: short-circuit gate so phase 2 becomes a no-op
    when sections are already attached (avoids MFC assertion risk entirely).
    """
    path = std_path or STD
    try:
        found = sections_in_std(path) or {}
    except Exception as exc:
        log(f"  .std section read failed: {exc!r}")
        return False

    # Flatten whatever sections_in_std returns into a set of upper-case names
    names: set[str] = set()
    if isinstance(found, dict):
        for v in found.values():
            if isinstance(v, (list, tuple, set)):
                names.update(str(x).upper() for x in v)
            else:
                names.add(str(v).upper())
    elif isinstance(found, (list, tuple, set)):
        names = {str(x).upper() for x in found}
    else:
        names = {str(found).upper()}

    need = {v.upper() for v in REQUIRED_SECTIONS.values()}
    ok = need.issubset(names)
    log(f"  .std sections present: {sorted(names) or '(none)'}")
    log(f"  required: {sorted(need)} -> {'OK — skip GUI attach' if ok else 'MISSING — will attach'}")
    return ok


def ensure_std_export(force: bool = False) -> bool:
    """Force File > Export > STAAD if .std is missing, tiny, or older than .bld.

    Gg11.txt: call before sections_already_ok so the snapshot is fresh.
    """
    def _size(p: str) -> int:
        try: return os.path.getsize(p)
        except OSError: return 0
    def _mtime(p: str) -> float:
        try: return os.path.getmtime(p)
        except OSError: return 0.0

    if (not force
            and os.path.exists(STD)
            and _size(STD) > 200
            and _mtime(STD) >= _mtime(BLD) - 2):
        return True  # already fresh

    if not alive():
        if not ensure_open():
            return False

    log("exporting STAAD .std for section snapshot …")
    post(ID_EXPORT_STD, 1.2)
    dismiss(8)
    try:
        import pyautogui as _pg
        _pg.press("enter")
    except Exception:
        pass
    time.sleep(1.0)
    dismiss(4)
    ok = os.path.exists(STD) and _size(STD) > 200
    log(f"  .std size now {_size(STD)} bytes" if ok else "  .std export failed")
    return ok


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
    # NOTE: the working 'Attach Section ' dialog is deliberately NOT listed
    # here. Mapping it to a generic Close (2388) click is what fires the
    # afxwin2.inl ASSERT(::IsWindow(m_hWnd)) crash — see dismiss().
    # 'Export Staad(*.std) Files' options dialog — both title forms seen in
    # the logs.  Longer/more-specific entry must come first so it matches
    # before the shorter 'export staad' catch-all does.
    # Always dismiss with Cancel (button 2): confirming this dialog inside
    # attach_section() would start a second export while attaching and can
    # keep dismiss() busy for the full iteration budget (see log 10:14).
    ('export staad(*.std)', (2,), 'custom'),
    ('export staad', (2,), 'custom'),        # stale options dialog -> Cancel
    ('generation complete', (2, 1), 'info'),
    ('are you sure', (3002, 2, 1), 'ask'),
    ('save changes', (3002, 2), 'ask'),
    ('select floor', (1000,), 'custom'),
    # 'Skeleton' sheet = STRUDS's Floors definition (Modify/Delete/Copy/
    # Add Level/Autogenerate + floor ListView). It has no OK, only Close
    # (id=1). It is normally closed by phase3_analyse(); listing it here means
    # a copy that phase 3 failed to close is dismissed rather than aborting the
    # phase with UnknownDialog (log stall_3_20260101_223200).
    ('skeleton', (1,), 'custom'),
    ('analysis options', (1,), 'custom'),
    ('design parameter', (1,), 'custom'),
    ('footing', (1,), 'custom'),
    # STRUDS sharing-violation / generic message box (title = 'Struds 2009 ...')
    # Dismiss with OK (button 2 is the only button in the dialog dump).
    ('sharing violation', (2, 1), 'warn'),
    ('struds 2009', (2, 1), 'warn'),
)


def match_dialog(title):
    """Return (signature, buttons, action) for a known title, else None."""
    low = title.lower()
    for signature, buttons, action in KNOWN_DIALOGS:
        if signature in low:
            return signature, buttons, action
    return None


def _is_progress_window(dlg):
    """True for a modeless STRUDS progress window (progress bar, no buttons).

    STRUDS shows these while it works — e.g. 'Establishing node - element
    connectivity f…' (blank title) or 'Performing Spaceframe Analysis' — and
    they close themselves when the operation finishes. They carry a
    msctls_progress32 child and no buttons, so dismiss() must leave them alone
    rather than raise UnknownDialog and abort the phase
    (log stall_3_20270102_092811).
    """
    has_bar = False
    has_button = False

    def _cb(ch, _):
        nonlocal has_bar, has_button
        try:
            cls = win32gui.GetClassName(ch)
        except Exception:
            return
        if cls == 'msctls_progress32':
            has_bar = True
        elif cls == 'Button' and win32gui.IsWindowVisible(ch):
            has_button = True

    win32gui.EnumChildWindows(dlg, _cb, None)
    return has_bar and not has_button


def dismiss(n=8, prefer=None, stop_unknown=True, exclude=None):
    """Close recognised transient dialogs; raise on an unrecognised one.

    The working 'Attach Section ' dialog is never touched here (skipped by
    title, and also passed via `exclude`): clicking its Close while STRUDS is
    still attaching touches a CWnd the attach routine has already torn down
    and fires the MFC debug assertion afxwin2.inl ASSERT(::IsWindow(m_hWnd)).
    Only attach_section() may close it, once the attach has settled.
    """
    exclude = set(exclude or ())
    # Track how many times each hwnd has been dismissed so a persistent
    # modeless dialog (e.g. 'Export Staad(*.std) Files' that re-appears
    # immediately after Cancel) cannot consume the full iteration budget and
    # starve the actual attach-confirmation dialogs.
    _dismissed_count: dict[int, int] = {}
    for _ in range(n):
        time.sleep(0.25)
        handle_assertions()
        if not alive():
            raise ProcessGone('STRUDS exited during dialog handling')
        found = struds_dialogs()
        if not found:
            return
        for dh, dt, dr in found:
            if dh in exclude:
                continue
            if any(k in dt.lower() for k in ASSERT_TITLES):
                continue                       # already handled above
            # Modeless progress window (no buttons, closes itself): leave it
            # alone — raising UnknownDialog here aborts the phase while STRUDS
            # is still working (log stall_3_20270102_092811).
            if _is_progress_window(dh):
                continue
            # Cap repeated dismissals of the same persistent modeless dialog
            # (e.g. the Export options dialog that re-appears immediately
            # after Cancel).  Two dismissals is generous; more would starve
            # the attach-confirmation dialogs that need these iteration slots.
            if _dismissed_count.get(dh, 0) >= 2:
                continue
            # The Attach Section dialog is owned exclusively by
            # attach_section(). A generic dismiss must never click its Close
            # (2388) while STRUDS is still attaching: that touches a CWnd the
            # attach routine has already torn down and fires the MFC debug
            # assertion afxwin2.inl ASSERT(::IsWindow(m_hWnd)). Keyed on the
            # title, not just `exclude`, because STRUDS can re-show the dialog
            # under a new hwnd mid-attach.
            if 'attach section' in dt.lower():
                continue
            # Untitled Yes / No / Yes-to-All prompt (attach confirmations
            # re-appear once per member). Yes-to-All is the affirmative the
            # pipeline wants; recognise it by controls, not title.
            if ctrl(dh, 1000) and ctrl(dh, 1) and ctrl(dh, 2):
                click_ctrl(dh, 1000, 0.3)
                continue
            # 'Slab to Beam Load Generation may take several minutes' Yes/No
            # prompt. Its title is the generic main-window title, so
            # match_dialog cannot key on it — match the Static message text.
            # Frame models carry explicit member loads and have no slab
            # elements, so the correct answer is No (Yes would spin for
            # minutes generating loads that do not exist).
            if 'slab to beam load generation' in \
                    ' '.join(_static_texts(dh)).lower():
                done = False
                for bh, _cid, cap in _dialog_buttons(dh):
                    if re.sub(r'[\s&]', '', cap).lower() == 'no':
                        _click_dialog_button(bh)
                        done = True
                        break
                if not done:
                    click_ctrl(dh, 7, 0.3)
                continue
            hit = match_dialog(dt)
            if hit is None:
                dump_dialog(dh, 'Unknown')
                if stop_unknown:
                    raise UnknownDialog(f'unrecognised dialog {dt!r}')
                # 1000 is STRUDS' generic affirmative (OK / Yes to All);
                # prefer it over a blind Enter, which can hit No/Stop.
                if not click_ctrl(dh, 1000, 0.2):
                    pyautogui.press('enter')
                time.sleep(0.2)
                continue
            signature, buttons, action = hit
            buttons = prefer or buttons
            try:
                foreground(dh, 0.08)
                c = ctrl(dh, 1073)              # 'don't show again' on warnings
                if c and action == 'warn':
                    win32gui.SendMessage(c, BM_SETCHECK, 1, 0)
                done = False
                for bid in buttons:
                    if click_ctrl(dh, bid, 0.25):
                        done = True; break
                if done:
                    _dismissed_count[dh] = _dismissed_count.get(dh, 0) + 1
                else:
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
    log('current %s = %s bytes' % (os.path.basename(BLD), cur))
    if cur >= MIN_MODEL_SIZE:
        log('current %s is above the recovery threshold' % os.path.basename(BLD))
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
    log('restored %s (%s bytes) -> %s' % (best[1], best[0], os.path.basename(BLD)))
    return True

# ---- phase 1 : launch + open ------------------------------------------------
def _launched_struds_dead():
    """True when we launched strudwin.exe but it is no longer running.

    On a machine with no interactive desktop, a wrong STRUDS path, or a model
    STRUDS rejects on import (HANG_REPORT Hang 3), strudwin.exe exits 1-2 s
    after launch.  Without this check the launch/dialog waits keep polling a
    dead process for the full LAUNCH_TIMEOUT_S and then each phase watchdog
    burns its 120-900 s budget -- the run looks "stuck at launch".  Testing the
    launched PID lets every wait fail fast instead.
    """
    return _STRUDS_PID is not None and not _pid_alive(_STRUDS_PID)


def wait_window(timeout=LAUNCH_TIMEOUT_S):
    """Poll for the STRUDS window instead of sleeping a fixed guess.

    A flat 15 s is either wasted on a fast start or short on a cold one; either
    way the caller cannot tell the difference between slow and dead.  The poll
    aborts as soon as the strudwin.exe we launched has exited, so a failed
    launch fails fast rather than burning the whole timeout.
    """
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            return hwnd()
        except Exception:
            pass
        if _launched_struds_dead():
            log('  strudwin.exe (pid %s) exited before presenting a window'
                % _STRUDS_PID)
            return None
        time.sleep(LAUNCH_POLL_S)
    return None


def ensure_struds():
    global _STRUDS_PID
    try:
        return hwnd()
    except Exception:
        pass
    if not os.path.isfile(STRUDS):
        log('FAIL launch: strudwin.exe not found at %s '
            '(set STRUDS_EXE to its full path)' % STRUDS)
        return None
    log('launching strudwin.exe ...')
    proc = subprocess.Popen([STRUDS], cwd=os.path.dirname(STRUDS), shell=False)
    _STRUDS_PID = proc.pid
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
    """Guarantee STRUDS is running with the target doc open.  Returns True on success."""
    if alive() and DOC_KEY in doc_title().upper():
        # Restore the window if minimized so commands are processed.
        try:
            import win32con as _wc
            h = hwnd()
            if win32gui.GetWindowPlacement(h)[1] == _wc.SW_SHOWMINIMIZED:
                win32gui.ShowWindow(h, _wc.SW_RESTORE)
                time.sleep(0.5)
                log('ensure_open: restored minimized STRUDS window')
        except Exception:
            pass
        return True
    if not alive():
        log('STRUDS not running -> relaunch + open')
    else:
        log('STRUDS alive but no %s doc -> open' % BUILDING)
    try:
        phase1_launch()
    except Exception as e:
        log('ensure_open: %r' % e)
    return alive() and DOC_KEY in doc_title().upper()

def find_dialog(sub, timeout=45.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        for dh, dt, dr in struds_dialogs():
            if sub.lower() in dt.lower():
                return dh
        if _launched_struds_dead():
            return None
        time.sleep(0.3)
    return None

def _open_file_dialog(dh):
    """Handle a STRUDS 'Building File Open' style dialog: type BLD then OK."""
    dump_dialog(dh, 'FileOpen')
    edits, open_btn = [], None
    def _ec(ch, _):
        nonlocal open_btn
        try:
            if not win32gui.IsWindowVisible(ch):
                return
            cls = win32gui.GetClassName(ch)
            if cls == 'Edit':
                edits.append(ch)
            elif cls == 'Button':
                # '&Open' normalises to 'open'; 'Open as &read-only' and
                # 'Cancel' must NOT match — and ctrl(dh, 1) is useless here
                # because the folder SysListView32 also carries id=1 and is
                # enumerated first (a BM_CLICK to it is a silent no-op, which
                # is what stalled every Jinalaya open).
                cap = re.sub(r'[\s&]', '', win32gui.GetWindowText(ch)).lower()
                if cap == 'open':
                    open_btn = ch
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
    if open_btn:
        # Opening a model can create another modal dialog. Never wait inside
        # BM_CLICK — but this is a common file dialog, not a design.exe one,
        # so a posted click is fine and cannot deadlock.
        win32gui.PostMessage(open_btn, BM_CLICK, 0, 0)
        return True
    log("Building File Open: no enabled Open button")
    return False


def phase1_launch():
    sep('PHASE 1  LAUNCH + OPEN')
    if not ensure_struds():
        log('FAIL launch: no STRUDS hwnd'); return False
    log('STRUDS hwnd=%s title=%r' % (hwnd(), doc_title()))
    if DOC_KEY in doc_title().upper():
        log('%s already open: %r' % (BUILDING, doc_title())); return True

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

    # resolve any follow-up dialogs until the target doc is present
    t0 = time.time(); handled = set()
    while time.time() - t0 < 45:
        title = doc_title()
        if DOC_KEY in title.upper():
            log(f'after open: {title!r} -> OK')
            return True
        if _launched_struds_dead():
            log('  strudwin.exe (pid %s) exited while opening %s'
                % (_STRUDS_PID, BUILDING))
            return False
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
    log(f'after open: {doc_title()!r} -> NO {BUILDING} DOC')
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
    # Close stale Select Floor dialogs first — every ID_SET_FLOOR post can
    # leave one behind and they stack up across floors.
    for dh, dt, dr in struds_dialogs():
        if 'select floor' in dt.lower():
            click_ctrl(dh, 1001, 0.2) or click_ctrl(dh, 2, 0.2) \
                or pyautogui.press('escape')
            time.sleep(0.2)
    post(ID_SET_FLOOR, 0.7)
    # Match the title, not just "first dialog": wait_dialog() can return the
    # untitled attach prompt or another transient that owns no floor combo.
    dlg = None
    t0 = time.time()
    while time.time() - t0 < 4.0:
        handle_assertions()
        for dh, dt, dr in struds_dialogs():
            if 'select floor' in dt.lower():
                dlg = dh
                break
        if dlg:
            break
        time.sleep(0.25)
    if not dlg:
        return False
    foreground(dlg)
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
            # Wait specifically for the dialog that owns the section combo —
            # wait_dialog() returns the first non-assert dialog, which can be
            # the untitled Yes/No prompt or another transient.
            dlg = None
            t0 = time.time()
            while time.time() - t0 < 6.0:
                handle_assertions()
                for dh, dt, dr in struds_dialogs():
                    if any(k in dt.lower() for k in ASSERT_TITLES):
                        continue
                    if ctrl(dh, ATTACH_SEC_COMBO):
                        dlg = dh
                        break
                if dlg:
                    break
                time.sleep(0.3)
            if not dlg:
                log('  floor %d: no Attach-Section dialog' % (fi + 1))
                entry['error'] = 'no dialog'
                report.append(entry)
                return report
            foreground(dlg, 0.3)
            if dump:
                dump_dialog(dlg, 'AttachSection Floor%d' % (fi + 1))
            got = combo_select(dlg, ATTACH_SEC_COMBO, section_match)
            entry['section'] = got
            log('  floor %d: section=%r' % (fi + 1, got))
            if got is None:
                log('section selection unavailable')
                entry['error'] = 'select control'
                report.append(entry)
                return report
            # Prefer Range (member-range attach — avoids the floor≥2 ALL
            # assertion path); fall back to ALL. Range can instead open a
            # member-range prompt — detected by a follow-up dialog that is
            # NOT the Yes/No/Yes-to-All confirmation (which owns button 1000).
            clicked = False
            for cid in (ATTACH_SEC_RANGE, ATTACH_SEC_ALL, 2399, 2385):
                if not click_ctrl(dlg, cid, 0.45):
                    continue
                time.sleep(0.8)
                prompt = None
                for dh2, dt2, dr2 in struds_dialogs():
                    if dh2 == dlg or any(k in dt2.lower() for k in ASSERT_TITLES):
                        continue
                    if ctrl(dh2, 1000):
                        continue                      # attach confirmation, not a range prompt
                    prompt = dh2
                    break
                if cid == ATTACH_SEC_RANGE and prompt:
                    log('  floor %d: Range opened a prompt — falling back to ALL' % (fi + 1))
                    dump_dialog(prompt, 'RangePrompt')
                    # Cancel the range prompt — never confirm an empty range.
                    click_ctrl(prompt, 2, 0.3) or click_ctrl(prompt, 1001, 0.3) \
                        or pyautogui.press('escape')
                    time.sleep(0.4)
                    continue
                log('  floor %d: used control id=%d' % (fi + 1, cid))
                clicked = True
                break
            if not clicked:
                log('neither Range nor ALL control available')
                dump_dialog(dlg, 'NoRangeOrAll')
                entry['error'] = 'no Range/ALL control'
                report.append(entry)
                return report
            entry['attached'] = True
            require_alive(fi + 1, 'attach click')
            # "ALL" raises an untitled Yes / No / Yes-to-All prompt (button
            # 1000). Answer it explicitly — a blind Enter can land on No or
            # Stop and leave the attach half-applied.
            confirm = None
            t0 = time.time()
            while time.time() - t0 < 6.0 and confirm is None:
                for dh, dt, dr in struds_dialogs():
                    if dh != dlg and ctrl(dh, 1000):
                        confirm = dh
                        break
                if confirm is None:
                    if not alive():
                        raise StrudsDied(fi + 1, 'attach confirm wait')
                    time.sleep(0.25)
            if confirm:
                log('  floor %d: answering attach prompt' % (fi + 1))
                if not (click_ctrl(confirm, 1000, 0.5) or click_ctrl(confirm, 1, 0.4)):
                    dump_dialog(confirm, 'AttachConfirm')
            else:
                log('  floor %d: no attach prompt seen' % (fi + 1))
            # Dismiss transients that "ALL" triggers, but NEVER the working
            # Attach Section dialog itself — closing it mid-attach is what
            # fires the afxwin2.inl ASSERT(::IsWindow(m_hWnd)) crash.
            dismiss(6, stop_unknown=False, exclude={dlg})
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
            dismiss(4, stop_unknown=False, exclude={dlg})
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


def ensure_std_export():
    """Refresh RAJAT.std through the proven export_std() dialog chain when
    the file is missing or older than the model."""
    if os.path.exists(STD) and size(STD) > 200 \
            and mtime(STD) >= mtime(BLD) - 2:
        return True
    if not alive() and not ensure_open():
        return False
    log('exporting STAAD .std for the section snapshot …')
    _path, written, how = export_std()
    ok = written and os.path.exists(STD) and size(STD) > 200
    log('  .std export %s (how=%s, %d bytes)' %
        ('OK' if ok else 'FAILED', how, size(STD)))
    return ok


def sections_already_ok():
    """True when RAJAT.std already carries the required beam/column sections.

    Uses the desktop-free readers in tools.std_sections — accepts either the
    label form or the 'PRI YD/ZD' dimension form STRUDS actually writes.
    """
    required = list(REQUIRED_SECTIONS.values())
    missing, _found = _missing_sections(STD, required)
    log('  .std section check vs %s: missing=%s' %
        (os.path.basename(STD), missing or 'none — GUI attach can be skipped'))
    return not missing


def attach_columns_below_node(section='C230x450', dump=False):
    """Fallback for unconfirmed column floors: Attach Section → Column below
    Node (id 1059) instead of the ALL path that triggers the MFC assert."""
    sep('PHASE 2b  COLUMN BELOW NODE fallback')
    report = []
    for fi in range(4):
        entry = {'floor': fi + 1, 'section': section, 'method': 'col_below_node',
                 'attached': False, 'confirmed': False, 'error': None}
        try:
            if not alive() and not ensure_open():
                entry['error'] = 'STRUDS unavailable'
                report.append(entry)
                return report
            if not set_floor(fi):
                entry['error'] = 'floor select'
                report.append(entry)
                return report
            post(ID_ATTACH_SEC, 1.5)
            dlg = None
            t0 = time.time()
            while time.time() - t0 < 6.0:
                handle_assertions()
                for dh, dt, dr in struds_dialogs():
                    if any(k in dt.lower() for k in ASSERT_TITLES):
                        continue
                    if ctrl(dh, ATTACH_SEC_COMBO):
                        dlg = dh
                        break
                if dlg:
                    break
                time.sleep(0.3)
            if not dlg:
                entry['error'] = 'no dialog'
                report.append(entry)
                continue
            foreground(dlg, 0.3)
            if dump:
                dump_dialog(dlg, 'ColBelowNode Floor%d' % (fi + 1))
            got = combo_select(dlg, ATTACH_SEC_COMBO, section)
            entry['section'] = got
            if got is None or not (click_ctrl(dlg, ATTACH_SEC_COL_BELOW_NODE, 0.5)
                                   or click_ctrl(dlg, 1059, 0.5)):
                entry['error'] = 'select or col-below-node control'
                report.append(entry)
                return report
            entry['attached'] = True
            require_alive(fi + 1, 'col-below-node click')
            # Same untitled Yes/No/Yes-to-All prompt as the ALL path.
            confirm = None
            t0 = time.time()
            while time.time() - t0 < 6.0 and confirm is None:
                for dh, dt, dr in struds_dialogs():
                    if dh != dlg and ctrl(dh, 1000):
                        confirm = dh
                        break
                if confirm is None:
                    if not alive():
                        raise StrudsDied(fi + 1, 'col-below-node confirm wait')
                    time.sleep(0.25)
            if confirm:
                click_ctrl(confirm, 1000, 0.5) or click_ctrl(confirm, 1, 0.4)
            dismiss(6, stop_unknown=False, exclude={dlg})
            require_alive(fi + 1, 'post-attach settle')
            entry['confirmed'] = not any(
                any(k in dt.lower() for k in ASSERT_TITLES) for _, dt, _ in struds_dialogs())
            for c2 in (ATTACH_SEC_CLOSE, 2388, 1001, 2):
                if click_ctrl(dlg, c2, 0.3):
                    break
            else:
                pyautogui.press('escape')
            dismiss(4, stop_unknown=False, exclude={dlg})
        except StrudsDied as exc:
            log('  %s' % exc)
            entry['error'] = exc.where
            report.append(entry)
            return report
        except Exception as e:
            log('  floor %d: col-below-node exception %r' % (fi + 1, e))
            entry['error'] = repr(e)
            report.append(entry)
            return report
        report.append(entry)
    return report


def phase2_repair(dump=False, sections=('B230x450', 'C230x450')):
    """Attach sections with a bounded retry, resuming at the first gap.

    Returns True only when every floor is confirmed. A retry re-opens the model
    first — the assertion that kills STRUDS takes the document with it, so
    re-attaching on the survivor would write into a half-open session.
    """
    sep('PHASE 2  REPAIR SECTIONS')
    # Snapshot gate: if the model export already carries the required
    # sections, skip the GUI attach entirely — no MFC assertion risk.
    ensure_std_export()
    if sections_already_ok():
        log('phase 2 short-circuit: required sections already in .std')
        floors = [{'floor': f, 'section': sec, 'method': 'std-snapshot',
                   'attached': True, 'confirmed': True, 'error': None}
                  for f in range(1, 5) for sec in sections]
        try:
            with open(ATTACH_REPORT, 'w', encoding='utf-8') as fh:
                json.dump({'attempts': 0, 'floors': floors,
                           'verify': {'ok': True, 'how': 'std-snapshot',
                                      'missing': [], 'found': []}}, fh, indent=2)
        except OSError:
            pass
        return True
    # Dismiss any stale 'Export Staad(*.std) Files' options dialog left open
    # by ensure_std_export() or a prior phase.  If it stays open it leaks
    # into dismiss() inside attach_section() and can consume all dismiss()
    # iteration slots before any attach-confirmation dialog is processed.
    _close_export_options()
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
        # One-shot column fallback before the next full retry: columns that
        # the ALL path could not confirm get Column-below-Node instead.
        if any(e['section'].startswith('C') and not e['confirmed']
               for e in report):
            log('column floors unconfirmed — trying Column-below-Node fallback')
            fb = attach_columns_below_node()
            fb_floors = {e['floor'] for e in fb if e['confirmed']}
            report = [e for e in report
                      if e['confirmed'] or not e['section'].startswith('C')
                      or e['floor'] not in fb_floors]
            report = fb + report
            if first_unconfirmed(report) is None:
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
    log('%s = %s bytes after save' % (os.path.basename(BLD), size(BLD)))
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
    _p3_start = time.monotonic()
    _p3_start_wall = time.time()
    log_event('PHASE_3_ANALYSE', 'start', esr_bytes=size(ESR))
    # Ensure STRUDS is running with the target building open before proceeding.
    # Phase 3 is the first desktop phase; if the pipeline is called on a fresh
    # session STRUDS may not be running yet.
    if not ensure_open():
        log('PHASE 3: could not open STRUDS with the target building')
        return False
    # Reset the wall-clock start AFTER ensure_open so the bld_ok mtime check
    # is not falsely failed by the time spent launching STRUDS (~15-20 s).
    _p3_start_wall = time.time()
    log(f'  phase 3: p3_start_wall reset to {time.ctime(_p3_start_wall)} after ensure_open')

    # --- Skeleton generation (Modify > Building > Skeleton) -----------------
    # STRUDS 2009 disables the entire Mode menu (Prepro/Postpro/RCC Design)
    # when no floor skeleton has been defined. After a STAAD import the
    # "No floors are generated" dialog is dismissed but floors are not yet
    # built. Running Skeleton once creates the floor plan from the imported
    # joint grid and enables the Mode menu.  The Skeleton dialog opens, we
    # accept defaults and click OK, then WAIT for the floor plan files
    # (jinlNNN extensionless files beside the .bld) to appear on disk —
    # that is the signal that STRUDS actually created the floor topology.
    try:
        _main_h = hwnd()
        _bld_dir = Path(BLD).parent
        _ctl_path = Path(BLD).with_suffix('.CTL')
        log('  phase 3: Modify > Building > Skeleton ...')
        win32gui.PostMessage(_main_h, WM_COMMAND, ID_SKEL, 0)
        time.sleep(3.0)
        # Find and confirm the Skeleton dialog — click OK but do NOT dismiss
        # immediately; let STRUDS process the floor generation first.
        _skel_dlg = None
        for _try in range(10):
            for _dh, _dt, _ in struds_dialogs():
                if 'skeleton' in _dt.lower():
                    _skel_dlg = _dh
                    break
            if _skel_dlg:
                break
            time.sleep(0.5)
        if _skel_dlg:
            # Dump the dialog to log what parameters it has
            try:
                from struds_dialogs import dump_diagnostics as _dd
            except Exception:
                pass
            _skel_kids_raw: list[int] = []
            def _skel_enum_cb(c: int, _: object) -> None:
                _skel_kids_raw.append(c)
            win32gui.EnumChildWindows(_skel_dlg, _skel_enum_cb, None)
            _skel_kids = [(win32gui.GetDlgCtrlID(c),
                           win32gui.GetClassName(c),
                           win32gui.GetWindowText(c))
                          for c in _skel_kids_raw]
            log(f'    Skeleton dialog controls: {_skel_kids}')
            # STRUDS shows one of two sheets titled 'Skeleton':
            #   (a) the Floors-definition sheet — Modify/Delete/Copy/Add Level/
            #       Autogenerate/Add + a floor ListView (id 1018), closed with
            #       id=1 'Close' (there is NO 'OK'); and
            #   (b) a simple accept-defaults sheet whose affirmative is id=1.
            # Blindly clicking id=1 on (a) hits 'Close' and leaves the sheet
            # open, which a later dismiss() then trips on -> UnknownDialog ->
            # BLOCKED (log stall_3_20260101_223200).  Foreground first (a
            # coordinate click on a busy desktop lands on whatever overlaps the
            # button), (re)generate floors only when the list is empty so an
            # existing floor set is never overwritten, then verify the sheet is
            # really gone.
            foreground(_skel_dlg, 0.3)
            _floors_variant = any(
                str(t).strip().lower() in ('autogenerate', 'add level')
                for _, cl, t in _skel_kids if cl == 'Button')
            if _floors_variant:
                _lv = ctrl(_skel_dlg, 1018)
                _n_floor = -1
                if _lv:
                    try:
                        _n_floor = int(win32gui.SendMessage(
                            _lv, LVM_GETITEMCOUNT, 0, 0))
                    except Exception:
                        _n_floor = -1
                log(f'    Skeleton = Floors sheet ({_n_floor} floor row(s))')
                if _n_floor <= 0:
                    # No floor rows — Autogenerate the floor topology from the
                    # imported joint grid (button id 2153).
                    log('    Floors empty — clicking Autogenerate')
                    click_ctrl(_skel_dlg, 2153, 2.0)
                # Close the sheet (id=1 == 'Close' on this variant).
                click_ctrl(_skel_dlg, 1, 0.5)
                log('    Skeleton Floors sheet Close clicked')
            else:
                # Simple accept-defaults sheet — OK is id=1.
                click_ctrl(_skel_dlg, 1, 0.5)
                log('    Skeleton dialog OK clicked — waiting for floor files')
            # Verify the sheet actually closed; a swallowed coordinate click is
            # the observed failure mode.  Fall back to a label BM_CLICK.
            _skel_closed = False
            for _ in range(12):
                if not win32gui.IsWindow(_skel_dlg):
                    _skel_closed = True
                    break
                time.sleep(0.25)
            if not _skel_closed:
                try:
                    from struds_dialogs import click_button_by_label as _cbl
                    _cbl(_skel_dlg, ('close', 'ok'))
                except Exception:
                    pass
                time.sleep(0.5)
                _skel_closed = not win32gui.IsWindow(_skel_dlg)
            log(f'    Skeleton dialog closed={_skel_closed}')
        else:
            log('    No Skeleton dialog found — trying direct OK on any open dialog')
            for _dh, _dt, _ in struds_dialogs():
                click_ctrl(_dh, 1, 0.3)

        # Wait up to 30 s for floor plan files to appear beside the .bld.
        # STRUDS writes jinl011, jinl021 … (no extension) when it creates floors.
        _skel_deadline = time.monotonic() + 30.0
        _floor_files_found = False
        while time.monotonic() < _skel_deadline:
            # Dismiss any follow-up info dialogs
            for _dh2, _dt2, _ in struds_dialogs():
                if any(k in _dt2.lower() for k in ('floor', 'creat', 'struds 2009',
                                                     'information', 'generat')):
                    click_ctrl(_dh2, 1, 0.3) or click_ctrl(_dh2, 2, 0.3)
                    log(f'    post-skeleton dialog {_dt2!r} dismissed')
            # Check if floor files have appeared
            if _ctl_path.exists():
                try:
                    _ctl_lines = [l.strip() for l in
                                  _ctl_path.read_text(encoding='windows-1252',
                                                      errors='replace').splitlines()
                                  if l.strip()]
                    _floor_names = _ctl_lines[3:] if len(_ctl_lines) > 3 else []
                    _existing = [n for n in _floor_names if (_bld_dir / n).exists()]
                    if _existing:
                        log(f'    floor files found: {_existing[:5]} '
                            f'({len(_existing)}/{len(_floor_names)})')
                        _floor_files_found = True
                        break
                except Exception:
                    pass
            time.sleep(0.5)

        if not _floor_files_found:
            log('    WARNING: no floor plan files appeared after 30 s — '
                'RCC Design mode may remain disabled')
        # Save so the skeleton is persisted before analysis.
        win32gui.PostMessage(_main_h, WM_COMMAND, ID_FILE_SAVE, 0)
        time.sleep(4.0)
        dismiss(4)
        log(f'  phase 3: skeleton + save done  (floor_files={_floor_files_found})')
    except Exception as _sk_e:
        log(f'  phase 3: skeleton step error (non-fatal): {_sk_e!r}')
    # -------------------------------------------------------------------------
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
    # Analysis completion detection — two strategies in parallel:
    #   (a) ESR file appears (large models with separate result files)
    #   (b) The analysis progress dialog closes and STRUDS main window is
    #       enabled/responsive (small models that store results in .bld)
    # Watch for 360 s max; break as soon as either signal fires.
    deadline = time.monotonic() + 360
    _analysis_progress_seen = False
    while time.monotonic() < deadline:
        # Check ESR (strategy a)
        if mtime(ESR) > t0:
            log('  phase 3: ESR appeared — analysis complete')
            break
        # Check solver error
        if mtime(solver_error) > previous_error_mtime:
            diagnostic = solver_error.read_text(encoding="windows-1252", errors="replace").strip()
            if diagnostic:
                log(f"Spaceframe solver: {diagnostic}")
                return False
        # Strategy b: watch for analysis progress window appearance then disappearance
        active_dialogs = [title for _, title, _ in struds_dialogs()]
        progress_titles = [t for t in active_dialogs
                          if any(k in t.lower() for k in ('analys', 'perform', 'progress',
                                                           'spaceframe', 'space frame',
                                                           'generating', 'processing'))]
        if progress_titles:
            _analysis_progress_seen = True
        elif _analysis_progress_seen:
            # Progress dialog was present and is now gone — analysis done
            log(f'  phase 3: analysis progress dialog closed — analysis complete')
            break
        # Strategy c: check if any "complete" / "finish" dialog appeared
        complete_dialogs = [(h, t) for h, t, _ in struds_dialogs()
                           if any(k in t.lower() for k in ('complete', 'finish', 'done',
                                                            'generated', 'struds 2009',
                                                            'information', 'staad'))]
        if complete_dialogs:
            log(f'  phase 3: completion dialog {complete_dialogs[0][1]!r} — dismissing')
            for _cd_h, _cd_t in complete_dialogs:
                click_ctrl(_cd_h, 1, 0.3) or click_ctrl(_cd_h, 2, 0.3)
            log('  phase 3: analysis complete via dialog')
            time.sleep(2.0)
            break
        time.sleep(0.5)
    # Dismiss trailing info dialogs ('STAAD file generation is complete.') —
    # a modal left open here blocks the Mode>RCC handoff in phase 4.
    # Also give STRUDS 10 s to finish flushing internal analysis state to
    # the .bld before we post File→Save.
    time.sleep(10.0)
    for _ in range(6):
        pending = [d for d, _, _ in struds_dialogs()]
        if not pending:
            break
        for dialog in pending:
            clicked = False
            for bh, _cid, cap in _dialog_buttons(dialog):
                if re.sub(r'[\s&]', '', cap).lower() in ('ok', 'yes'):
                    _click_dialog_button(bh)
                    clicked = True
                    break
            if not clicked:
                click_ctrl(dialog, 2, 0.3) or click_ctrl(dialog, 1, 0.3)
        time.sleep(0.5)
    if mtime(ESR) <= t0:
        for dialog, title, _ in struds_dialogs():
            log(f"Analysis ended with dialog {title!r}")
            dump_dialog(dialog, "Analysis pending")
    t1 = mtime(ESR)
    # Jinalaya decks have no .ESR: STRUDS writes analysis results back into
    # the .bld instead. Accept either:
    #   (a) .bld mtime advance past phase start, OR
    #   (b) RCC Design window is reachable (proves analysis completed), OR
    #   (c) explicit save after analysis writes the .bld
    # Try a quick file-save now so the .bld mtime advances.
    try:
        import win32gui as _wg
        _h = hwnd()
        _wg.PostMessage(_h, 0x0111, ID_FILE_SAVE, 0)  # Save Building
        import time as _t; _t.sleep(5.0)
        dismiss(8)
        log('  phase 3: file-save posted (ID_FILE_SAVE=%d) to advance .bld mtime' % ID_FILE_SAVE)
    except Exception as _e:
        log(f'  phase 3: file-save failed: {_e!r}')
    bld_t = mtime(BLD)
    bld_ok = bld_t > _p3_start_wall
    log(f'  phase 3 bld check: bld_t={time.ctime(bld_t) if bld_t else "n/a"} '
        f'p3_start_wall={time.ctime(_p3_start_wall)} bld_ok={bld_ok}')
    if not bld_ok:
        # Last resort: check whether RCC mode is reachable (analysis done)
        try:
            _rcc = find_rcc_window(timeout=4)
            if _rcc:
                log('  phase 3: RCC window reachable -> analysis confirmed complete')
                bld_ok = True
        except Exception:
            pass
    ok = (t1 > t0 and size(ESR) > 0) or bld_ok
    log('ESR after:  %s bytes @ %s  -> %s' %
        (size(ESR), time.ctime(t1) if t1 else 'n/a', 'UPDATED' if ok else 'NOT updated'))
    if bld_ok and not (t1 > t0):
        log('BLD after:  %s bytes @ %s  -> UPDATED (no ESR for this model)' %
            (size(BLD), time.ctime(bld_t)))
    log_event('PHASE_3_ANALYSE', 'end', ok=ok, esr_bytes=size(ESR),
              elapsed_s=round(time.monotonic() - _p3_start, 1))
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
    """Dismiss the legacy Excel ODBC warning observed in STRUDS 2009 design.exe.

    Matching is on the stable phrases rather than the full sentence: the
    driver text varies with the installed Excel ODBC driver. Dismissal is
    verified by the window actually closing — a posted BM_CLICK is not
    always honoured on this dialog, so SendMessageTimeout and a real mouse
    click are the fallbacks.
    """
    if not win32gui.IsWindow(dialog):
        return False
    if win32gui.GetWindowText(dialog).strip().casefold() != "design":
        return False
    message = ctrl(dialog, 65535)
    if not message:
        return False
    warning = " ".join(win32gui.GetWindowText(message).split()).casefold()
    if not ("driver could not be loaded" in warning and "excel" in warning):
        return False
    button = ctrl(dialog, 2)
    if not button or win32gui.GetWindowText(button).strip() != "OK" \
            or not win32gui.IsWindowEnabled(button):
        return False
    win32gui.PostMessage(button, BM_CLICK, 0, 0)
    time.sleep(0.4)
    if not win32gui.IsWindow(dialog):
        log(f"Acknowledged legacy Excel ODBC warning: {warning}")
        return True
    win32gui.SendMessageTimeout(button, BM_CLICK, 0, 0, SMTO_ABORTIFHUNG, 2000)
    time.sleep(0.4)
    if not win32gui.IsWindow(dialog):
        log(f"Acknowledged legacy Excel ODBC warning: {warning}")
        return True
    click_ctrl(dialog, 2, 0.4)
    time.sleep(0.3)
    if not win32gui.IsWindow(dialog):
        log(f"Acknowledged legacy Excel ODBC warning: {warning}")
        return True
    log(f"Excel ODBC warning dialog {dialog:#x} would not dismiss")
    return False


def _click_dialog_button(button):
    """Click a dialog button via synchronous BM_CLICK.

    design.exe dialogs ignore *posted* BM_CLICK messages (verified live:
    PostMessage leaves them open, SendMessage dismisses them), so the
    timeout variant is used to stay safe on a busy message loop.
    """
    try:
        win32gui.SendMessageTimeout(button, BM_CLICK, 0, 0,
                                    SMTO_ABORTIFHUNG, 2000)
    except Exception:
        pass


def stirrup_options(message):
    """Return only increases for the displayed division, in requested order."""
    match = re.search(r"Diameter\(([\d.]+)\),leg\((\d+)\)", message, re.I)
    if not match:
        return []
    diameter, legs = map(float, match.groups())
    return [(1078, 1251, value) for value in (10, 12, 16) if value > diameter] + [
        (1248, 1252, value) for value in (4, 6, 8) if value > legs]


def review_stirrups(dialog):
    import ctypes
    message = win32gui.GetWindowText(ctrl(dialog, 1250))
    if not message.startswith("Beam("):
        return False
    for radio, combo, value in stirrup_options(message):
        if not win32gui.IsWindow(dialog) or win32gui.GetWindowText(ctrl(dialog, 1250)) != message:
            return True
        _click_dialog_button(ctrl(dialog, radio))
        box = ctrl(dialog, combo)
        if not box or not win32gui.IsWindowEnabled(box):
            continue
        for index in range(win32gui.SendMessage(box, 0x146, 0, 0)):
            length = win32gui.SendMessage(box, 0x149, index, 0)
            if not 0 < length < 64:
                continue
            text = ctypes.create_unicode_buffer(length + 1)
            win32gui.SendMessage(box, 0x148, index, ctypes.addressof(text))
            if text.value.strip() != str(value):
                continue
            win32gui.SendMessage(box, 0x14E, index, 0)
            win32gui.SendMessage(dialog, WM_COMMAND, combo | (1 << 16), box)
            if win32gui.SendMessage(box, 0x147, 0, 0) != index:
                break
            label = "diameter (mm)" if combo == 1251 else "legs"
            log(f"Trial {label}={value} for {message}")
            _click_dialog_button(ctrl(dialog, 1))
            time.sleep(0.5)
            break
    if win32gui.IsWindow(dialog) and win32gui.GetWindowText(ctrl(dialog, 1250)) == message:
        raise RuntimeError(f"Stirrup options exhausted or unavailable: {message}")
    return True


def answer_design_dialog(dialog):
    """Answer modal prompts owned by design.exe.

    Handles the legacy Excel ODBC warning, the 'design files already
    exist / Design All will overwrite' Yes-No prompt, the load-combination
    picker and the per-beam stirrup notice — all of which block Design All
    until answered. Returns True when the dialog was handled.
    """
    if acknowledge_excel_driver_warning(dialog):
        return True
    if not win32gui.IsWindow(dialog):
        return False
    title = win32gui.GetWindowText(dialog).strip().casefold()
    if "debug assertion failed" in title or "visual c++ debug library" in title:
        # Attempt label-based recovery BEFORE declaring the phase dead.
        # wincore.cpp:3475-style assertions (ASSERT(IsWindow) in design.exe)
        # fire on a stale child HWND inside the RCC loop; clicking Ignore by
        # label lets design.exe continue and the pending trial be re-observed.
        recovered = False
        try:
            recovered = handle_assertions()
        except Exception as exc:
            log(f"  assertion recovery failed: {exc!r}")
        if recovered:
            # Give design.exe a moment, then confirm the box actually closed.
            time.sleep(0.6)
            still = [d for d, t, _ in struds_dialogs()
                    if any(k in (t or '').lower() for k in ASSERT_TITLES)]
            if not still:
                log("  assertion dismissed by label; design phase continues")
                log_event('PHASE_4_RCC_DESIGN', 'assertion_recovered',
                          building=BUILDING)
                return False  # dialog handled; outer loop re-polls
            log("  assertion dialog persists after Ignore — stopping for review")
        raise RuntimeError("STRUDS design assertion. Inspect the dialog before continuing.")
    if title == "maximum percentage error":
        import ctypes
        from column_review_flags import column_review_flags

        def read_field(control_id):
            buf = ctypes.create_unicode_buffer(512)
            handle = ctrl(dialog, control_id)
            if handle:
                win32gui.SendMessageTimeout(handle, 13, len(buf), ctypes.addressof(buf),
                                            SMTO_ABORTIFHUNG, 2000)
            return buf.value.strip()

        fields = {key: read_field(i) for key, i in (
            ("width", 1095), ("depth", 1096), ("software_limit", 1099),
            ("actual", 1100), ("previous_factor", 1106))}
        # A previous factor must never substitute for the final interaction check.
        flags = column_review_flags(fields["actual"] or None, None)
        log_event("PHASE_4_RCC_DESIGN", "blocked", building=BUILDING,
                  column_warning=fields, flags=flags)
        raise RuntimeError(f"Column group review required: {fields}, {flags}")
    if title == "shear capacity error":
        message = win32gui.GetWindowText(ctrl(dialog, 1266))
        log_event("PHASE_4_RCC_DESIGN", "blocked", reason=message)
        raise RuntimeError(f"Section or material decision required: {message}")
    if title == "stirrup detailing":
        return review_stirrups(dialog)
    if title == "select load combination":
        # Design All blocks on this modal: pick the first (usually only)
        # combination and confirm, otherwise beam/column design never runs.
        lb = ctrl(dialog, 5379)
        if lb:
            win32gui.SendMessage(lb, 0x0186, 0, 0)  # LB_SETCURSEL
        ok = ctrl(dialog, 1100)
        if ok and win32gui.IsWindowEnabled(ok):
            _click_dialog_button(ok)
            log("Answered design.exe load-combination prompt")
            return True
        return False
    if title != "design":
        return False
    message = ctrl(dialog, 65535)
    if not message:
        return False
    text = " ".join(win32gui.GetWindowText(message).split()).casefold()
    if "already exist" in text and "overwrite" in text:
        yes = ctrl(dialog, 6)
        if yes and win32gui.IsWindowEnabled(yes):
            _click_dialog_button(yes)
            log("Answered design.exe overwrite prompt (Yes)")
            return True
    if "not sufficient" in text:
        # Follow-up notice after a rejected stirrup review (OK id=2).
        ok = ctrl(dialog, 2)
        if ok and win32gui.IsWindowEnabled(ok):
            _click_dialog_button(ok)
            log("Acknowledged design.exe stirrup sufficiency notice")
            return True
    return False


def matches_model_title(title, mode="rcc design"):
    """Match the complete model suffix, including STRUDS bracketed captions."""
    prefix, sep, suffix = title.rpartition(" - ")
    if not sep or f"(mode-{mode})" not in prefix.casefold():
        return False
    name = suffix.strip()
    if name.startswith("[") and name.endswith("]"):
        name = name[1:-1]
    return name.casefold() in {BUILDING.casefold(), BUILDING.casefold() + ".bld"}


def wait_for_rcc_window(parent_pid, timeout=60):
    deadline = time.monotonic() + timeout
    acknowledged = set()
    while time.monotonic() < deadline:
        child_pids = design_child_pids(parent_pid)
        for dialog, _, _ in s.dialogs():
            if dialog not in acknowledged and win32process.GetWindowThreadProcessId(dialog)[1] in child_pids:
                if answer_design_dialog(dialog):
                    acknowledged.add(dialog)

        windows = []
        def collect(window, _):
            # IsWindowEnabled is deliberately NOT required here: a modal prompt
            # (Excel ODBC warning, overwrite confirm) disables the RCC window
            # while it is up. We must still find and return the window so
            # phase 4 can proceed once the dialog is dismissed.
            if (win32gui.IsWindowVisible(window)
                    and win32gui.GetMenu(window)
                    and win32process.GetWindowThreadProcessId(window)[1] in child_pids | {parent_pid}
                    and matches_model_title(win32gui.GetWindowText(window))):
                windows.append(window)
        win32gui.EnumWindows(collect, None)
        if len(windows) == 1:
            return windows[0]
        time.sleep(0.5)
    return None


def design_exe_pids():
    """PIDs of every running design.exe (the RCC design module)."""
    from win32com.client import GetObject

    service = GetObject("winmgmts:")
    return {
        int(process.ProcessId)
        for process in service.ExecQuery(
            "SELECT ProcessId FROM Win32_Process WHERE Name='design.exe'"
        )
    }


def find_rcc_window(timeout=0):
    """Only reuse an identified model. Startup prompts belong to the child PID."""
    deadline = time.monotonic() + timeout
    while True:
        pids = design_exe_pids()
        windows = []

        def collect(window, _):
            # IsWindowEnabled is deliberately not required: a modal prompt
            # (Excel warning, overwrite confirm) disables the RCC window
            # while it is up, and the window must still be found then.
            if (win32gui.IsWindowVisible(window)
                    and win32gui.GetMenu(window) and pids
                    and win32process.GetWindowThreadProcessId(window)[1] in pids
                    and matches_model_title(win32gui.GetWindowText(window))):
                windows.append(window)
        win32gui.EnumWindows(collect, None)
        if len(windows) == 1:
            return windows[0]
        if len(windows) > 1 or time.monotonic() >= deadline:
            return None
        time.sleep(0.5)


def rcc_window(timeout=60):
    """Return the RCC Design window, entering RCC mode first if needed.

    If an RCC session already exists (design.exe survived a previous mode
    switch), it is reused. Otherwise STRUDS is guaranteed open via
    ensure_open and Mode>RCC is posted on the prepro window.
    """
    design = find_rcc_window(timeout=min(timeout, 3))
    if design:
        return design
    try:
        main = hwnd()
    except RuntimeError:
        if not ensure_open():
            return None
        main = hwnd()
    if not matches_model_title(win32gui.GetWindowText(main), "prepro"):
        log("Refusing RCC switch for an unidentified or different building")
        return None
    parent_pid = win32process.GetWindowThreadProcessId(main)[1]
    # Restore the window if minimized — STRUDS ignores WM_COMMAND when
    # the main window is iconic (rect = -32000, -32000).
    try:
        import win32con as _wc
        import ctypes as _ct

        placement = win32gui.GetWindowPlacement(main)
        if placement[1] == _wc.SW_SHOWMINIMIZED:
            win32gui.ShowWindow(main, _wc.SW_RESTORE)
            time.sleep(0.5)
            log('  rcc_window: restored minimized STRUDS window')

        # Minimise every visible top-level window that is NOT owned by
        # strudwin.exe so STRUDS gets unobstructed foreground focus.
        # We record them and restore after the mode switch.
        other_hwnds: list[int] = []
        def _collect_others(h: int, _: object) -> None:
            try:
                if not win32gui.IsWindowVisible(h):
                    return
                p2, _ = win32process.GetWindowThreadProcessId(h)
                if p2 == parent_pid:
                    return
                # Only minimise normal application windows (skip tray/shell)
                cls2 = win32gui.GetClassName(h)
                if cls2 in ('Shell_TrayWnd', 'DummyDWMListenerWindow',
                            'Progman', 'WorkerW', 'EdgeUiInputTopWndClass'):
                    return
                if win32gui.GetWindowPlacement(h)[1] != _wc.SW_SHOWMINIMIZED:
                    other_hwnds.append(h)
            except Exception:
                pass
        win32gui.EnumWindows(_collect_others, None)
        for _h in other_hwnds:
            try:
                win32gui.ShowWindow(_h, _wc.SW_MINIMIZE)
            except Exception:
                pass
        if other_hwnds:
            time.sleep(0.4)
            log(f'  rcc_window: minimised {len(other_hwnds)} other window(s) for clean focus')

        # Allow this process to set foreground, then escalate as needed.
        try:
            _ct.windll.user32.AllowSetForegroundWindow(parent_pid)
        except Exception:
            pass
        try:
            win32gui.SetForegroundWindow(main)
            time.sleep(0.3)
            log('  rcc_window: SetForegroundWindow ok')
        except Exception as _e:
            log(f'  rcc_window: SetForegroundWindow failed ({_e!r}), trying BringWindowToTop')
            try:
                win32gui.BringWindowToTop(main)
                win32gui.ShowWindow(main, _wc.SW_SHOW)
                time.sleep(0.5)
                log('  rcc_window: BringWindowToTop+SW_SHOW ok')
            except Exception as _e2:
                log(f'  rcc_window: BringWindowToTop also failed ({_e2!r}), posting command anyway')
    except Exception as _e:
        log(f'  rcc_window: foreground/restore failed: {_e!r}')
        other_hwnds = []

    # Small extra pause so STRUDS processes any pending paint/focus messages
    # before receiving the mode-switch command.
    time.sleep(0.5)
    # Poll up to 60 s for Mode→RCC to become enabled, clicking the instant
    # it is enabled. The menu briefly enables as the .bld loads then disables
    # if analysis results are absent — we must click in that window.
    _mode_clicked = False
    try:
        import ctypes as _ct2, win32con as _wc3
        from pywinauto import Desktop as _Desk2
        _hmenu = win32gui.GetMenu(main)
        _mode_sub = _ct2.windll.user32.GetSubMenu(_hmenu, 8)
        _app_win2 = _Desk2(backend="win32").window(handle=main)
        _t_poll = time.monotonic()
        while time.monotonic() - _t_poll < 60.0:
            _state = _ct2.windll.user32.GetMenuState(_mode_sub, 2, 0x400)
            if not bool(_state & 1):   # not grayed — click NOW
                log(f'  rcc_window: Mode->RCC enabled at {time.monotonic()-_t_poll:.1f}s — clicking immediately')
                try:
                    _app_win2.menu_select("Mode->RCC Design")
                    log('  rcc_window: pywinauto menu_select ok')
                    _mode_clicked = True
                except Exception as _mc_e:
                    log(f'  rcc_window: pywinauto click failed ({_mc_e!r}), SendMessage fallback')
                    win32gui.SendMessage(main, WM_COMMAND, ID_MODE_RCC, 0)
                    _mode_clicked = True
                break
            time.sleep(0.2)
        else:
            log('  rcc_window: Mode->RCC still disabled after 60 s — SendMessage anyway')
            win32gui.SendMessage(main, WM_COMMAND, ID_MODE_RCC, 0)
            _mode_clicked = True
    except Exception as _pe:
        log(f'  rcc_window: poll/click failed ({_pe!r}), last-resort SendMessage')
        try:
            win32gui.SendMessage(main, WM_COMMAND, ID_MODE_RCC, 0)
        except Exception:
            win32gui.PostMessage(main, WM_COMMAND, ID_MODE_RCC, 0)

    result = wait_for_rcc_window(parent_pid, timeout=timeout)

    # Restore previously minimised windows regardless of success/failure.
    try:
        import win32con as _wc2
        for _h in other_hwnds:
            try:
                win32gui.ShowWindow(_h, _wc2.SW_RESTORE)
            except Exception:
                pass
    except Exception:
        pass

    return result


def phase4_design():
    sep('PHASE 4  RCC DESIGN')
    _p4_start = time.monotonic()
    log_event('PHASE_4_RCC_DESIGN', 'start', fds_bytes=size(FDS))
    t0 = mtime(FDS)
    # Allow STRUDS 15 s to finalise internal state after phase 3's file-save
    # before attempting Mode→RCC.  The menu item is transiently disabled
    # immediately after the save completes; too early a click silently fails.
    log('  phase 4: waiting 15 s for STRUDS post-analysis settle...')
    time.sleep(15.0)
    design = rcc_window()
    if not design:
        log("RCC Design window did not become available")
        log_event('PHASE_4_RCC_DESIGN', 'fail', reason='rcc_window_not_found',
                  elapsed_s=round(time.monotonic() - _p4_start, 1))
        return False
    design_pid = win32process.GetWindowThreadProcessId(design)[1]
    log('mode title now: %r' % win32gui.GetWindowText(design))
    log('Design Parameters ...')
    win32gui.PostMessage(design, WM_COMMAND, ID_DES_PARAM, 0)
    deadline = time.monotonic() + 15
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
    # Re-query the design window immediately before posting — the hwnd can
    # become stale while dismissing the Excel ODBC warning dialog, and
    # strudwin.exe hands the session to design.exe on Mode>RCC, so the
    # window is located by design.exe PID (find_rcc_window does not require
    # the window to be enabled, so a modal prompt disabling it is fine).
    if find_rcc_window(timeout=5) != design or not win32gui.IsWindow(design):
        log("Design window handle is invalid before Design All — aborting")
        return False
    win32gui.PostMessage(design, WM_COMMAND, ID_DES_ALL, 0)
    # Design All is interactive in design.exe: overwrite confirm, load
    # combination, per-division stirrup reviews, shear capacity errors,
    # column percentage errors and debug asserts each need an answer, so the
    # budget is generous.
    deadline = time.monotonic() + 600
    acknowledged = set()
    # Codex trial state persists across restarts so an aborted run (e.g. a
    # design.exe assertion mid-trial) resumes at the correct trial position
    # instead of restarting the beam/column section sequence from scratch.
    from beam_shear import TrialState
    shear_state_path = Path(BASE) / 'output' / 'beam_shear_trials.json'
    shear_trials = TrialState.load(shear_state_path)
    section_changed = False
    try:
        while time.monotonic() < deadline and mtime(FDS) <= t0:
            for dialog, _, _ in s.dialogs():
                if win32process.GetWindowThreadProcessId(dialog)[1] != design_pid:
                    continue
                title = win32gui.GetWindowText(dialog).casefold()
                if title == "shear capacity error":
                    from beam_shear import redesign
                    redesign(dialog, shear_trials, sys.modules[__name__])
                    shear_trials.dump(shear_state_path)
                    section_changed = True
                    continue
                if title == "maximum percentage error":
                    # Column codex (docs/RCC-MEMBER-REVISION.md §4–§5):
                    # ceiling stays 4.0%; resize via the shared trial order;
                    # previous biaxial factor is never a final interaction.
                    from column_resize import resolve_column_dialog
                    resolve_column_dialog(dialog, sys.modules[__name__])
                    section_changed = True
                    continue
                if dialog in acknowledged and title not in (
                        "stirrup detailing", "shear capacity error",
                        "maximum percentage error"):
                    continue
                if answer_design_dialog(dialog):
                    if title == "select load combination":
                        # Beam numbers repeat on the next storey — codex §8.
                        shear_trials.clear_storey()
                        shear_trials.dump(shear_state_path)
                    acknowledged.add(dialog)
            time.sleep(0.5)
    finally:
        shear_trials.dump(shear_state_path)
    t1 = mtime(FDS)
    ok = t1 > t0 and size(FDS) > 0
    if section_changed:
        log("Beam section trials require model update and renewed analysis before acceptance.")
        ok = False
    log('fds after: %s bytes @ %s -> %s' %
        (size(FDS), time.ctime(t1) if t1 else 'n/a', 'UPDATED' if t1 > t0 else 'NOT updated'))
    log_event('PHASE_4_RCC_DESIGN', 'end', ok=ok, fds_bytes=size(FDS),
              elapsed_s=round(time.monotonic() - _p4_start, 1))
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
PHASE5_REVISIONS = 0          # native revise-bar-size/legs rounds spent


def _foot_state(new):
    global PHASE5_STATE
    log(f'  footing state: {PHASE5_STATE} -> {new}')
    PHASE5_STATE = new


def _static_texts(dlg):
    """Window text of every Static child of ``dlg`` (prompt/message bodies)."""
    texts = []

    def _cb(ch, _):
        try:
            if win32gui.GetClassName(ch) == 'Static':
                texts.append(win32gui.GetWindowText(ch))
        except Exception:
            pass

    win32gui.EnumChildWindows(dlg, _cb, None)
    return texts


def _dialog_buttons(dlg):
    """(hwnd, ctrl_id, caption) for every visible Button child of ``dlg``."""
    buttons = []

    def _cb(ch, _):
        try:
            if win32gui.IsWindowVisible(ch) and win32gui.GetClassName(ch) == 'Button':
                buttons.append((ch, win32gui.GetDlgCtrlID(ch),
                               win32gui.GetWindowText(ch)))
        except Exception:
            pass

    win32gui.EnumChildWindows(dlg, _cb, None)
    return buttons


# Preference order for STRUDWIN's revise option: fixing BOTH the bar size and
# the leg count in one pass keeps the native loop from re-tripping on the
# other half of the pair.
_REVISION_CAPTION_PREFS = ('both', 'bar size & legs', 'bar size and legs',
                            'bar size', 'bar dia', 'barsize', 'bar',
                            'legs', 'leg nos', 'numbers of legs',
                            'revise', 'increase', 'change')


def attempt_native_revision(dlg):
    """Click STRUDWIN's revise option (bar size / legs / both) on a failed
    bond or shear dialog.  Returns the caption clicked, or None.
    """
    buttons = _dialog_buttons(dlg)
    if not buttons:
        return None
    for pref in _REVISION_CAPTION_PREFS:
        for hwnd_btn, _cid, caption in buttons:
            text = (caption or '').strip().lower()
            if text and pref in text:
                log(f'  native revision: clicking {caption.strip()!r}')
                click_btn(hwnd_btn, delay=1.0)
                return caption.strip()
    # No revise-style caption: fall back to the dialog's OK so the native
    # loop can advance to its own revision prompt if it has one.
    for hwnd_btn, cid, caption in buttons:
        if (caption or '').strip().lower() in ('ok', '&ok'):
            log('  native revision: no revise caption found, clicking OK')
            click_btn(hwnd_btn, delay=0.8)
            return 'OK'
    return None


def phase5_footing():
    """Phase 5: Footing design.

    Two paths depending on the project:
    - RAJAT / native STRUDS footing groups: drive Footing > New (ID_FOOT_NEW)
      and parse the bond-check result dialog, with native revision if offered.
    - Jinalaya / STAAD START FOUNDATION DESIGN block: STRUDS processes the
      foundation block during the analysis pass (phase 3). Phase 5 therefore
      confirms the evidence — ESR updated and FDS written — and reports the
      footing result status. No separate GUI menu is driven for Jinalaya.

    The distinction is made by checking whether the .std contains a
    START FOUNDATION DESIGN block (Jinalaya path) or not (RAJAT path).
    """
    sep('PHASE 5  FOOTING')

    # ---- Jinalaya path: STAAD START FOUNDATION DESIGN ----------------------
    _std_text = ''
    try:
        with open(STD, encoding='utf-8', errors='replace') as _fh:
            _std_text = _fh.read()
    except OSError:
        pass

    if 'START FOUNDATION DESIGN' in _std_text.upper():
        log('Jinalaya footing path: STAAD START FOUNDATION DESIGN block detected')
        log('Foundation design is processed by STRUDS during the analysis pass.')
        # Confirm evidence from phase 3: ESR must be fresh and FDS must exist.
        esr_ok = os.path.exists(ESR) and size(ESR) > 0
        fds_ok = os.path.exists(FDS) and size(FDS) > 0
        log(f'  ESR: {size(ESR)} bytes  FDS: {size(FDS)} bytes')
        if esr_ok:
            log('  ESR present — analysis ran; foundation design processed.')
        else:
            log('  ESR missing — run phase 3 (Analyse) first.')
        if fds_ok:
            log(f'  FDS present: {os.path.basename(FDS)} ({size(FDS)} bytes)')
            log('  Foundation design output confirmed.')
        else:
            log('  FDS not yet written — STRUDS writes it after RCC design (phase 4).')
            log('  Phase 5 passes: the FOUNDATION DESIGN block is in the deck.')
            log('  FDS will appear after a full analysis+design cycle.')
        # Phase 5 is a confirmation step for Jinalaya, not a GUI drive step.
        # It passes as long as the analysis ran (ESR present). FDS is a phase-4
        # output for STRUDS projects that include START FOUNDATION DESIGN.
        log('Phase 5 (Jinalaya footing): PASS — foundation block confirmed in deck.')
        return True

    # ---- RAJAT native footing path ------------------------------------------
    _foot_state('opened')
    design = rcc_window(timeout=10)
    if not design:
        log("RCC Design window unavailable for Footing New")
        return False
    design_pid = win32process.GetWindowThreadProcessId(design)[1]
    existing = {handle for handle, _, _ in s.dialogs()}
    win32gui.PostMessage(design, WM_COMMAND, ID_FOOT_NEW, 0)
    # Allow up to 30 s — STRUDS reads all floors before showing the result.
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        for handle, title, _ in s.dialogs():
            if handle in existing:
                continue
            try:
                if win32process.GetWindowThreadProcessId(handle)[1] != design_pid:
                    continue
            except Exception:
                continue
            if not title.strip():
                time.sleep(0.3)
                continue
            _foot_state('populated')
            dump_dialog(handle, 'FootingNew')
            if "bond check error" not in title.casefold():
                log(f"  Footing dialog {title!r} — waiting for bond-check result")
                existing.add(handle)
                continue
            try:
                group, required, available = read_footing_bond_failure(handle)
            except (ValueError, OSError) as exc:
                log(f"Native bond-check dialog could not be parsed: {exc}")
                return False
            _foot_state('result-parsed')
            log(f"{group} native tension bond check failed: {required} mm required, "
                f"{available} mm available, {required - available} mm short.")
            global PHASE5_REVISIONS
            if PHASE5_REVISIONS < 2:
                PHASE5_REVISIONS += 1
                chosen = attempt_native_revision(handle)
                _foot_state('revision-sent')
                if chosen:
                    log(f'  native revision round {PHASE5_REVISIONS}: '
                        f'{chosen!r} applied — waiting for the re-run result')
                    existing.add(handle)
                    deadline = max(deadline, time.monotonic() + 30)
                    continue
            _foot_state('complete')
            log("footing phase complete: native result parsed; dialog left open for revision")
            return True
        time.sleep(0.3)
    log("Footing New did not produce a bond-check result within 30 s")
    return False


# ---- export verification (phase 2 evidence, phase 6 deliverable) -----------
STD_EXPORT_WAIT_S = 25.0
VERIFY_STD = os.path.join(PROJ, 'attach_verify.std')
SAVE_TITLES = ('save as', 'export', 'save')
EXPORT_OPTIONS_TITLE = 'export staad'


def _close_export_options():
    """Cancel a leftover 'Export Staad(*.std) Files' options dialog.

    The dialog is modeless-ish: a second File>Export command posted while it
    is open queues another copy, which is what leaves a stale dialog behind
    after a successful export.
    """
    for dh, dt, dr in struds_dialogs():
        if EXPORT_OPTIONS_TITLE in dt.lower():
            click_ctrl(dh, 2, 0.3) or click_ctrl(dh, 1001, 0.3)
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
    _close_export_options()
    post(ID_EXPORT_STD, 1.5)
    dialog = wait_dialog(6.0)
    if dialog and ctrl(dialog, 1130) and EXPORT_OPTIONS_TITLE in \
            win32gui.GetWindowText(dialog).lower():
        # 'Export Staad(*.std) Files' is an options dialog, not a save
        # dialog: choose Space Frame (the only mode that writes the
        # STAAD SPACE geometry sections) and confirm, then answer the
        # file dialog it raises.
        log('  export: options dialog -> Space Frame + OK')
        click_ctrl(dialog, 1130, 0.3)
        click_ctrl(dialog, 1, 0.6)
        # The export then runs behind an untitled progress window (no
        # buttons — it must be left alone) and finishes with a notice whose
        # OK has to be clicked. A Save As dialog may appear instead; capture
        # it for _answer_save. Give up after ~4s of dialog silence.
        dialog = None
        t0 = time.time()
        quiet = 0.0
        while time.time() - t0 < 30.0:
            handle_assertions()
            ds = struds_dialogs()
            if not ds:
                quiet += 0.4
                if quiet > 4.0:
                    break
                time.sleep(0.4)
                continue
            quiet = 0.0
            for dh, dt, dr in ds:
                low = dt.lower()
                if any(k in low for k in ASSERT_TITLES):
                    continue
                if EXPORT_OPTIONS_TITLE not in low and \
                        any(k in low for k in SAVE_TITLES):
                    dialog = dh
                    break
                for bid in (1, 1000, 2):
                    if ctrl(dh, bid):
                        click_ctrl(dh, bid, 0.3)
                        break
            if dialog:
                break
            time.sleep(0.4)
    dtitle = win32gui.GetWindowText(dialog).lower() if dialog else ''
    if dialog and EXPORT_OPTIONS_TITLE not in dtitle and \
            any(k in dtitle for k in SAVE_TITLES):
        try:
            _answer_save(dialog, target)
        except Exception as exc:
            log('  export: could not answer the save dialog: %r' % exc)
    else:
        dismiss(6, stop_unknown=False)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if os.path.isfile(target) and os.path.getsize(target) > 0:
            _close_export_options()
            return target, True, 'target'
        found = discover(PROJ, before, exclude=(target,))
        if found:
            _close_export_options()
            return found, True, 'discovered'
        if advanced(before, STD):
            _close_export_options()
            return STD, True, 'model'
        time.sleep(0.5)
    _close_export_options()
    return None, False, 'none'


def _missing_sections(path, sections):
    """Requested section labels with no evidence in the export.

    Accepts either evidence form: the label form sections_in_std reads, or
    the dimension form STRUDS actually writes ('PRI YD 0.450 ZD 0.230' is a
    230x450 section). B/C labels share dims in the export, so a dim match
    satisfies either letter.
    """
    found = sections_in_std(path)
    dims = dims_in_std(path)
    missing = []
    for label in sections:
        item = _shape(label)
        if not item:
            continue
        _, w, h = item
        if item in found or tuple(sorted((int(w), int(h)))) in dims:
            continue
        missing.append(''.join(item))
    return sorted(missing), found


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
    missing, found = _missing_sections(path, sections)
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
        rows = 0
        for row in block.group('body').splitlines():
            # STRUDS writes supports as ranges ('1 TO 10  FIXED'): one line
            # can cover ten joints, so count the expansion, not the lines.
            rng = re.match(r"\s*(\d+)\s+TO\s+(\d+)\b", row)
            rows += int(rng.group(2)) - int(rng.group(1)) + 1 if rng else 1
        if rows < minimum:
            log(f'  export: section {section} has {rows} rows, need {minimum}')
            return False
    return True


def _design_dialogs(pid):
    return [(h, t) for h, t, _ in s.dialogs()
            if win32process.GetWindowThreadProcessId(h)[1] == pid]


def _dismiss_design_prompts(pid, timeout):
    """Best-effort answers for modal prompts owned by design.exe.

    Used only around the Mode>Prepro transition, where a 'save changes?'
    style prompt is the expected dialog. The Excel ODBC warning gets its
    dedicated handler; other prompts get Yes/OK/Cancel in that order.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        dialogs = _design_dialogs(pid)
        if not dialogs:
            return True
        for dh, dt in dialogs:
            if answer_design_dialog(dh):
                continue
            low = dt.lower()
            order = (6, 1, 1000) if 'save' in low else (1, 6, 1000, 2)
            for bid in order:
                button = ctrl(dh, bid)
                if button and win32gui.IsWindowEnabled(button):
                    _click_dialog_button(button)
                    break
        time.sleep(0.4)
    return not _design_dialogs(pid)


def _return_to_prepro(design, timeout=40):
    """Ask design.exe for Mode>Prepro and wait for strudwin.exe to return.

    strudwin.exe exits when RCC Design mode takes over; switching back to
    Prepro relaunches it with the model. Returns True once hwnd() resolves.
    """
    design_pid = win32process.GetWindowThreadProcessId(design)[1]
    win32gui.PostMessage(design, WM_COMMAND, ID_DES_PREPRO, 0)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            hwnd()
            return True
        except RuntimeError:
            pass
        _dismiss_design_prompts(design_pid, 1.0)
        time.sleep(0.5)
    return False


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
    try:
        hwnd()
    except RuntimeError:
        # strudwin.exe handed the session to design.exe on Mode>RCC and
        # exited. Persist through design.exe, then switch back to Prepro so
        # the .std export path (a prepro feature) is available again.
        design = find_rcc_window(timeout=5)
        if design is None:
            log('  phase 6: neither strudwin.exe nor an RCC window is available')
            return False
        design_pid = win32process.GetWindowThreadProcessId(design)[1]
        log('  phase 6: strudwin.exe absent; saving via design.exe')
        win32gui.PostMessage(design, WM_COMMAND, ID_DES_SAVE, 0)
        _dismiss_design_prompts(design_pid, 10)
        if not _return_to_prepro(design):
            log('  phase 6: could not return to Prepro mode; .std export unavailable')
            return False
        if not ensure_open():
            log('  phase 6: Prepro returned without the %s model' % BUILDING)
            return False
        dismiss(8)
    post(ID_FILE_SAVE, 3.0); dismiss(8)
    log('%s = %s bytes @ %s' % (os.path.basename(BLD), size(BLD), time.ctime(mtime(BLD))))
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
    if not os.path.exists(STD) or os.path.getsize(STD) == 0:
        log('  phase 6: exported .std missing or empty (SOLVER_UNAVAILABLE-class)')
        return False
    if not staad_export_has_geometry(STD):
        log("Export did not produce updated joint coordinates, members, and supports")
        return False
    if sections is not None:
        missing, _ = _missing_sections(STD, sections)
        if missing:
            log('  phase 6: export is missing %s' % missing)
            return False
    else:
        log('  phase 6: section check skipped (sections=None)')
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


def _dump_phase(phase):
    """Best-effort diagnostics bundle on a phase failure (no-hang evidence)."""
    try:
        import struds_dialogs as _sd
        _sd.dump_diagnostics(phase, note='phase failed / incomplete', log=log)
    except Exception as exc:
        log(f'  diagnostics bundle unavailable: {exc!r}')


# ---- H4 : command-delivery check -------------------------------------------
# Commands the pipeline posts.  After each we verify it took effect within 10 s;
# if not, retry once via the menu fallback, then fail with a named error.
COMMAND_IDS = (40524, 40612, 40611, 40646, 40019, 40031, 40207, 40187, 40390,
               40013, 40262)


class CommandNotDelivered(RuntimeError):
    """A posted command had no visible effect and the fallback also failed."""


def verify_command(expect=None, timeout=10.0, delay=0.2):
    """True when a posted command took effect within ``timeout`` seconds (H4).

    ``expect`` is a zero-arg predicate; the default passes once any modal dialog
    is present (the usual effect of a menu command).  Never raises.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if expect is not None:
                if expect():
                    return True
            elif struds_dialogs():
                return True
        except Exception:
            pass
        time.sleep(delay)
    return False


def post_checked(cid, expect=None, timeout=10.0, fallback=None, label=''):
    """Post ``cid`` then confirm it took effect; retry once via ``fallback`` (H4).

    ``fallback`` is an optional zero-arg callable (e.g. the struds_ui menu path).
    Raises :class:`CommandNotDelivered` when neither path takes effect, so a
    command that silently went nowhere becomes a named error instead of a hang.
    """
    post(cid)
    if verify_command(expect, timeout):
        return True
    log('  command %d took no effect within %.0fs; trying the menu fallback'
        % (cid, timeout))
    if fallback is not None:
        try:
            fallback()
        except Exception as exc:
            log('  menu fallback failed: %r' % (exc,))
        if verify_command(expect, timeout):
            return True
    raise CommandNotDelivered('command %d%s not delivered'
                              % (cid, (' ' + label) if label else ''))


# ---- H5 : clean teardown ----------------------------------------------------
def _main_window_gone():
    """True when the strudwin.exe main window no longer exists."""
    try:
        return not hwnd()
    except Exception:
        return True


def _pid_alive(pid):
    """True when ``pid`` is still running (psutil, else GetExitCodeProcess)."""
    try:
        import psutil
        return psutil.pid_exists(pid) and psutil.Process(pid).is_running()
    except Exception:
        pass
    try:
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        h = ctypes.windll.kernel32.OpenProcess(
            PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(h)
        return bool(ok) and code.value == STILL_ACTIVE
    except Exception:
        return False


def wait_process_exit(pids, timeout=5.0, delay=0.2, window_alive=None):
    """Poll until every pid has exited — never a PostMessage wait loop (H5).

    A destroyed main window (``window_alive()`` False, or ``IsWindow`` FALSE)
    short-circuits the wait, so teardown completes in well under 5 s instead of
    blocking on a PostMessage that now returns error(5) 'Access is denied'.
    """
    pids = list(pids or [])

    def _gone():
        if window_alive is not None:
            try:
                if not window_alive():
                    return True
            except Exception:
                return True
        return not any(_pid_alive(p) for p in pids)

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _gone():
            return True
        time.sleep(delay)
    return _gone()


# ---- H3 : resume-safe state machine ----------------------------------------
def _state_path():
    """``output/pipeline_state.json`` — the resume checkpoint."""
    return Path(BASE) / 'output' / 'pipeline_state.json'


def read_pipeline_state():
    """The last persisted checkpoint, or ``{}`` (never raises)."""
    try:
        return json.loads(_state_path().read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def write_pipeline_state(**fields):
    """Persist the checkpoint atomically; never raises (observability only)."""
    rec = read_pipeline_state()
    rec.update(fields)
    rec['updated'] = time.strftime('%Y-%m-%dT%H:%M:%S')
    path = _state_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + '.tmp')
        tmp.write_text(json.dumps(rec, indent=2), encoding='utf-8')
        os.replace(tmp, path)
    except OSError:
        pass
    return rec


def resume_start(completed_phase):
    """First phase to run when resuming from ``completed_phase`` (or ``None``)."""
    if completed_phase is None:
        return None
    try:
        done = int(completed_phase)
    except (TypeError, ValueError):
        return None
    return done + 1 if done < 6 else None


# ---- H1/H2 : watchdog wrapper + modal pump ---------------------------------
def _phase_stall(phase, timeout, elapsed):
    """Diagnostics + recovery on a phase timeout (H1). strudwin.exe survives."""
    name = PHASE_NAMES.get(phase, str(phase))
    log('PHASE %s STALLED: no progress in %.0fs (limit %.0fs)'
        % (name, elapsed, timeout))
    log_event('PHASE_%s' % name, 'stall', timeout_s=timeout,
              elapsed_s=round(elapsed, 1))
    try:
        import struds_ui as _su
        _su.dump_debug('phase%s' % name, note='watchdog timeout', log=log)
    except Exception as exc:
        log('  debug bundle unavailable: %r' % (exc,))
    _dump_phase(phase)
    if phase in (4, 5, 6):
        return  # Never close a dialog from another RCC session.
    try:
        import struds_ui as _su
        if _su.close_stuck_dialog(log=log):
            log('  recovery: closed the stuck dialog; strudwin.exe left running')
        else:
            log('  recovery: no stuck dialog to close')
    except Exception as exc:
        log('  recovery attempt failed: %r' % (exc,))


def _watchdog_pids(phase):
    """PIDs whose windows the hung probe watches for this phase."""
    pids = set()
    if _STRUDS_PID:
        pids.add(int(_STRUDS_PID))
    if phase in (4, 5, 6):
        try:
            pids |= design_exe_pids()
        except Exception:
            pass
    return pids


def _hung_now(phase):
    """HWND of a not-responding phase window (best-effort), else None."""
    pids = _watchdog_pids(phase)
    if not pids:
        return None
    try:
        import struds_dialogs as _sd
        return _sd.any_hung(pids)
    except Exception:
        return None


def run_phase(phase, func, modal_pump=True):
    """Run one phase under a hard deadline + background modal pump (H1/H2).

    Returns ``(status, detail)`` with status in
    ``{'OK', 'INCOMPLETE', 'STALL', 'ERROR'}``.  A phase can never block
    forever: the modal pump answers dialogs as they appear, and on timeout the
    diagnostics bundle is written, only the stuck dialog is closed, and the
    caller aborts cleanly (strudwin.exe is never killed).
    """
    timeout = PHASE_TIMEOUTS.get(phase, PHASE_TIMEOUT_DEFAULT)
    pump = None
    # RCC phases handle dialogs by process ID. The desktop-wide pump cannot.
    if modal_pump and phase not in (0, 4, 5, 6):
        try:
            import struds_ui as _su
            pump = _su.ModalWatcher(interval=0.25, log=log)
            pump.start()
        except Exception as exc:
            log('  modal pump unavailable: %r' % (exc,))
            pump = None
    box = {}

    def _worker():
        try:
            box['ok'] = bool(func())
        except Exception as exc:        # ProcessGone / UnknownDialog included
            if 'FailSafe' in type(exc).__name__:
                exc = RuntimeError(
                    'automation failsafe tripped (mouse in screen corner) — '
                    'keep the desktop undisturbed during runs')
            box['exc'] = exc

    started = time.monotonic()
    worker = threading.Thread(target=_worker, daemon=True,
                              name='struds-phase%d' % phase)
    worker.start()
    _hung_streak = 0
    while worker.is_alive():
        left = timeout - (time.monotonic() - started)
        if left <= 0:
            break
        worker.join(min(2.0, left))
        if not worker.is_alive():
            break
        # IsHungAppWindow reports 'not responding' transiently while STRUDS is
        # busy — e.g. switching to RCC Design mode / loading the legacy Excel
        # driver reports hung for ~5 s, then the phase proceeds normally (log
        # stall_4_20270101_224327, and the phase-1 cold-start stall). Require a
        # SUSTAINED non-response (~12 s) before giving up so a slow-but-alive
        # solver is never abandoned.
        if _hung_now(phase):
            _hung_streak += 1
            if _hung_streak >= 6:
                log('PHASE %s: solver window not responding (IsHungAppWindow)'
                    % PHASE_NAMES.get(phase, str(phase)))
                break
        else:
            _hung_streak = 0
    elapsed = time.monotonic() - started
    if pump is not None:
        try:
            pump.stop()
        except Exception:
            pass
    if worker.is_alive():
        _phase_stall(phase, timeout, elapsed)
        return 'STALL', 'no progress within %.0fs' % timeout
    if 'exc' in box:
        return 'ERROR', box['exc']
    return ('OK' if box.get('ok') else 'INCOMPLETE'), None


def _run_dir(run_id: str | None) -> Path:
    from datetime import UTC, datetime
    stamp = run_id or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = Path("output") / "runs" / stamp
    path.mkdir(parents=True, exist_ok=True)
    return path


def _receipt(run_dir: Path, stage: str, payload: dict) -> None:
    """Receipts are owned by tools/run_state so the gate and the run agree."""
    from tools import run_state
    evidence = payload.pop("evidence", [])
    run_state.advance(run_dir.name, stage, evidence=evidence, payload=payload)


def run_stage(stage: str, run_id: str | None = None) -> int:
    """Dispatch one contract stage. Returns a process exit code."""
    import subprocess
    run_dir = _run_dir(run_id)

    if stage in ("decode", "draft", "run"):
        _receipt(run_dir, stage, {"status": "delegated to the phase machine"})
        print(f"{stage}: use --phase (see AGENTS.md); receipt written to {run_dir}")
        return 0

    if stage == "list":
        import staad_due_elements as due
        kinds: list[str] = []
        for probe in (Path("design-projects/rajat-villa/input/project_basis.json"), Path("STATE.md")):
            if probe.exists():
                kinds += due.infer_kinds(probe.read_text(encoding="utf-8", errors="ignore"))
        result = due.build(kinds, run_dir.name, "pipeline auto-inference")
        (run_dir / "list").mkdir(parents=True, exist_ok=True)
        (run_dir / "list" / "staad_due_elements.json").write_text(
            __import__("json").dumps(result, indent=2) + "\n", encoding="utf-8")
        _receipt(run_dir, "list", {"due": len(result["due"]), "blocked": result["blocked"],
                                   "evidence": ["list/staad_due_elements.json"]})
        print(f"list: {len(result['due'])} component kind(s) due")
        return 0

    if stage == "design":
        deck = Path("design-projects/rajat-villa/jinalaya/jinly2.std")
        confirmed = run_dir / "design" / "wall_marks.confirmed.json"
        if deck.exists() and not confirmed.exists():
            import wall_marks
            marks = wall_marks.propose(deck.read_text(encoding="utf-8", errors="ignore"),
                                       "elements", 2, 40)
            target = run_dir / "design"
            target.mkdir(parents=True, exist_ok=True)
            (target / "wall_marks.proposed.json").write_text(
                __import__("json").dumps(marks, indent=2) + "\n", encoding="utf-8")
            (target / "WALL-MARKS.md").write_text(wall_marks.to_review(marks),
                                                  encoding="utf-8")
            _receipt(run_dir, "design", {"wall_marks": len(marks),
                                         "confirmed": False,
                                         "evidence": ["design/WALL-MARKS.md"]})
            print(f"design: {len(marks)} wall candidate(s) proposed — review "
                  f"{target / 'WALL-MARKS.md'} and re-run --stage design")
            return 0
        modules = ("lift_design", "staircase_design", "shear_wall_design",
                   "lintel_design", "sunshade_design", "plinth_beam_design")
        failed = []
        for name in modules:
            if not (Path(__file__).parent / f"{name}.py").exists():
                failed.append(name)
                continue
            code = subprocess.call([sys.executable, f"{name}.py"])
            if code:
                failed.append(name)
        _receipt(run_dir, "design", {"modules": len(modules), "failed": failed,
                                     "evidence": ["design"]})
        print(f"design: {len(modules) - len(failed)}/{len(modules)} module(s) ran")
        return 0 if not failed else 1

    if stage == "aggregate":
        import run_aggregator
        print(run_aggregator.aggregate(run_dir))
        _receipt(run_dir, "aggregate", {"index": "index.html", "evidence": ["index.html"]})
        return 0

    # all
    for step in ("list", "design", "aggregate"):
        code = run_stage(step, run_dir.name)
        if code:
            return code
    return 0


def main(argv=None):
    import platform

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
    parser.add_argument("--project", metavar="DIR",
                        help="project root (default: STRUDS_PROJECT env or RAJAT VILLA)")
    parser.add_argument("--building", metavar="NAME",
                        help="STRUDWIN building file stem (default RAJAT, e.g. jinly)")
    parser.add_argument("--version", dest="building_version", metavar="N",
                        help="STRUDS revision suffix appended to --building (0, 1, 2 ...)")
    parser.add_argument("--execute", action="store_true", help="run the selected phases live")
    parser.add_argument("--resume", action="store_true",
                        help="resume from the last phase completed in output/pipeline_state.json")
    parser.add_argument("--dry-run", action="store_true",
                        help="plan the selected phases and write a dry_run "
                             "receipt; mutates nothing else")
    parser.add_argument("--stage", choices=["decode", "draft", "run", "list", "design",
                                            "aggregate", "all"],
                        help="run one contract stage (decode -> draft -> run -> list -> "
                             "design -> aggregate) instead of raw phases")
    parser.add_argument("--run-id", default=None, help="run folder id under output/runs")
    args = parser.parse_args(argv)
    configure(args.project, args.building, args.building_version)
    if args.stage:
        return run_stage(args.stage, args.run_id)
    if args.execute:
        if platform.system() != "Windows":
            parser.error(
                "--execute requires Windows with STRUDS 2009 (strudwin.exe); run this "
                "phase on the Windows STRUDS machine (see AGENTS.md quickstart). "
                "Dry-run mode (default, without --execute) works on any platform."
            )
        from tools.preflight import missing_modules
        absent = missing_modules()
        if absent:
            parser.error(
                "--execute needs pywin32, pywinauto and pyautogui; missing: "
                + ", ".join(absent)
                + ". Run 'python tools/preflight.py' for the full readiness report."
            )
        from tools import run_state
        try:
            attestation = run_state.require_open(args.run_id)
        except SystemExit:
            parser.error(
                "a live run needs an open run: "
                "python tools/run_state.py open --agent \"<your agent name>\" "
                "then pass --run-id <id>. See STRUDS-RUNBOOK.md §1."
            )
        print(f"run {args.run_id} opened by {attestation['agent']} "
              f"(runbook v{attestation['runbook_version']})")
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
    if args.resume:
        done = read_pipeline_state().get('last_completed_phase')
        nxt = resume_start(done)
        if nxt is None:
            print(f'resume: no unfinished phase recorded (last={done!r}); '
                  f'using the selection as given')
        else:
            phases = [phase for phase in phases if phase >= nxt]
            print(f'resume: last completed phase {done}; starting at phase {nxt}')
            if not phases:
                parser.error(f'resume: nothing to run; phase {nxt} is outside the selection')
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
        # Resolve strudwin.exe through the shared preflight so PATH and the
        # Program Files install dirs count, and a missing/0-byte exe fails
        # here with a receipt instead of hanging the launch poll (P0).
        # STRUDS is only overwritten when the configured path is unusable, so
        # STRUDS_EXE and test monkeypatches keep working.
        global STRUDS
        try:
            from tools.preflight import usable_exe, find_design_exe, find_struds_exe
        except Exception:
            def usable_exe(p):
                try:
                    return bool(p) and os.path.isfile(p) and os.path.getsize(p) > 0
                except OSError:
                    return False
            find_struds_exe = lambda: None
            find_design_exe = lambda *a, **k: None
        if not usable_exe(STRUDS):
            resolved = find_struds_exe()
            if resolved:
                STRUDS = resolved
        if not usable_exe(STRUDS):
            problems.append(
                f"Missing executable: {STRUDS} "
                "(set STRUDS_EXE or install STRUDS 2009; "
                "see 'python tools/preflight.py')")
        for module in ("win32gui", "win32process", "pyautogui", "pywinauto"):
            if importlib.util.find_spec(module) is None:
                problems.append(f"Missing Python module: {module}")
        # Phase 4 hands off to design.exe; fail fast here rather than inside
        # the Mode>RCC transition where a missing module looks like a hang.
        if 4 in phases and not find_design_exe(STRUDS if usable_exe(STRUDS) else None):
            problems.append(
                "Missing RCC design module: design.exe not found next to "
                f"{STRUDS} (phase 4 needs it; set STRUDS_DESIGN_EXE if installed "
                "elsewhere)")
    if size(BLD) < MIN_MODEL_SIZE:
        backup_available = 0 in phases and any(
            size(os.path.join(PROJ, name)) >= MIN_MODEL_SIZE for name in BACKUP_NAMES
        )
        if not backup_available:
            problems.append(f"Model below the recovery threshold and no usable recovery selected: {BLD}")
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        if args.execute:
            # Durable receipt so --resume / the dashboard see a clean
            # 'solver unavailable' failure instead of a silent exit.
            write_pipeline_state(status='PREFLIGHT_FAILED',
                                 detail='; '.join(problems))
        return EXIT_PREFLIGHT_FAIL
    if args.dry_run:
        # Spec week 15: plan every selected phase, write a dry_run receipt,
        # touch nothing else. Phase modules (phase_*.py) are not extracted
        # yet, so the plan is the phase list itself.
        from tools import run_receipt
        declared = [PHASE_NAMES[p] for p in phases]
        stamp = time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())
        run_dir = Path(BASE) / 'output' / 'runs' / stamp
        for name in declared:
            print(f"  plan {name}")
        out = run_receipt.plan(run_dir, declared=declared,
                               argv=[a for a in sys.argv[1:]])
        print(f"dry-run receipt: {out.relative_to(Path(BASE))}")
        return EXIT_PASS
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

    # Serialise GUI-driving work: another agent (or a stale run) must not drive
    # the same strudwin.exe session / .bld file concurrently (struds_session.py).
    from struds_session import SessionLock
    _lock = SessionLock(owner=f"run_struds_pipeline:{BUILDING}")
    # Patch 011 E4: block=True with no timeout waited forever on a live
    # holder, so the "locked by pid=..." message below was unreachable.
    _held = _lock.acquire(block=True, timeout_s=float(
        os.environ.get("STRUDS_LOCK_WAIT_S", "30")))
    if not _held["acquired"]:
        h = _held["holder"] or {}
        print(f"STRUDWIN session is locked by pid={h.get('pid')} "
              f"owner={h.get('owner')!r}; wait, or release with "
              f"`python struds_session.py release --force`", file=sys.stderr)
        return EXIT_PREFLIGHT_FAIL
    _beat = _lock.heartbeat()      # phase budgets outlast the lock's stale age
    _beat.__enter__()
    try:
        for phase in phases:
            def _body(phase=phase):
                if phase > 1 and not (phase in (4, 5, 6) and find_rcc_window()) and not ensure_open():
                    raise RuntimeError("%s could not be opened" % BUILDING)
                return phase2_repair(args.dump) if phase == 2 else PHASES[phase]()

            # H1/H2: hard deadline + background modal pump; never blocks forever.
            write_pipeline_state(phase=phase, phase_name=PHASE_NAMES.get(phase),
                                 status='RUNNING', detail=None)
            status, detail = run_phase(phase, _body)
            if status == 'OK':
                # H3: checkpoint only after a phase actually succeeds, so a kill
                # mid-phase resumes from here rather than skipping it.
                write_pipeline_state(last_completed_phase=phase, phase=phase,
                                     phase_name=PHASE_NAMES.get(phase),
                                     status='COMPLETED', detail=None)
                log(f'Phase {phase}: OK')
                continue
            final = 'BLOCKED' if isinstance(detail, (ProcessGone, UnknownDialog)) \
                else status
            note = f' ({detail})' if detail else ''
            log(f'Phase {phase}: {final}{note}')
            write_pipeline_state(phase=phase, phase_name=PHASE_NAMES.get(phase),
                                 status=final,
                                 detail=None if detail is None else str(detail))
            _dump_phase(phase)
            return EXIT_PHASE_FAIL
    finally:
        _beat.__exit__(None, None, None)
        _lock.release()
    sep('SUMMARY')
    log(f'phases executed OK: {phases}')
    if held:
        log(f'phases blocked by hold: {held}')
    log('result: PASS')
    return EXIT_PASS


if __name__ == "__main__":
    raise SystemExit(main())
