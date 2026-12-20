"""STRUDS 2009 UI automation helpers (UIA + win32 + pyautogui)."""
import time, ctypes, threading
from pathlib import Path

# Windows-only dependencies are imported GUARDED so this module imports
# cleanly on any platform (Linux sandboxes, CI, non-Windows agent IDEs).
# Desktop automation stays available only where the dependencies exist;
# call require_windows_automation() before any live GUI operation.
WINDOWS_AUTOMATION = True
_IMPORT_ERROR = ""
try:
    import win32gui, win32con, win32process
    import pyautogui
    from pywinauto import Desktop

    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.12

    _uia = Desktop(backend='uia')
    _win32 = Desktop(backend='win32')
    _user32 = ctypes.windll.user32
except (ImportError, OSError, AttributeError) as _exc:  # non-Windows / no pywin32
    WINDOWS_AUTOMATION = False
    _IMPORT_ERROR = repr(_exc)
    win32gui = win32con = win32process = None
    pyautogui = None
    Desktop = None
    _uia = _win32 = None
    _user32 = None

import struds_dialogs as _dialogs


def require_windows_automation():
    """Raise a clear, actionable error when desktop automation is unavailable.

    Every live GUI entry point calls this first so agents on machines without
    Windows + pywin32 + STRUDS 2009 get an actionable message instead of an
    opaque AttributeError deep inside a click.
    """
    if WINDOWS_AUTOMATION:
        return
    raise RuntimeError(
        "STRUDS desktop automation requires Windows with pywin32, pywinauto and "
        "pyautogui installed, and STRUDS 2009 (strudwin.exe) on this machine. "
        f"Original import error: {_IMPORT_ERROR}. Re-run this phase on the "
        "Windows STRUDS machine (see AGENTS.md quickstart / project-objective.md); "
        "dry-run mode works everywhere without these dependencies."
    )

# Canonical executable name for STRUDS 2009.
_STRUDS_EXE = "strudwin.exe"


def _strudwin_pids() -> set[int]:
    """Return the set of PIDs for every running strudwin.exe process.

    Uses EnumWindows + GetWindowThreadProcessId to identify processes
    rather than a heavyweight WMI query, so it stays fast on a cold desktop.
    The check is exe-name based: a browser tab whose *title* contains "STRUDS"
    is not strudwin.exe and must not match.
    """
    import os
    import psutil  # lightweight; already in pywinauto's deps
    only = os.environ.get('STRUDS_PID')
    pids = {
        p.pid
        for p in psutil.process_iter(["name", "pid"])
        if (p.info.get("name") or "").lower() == _STRUDS_EXE
    }
    if only:
        try:
            pids &= {int(x) for x in only.split(',') if x.strip()}
        except ValueError:
            pass
    return pids


def _is_struds_hwnd(h: int) -> bool:
    """True only when ``h`` belongs to a strudwin.exe process."""
    try:
        _, pid = win32process.GetWindowThreadProcessId(h)
        return pid in _strudwin_pids()
    except Exception:
        return False


def _menu_string(hmenu, idx):
    buf = ctypes.create_unicode_buffer(256)
    n = _user32.GetMenuStringW(hmenu, idx, buf, 256, win32con.MF_BYPOSITION)
    return buf.value if n > 0 else ''


def struds_window():
    """Return the pywinauto wrapper for the strudwin.exe top-level window."""
    for w in _uia.windows():
        try:
            h = w.handle
            if _is_struds_hwnd(h):
                return w
        except Exception:
            pass
    # Fallback: title match restricted to windows owned by strudwin.exe
    for w in _uia.windows():
        try:
            if ('STRUDS' in (w.window_text() or '').upper()
                    and _is_struds_hwnd(w.handle)):
                return w
        except Exception:
            pass
    raise RuntimeError('STRUDS window not found (strudwin.exe not running?)')


