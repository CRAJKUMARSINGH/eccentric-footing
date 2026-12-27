"""Live-driving shim for trace recording (spec week 14/16).

``run_recording`` imports ``drive_live`` lazily so the replay/CI path never
touches Win32. The real driver delegates to the desktop pipeline; until the
phase modules land it raises a clear error rather than hanging.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from struds.struds.record import Recorder


def drive_live(rec: Recorder) -> None:
    """Drive one live STRUDS session, recording every transition.

    TODO(week 16): wire to ``run_struds_pipeline`` phases so a recorded run and
    a pipeline run share one code path. Until then live recording is done by
    passing an explicit ``drive`` callable to ``run_recording``.
    """
    raise RuntimeError(
        "drive_live is not wired yet — pass drive= to run_recording() or "
        "record via run_struds_pipeline once phase modules land")
