"""Project-independent STRUDS column revision codex. No design verdicts.

Codex (docs/RCC-MEMBER-REVISION.md §4–§5):
  - Steel ceiling 4.0% (project). Never raise the ceiling to pass a rounded
    display: 4.0093% is a FAIL.
  - If only the software target is below the ceiling and actual steel is
    within the ceiling, set the software limit to the ceiling for ONE group.
  - If actual steel exceeds the ceiling, resize the group via the shared
    rectangular section trial order (230x300 -> 300x300 -> 300x450 ->
    350x450 -> 350x550 ...).
  - The dialog's "Previous Biax.Factor" is historical. It never substitutes
    for the final independent interaction check, so every recorded trial
    keeps the "final biaxial interaction unverified" flag until a fresh
    verified check exists.
  - Screen out 230 mm column widths where the 300 mm minimum governs
    (IS 13920) — the trial order raises width to 300 first anyway.

GUI interaction mirrors beam_shear.redesign: read → verify scope → write →
read back → log → confirm. Any UIPI denial fails fast with an actionable
message instead of hanging on an unelevated console.
"""
import ctypes
import time

from beam_shear import section_trials
from column_review_flags import STEEL_CEILING, column_review_flags

# ---------------------------------------------------------------------------
# Geometry limits — escalate rather than trial beyond these.
# ---------------------------------------------------------------------------
MAX_WIDTH_MM = 450
MAX_DEPTH_MM = 750

# Dialog control ids (STRUDS 2009 design.exe "Maximum percentage error").
CTRL = {
    "width": 1095,
    "depth": 1096,
    "change_size": 1085,
    "change_limit": 1098,
    "software_limit": 1099,
    "actual": 1100,
    "previous_factor": 1106,
    "redesign": 1030,
}


# ---------------------------------------------------------------------------
# Pure decision logic (unit-testable without any GUI)
# ---------------------------------------------------------------------------

def decide(width, depth, software_limit, actual_percent):
    """Return ``(action, payload)`` for one dialog observation.

    Actions:
      ``("set_ceiling", 4.0)``  raise the software limit to the project ceiling
                                for this one group (actual within ceiling).
      ``("resize", (w, d))``    next shared-trial-order section for the group.
      ``("escalate", (w, d))``  trial order exhausted at the geometry limits.
      ``("stop", reason)``      no compliant automated action.
    """
    try:
        w, d = int(width), int(depth)
        limit, actual = float(software_limit), float(actual_percent)
    except (TypeError, ValueError):
        return ("stop", "missing or invalid dialog fields")
    ceiling = float(STEEL_CEILING)

    flags = column_review_flags(actual, None)
    if limit > ceiling:
        return ("stop", "software limit above project ceiling")
    if actual <= 0:
        return ("stop", "missing actual steel percentage")
    if actual > ceiling:
        target = next(section_trials(w, d))
        if target[0] > MAX_WIDTH_MM or target[1] > MAX_DEPTH_MM:
            return ("escalate", target)
        return ("resize", target)
    if limit < ceiling:
        return ("set_ceiling", ceiling)
    return ("stop", "no compliant action for these values: "
                     f"dims={w}x{d}, limit={limit}, actual={actual}")


# ---------------------------------------------------------------------------
# GUI resolution for one dialog occurrence
# ---------------------------------------------------------------------------

def _probe_writable(driver, dialog, ctrl_id):
    """Fail fast when UIPI blocks writes from this integrity level.

    Returns True when the probe write/read-back path is available; raises
    RuntimeError with the actionable elevation message otherwise.
    """
    gui = driver.win32gui
    handle = driver.ctrl(dialog, ctrl_id)
    if not handle:
        raise RuntimeError(f"Missing column control {ctrl_id}")
    try:
        # BM_GETCHECK-style probe: a denial raises error(5) on pywin32.
        gui.SendMessage(handle, 240, 0, 0)
    except Exception as exc:
        if getattr(exc, "winerror", None) == 5 or "Access is denied" in str(exc):
            raise RuntimeError(
                "UIPI: design.exe runs at a higher integrity level than this "
                "console. Stop and rerun the resolver from an ELEVATED console "
                "(same integrity as design.exe). No write was attempted."
            ) from exc
        raise
    return True


