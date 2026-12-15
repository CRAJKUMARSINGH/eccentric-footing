"""Run the test suite and write results to a file."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
import pytest

out = Path("test_all_result.txt")
rc = pytest.main([
    "tests/",
    f"--junitxml=test_all_junit.xml",
    "--tb=short",
    "-q",
    "--ignore=tests/test_deploy_pack.py",
])
out.write_text(f"exit_code={int(rc)}\n")
print("exit_code=", int(rc))
