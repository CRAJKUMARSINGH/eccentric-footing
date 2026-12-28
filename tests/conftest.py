"""Make ``src/``, ``scripts/`` and the repo root importable when running pytest
from the repo root without a prior ``pip install -e .``.

Also owns the two opt-in lanes:

* ``slow``   -- wall-clock heavy modules. Deselected unless ``--slow``.
* ``struds`` -- drives ``strudwin.exe``. Deselected unless ``--live-struds``.

Both are *deselected*, not skipped, so a default run reports neither a skip
count nor dead time. ``-m struds`` and ``-m slow`` still work as aliases.
"""
import functools
import os
import re
import shutil
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for _path in (ROOT / "src", ROOT / "scripts", ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

STRUDS_EXE = "strudwin.exe"


def pytest_configure(config):
    """Pin a unique tmp base per session.

    pytest's default numbered-temp scheme keeps one shared ``pytest-current``
    symlink under ``%TEMP%\\pytest-of-<user>``. On Windows a second (or a
    crashed/wedged) session leaves that symlink and its numbered dirs locked,
    so ``cleanup_dead_symlinks`` raises ``PermissionError: [WinError 5]`` at
    session finish -- the run then exits 1 even though every test passed, and
    the summary/durations never print. An explicit per-process basetemp skips
    the numbered scheme entirely, so repeated or concurrent runs cannot
    collide.
    """
    # Patch 011 E8: tests must not write the operator's run log (the tracked
    # output/pipeline_run.jsonl the automation dashboard reads its status from).
    os.environ.setdefault("STRUDS_RUNLOG", os.path.join(
        tempfile.gettempdir(), f"pytest-struds-runlog-{os.getpid()}.jsonl"))
    if not getattr(config.option, "basetemp", None):
        base = os.path.join(
            tempfile.gettempdir(),
            f"pytest-struds-{os.getpid()}-{uuid.uuid4().hex[:8]}",
        )
        config.option.basetemp = base
        # pytest never removes an explicit basetemp; drop it ourselves (tolerating
        # a lingering handle) so repeated runs do not fill %TEMP%. add_cleanup
        # needs a zero-arg callable.
        config.add_cleanup(functools.partial(shutil.rmtree, base, True))


@pytest.fixture
def app():
    import app_server
    return app_server.app


@pytest.fixture
def client(app):
    return app.test_client()


def pytest_addoption(parser):
    group = parser.getgroup("struds")
    group.addoption("--slow", action="store_true", default=False,
                    help="include tests marked slow (excluded by default)")
    group.addoption("--live-struds", action="store_true", default=False,
                    help=f"include tests that drive {STRUDS_EXE} (excluded by default)")


def struds_exe():
    """Path to the STRUDS desktop executable, or ``None``.

    Delegates to ``tools.preflight.find_struds_exe`` so ``STRUDS_EXE``, ``PATH``,
    and standard Windows install dirs stay in one place.
    """
    from tools.preflight import find_struds_exe
    return find_struds_exe()


def _named(markexpr: str, marker: str) -> bool:
    """True when ``marker`` is named in a ``-m`` expression and not negated.

    Plain substring matching is wrong here: the default ``addopts`` is
    ``-m 'not pinned and not live'``, which *contains* the text ``live``. The
    negative lookbehind keeps that from selecting the live lane.
    """
    return re.search(rf"(?<!\bnot )\b{re.escape(marker)}\b", markexpr) is not None


def _opted_in(config, option, marker):
    """True when the flag was passed, or the marker is positively named in ``-m``."""
    if option and config.getoption(option):
        return True
    return _named(str(getattr(config.option, "markexpr", "") or ""), marker)


def pytest_collection_modifyitems(config, items):
    # ``-m live`` is the CI lane (live.yml); ``--live-struds``/``-m struds`` is
    # the local opt-in. Both must keep the desktop tests rather than drop them.
    want_struds = (_opted_in(config, "live_struds", "struds")
                   or _opted_in(config, None, "live"))
    want_slow = _opted_in(config, "slow", "slow")

    # Asking for the desktop lane on a host that cannot run it is an error, not
    # a green run with zero tests.
    if want_struds and struds_exe() is None:
        pytest.exit("strudwin.exe not found -- set STRUDS_EXE to its full path "
                    "or drop --live-struds", returncode=5)

    drop = set()
    if not want_struds:
        drop.add("struds")
    if not want_slow:
        drop.add("slow")
    if not drop:
        return

    keep, gone = [], []
    for item in items:
        (gone if any(item.get_closest_marker(m) for m in drop) else keep).append(item)
    config.hook.pytest_deselected(items=gone)
    items[:] = keep


def pytest_report_header(config):
    header = []
    if not _opted_in(config, "live_struds", "struds"):
        header.append(f"{STRUDS_EXE} tests deselected (--live-struds to include)")
    if not _opted_in(config, "slow", "slow"):
        header.append("slow tests deselected (--slow to include)")
    return header
