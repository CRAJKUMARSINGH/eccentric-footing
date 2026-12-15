#!/usr/bin/env python3
import subprocess, sys, os

os.chdir(r"e:\Rajkumar\eccentric-footing")

result = subprocess.run(
    [sys.executable, "-m", "pytest",
     "tests/test_footing_drafting.py",
     "tests/test_footing_drafting_props.py",
     "-v", "--tb=short"],
    capture_output=True, text=True
)
with open("test_results_drafting.log", "w", encoding="utf-8") as f:
    f.write(result.stdout)
    f.write(result.stderr)
print(f"rc={result.returncode}")
