import subprocess, os
ROOT = r"e:\Rajkumar\eccentric-footing"
r = subprocess.run(["git", "stash", "pop"], capture_output=True, text=True, cwd=ROOT)
print(r.stdout or r.stderr)
