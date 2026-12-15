import subprocess, pathlib

ROOT = pathlib.Path(__file__).parent

def run(*cmd):
    r = subprocess.run(list(cmd), cwd=str(ROOT), capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()

print(run("git", "show", "--stat", "--oneline", "HEAD"))
