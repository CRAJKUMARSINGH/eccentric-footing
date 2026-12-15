import sys, io
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
import pytest
rc = pytest.main([
    "tests/test_contact_solver.py",
    "--tb=short", "-q", "--no-header",
])
sys.exit(rc)
