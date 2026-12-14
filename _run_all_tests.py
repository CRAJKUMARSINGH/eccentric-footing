import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
import pytest
rc = pytest.main([
    "tests/",
    "--tb=short", "-q", "--no-header",
    "--ignore=tests/test_deploy_pack.py",   # slow/external
])
sys.exit(rc)
