"""Project-independent STRUDS beam shear trial order. No capacity verdicts.

Codex (docs/RCC-MEMBER-REVISION.md §3–§5):
  Spacing warning:   try dia 10, 12, 16 mm, then legs 4, 6, 8 — stop at first success.
  Capacity failure:  raise width < 300 → 300; then depth +150; then width +50;
                     then depth +100 each time (independent per beam, independent per project).
  Never reduce dimensions. Never transfer a PASS across beams. Record every trial.
  Stop on unsupported section, conflicting dims, exhausted options, or unresolved errors.

TrialState persists the per-beam trial position across pipeline restarts.
  Serialise:   state = TrialState(); state.dump(path)
  Restore:     state = TrialState.load(path)
  Clear storey: state.clear_storey()   — call on 'Select Load Combination'
"""
import ctypes
import json
import re
import time
from pathlib import Path

# ---------------------------------------------------------------------------
# Geometry limits — stop well before impractical sections.
# Update if the project allows larger members.
# ---------------------------------------------------------------------------
MAX_WIDTH_MM = 450
MAX_DEPTH_MM = 900


# ---------------------------------------------------------------------------
# Section trial generator (codex §5)
# ---------------------------------------------------------------------------

def section_trials(width, depth):
    """Yield the codex trial sequence starting from the given section.

    Never reduces either dimension.  Each yielded value is the *next* section
    to try after a persistent failure at the current one.  The generator never
    terminates — the caller is responsible for stopping at geometry limits or
    on a PASS.
    """
    if width < 300:
        width = 300
        yield width, depth        # trial 1 — raise width to 300
    depth += 150
    yield width, depth            # trial 2 — depth + 150
    width += 50
    yield width, depth            # trial 3 — width + 50
    while True:
        depth += 100
        yield width, depth        # trials 4+ — depth + 100


# ---------------------------------------------------------------------------
# Error message parser
# ---------------------------------------------------------------------------

def parse_error(message):
    """Return (beam_name, (width_mm, depth_mm)) from a STRUDS shear error string.

    Raises RuntimeError for unrecognised messages or non-integer dimensions.
    """
    match = re.search(r"Beam\s+([^()]+)\(\s*([\d.]+)m\s*x\s*([\d.]+)m\)", message)
    if not match or "Maximum Allowable Shear" not in message:
        raise RuntimeError(f"Unrecognised shear error: {message}")
    dims = [float(x) * 1000 for x in match.groups()[1:]]
    if any(x <= 0 or abs(round(x) - x) > 1e-6 for x in dims):
        raise RuntimeError("Unverified section dimensions")
    return match[1].strip(), tuple(map(round, dims))


# ---------------------------------------------------------------------------
# Persistent trial state
# ---------------------------------------------------------------------------

