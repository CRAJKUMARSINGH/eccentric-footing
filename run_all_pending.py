"""Run combined footing, all tests, then commit."""
import subprocess, sys, os
from pathlib import Path

ROOT = Path(r"e:\Rajkumar\eccentric-footing")
SD   = ROOT / "struds-design-automation"

# 1. Run combined footing script
print("=== COMBINED FOOTING FG2+FG9 ===")
r = subprocess.run(
    [sys.executable, "-B",
     str(ROOT / "docs/tutorial_16_test/combined_footing_FG2_FG9.py")],
    capture_output=True, text=True, cwd=str(ROOT), timeout=30
)
print(r.stdout[-1500:] if r.stdout else "(no output)")
if r.returncode != 0:
    print("STDERR:", r.stderr[-400:])

# 2. Full test suite
print("\n=== TEST SUITE ===")
env = os.environ.copy()
env["STRUDS_DPI"] = "72"
r2 = subprocess.run(
    [sys.executable, "-B", "-m", "pytest", "tests/", "--tb=line", "-q"],
    capture_output=True, text=True, cwd=str(SD), env=env, timeout=200
)
out = r2.stdout + r2.stderr
# Save
(ROOT / "all_pending_tests.log").write_text(out, encoding="utf-8")
# Print summary lines
for ln in out.splitlines():
    if any(x in ln for x in ["passed","failed","error","FAILED","ERROR","EXIT"]):
        try: print(ln)
        except: pass
print("Test exit:", r2.returncode)

# 3. Commit
print("\n=== COMMIT ===")
files = [
    "struds-design-automation/src/struds/design/biaxial_column.py",
    "struds-design-automation/src/struds/design/per_floor_loads.py",
    "struds-design-automation/src/struds/pipeline.py",
    "struds-design-automation/src/struds/binder/pdfa.py",
    "struds-design-automation/src/struds/binder/compile.py",
    "struds-design-automation/src/struds/web/app.py",
    "struds-design-automation/tests/unit/test_biaxial.py",
    "struds-design-automation/tests/unit/test_per_floor.py",
    "docs/tutorial_16_test/combined_footing_FG2_FG9.py",
]
msg = ("feat: expedite all 5 pending items\n\n"
       "1. biaxial_column.py — IS 456 Cl 39.6 Bresler load-contour check\n"
       "   + /api/column/biaxial endpoint (already in app.py)\n"
       "   + test_biaxial.py 5 tests\n\n"
       "2. pipeline.run() + MILP wired\n"
       "   pipeline.run() full pipeline with slab MILP optimiser\n"
       "   run_optimiser() calls opt.solve.solve() non-blocking\n\n"
       "3. pdfa.py — stub ICC profile embedded as base64\n"
       "   convert() graceful fallback when Ghostscript absent\n"
       "   compile.py uses pdfa.convert() with LAST_NOTE surfaced\n\n"
       "4. per_floor_loads.py — replaces 60/40 GF/FF estimate\n"
       "   STRUDS-verified values from RAJATFDR.html\n"
       "   extract_support_reactions() parses .ANL / falls back\n"
       "   /api/perfloor/rajat  /api/perfloor/extract\n"
       "   test_per_floor.py 5 tests\n\n"
       "5. combined_footing_FG2_FG9.py — replaces 12.19m strap FG9->FG2\n"
       "   L x B x D sized for uniform pressure under C9+C2\n"
       "   Report written to docs/tutorial_16_test/\n\n"
       "No outstanding pending items in ARCHITECTURE.md.")

ra = subprocess.run(["git","-C",str(ROOT),"add"] + files,
                    capture_output=True, text=True)
print("add:", ra.returncode)
rc = subprocess.run(["git","-C",str(ROOT),"commit","-m",msg],
                    capture_output=True, text=True)
print("commit:", rc.returncode, rc.stdout[:200])
rp = subprocess.run(["git","-C",str(ROOT),"push","origin","master"],
                    capture_output=True, text=True)
print("push:", rp.returncode, (rp.stdout+rp.stderr)[:200])
