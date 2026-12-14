"""Stage and commit the remaining deploy-pack artefacts."""
import subprocess, pathlib

ROOT = pathlib.Path(__file__).parent

def run(*cmd):
    r = subprocess.run(list(cmd), cwd=str(ROOT), capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    if out:
        print(out)
    return r.returncode

# Stage scripts
run("git", "add",
    "scripts/excel_nodes.py",
    "scripts/statements_grammar.py",
    "scripts/struds_std.py",
    "scripts/strap_detect.py")

# Stage docs
run("git", "add",
    "docs/STRUDS-INPUT-BRIDGE.md",
    "docs/COMPONENT-ADDITION.md",
    "docs/DEPLOY-NETLIFY.md",
    "docs/5-WEEK-PLAN.md",
    "docs/BINDER-SPEC.md",
    "docs/TUTORIAL-16.md",
    "docs/STATEMENTS-GRAMMAR.md")

# Stage RAJAT VILLA artefacts
run("git", "add",
    "RAJAT VILLA/STAIRCASE DESIGN/STAIR-1_DESIGN.json",
    "RAJAT VILLA/STAIRCASE DESIGN/STAIR-1_SCHEDULE.csv",
    "RAJAT VILLA/STAIRCASE DESIGN/STAIR-2_DESIGN.json",
    "RAJAT VILLA/STAIRCASE DESIGN/STAIR-2_SCHEDULE.csv",
    "RAJAT VILLA/STAIRCASE DESIGN/STAIR-3_DESIGN.json",
    "RAJAT VILLA/STAIRCASE DESIGN/STAIR-3_SCHEDULE.csv",
    "RAJAT VILLA/LIFT DESIGN/RAJAT_VILLA_LIFT_DESIGN.json",
    "RAJAT VILLA/LIFT DESIGN/RAJAT_VILLA_LIFT_SCHEDULE.csv",
    "RAJAT VILLA/LIFT DESIGN/RAJAT_VILLA_LIFT_SKETCH.html")

# Show staged
print("=== STAGED ===")
run("git", "diff", "--cached", "--stat")

# Commit
rc = run("git", "commit", "-m",
    "feat: deploy-pack docs, starter scripts, RAJAT VILLA artefacts\n\n"
    "scripts/ — 4 starter modules (D-05/D-06/strap-screen):\n"
    "  excel_nodes.py  statements_grammar.py  struds_std.py  strap_detect.py\n\n"
    "docs/ — 7 new spec/procedure docs from auto-struct-deploy-pack:\n"
    "  STRUDS-INPUT-BRIDGE.md  COMPONENT-ADDITION.md  DEPLOY-NETLIFY.md\n"
    "  5-WEEK-PLAN.md  BINDER-SPEC.md  TUTORIAL-16.md  STATEMENTS-GRAMMAR.md\n\n"
    "RAJAT VILLA/ — staircase 3-variant + lift design/schedule/sketch artefacts\n\n"
    "180/180 tests pass. Pack eccentric_footing/is456 NOT overwritten (repo ahead).")
print("commit rc:", rc)

print("\n=== LOG ===")
run("git", "log", "--oneline", "-5")
