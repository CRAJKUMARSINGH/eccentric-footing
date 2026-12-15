import subprocess, sys

cwd = r"E:\Rajkumar\eccentric-footing"

# Stage logs
for f in ["creat.md", "README.md"]:
    r = subprocess.run(["git", "add", f], cwd=cwd, capture_output=True, text=True)
    print(f"add {f}:", r.returncode, r.stderr.strip())

r = subprocess.run(
    ["git", "commit", "-m", "docs: sync session logs after Func Eccentricity W0-W5 enrichment"],
    cwd=cwd, capture_output=True, text=True
)
print("commit:", r.returncode, r.stdout.strip(), r.stderr.strip())

r = subprocess.run(
    ["git", "push", "origin", "main"],
    cwd=cwd, capture_output=True, text=True
)
print("push:", r.returncode, r.stdout.strip(), r.stderr.strip())
