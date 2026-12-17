"""STRUDS 2009 UI automation helpers (UIA + win32 + pyautogui)."""
import time, ctypes
import win32gui, win32con, win32process
import pyautogui
from pywinauto import Desktop

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.12

_uia = Desktop(backend='uia')
_win32 = Desktop(backend='win32')
_user32 = ctypes.windll.user32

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
    h = hwnd()
    win32gui.ShowWindow(h, win32con.SW_RESTORE)
    win32gui.SetForegroundWindow(h)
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
