"""Helper: run the edge footing generator and write strap_integration.log."""
import subprocess, sys, pathlib

root = pathlib.Path(__file__).parent
result = subprocess.run(
    [sys.executable, str(root / "scripts" / "generate_edge_footing_designs.py")],
    capture_output=True, text=True, cwd=str(root)
)
log = result.stdout + result.stderr
(root / "strap_integration.log").write_text(log, encoding="utf-8")
print("returncode:", result.returncode)
lines = log.splitlines()
print("--- first 5 lines of log ---")
for ln in lines[:5]:
    print(ln)
print("--- last 5 lines of log ---")
for ln in lines[-5:]:
    print(ln)
