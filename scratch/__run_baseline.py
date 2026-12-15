"""
Run the three targeted tests on the stashed (baseline) state and pop the stash.
Outputs results to baseline_reg.txt and baseline_other.txt, then prints a summary.
"""
import subprocess, sys, os

ROOT = r"e:\Rajkumar\eccentric-footing"
os.chdir(ROOT)

def run(label, outfile, args):
    r = subprocess.run(
        [sys.executable, "-m", "pytest"] + args + ["-v", "--tb=short"],
        capture_output=True, text=True, cwd=ROOT
    )
    with open(outfile, "w", encoding="utf-8") as f:
        f.write(r.stdout + r.stderr)
    passed = r.returncode == 0
    print(f"{label}: {'PASS' if passed else 'FAIL'} (exit {r.returncode})")
    # Print last 15 lines
    lines = (r.stdout + r.stderr).splitlines()
    for l in lines[-15:]:
        print("  " + l)
    return r.returncode

rc1 = run(
    "registry test (baseline)",
    "baseline_reg.txt",
    ["tests/test_components.py::test_registry_exposes_named_designers"]
)

rc2 = run(
    "staad_generator_routes (baseline)",
    "baseline_staad.txt",
    ["-k", "test_staad_generator_routes"]
)

rc3 = run(
    "footing_dxf (baseline)",
    "baseline_dxf.txt",
    ["-k", "test_footing_dxf_accepts_only_closed_axis_aligned_rectangles"]
)

print(f"\nSummary: registry={rc1}  staad={rc2}  dxf={rc3}")

# Now pop the stash to restore the patch
r = subprocess.run(["git", "stash", "pop"], capture_output=True, text=True, cwd=ROOT)
print("\ngit stash pop:", r.stdout.strip() or r.stderr.strip())
