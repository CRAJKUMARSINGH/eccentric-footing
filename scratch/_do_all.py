"""
One-shot: run pytest, then git add+commit+push.
Writes results to _do_all_result.txt.
"""
import subprocess, sys, pathlib, os

REPO = pathlib.Path(r"e:\Rajkumar\eccentric-footing")
SD   = REPO / "struds-design-automation"
OUT  = REPO / "_do_all_result.txt"

lines = []

# 0. Delete stale srgb.icc so test regenerates from new ICC builder
icc = SD / "src/struds/binder/srgb.icc"
if icc.exists():
    icc.unlink()
    lines.append(f"[cleanup] deleted stale {icc}")
else:
    lines.append(f"[cleanup] {icc} not present (already clean)")

# 1. Run pytest
r = subprocess.run(
    [sys.executable, "-B", "-m", "pytest", "tests/", "-q", "--tb=line"],
    cwd=str(SD), capture_output=True, text=True
)
lines.append(f"\n=== PYTEST RC={r.returncode} ===")
lines.append(r.stdout)
if r.stderr:
    lines.append(r.stderr)

# 2. Git add changed files
files = [
    "struds-design-automation/src/struds/opt/solve.py",
    "struds-design-automation/src/struds/binder/pdfa.py",
    "struds-design-automation/tests/unit/test_pending_items.py",
]
add = subprocess.run(
    ["git", "add"] + files,
    cwd=str(REPO), capture_output=True, text=True
)
lines.append(f"\n=== GIT ADD RC={add.returncode} ===")
lines.append(add.stdout + add.stderr)

# 3. Git commit
commit = subprocess.run(
    ["git", "commit", "-m",
     "fix(engine): drop random_seed from milp() + valid sRGB ICC profile"],
    cwd=str(REPO), capture_output=True, text=True,
    env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}
)
lines.append(f"\n=== GIT COMMIT RC={commit.returncode} ===")
lines.append(commit.stdout + commit.stderr)

# 4. Git push
push = subprocess.run(
    ["git", "push", "origin", "main"],
    cwd=str(REPO), capture_output=True, text=True,
    env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}
)
lines.append(f"\n=== GIT PUSH RC={push.returncode} ===")
lines.append(push.stdout + push.stderr)

result = "\n".join(lines)
OUT.write_text(result, encoding="utf-8")
print(result)
