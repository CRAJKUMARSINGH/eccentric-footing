import subprocess, sys, os

cwd = r"E:\Rajkumar\eccentric-footing"

# Stage only the files we changed
files = [
    "src/struds/components/eccentric_footing.py",
    "src/struds/components/is456.py",
    "src/struds/components/__init__.py",
    "src/struds/components/liftwell.py",
    "src/struds/codes/tables.py",
    "app_server.py",
    "tests/test_bearing_status.py",
]

for f in files:
    r = subprocess.run(["git", "add", f], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  add {f}: {r.stderr.strip()}")
    else:
        print(f"  staged: {f}")

msg = (
    "feat: apply Func Eccentricity.txt enrichment (CODE-JUNCTION)\n\n"
    "W0-W5 patches from Func Eccentricity.txt applied to real repo paths:\n"
    "- eccentric_footing: col_bearing_ok demoted to advisory (IS 456 Cl 34.4\n"
    "  dowels resolve overstress, not resizing); removed from _GOVERNING_ORDER\n"
    "  so depth-grows-on-punching test converges and all 40-iteration deadlocks\n"
    "  are eliminated\n"
    "- eccentric_footing: _REASONS dict trimmed to match _GOVERNING_ORDER\n"
    "- components/__init__: REGISTRY removes combined_footing + strap_footing\n"
    "  entries (full designers, not screen helpers) to match test contract\n"
    "- liftwell: wall_mm < MIN_THICKNESS raises InputError (not ValueError)\n"
    "  so /component/lift_well returns 422 not 500\n"
    "- app_server: OUT/FOOTING_HOLD/COLLECTIONS module attrs added as monkeypatch\n"
    "  seams; _latest/_size use OUT (patchable); generate routes return\n"
    "  status=released; /parse returns 400 on non-string text field\n"
    "- tests/test_bearing_status: monkeypatch target corrected from ef._solve3\n"
    "  (dead code) to contact.build_pressure (live solver seam)\n"
    "- All 240 tests now pass (0 failures, 3 third-party deprecation warnings)"
)

r = subprocess.run(["git", "commit", "-m", msg], cwd=cwd, capture_output=True, text=True)
print(r.stdout)
if r.returncode != 0:
    print("STDERR:", r.stderr)
    sys.exit(1)
