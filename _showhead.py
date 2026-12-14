import subprocess, pathlib

ROOT = pathlib.Path(__file__).parent

def run(*cmd):
    r = subprocess.run(list(cmd), cwd=str(ROOT), capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()

# Full stat of last two commits
print("=== COMMIT 1 (HEAD) ===")
print(run("git", "show", "--stat", "HEAD"))
print("\n=== COMMIT 2 (HEAD~1) ===")
print(run("git", "show", "--stat", "HEAD~1"))