class TrialState:
    """Serialisable per-beam trial position.

    Keyed by beam name.  Values are ``(current_dims, trials_so_far)`` where
    ``trials_so_far`` counts how many times ``next()`` has been called so the
    generator can be reconstructed after a restart.
    """

    def __init__(self):
        # beam_name -> {"origin": [w, d], "current": [w, d], "count": n}
        self._data: dict = {}

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def dump(self, path) -> None:
        """Atomically write state to *path* (a str or Path)."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, indent=2))
        tmp.replace(path)

    @classmethod
    def load(cls, path) -> "TrialState":
        """Restore from *path*; return a fresh empty state if the file is absent."""
        path = Path(path)
        inst = cls()
        if path.exists():
            try:
                inst._data = json.loads(path.read_text())
            except Exception:
                pass  # corrupted file → start fresh
        return inst

    # ------------------------------------------------------------------
    # Storey boundary
    # ------------------------------------------------------------------

    def clear_storey(self) -> None:
        """Reset per-beam state at a storey boundary (new Select Load Combination).

        Beam numbers can repeat on the next storey; each storey must be treated
        independently (docs/RCC-MEMBER-REVISION.md §8).
        """
        self._data.clear()

    # ------------------------------------------------------------------
    # Trial access
    # ------------------------------------------------------------------

    def next_trial(self, beam: str, current: tuple) -> tuple:
        """Return the next section to try for *beam* at *current* (w, d) in mm.

        Raises RuntimeError when:
        - the displayed current section disagrees with the last recorded trial
          (the beam was changed externally — stop and review);
        - the next trial would exceed project geometry limits.
        """
        entry = self._data.get(beam)
        if entry is None:
            # First encounter for this beam this storey.
            entry = {"origin": list(current), "current": list(current), "count": 0}
            self._data[beam] = entry
        else:
            if entry.get("passed"):
                raise RuntimeError(f"{beam}: already passed — no further trials.")
            recorded = tuple(entry["current"])
            if recorded != current:
                raise RuntimeError(
                    f"{beam}: recorded current {recorded}, observed {current}. "
                    "Section changed externally — review before retry."
                )

        # Reconstruct the generator at the right position.
        gen = section_trials(*entry["origin"])
        for _ in range(entry["count"]):
            next(gen)
        target = next(gen)

        if target[0] > MAX_WIDTH_MM or target[1] > MAX_DEPTH_MM:
            raise RuntimeError(
                f"{beam}: trial {target} exceeds project geometry limits "
                f"({MAX_WIDTH_MM} × {MAX_DEPTH_MM} mm). Escalate to combined/alternate."
            )

        entry["current"] = list(target)
        entry["count"] += 1
        return target

    def record_pass(self, beam: str) -> None:
        """Mark a beam as having passed — no further trials should be issued."""
        if beam in self._data:
            self._data[beam]["passed"] = True

    def is_passed(self, beam: str) -> bool:
        return self._data.get(beam, {}).get("passed", False)

    def summary(self) -> dict:
        return {b: dict(v) for b, v in self._data.items()}


# ---------------------------------------------------------------------------
# GUI handler — maximum shear capacity dialog
# ---------------------------------------------------------------------------

def redesign(dialog, state, driver):
    """Apply the next codex section trial for one explicit capacity failure.

    *state* must be a TrialState instance (or a plain dict for legacy callers;
    legacy dict path is preserved for backward compatibility).

    The function:
    1. Reads and validates the error message and current section.
    2. Confirms scope (rectangular, current-beam radio active).
    3. Verifies displayed dimensions match the error.
    4. Writes the next trial dimensions.
    5. Verifies the write succeeded.
    6. Logs the trial with requires_reanalysis=True.
    7. Clicks OK and updates state.

    Raises RuntimeError on any verification failure — never silently ignores.
    """
    gui = driver.win32gui
    pid = lambda h: driver.win32process.GetWindowThreadProcessId(h)[1]
    main = driver.find_rcc_window()
    if not main or pid(main) != pid(dialog):
        raise RuntimeError("Unverified RCC owner")

    def control(i):
        handle = driver.ctrl(dialog, i)
        if not handle:
            raise RuntimeError(f"Missing shear control {i}")
        return handle

    def read(i):
        buf = ctypes.create_unicode_buffer(512)
        gui.SendMessage(control(i), 13, 512, ctypes.addressof(buf))
        return buf.value.strip()

    def click(i):
        button = control(i)
        if not gui.IsWindowVisible(button) or not gui.IsWindowEnabled(button):
            raise RuntimeError(f"Unavailable shear control {i}")
        driver._click_dialog_button(button)
        time.sleep(.25)

    def checked(i):
        return gui.SendMessage(control(i), 240, 0, 0)

    message = read(1266)
    beam, current = parse_error(message)
    properties = read(2390)
    if "Rectangular Section" not in properties:
        raise RuntimeError(f"Unsupported section for {beam}")

    # ------------------------------------------------------------------
    # Determine target using TrialState (preferred) or legacy dict
    # ------------------------------------------------------------------
    if isinstance(state, TrialState):
        if state.is_passed(beam):
            raise RuntimeError(f"{beam}: already passed — no further trials.")
        target = state.next_trial(beam, current)
    else:
        # Legacy plain-dict path (backward compat with beam_trials.py scripts).
        if beam not in state:
            state[beam] = current, section_trials(*current)
        expected, trials = state[beam]
        if current != expected:
            raise RuntimeError(
                f"{beam}: expected {expected}, observed {current}. Review before retry"
            )
        target = next(trials)
        if target[0] > MAX_WIDTH_MM or target[1] > MAX_DEPTH_MM:
            raise RuntimeError(
                f"{beam}: trial {target} exceeds geometry limits. Escalate."
            )
        state[beam] = target, trials

    # ------------------------------------------------------------------
    # Confirm scope: current-beam only, rectangular, correct radio active
    # ------------------------------------------------------------------
    click(1272)   # Current beam radio
    click(1078)   # Width/Depth radio
    if (read(5582) != "Rectangular"
            or checked(1272) != 1
            or checked(1078) != 1
            or any(checked(i) for i in (1079, 1080, 1277))):
        raise RuntimeError("Current-beam scope not confirmed")

    # ------------------------------------------------------------------
    # Verify displayed dimensions match the error message
    # ------------------------------------------------------------------
    fields = (5795, 5797)
    if tuple(float(read(i)) for i in fields) != current:
        raise RuntimeError(
            f"Displayed {tuple(float(read(i)) for i in fields)} ≠ error dims {current}"
        )

    # ------------------------------------------------------------------
    # Write next trial dimensions
    # ------------------------------------------------------------------
    for i, value in zip(fields, target):
        if not gui.SendMessage(control(i), 12, 0, str(value)):
            raise RuntimeError("Section entry failed")

    # ------------------------------------------------------------------
    # Verify write success (all checks must pass together)
    # ------------------------------------------------------------------
    if (tuple(float(read(i)) for i in fields) != target
            or read(1266) != message
            or read(2390) != properties
            or checked(1078) != 1
            or driver.find_rcc_window() != main):
        raise RuntimeError("Trial verification failed — section not accepted by STRUDS")

    # ------------------------------------------------------------------
    # Log and confirm
    # ------------------------------------------------------------------
    driver.log_event(
        "PHASE_4_RCC_DESIGN", "shear_trial",
        building=driver.BUILDING,
        beam=beam, warning=message,
        original=current, trial=target,
        properties=properties,
        requires_reanalysis=True,
    )
    driver.log(f"{driver.BUILDING} {beam} shear trial {current} -> {target} mm "
               f"[reanalysis required before acceptance]")
    click(1268)   # OK
    time.sleep(.75)
