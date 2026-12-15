"""Run pytest after test fix — write to _test_result3.txt."""
import subprocess, sys, pathlib

root = pathlib.Path(r"e:\Rajkumar\eccentric-footing\struds-design-automation")
out_file = pathlib.Path(r"e:\Rajkumar\eccentric-footing\_test_result3.txt")

result = subprocess.run(
    [sys.executable, "-B", "-m", "pytest", "tests/", "-q", "--tb=line"],
    cwd=str(root),
    capture_output=True,
    text=True,
)
output = result.stdout + result.stderr
out_file.write_text(output, encoding="utf-8")
print(f"RC={result.returncode}")
print(output[-500:])