def resolve_column_dialog(dialog, driver, journal=None):
    """Apply the codex decision to one 'Maximum percentage error' dialog.

    Returns True when an action was applied and Redesign clicked; False when
    the dialog closed or no single dialog remains. Raises RuntimeError for
    every non-compliant situation (missing controls, failed verification,
    UIPI denial, exhausted trials). Never raises the ceiling past 4.0%.
    """
    gui = driver.win32gui
    pid = lambda h: driver.win32process.GetWindowThreadProcessId(h)[1]
    main = driver.find_rcc_window()
    if not main or pid(main) != pid(dialog):
        raise RuntimeError("Unverified RCC owner for column dialog")

    def say(*parts):
        line = " ".join(str(p) for p in parts)
        driver.log(line)
        if journal is not None:
            journal.write(line + "\n")

    def control(key):
        handle = driver.ctrl(dialog, CTRL[key])
        if not handle:
            raise RuntimeError(f"Missing column control {CTRL[key]} ({key})")
        return handle

    def read(key):
        buf = ctypes.create_unicode_buffer(512)
        gui.SendMessage(control(key), 13, 512, ctypes.addressof(buf))
        return buf.value.strip()

    def click(key):
        button = control(key)
        if not gui.IsWindowVisible(button) or not gui.IsWindowEnabled(button):
            raise RuntimeError(f"Unavailable column control {CTRL[key]} ({key})")
        driver._click_dialog_button(button)
        time.sleep(.4)

    fields = {
        "width": read("width"),
        "depth": read("depth"),
        "software_limit": read("software_limit"),
        "actual": read("actual"),
        "previous_factor": read("previous_factor"),
    }
    # The previous factor is historical and never a final interaction result.
    flags = column_review_flags(fields["actual"] or None, None)
    say("column dialog", fields, "flags", flags)

    action, payload = decide(fields["width"], fields["depth"],
                              fields["software_limit"], fields["actual"])

    if action == "stop":
        raise RuntimeError(f"Column group review required: {fields}, {flags}")
    if action == "escalate":
        raise RuntimeError(
            f"Column trial order exhausted at {payload} (limits "
            f"{MAX_WIDTH_MM}x{MAX_DEPTH_MM} mm). Escalate to engineer."
        )

    _probe_writable(driver, dialog, CTRL["change_size"])

    if action == "set_ceiling":
        # One group only; ceiling never above the project 4.0%.
        click("change_limit")
        if not gui.SendMessage(control("software_limit"), 12, 0, str(payload)):
            raise RuntimeError("Software-limit entry failed")
        if float(read("software_limit")) != float(payload):
            raise RuntimeError("Software-limit verification failed")
        say("set software limit to project ceiling", payload, "for one group only")
    elif action == "resize":
        target = payload
        click("change_size")
        for key, value in zip(("width", "depth"), target):
            handle = control(key)
            if not gui.IsWindowEnabled(handle):
                raise RuntimeError(f"Column size field {key} disabled")
            if not gui.SendMessage(handle, 12, 0, str(value)):
                raise RuntimeError("Column size entry failed")
        now = (int(read("width")), int(read("depth")))
        if now != target:
            raise RuntimeError(f"Column resize verification failed: {now} != {target}")
        if float(read("software_limit")) > float(STEEL_CEILING):
            raise RuntimeError("Software limit above ceiling after resize")
        say("resized group", (fields["width"], fields["depth"]), "->", target)

    driver.log_event("PHASE_4_RCC_DESIGN", "column_trial",
                     building=driver.BUILDING,
                     column_warning=fields, action=action, trial=payload,
                     flags=flags, requires_reanalysis=True)
    if not gui.IsWindow(dialog):
        say("dialog closed after action")
        return True
    click("redesign")
    time.sleep(1.5)
    return True  # caller re-observes the dialog on the next poll
