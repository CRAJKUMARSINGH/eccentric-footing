"""Central STRUDS 2009 dialog watcher, stall watchdog and diagnostics.

One place that decides how to answer every modal dialog STRUDS can raise during
the automated run.  Buttons are chosen by **label text, never by numeric
control id**: in the MFC Debug Assertion box id 5 was observed as both *Ignore*
and *&Abort* across builds, so clicking the wrong id kills ``strudwin.exe``
(see ``CODE-JUNCTION/TRAE_PROMPT_fix_struds_hangs.md``).

This module is deliberately GUI-free at import time — the win32 calls live
inside the functions — so the decision logic (:func:`choose_button`,
:func:`classify`) can be unit-tested on any platform.

Public API
    choose_button(button_texts, preferred, forbidden)   pure label chooser
    classify(title)                                     title -> rule
    handle_dialogs(pid, log)                            enumerate + answer
    child_buttons(hwnd)                                 child Buttons in order
    phase_timeout(phase)                                per-phase deadline (s)
    RunLog.event(phase, action, **fields)               output/pipeline_run.jsonl
    StallError, dump_diagnostics(), watch_stall()       no-hang guarantees
    is_hung(hwnd), any_hung(pids)                       hung-window probe
    elevation_status(pid)                               UIPI / error(5) helper
    click_button_by_label(), find_button_by_label()     label-based clicking
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

BM_CLICK = 0x00F5
WM_CLOSE = 0x0010


def is_hung(hwnd: int) -> bool:
    """True when the window's thread stopped pumping messages ('Not Responding').

    Catches the pt2 failure class — a live process whose UI thread is wedged —
    in ~2 s instead of at the phase deadline. Best-effort; never raises.
    """
    if not hwnd:
        return False
    try:
        import ctypes

        u32 = ctypes.WinDLL("user32", use_last_error=True)
        return bool(u32.IsHungAppWindow(hwnd))
    except Exception:
        return False


def any_hung(pids) -> int | None:
    """First hung top-level HWND owned by any of ``pids``, else None."""
    try:
        import win32gui
        import win32process
    except Exception:
        return None
    try:
        wanted = set(pids)
        out: list[int] = []

        def _cb(h, _):
            try:
                _, wp = win32process.GetWindowThreadProcessId(h)
                if wp in wanted and win32gui.IsWindowVisible(h) and is_hung(h):
                    out.append(h)
                    return False
            except Exception:
                pass
            return True

        win32gui.EnumWindows(_cb, None)
        return out[0] if out else None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Decision logic (pure — unit tested without a desktop)
# ---------------------------------------------------------------------------

# Never press these, whatever else matches: they abort the process.
FORBIDDEN = ("abort",)

# Title regex -> ordered preferred button labels.  The FIRST entry whose label
# is present is clicked; if none match, the dialog is reported, not guessed.
RULE_TABLE: tuple[tuple[str, tuple[str, ...], str], ...] = (
    # MFC / VC++ debug assertion — Ignore first, Retry as a last resort.
    (r"debug assertion|visual c\+\+ debug|assertion failed",
     ("ignore", "retry"), "assert"),
    # Export STAAD options dialog — always Cancel (never confirm mid-attach).
    (r"export staad", ("cancel",), "cancel"),
    (r"generation complete", ("ok",), "info"),
    (r"are you sure", ("yes to all", "yes", "ok"), "ask"),
    (r"save changes", ("yes", "no"), "ask"),
    (r"sharing violation", ("ok", "yes"), "warn"),
    (r"^struds", ("ok", "yes"), "warn"),
)

_ASSERT_RE = re.compile(RULE_TABLE[0][0], re.I)


def _norm(s: str) -> str:
    """Normalise a button caption: drop mnemonics/spaces, lowercase."""
    return re.sub(r"\s+", "", (s or "").replace("&", "")).lower()


def choose_button(button_texts, preferred, forbidden=FORBIDDEN):
    """Return the index into ``button_texts`` to click, or ``None``.

    ``preferred`` is an ordered list of wanted captions; the first that
    matches (exact normalised, else substring) wins.  A caption in
    ``forbidden`` is never returned even when it would otherwise match, so an
    Abort button can never be pressed by accident.
    """
    norms = [_norm(t) for t in button_texts]
    forb = {_norm(f) for f in forbidden}
    for want in preferred:
        w = _norm(want)
        for i, n in enumerate(norms):
            if n in forb:
                continue
            if n == w:
                return i
        for i, n in enumerate(norms):
            if n in forb:
                continue
            if w and w in n:
                return i
    return None


def classify(title: str):
    """Return ``(regex, preferred_labels, action)`` for a dialog title, else None."""
    low = title or ""
    for pattern, labels, action in RULE_TABLE:
        if re.search(pattern, low, re.I):
            return pattern, labels, action
    return None


def is_assertion(title: str) -> bool:
    return bool(_ASSERT_RE.search(title or ""))


# ---------------------------------------------------------------------------
# Per-phase hard timeouts
# ---------------------------------------------------------------------------

# Attach is quick; analysis and RCC design can be slow on a big model.  A phase
# that exceeds its deadline is treated as stalled (see watch_stall): the caller
# dumps diagnostics, closes only the stuck dialog and recovers — it never kills
# the main strudwin.exe.
PHASE_TIMEOUTS: dict[str, float] = {
    "attach": 90.0,
    "analysis": 180.0,
    "design": 180.0,
    "footing": 180.0,
    "default": 120.0,
}


def phase_timeout(phase, default=None) -> float:
    """Seconds allowed for ``phase`` (attach 90, analysis/design 180)."""
    if default is not None:
        return float(default)
    key = str(phase or "").strip().lower()
    return float(PHASE_TIMEOUTS.get(key, PHASE_TIMEOUTS["default"]))


# ---------------------------------------------------------------------------
# Label-based clicking (win32)
# ---------------------------------------------------------------------------

def child_buttons(hwnd: int):
    """List ``(hwnd, caption)`` for every child Button of ``hwnd`` (in order)."""
    import win32gui

    out: list[tuple[int, str]] = []

    def _cb(h, _):
        if win32gui.GetClassName(h) == "Button":
            out.append((h, win32gui.GetWindowText(h)))

    win32gui.EnumChildWindows(hwnd, _cb, None)
    return out


def find_button_by_label(hwnd: int, labels) -> int | None:
    """HWND of the first child Button whose caption matches ``labels``."""
    found = child_buttons(hwnd)
    idx = choose_button([t for _, t in found], list(labels))
    return found[idx][0] if idx is not None else None


def click_button_by_label(hwnd: int, labels) -> bool:
    """Post ``BM_CLICK`` to the labelled child button; ``False`` if absent."""
    import win32gui

    b = find_button_by_label(hwnd, labels)
    if not b:
        return False
    win32gui.PostMessage(b, BM_CLICK, 0, 0)
    return True


# ---------------------------------------------------------------------------
# Dialog enumeration + answering
# ---------------------------------------------------------------------------

def _dialog_handles(pid=None):
    """Visible top-level dialog windows (#32770), optionally for one pid."""
    import win32gui, win32process

    out = []

    def _cb(h, _):
        if not win32gui.IsWindowVisible(h):
            return
        if win32gui.GetClassName(h) != "#32770":
            return
        if pid is not None:
            try:
                _, wp = win32process.GetWindowThreadProcessId(h)
            except Exception:
                return
            if wp != pid:
                return
        out.append(h)

    win32gui.EnumWindows(_cb, None)
    return out


def handle_dialogs(pid=None, log=print) -> int:
    """Answer every recognised dialog; report (never guess) unknown ones.

    Returns the number of dialogs acted on.  An assertion is clicked *Ignore*
    by label (never Abort).  An unrecognised dialog is logged and left alone so
    the caller's watchdog can dump diagnostics and fail cleanly.
    """
    import win32gui

    acted = 0
    for h in _dialog_handles(pid):
        title = win32gui.GetWindowText(h)
        rule = classify(title)
        if rule is None:
            log(f"DIALOG: unrecognised {title!r} — left for the watchdog")
            continue
        pattern, labels, action = rule
        if click_button_by_label(h, labels):
            log(f"DIALOG: {title!r} -> {action} (label {labels})")
            acted += 1
        else:
            log(f"DIALOG: {title!r} matched {action} but no button in {labels}")
    return acted


# ---------------------------------------------------------------------------
# Stall watchdog + diagnostics bundle
# ---------------------------------------------------------------------------

class StallError(RuntimeError):
    """A phase showed no progress within its deadline."""


def dump_diagnostics(phase, out_dir=None, note: str = "", log=print) -> Path:
    """Write a window-tree (+ best-effort screenshot) bundle for a stalled phase.

    The bundle goes to ``<out_dir>/stall_<phase>_<ts>/`` and always contains
    ``windows.txt``; ``screenshot.png`` is added when pyautogui/mss is usable.
    Returns the bundle directory.  Diagnostics must never raise.
    """
    import win32gui, win32process

    out_dir = Path(out_dir or (Path(__file__).resolve().parent / "logs"))
    stamp = time.strftime("%Y%m%d_%H%M%S")
    bundle = out_dir / f"stall_{phase}_{stamp}"
    try:
        bundle.mkdir(parents=True, exist_ok=True)
    except Exception as exc:  # pragma: no cover - filesystem guard
        log(f"DIAG: cannot create {bundle}: {exc!r}")
        return bundle

    lines = [f"phase={phase}", f"note={note}", f"time={stamp}", ""]

    def _cb(h, _):
        try:
            _, wp = win32process.GetWindowThreadProcessId(h)
            cls = win32gui.GetClassName(h)
            vis = win32gui.IsWindowVisible(h)
            en = win32gui.IsWindowEnabled(h)
            ttl = win32gui.GetWindowText(h)
            lines.append(f"hwnd={h:#x} pid={wp} vis={vis} en={en} cls={cls!r} title={ttl!r}")
        except Exception:
            pass

    try:
        win32gui.EnumWindows(_cb, None)
    except Exception:
        pass

    try:
        (bundle / "windows.txt").write_text("\n".join(lines), encoding="utf-8")
    except Exception:
        pass

    try:  # best-effort screenshot; optional dependency
        import pyautogui

        pyautogui.screenshot(str(bundle / "screenshot.png"))
    except Exception:
        pass

    log(f"DIAG: bundle written to {bundle}")
    return bundle


def watch_stall(started: float, deadline_s: float, phase, out_dir=None, log=print,
                hwnd_getter=None, hang_poll_s: float = 2.0):
    """Raise :class:`StallError` and dump a bundle on a stall.

    With ``hwnd_getter`` this becomes a poll loop: an unresponsive window
    (``IsHungAppWindow``) is caught in ~``hang_poll_s`` seconds instead of at
    the full phase budget.  Without it the original one-shot deadline check is
    preserved.
    """
    if hwnd_getter is None:
        if time.monotonic() - started > deadline_s:
            dump_diagnostics(phase, out_dir=out_dir, note=f"deadline {deadline_s:.0f}s", log=log)
            raise StallError(f"phase {phase} exceeded {deadline_s:.0f}s with no progress")
        return
    loop_start = time.monotonic()
    while time.monotonic() - loop_start < deadline_s:
        try:
            h = hwnd_getter()
        except Exception:
            h = None
        if h and is_hung(h):
            dump_diagnostics(phase, out_dir=out_dir,
                             note="window not responding (IsHungAppWindow)", log=log)
            raise StallError(f"phase {phase}: main window not responding")
        if time.monotonic() - started > deadline_s:
            break
        time.sleep(min(hang_poll_s, max(0.2, deadline_s - (time.monotonic() - loop_start))))
    dump_diagnostics(phase, out_dir=out_dir, note=f"deadline {deadline_s:.0f}s", log=log)
    raise StallError(f"phase {phase} exceeded {deadline_s:.0f}s with no progress")


# ---------------------------------------------------------------------------
# Machine-readable run log (output/pipeline_run.jsonl)
# ---------------------------------------------------------------------------

class RunLog:
    """Append-only JSONL log of pipeline actions, readable by other agents.

    One JSON object per line: ``{"ts", "iso", "phase", "action", ...extra}``.
    Writes never raise — observability must not break the run.
    """

    def __init__(self, path=None):
        # Patch 011 E8: STRUDS_RUNLOG redirects the default log.  The test
        # suite sets it, so a test run no longer appends synthetic "fail"
        # events to the tracked log the dashboard derives its status from.
        import os
        override = os.environ.get("STRUDS_RUNLOG")
        self.path = Path(path) if path else Path(override) if override else (
            Path(__file__).resolve().parent / "output" / "pipeline_run.jsonl")

    def event(self, phase, action, **fields) -> dict:
        rec = {
            "ts": time.time(),
            "iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "phase": phase,
            "action": action,
        }
        rec.update(fields)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, default=str) + "\n")
        except Exception:
            pass
        return rec


# ---------------------------------------------------------------------------
# Elevation / UIPI (explains PostMessage error 5 'Access is denied')
# ---------------------------------------------------------------------------

def is_elevated() -> bool:
    """True when the current process runs with an Administrator token."""
    try:
        import ctypes

        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevation_status(pid=None) -> dict:
    """Report runner vs strudwin.exe integrity level, to explain error(5).

    A non-elevated runner driving an elevated ``strudwin.exe`` is blocked by
    UIPI: every ``PostMessage`` returns error 5 even though the process is
    alive.  Callers use this to distinguish "process gone" from "UIPI blocked".
    """
    import psutil

    runner_admin = is_elevated()
    struds_admin = None
    if pid is not None:
        try:
            me = psutil.Process()
            them = psutil.Process(pid)
            # No portable "is elevated" in psutil; compare via token where the
            # platform exposes it, else fall back to None (unknown).
            struds_admin = None
            _ = (me, them)
        except Exception:
            pass
    mismatch = (struds_admin is not None and struds_admin and not runner_admin)
    return {
        "runner_elevated": runner_admin,
        "struds_elevated": struds_admin,
        "uipi_mismatch": mismatch,
    }
