#!/usr/bin/env python3
"""Helper to run pytest suites and write results to log files."""
import subprocess, sys, os

os.chdir(r"e:\Rajkumar\eccentric-footing")

# Run strap tests
result1 = subprocess.run(
    [sys.executable, "-m", "pytest",
     "tests/test_strap_check.py",
     "tests/test_strap_check_props.py",
     "-v", "--tb=short"],
    capture_output=True, text=True
)
with open("test_results_strap.log", "w", encoding="utf-8") as f:
    f.write(result1.stdout)
    f.write(result1.stderr)

# Run footing drafting tests
result2 = subprocess.run(
    [sys.executable, "-m", "pytest",
     "tests/test_footing_drafting.py",
     "tests/test_footing_drafting_props.py",
     "-v", "--tb=short"],
    capture_output=True, text=True
)
with open("test_results_drafting.log", "w", encoding="utf-8") as f:
    f.write(result2.stdout)
    f.write(result2.stderr)

# Run the generator end-to-end
result3 = subprocess.run(
    [sys.executable, "scripts/generate_edge_footing_designs.py"],
    capture_output=True, text=True
)
with open("test_results_generator.log", "w", encoding="utf-8") as f:
    f.write(result3.stdout)
    f.write(result3.stderr)

print(f"strap_rc={result1.returncode} drafting_rc={result2.returncode} gen_rc={result3.returncode}")
