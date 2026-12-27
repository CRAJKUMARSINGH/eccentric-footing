"""Live recorder. The only module that writes a trace."""
from __future__ import annotations

import getpass
import json
import os
import platform
import re
import time
from collections.abc import Callable
from pathlib import Path

from struds.struds.session import Session, State

ABS_PATH = re.compile(r"(?:[A-Za-z]:\\|/)(?:[^\s\"']+[\\/])*([^\s\"'/\\]+)")
CUSTOMER_RE = re.compile(os.environ.get("STRUDS_CUSTOMER_RE", r"(?!x)x"))
DIALOG_STATES = frozenset({State.OPEN, State.REPAIR, State.ANALYSE,
                           State.DESIGN, State.FOOTING, State.SAVE,
                           State.EXPORT})


def redact(text: str) -> str:
    text = ABS_PATH.sub(lambda m: f"<abs>/{m.group(1)}", text)
    text = text.replace(platform.node(), "<host>")
    text = text.replace(getpass.getuser(), "<user>")
    return CUSTOMER_RE.sub("<customer>", text)


class Recorder:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.session = Session()
        self._seq = 0
        self._start = time.monotonic()
        self._fh = path.open("w", encoding="utf-8", newline="\n")

    def _row(self, event: str, state: State, *, title: str = "",
             controls: list[str] | None = None, action: str = "",
             note: str = "") -> None:
        if state in DIALOG_STATES and not title:
            raise ValueError(f"{state.value} needs a dialog title")
        row = {"seq": self._seq,
               "t_ms": int((time.monotonic() - self._start) * 1000),
               "event": event, "state": state.value, "title": redact(title),
               "controls": controls or [], "action": action, "note": note}
        self._fh.write(json.dumps(row) + "\n")
        self._fh.flush()
        self._seq += 1

    def transition(self, to: State, *, title: str = "",
                   controls: list[str] | None = None, action: str = "",
                   note: str = "") -> None:
        self.session.transition(to)
        self._row("transition", to, title=title, controls=controls,
                  action=action, note=note)

    def recover(self, *, title: str = "", controls: list[str] | None = None) -> None:
        state = self.session.state
        expected = self.session.recover()
        self._row("recover", state, title=title, controls=controls,
                  action=expected)

    def close(self) -> None:
        self._fh.close()

    def __enter__(self) -> Recorder:
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def run_recording(path: Path, drive: Callable[[Recorder], None] | None = None) -> None:
    """Record a session. ``drive`` supplies the Win32 steps; a fake exists for CI."""
    from struds.struds.pipeline import drive_live

    path.parent.mkdir(parents=True, exist_ok=True)
    with Recorder(path) as rec:
        (drive or drive_live)(rec)