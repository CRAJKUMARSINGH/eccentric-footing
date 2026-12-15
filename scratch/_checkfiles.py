import subprocess, pathlib

ROOT = pathlib.Path(__file__).parent

def run(*cmd):
    r = subprocess.run(list(cmd), cwd=str(ROOT), capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()

# Check if files are tracked in git
files = [
    "scripts/excel_nodes.py",
    "scripts/statements_grammar.py",
    "scripts/struds_std.py",
    "scripts/strap_detect.py",
    "docs/STRUDS-INPUT-BRIDGE.md",
    "docs/COMPONENT-ADDITION.md",
    "docs/DEPLOY-NETLIFY.md",
    "docs/5-WEEK-PLAN.md",
    "docs/BINDER-SPEC.md",
    "docs/TUTORIAL-16.md",
    "docs/STATEMENTS-GRAMMAR.md",
    "RAJAT VILLA/STAIRCASE DESIGN/STAIR-1_DESIGN.json",
    "RAJAT VILLA/LIFT DESIGN/RAJAT_VILLA_LIFT_DESIGN.json",
]

for f in files:
    # git ls-files returns the name if tracked
    result = run("git", "ls-files", f)
    status = "TRACKED" if result.strip() else "UNTRACKED"
    exists = (ROOT / f).exists()
    print(f"{status}  exists={exists}  {f}")

# Also check the full commit log of HEAD
print("\n=== HEAD commit files ===")
print(run("git", "show", "--name-only", "--oneline", "HEAD"))
