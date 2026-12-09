"""Make src/ importable when running pytest from the repo root
without a prior `pip install -e .`."""
import sys
from pathlib import Path

SRC = Path(__file__).parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
