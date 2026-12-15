"""Stage remaining files and commit the deploy-pack enrichment."""
import subprocess, sys, pathlib

ROOT = pathlib.Path(__file__).parent
env = None

def run(cmd):
    r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if r.stdout.strip():
        print(r.stdout.strip())
    if r.stderr.strip():
        print(r.stderr.strip())
    return r.returncode

# Stage component layer additions
run(["git", "add",
     "src/struds/components/strap_detect.py",
     "src/struds/components/__init__.py"])

# Stage RAJAT VILLA artefacts (design JSONs, schedules, sketch)
run(["git", "add",
     "RAJAT VILLA/STAIRCASE DESIGN/STAIR-1_DESIGN.json",
     "RAJAT VILLA/STAIRCASE DESIGN/STAIR-1_SCHEDULE.csv",
     "RAJAT VILLA/STAIRCASE DESIGN/STAIR-2_DESIGN.json",
     "RAJAT VILLA/STAIRCASE DESIGN/STAIR-2_SCHEDULE.csv",
     "RAJAT VILLA/STAIRCASE DESIGN/STAIR-3_DESIGN.json",
     "RAJAT VILLA/STAIRCASE DESIGN/STAIR-3_SCHEDULE.csv",
     "RAJAT VILLA/LIFT DESIGN/RAJAT_VILLA_LIFT_DESIGN.json",
     "RAJAT VILLA/LIFT DESIGN/RAJAT_VILLA_LIFT_SCHEDULE.csv",
     "RAJAT VILLA/LIFT DESIGN/RAJAT_VILLA_LIFT_SKETCH.html"])

# Show what is staged
run(["git", "diff", "--cached", "--stat"])

# Commit
msg = (
    "feat: enrich repo from auto-struct-deploy-pack\n\n"
    "scripts/ — 4 new starter modules (D-05, D-06, strap screening):\n"
    "  excel_nodes.py      node + rect-slab CSV/TSV ingestion\n"
    "  statements_grammar.py  parse/validate/correct loop, 40 verbs\n"
    "  struds_std.py       minimal STAAD .STD plate-slab writer\n"
    "  strap_detect.py     single-pad vs. strap uniaxial screening\n\n"
    "src/struds/components/ — strap_detect.py added as library module;\n"
    "  exposed in components.__init__.__all__\n\n"
    "docs/ — 7 new specification docs from the pack:\n"
    "  STRUDS-INPUT-BRIDGE.md  COMPONENT-ADDITION.md  DEPLOY-NETLIFY.md\n"
    "  5-WEEK-PLAN.md  BINDER-SPEC.md  TUTORIAL-16.md  STATEMENTS-GRAMMAR.md\n\n"
    "RAJAT VILLA/ — staircase (3 variants) and lift design/schedule artefacts\n\n"
    "180 tests pass (EXIT 0). Older pack versions of eccentric_footing.py,\n"
    "is456.py and components/__init__ NOT overwritten — repo versions are ahead."
)
rc = run(["git", "commit", "-m", msg])
print("commit exit:", rc)

# Show log
run(["git", "log", "--oneline", "-4"])
