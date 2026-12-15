"""Run the test suite and write detailed output to a log file."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
import pytest

logf = Path("test_all_detail.log")
rc = pytest.main([
    "tests/",
    "--tb=long",
    "-v",
    "--no-header",
    "--ignore=tests/test_deploy_pack.py",
    "--log-file", str(logf),
    "-p", "no:terminal",          # suppress terminal output
    "--log-file-level=WARNING",
])
# Write a summary
with open("test_all_summary.txt", "w") as f:
    f.write(f"exit_code={int(rc)}\n")
print("done, exit_code=", int(rc))
