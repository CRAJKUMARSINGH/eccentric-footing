import sys, io
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
import pytest

out = io.StringIO()
rc = pytest.main([
    "tests/",
    "--tb=short", "-q", "--no-header",
    "--ignore=tests/test_deploy_pack.py",
], plugins=[])

# Results come through stdout already; just exit code matters
out_path = Path("test_all_rc.txt")
out_path.write_text(str(rc))
