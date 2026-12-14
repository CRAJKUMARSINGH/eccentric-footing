"""Throwaway test runner: writes pytest output to a log file, no console noise."""
import os
import subprocess
import sys

os.environ.setdefault("STRUDS_DPI", "72")
root = os.path.dirname(os.path.abspath(__file__))
target = sys.argv[1:-1] if len(sys.argv) > 3 else [sys.argv[1] if len(sys.argv) > 1 else "tests/"]
out = sys.argv[-1] if len(sys.argv) > 2 else "_baseline.log"
with open(os.path.join(root, out), "w", encoding="utf-8") as fh:
    r = subprocess.run([sys.executable, "-B", "-m", "pytest", *target,
                        "--tb=line", "-q", "-p", "no:cacheprovider"],
                       cwd=root, stdout=fh, stderr=subprocess.STDOUT,
                       timeout=1500)
    fh.write(f"\nEXITCODE:{r.returncode}\n")
print("done")
