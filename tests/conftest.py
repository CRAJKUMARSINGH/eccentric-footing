"""Make ``src/``, ``scripts/`` and the repo root importable when running pytest
from the repo root without a prior ``pip install -e .``.

Also owns the two opt-in lanes:

* ``slow``   -- wall-clock heavy modules. Deselected unless ``--slow``.
* ``struds`` -- drives ``strudwin.exe``. Deselected unless ``--live-struds``.

Both are *deselected*, not skipped, so a default run reports neither a skip
count nor dead time. ``-m struds`` and ``-m slow`` still work as aliases.
"""
import os
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for _path in (ROOT / "src", ROOT / "scripts", ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

STRUDS_EXE = "strudwin.exe"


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

    ``STRUDS_EXE`` overrides the lookup for runners where the install is not on
    ``PATH``.
    """
    explicit = os.environ.get("STRUDS_EXE")
    if explicit:
        return explicit if Path(explicit).exists() else None
    return shutil.which(STRUDS_EXE)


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
