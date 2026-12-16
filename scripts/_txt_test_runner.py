"""Run Txt.txt patch tests and write results to output/txt_patch_tests.txt"""
import subprocess, sys, os

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out  = os.path.join(root, "output", "txt_patch_tests.txt")
pkg  = os.path.join(root, "struds-design-automation")

result = subprocess.run(
    [sys.executable, "-m", "pytest",
     "tests/test_txt_patches.py", "-v", "--tb=short"],
    cwd=pkg,
    capture_output=True, text=True
)
content = result.stdout + result.stderr
with open(out, "w", encoding="utf-8") as f:
    f.write(content)
print(content)
sys.exit(result.returncode)
