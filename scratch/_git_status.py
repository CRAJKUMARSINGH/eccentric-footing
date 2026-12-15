import subprocess
cwd = r"E:\Rajkumar\eccentric-footing"
r = subprocess.run(["git", "log", "--oneline", "-4"], cwd=cwd, capture_output=True, text=True)
print("Log:", r.stdout.strip())
r2 = subprocess.run(["git", "status", "--short"], cwd=cwd, capture_output=True, text=True)
print("Status:", r2.stdout.strip() or "clean")
r3 = subprocess.run(["git", "push", "origin", "main"], cwd=cwd, capture_output=True, text=True)
print("Push rc:", r3.returncode, r3.stderr.strip()[:200])
