"""Make ``src/`` and the repo root importable when running pytest from the repo
root without a prior ``pip install -e .``."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _path in (ROOT / "src", ROOT / "scripts", ROOT):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