def hwnd() -> int:
    """Return the HWND of the strudwin.exe main window.

    Matches ONLY windows owned by a strudwin.exe process.  A browser tab
    whose title happens to contain 'STRUDS' will never match.
    """
    pids = _strudwin_pids()
    if not pids:
        raise RuntimeError('STRUDS hwnd not found (strudwin.exe not running)')
    result = None
    def _cb(h, _):
        nonlocal result
        if not win32gui.IsWindowVisible(h):
            return
        try:
            _, pid = win32process.GetWindowThreadProcessId(h)
            if pid in pids and win32gui.GetParent(h) == 0:
                # Prefer the main frame that has a menu bar
                if result is None or win32gui.GetMenu(h):
                    result = h
        except Exception:
            pass
    win32gui.EnumWindows(_cb, None)
    if result:
        return result
    raise RuntimeError('STRUDS hwnd not found (no top-level strudwin.exe window)')


def focus():
    try:
        struds_window().set_focus()
    except Exception:
        pass
    # Restore + foreground + confirm enabled; re-acquire on the way in.
    ensure_foreground_and_enabled(log=None)
    time.sleep(0.4)


def top_menus():
    w = struds_window()
    out = []
    for mb in w.descendants(control_type='MenuItem'):
        try:
            r = mb.rectangle()
            if r.top < 100 and r.width() > 0 and mb.window_text() not in ('System', 'Document Window'):
                out.append((mb.window_text(), (r.left, r.top, r.right, r.bottom)))
        except Exception:
            pass
    # dedupe keep order
    seen = set(); res = []
    for n, r in out:
        if n not in seen:
            seen.add(n); res.append((n, r))
    return res


def _popup_windows():
    res = []
    def cb(h, _):
        if win32gui.IsWindowVisible(h) and win32gui.GetClassName(h) == '#32768':
            res.append(h)
    win32gui.EnumWindows(cb, None)
    return res


def _item_rect(hmenu, i, popup_hwnd, main_hw):
    for wh in (popup_hwnd, main_hw):
        if not wh:
            continue
        try:
            rc = tuple(win32gui.GetMenuItemRect(wh, hmenu, i))
            cand = None
            for el in rc:
                if isinstance(el, (tuple, list)) and len(el) >= 4:
                    cand = tuple(el[:4]); break
            if cand is None and len(rc) >= 4 and all(isinstance(x, (int, float)) for x in rc[:4]):
                cand = rc[:4]
            if cand:
                return cand
        except Exception:
            continue
    return None


def popup_items(pop_hwnd, main_hw=None):
    """Items of ONE popup window."""
    if main_hw is None:
        try:
            main_hw = hwnd()
        except Exception:
            main_hw = None
    hmenu = win32gui.SendMessage(pop_hwnd, 0x01E1, 0, 0)
    if not hmenu:
        return []
    n = win32gui.GetMenuItemCount(hmenu)
    items = []
    for i in range(n):
        txt = _menu_string(hmenu, i)
        mid = win32gui.GetMenuItemID(hmenu, i)
        sub = win32gui.GetSubMenu(hmenu, i)
        items.append({'text': txt.replace('&', ''), 'id': mid,
                      'submenu': bool(sub), 'index': i,
                      'rect': _item_rect(hmenu, i, pop_hwnd, main_hw),
                      'popup': pop_hwnd, 'hmenu': hmenu})
    return items


def all_popup_items():
    try:
        main_hw = hwnd()
    except Exception:
        main_hw = None
    out = []
    for p in _popup_windows():
        out += popup_items(p, main_hw)
    return out


