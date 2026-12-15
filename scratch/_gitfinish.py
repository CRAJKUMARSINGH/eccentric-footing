"""Finish staging and commit."""
import subprocess, sys, pathlib

ROOT = pathlib.Path(__file__).parent

def run(*cmd):
    r = subprocess.run(list(cmd), cwd=str(ROOT), capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    if out:
        print(out)
    return r.returncode

# Check current status
print("=== STATUS ===")
run("git", "status", "--short")

print("\n=== STAGED STAT ===")
run("git", "diff", "--cached", "--stat")

print("\n=== LOG (last 4) ===")
run("git", "log", "--oneline", "-4")
