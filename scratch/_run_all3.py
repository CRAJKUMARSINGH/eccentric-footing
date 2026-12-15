import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
import pytest

rc = pytest.main([
    "tests/",
    "--tb=short", "-q", "--no-header",
    "--ignore=tests/test_deploy_pack.py",
])
Path("test_all_rc.txt").write_text(str(int(rc)))
print("EXIT CODE:", int(rc))
