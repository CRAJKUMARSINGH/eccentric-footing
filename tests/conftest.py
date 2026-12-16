"""Make ``src/`` and the repo root importable when running pytest from the repo
root without a prior ``pip install -e .``."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for _path in (ROOT / "src", ROOT / "scripts", ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))


@pytest.fixture
def app():
    import app_server
    return app_server.app


@pytest.fixture
def client(app):
    return app.test_client()


def pytest_collection_modifyitems(config, items):
    """Keep STRUDS desktop automation opt-in.

    ``tests/test_struds_pipeline.py`` drives ``strudwin.exe``. A bare
    ``pytest tests`` must not launch the desktop app; select it explicitly with
    ``-m struds``.
    """
    markexpr = str(getattr(config.option, "markexpr", "") or "")
    if "struds" in markexpr:
        return
    skip = pytest.mark.skip(reason="STRUDS desktop tests are opt-in; run with -m struds")
    for item in items:
        if item.get_closest_marker("struds"):
            item.add_marker(skip)