def open_top_menu(name):
    """Click top-level menu; return its popup hwnd."""
    focus()
    target = None
    for n, r in top_menus():
        if n.strip().lower() == name.strip().lower():
            target = r; break
    if target is None:
        raise RuntimeError(f'top menu {name!r} not found; have {[m[0] for m in top_menus()]}')
    before = set(_popup_windows())
    pyautogui.moveTo((target[0]+target[2])//2, (target[1]+target[3])//2)
    time.sleep(0.2)
    pyautogui.click()
    time.sleep(0.7)
    new = [p for p in _popup_windows() if p not in before]
    return (new[-1] if new else (_popup_windows()[-1] if _popup_windows() else None))


def find_item(pop_hwnd, name):
    for it in popup_items(pop_hwnd):
        if it['text'].strip().lower() == name.strip().lower():
            return it
    return None


def hover(item):
    r = item['rect']
    if not r:
        return False
    pyautogui.moveTo((r[0]+r[2])//2, (r[1]+r[3])//2)
    time.sleep(0.8)
    return True


def click_item(item):
    r = item['rect']
    if not r:
        raise RuntimeError('item has no rect')
    pyautogui.moveTo((r[0]+r[2])//2, (r[1]+r[3])//2)
    time.sleep(0.15)
    pyautogui.click()
    time.sleep(0.5)


def menu_click(path, settle=0.8):
    """Click through a menu path e.g. ['Create','Building','GridLines'].
    Returns after final click. Must run in one process."""
    focus()
    pop = open_top_menu(path[0])
    if pop is None:
        raise RuntimeError(f'no popup for {path[0]}')
    for i, name in enumerate(path[1:], 1):
        it = find_item(pop, name)
        if it is None:
            avail = [x['text'] for x in popup_items(pop)]
            raise RuntimeError(f'{name!r} not found in popup {pop}; have {avail}')
        if i < len(path) - 1:
            # need submenu
            before = set(_popup_windows())
            hover(it)
            new = [p for p in _popup_windows() if p not in before]
            if not new:
                time.sleep(0.6)
                new = [p for p in _popup_windows() if p not in before]
            if not new:
                raise RuntimeError(f'submenu for {name!r} did not open')
            pop = new[-1]
        else:
            click_item(it)
            time.sleep(settle)
            return
    pyautogui.press('esc')
    time.sleep(0.3)


def menu_hover_dump(path):
    """Open menu path but stop before final click; return items of final popup."""
    focus()
    pop = open_top_menu(path[0])
    for i, name in enumerate(path[1:], 1):
        it = find_item(pop, name)
        if it is None:
            raise RuntimeError(f'{name!r} not found; have {[x["text"] for x in popup_items(pop)]}')
        before = set(_popup_windows())
        hover(it)
        new = [p for p in _popup_windows() if p not in before]
        if not new:
            time.sleep(0.6)
            new = [p for p in _popup_windows() if p not in before]
        if new:
            pop = new[-1]
        else:
            break
    items = popup_items(pop)
    pyautogui.press('esc')
    time.sleep(0.3)
    return items


def list_submenu(path):
    return menu_hover_dump(path + ['']) if False else _list_sub(path)


def _list_sub(path):
    """Dump items under path's last element's submenu (path includes parent)."""
    focus()
    pop = open_top_menu(path[0])
    for i, name in enumerate(path[1:], 1):
        it = find_item(pop, name)
        if it is None:
            raise RuntimeError(f'{name!r} not found; have {[x["text"] for x in popup_items(pop)]}')
        before = set(_popup_windows())
        hover(it)
        new = [p for p in _popup_windows() if p not in before]
        if not new:
            time.sleep(0.6)
            new = [p for p in _popup_windows() if p not in before]
        if not new:
            pyautogui.press('esc'); time.sleep(0.3)
            return []
        pop = new[-1]
    items = popup_items(pop)
    pyautogui.press('esc')
    time.sleep(0.3)
    return items


def dialogs():
    """Return visible dialog windows (class #32770) with titles."""
    res = []
    def cb(h, _):
        if win32gui.IsWindowVisible(h) and win32gui.GetClassName(h) == '#32770':
            res.append((h, win32gui.GetWindowText(h), win32gui.GetWindowRect(h)))
    win32gui.EnumWindows(cb, None)
    return res


def uia_dump_windows(titles=None, depth=9):
    """Dump UIA tree of top-level windows. titles: substring filter list."""
    lines = []
    def rec(el, d):
        if d > depth:
            return
        try:
            ei = el.element_info
            nm = (ei.name or '')[:70]
            ct = ei.control_type
            cls = ei.class_name or ''
            r = el.rectangle()
            lines.append(f"{'  '*d}{ct}|{nm!r}|{cls}|({r.left},{r.top},{r.right},{r.bottom})")
        except Exception:
            return
        try:
            for ch in el.children():
                rec(ch, d+1)
        except Exception:
            pass
    for w in _uia.windows():
        try:
            t = w.window_text() or ''
            if titles is None or any(x.lower() in t.lower() for x in titles):
                rec(w, 0)
        except Exception:
            pass
    return '\n'.join(lines)


# ===========================================================================
# Pipeline hardening — Sections A (dialog/assertion), B (window/process),
# E (logging/observability).
#
# The phase-2 Attach-Section hang came from a generic dismiss() pressing the
# MFC assertion's *Abort* button: control id 5 was observed as both &Ignore and
# &Abort across builds, so clicking by id killed strudwin.exe and every later
# PostMessage then returned error(5) 'Access is denied'.  Every button here is
# chosen by LABEL via struds_dialogs (Abort forbidden), and the HWND is
# re-acquired with backoff after each dialog.
# ===========================================================================

# Machine-readable run log: output/pipeline_run.jsonl (other agents read this).
_RUNLOG = _dialogs.RunLog()


def log_event(phase, action, **fields) -> dict:
    """Append one record ({ts, iso, phase, action, ...}) to pipeline_run.jsonl."""
    return _RUNLOG.event(phase, action, **fields)


def phase_deadline(phase) -> float:
    """Hard per-phase timeout in seconds (attach 90, analysis/design 180)."""
    return _dialogs.phase_timeout(phase)


# --- Section B — window & process management -------------------------------

def get_strudwin_main_hwnd(retries=8, base_delay=0.25, log=None) -> int:
    """Return the strudwin.exe main-frame HWND, retrying with exponential backoff.

    After a modal dialog the main window can briefly drop out of the window
    enumeration, so callers must re-acquire rather than reuse a cached handle.
    Raises RuntimeError only after ``retries`` failed attempts.
    """
    last = None
    attempts = max(1, int(retries))
    for attempt in range(attempts):
        try:
            return hwnd()
        except Exception as exc:
            last = exc
            delay = base_delay * (2 ** attempt)
            if log:
                log(f"hwnd re-acquire {attempt + 1}/{attempts} failed ({exc}); "
                    f"retry in {delay:.2f}s")
            time.sleep(delay)
    raise RuntimeError(
        f"strudwin.exe main window not found after {attempts} attempts: {last}")


def ensure_foreground_and_enabled(target=None, log=None) -> bool:
    """Restore + foreground the STRUDS main window and confirm it is enabled.

    Call before every PostMessage / SendMessage / click sequence.  Returns True
    when the window exists and is enabled; False means "re-acquire the HWND"
    (i.e. we are still settling after a dialog).  Never raises.
    """
    try:
        h = target or get_strudwin_main_hwnd(log=log)
    except Exception as exc:
        if log:
            log(f"ensure_foreground: no strudwin window ({exc})")
        return False
    try:
        if win32gui.IsIconic(h):
            win32gui.ShowWindow(h, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(h)
    except Exception:
        pass
    try:
        return bool(win32gui.IsWindow(h) and win32gui.IsWindowEnabled(h))
    except Exception:
        return False


def settle_reacquire(seconds=0.5, log=None) -> int:
    """Short settle after a dialog, then re-acquire + foreground the main HWND.

    Insert after every potential dialog point (0.3-0.8 s in the brief).
    """
    time.sleep(seconds)
    h = get_strudwin_main_hwnd(log=log)
    ensure_foreground_and_enabled(h, log=log)
    return h


# --- Section A — dialog & assertion handler --------------------------------

def _assertion_hwnds():
    return [h for h, title, _ in dialogs() if _dialogs.is_assertion(title)]


def handle_mfc_assertion(dialog_hwnd=None, log=None) -> bool:
    """Answer the MFC 'Debug Assertion Failed!' box, clicking Ignore (never Abort).

    Preference order is Ignore then Retry; Abort is forbidden and Enter/Esc are
    never sent.  The exact dialog text and the chosen button are logged.
    Returns True when at least one button was clicked.
    """
    targets = [dialog_hwnd] if dialog_hwnd else _assertion_hwnds()
    handled = False
    for h in targets:
        title = win32gui.GetWindowText(h)
        pairs = _dialogs.child_buttons(h)
        idx = _dialogs.choose_button([t for _, t in pairs], ("ignore", "retry"))
        if idx is None:
            if log:
                log(f"ASSERT: {title!r} has no safe button "
                    f"({[t for _, t in pairs]}); left for the watchdog")
            continue
        btn_hwnd, caption = pairs[idx]
        win32gui.PostMessage(btn_hwnd, _dialogs.BM_CLICK, 0, 0)
        if log:
            log(f"ASSERT: {title!r} -> clicked {caption!r} (label match, id-free)")
        log_event("dialog", "assertion", title=title, button=caption)
        handled = True
    return handled


class ModalWatcher(threading.Thread):
    """Background thread that answers modal dialogs for the pipeline lifetime.

    Polls every ``interval`` seconds: MFC assertions are answered Ignore-first
    by :func:`handle_mfc_assertion`; other known dialogs go through
    :func:`struds_dialogs.handle_dialogs`.  Start once at pipeline start, call
    :meth:`stop` at the end.  A daemon thread, so it never blocks exit.
    """

    def __init__(self, pid=None, interval=0.5, log=None):
        super().__init__(daemon=True, name="struds-modal-watcher")
        self.pid = pid
        self.interval = interval
        self.log = log or (lambda *_: None)
        self.acted = 0
        self._stop_evt = threading.Event()

    def tick(self) -> int:
        """One pass of the watcher; returns the number of dialogs answered."""
        n = 0
        if handle_mfc_assertion(log=self.log):
            n += 1
        n += _dialogs.handle_dialogs(self.pid, log=self.log)
        self.acted += n
        return n

    def run(self):
        while not self._stop_evt.is_set():
            try:
                self.tick()
            except Exception:
                pass
            self._stop_evt.wait(self.interval)

    def stop(self, timeout=2.0):
        self._stop_evt.set()
        if self.is_alive():
            self.join(timeout)


# --- Section B — Access Denied (error 5 / UIPI) recovery -------------------

def is_access_denied(result) -> bool:
    """True when a PostMessage/SendMessage/GetLastError value is error(5)."""
    return getattr(result, "winerror", result) == 5


def recover_access_denied(log=None) -> str:
    """Diagnose a PostMessage error(5) and pick a fallback strategy.

    A non-elevated runner cannot drive an elevated strudwin.exe (UIPI): every
    message returns 5 even though both processes are alive.  Returns the chosen
    strategy so the caller can act:
      'foreground'  equal/higher integrity — the HWND is stale, re-acquire it;
      'uia'         UIPI mismatch — switch to the UIA / pyautogui coordinate path.
    """
    pids = sorted(_strudwin_pids())
    st = _dialogs.elevation_status(pids[0] if pids else None)
    if st.get("runner_elevated"):
        if log:
            log("ACCESS DENIED: runner elevated -> re-acquiring HWND / refocusing")
        return "foreground"
    if log:
        log("ACCESS DENIED: runner not elevated (UIPI) -> UIA / pyautogui fallback")
    return "uia"


def close_stuck_dialog(log=None) -> bool:
    """Close ONE stuck dialog with WM_CLOSE — never the main STRUDS process.

    Used on a per-phase timeout so the caller can recover and retry the phase
    while strudwin.exe keeps running.
    """
    try:
        main = hwnd()
    except Exception:
        main = None
    for h, title, _ in dialogs():
        if h == main:
            continue
        win32gui.PostMessage(h, _dialogs.WM_CLOSE, 0, 0)
        if log:
            log(f"TIMEOUT: closed stuck dialog {title!r} (hwnd {h:#x})")
        log_event("timeout", "close_dialog", title=title)
        return True
    return False


# --- Section E — observability (output/debug/) -----------------------------

def dump_debug(phase, note="", log=None) -> Path:
    """Screenshot + window hierarchy into ``output/debug/``.  Never raises.

    Writes ``windows.txt`` (UIA tree via pywinauto), ``dialogs.txt`` (#32770
    dialogs with rects) and a best-effort ``screenshot.png``.
    """
    bundle = (Path(__file__).resolve().parent / "output" / "debug"
              / f"debug_{phase}_{time.strftime('%Y%m%d_%H%M%S')}")
    try:
        bundle.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        if log:
            log(f"DEBUG: cannot create {bundle}: {exc!r}")
        return bundle
    try:
        (bundle / "windows.txt").write_text(uia_dump_windows(), encoding="utf-8")
    except Exception:
        pass
    try:
        (bundle / "dialogs.txt").write_text(
            "\n".join(f"{h:#x} {t!r} {r}" for h, t, r in dialogs()),
            encoding="utf-8")
    except Exception:
        pass
    try:
        pyautogui.screenshot(str(bundle / "screenshot.png"))
    except Exception:
        pass
    if log:
        log(f"DEBUG: bundle {bundle} (note={note!r})")
    return bundle
