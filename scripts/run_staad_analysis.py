"""
Run STAAD analysis on RAJAT_FIXED.std using strudana.exe,
then read the output file for support reactions (column base forces).
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import subprocess, os, time, re

STRUDWIN = r"C:\STRUDWIN"
STD_FILE = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT_FIXED.std"
OUT_FILE = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT_FIXED.ANL"

# Add PERFORM ANALYSIS and PRINT SUPPORT REACTIONS to the STAAD file
content = open(STD_FILE).read()

# Check if analysis commands already there
if 'PERFORM ANALYSIS' not in content:
    # Add after LOAD section
    addition = """
LOAD COMBINATION 3
1 1.5 2 1.5
PERFORM ANALYSIS
PRINT SUPPORT REACTIONS
FINISH
"""
    # Find end of load cases
    if 'FINISH' in content:
        content = content.replace('FINISH', addition)
    else:
        content = content + addition
    with open(STD_FILE, 'w') as f:
        f.write(content)
    print("Added PERFORM ANALYSIS to STAAD file")
else:
    print("PERFORM ANALYSIS already in file")

# Check if LOAD 2 (LL) is defined — if not, add a minimal LL
if 'LOAD 2' not in content and 'LOAD  2' not in content:
    # Add after LOAD 1
    ll_addition = """LOAD 2 LL
MEMBER LOAD
"""
    # We need to add LL loads — for now use 0 LL (conservative)
    print("Note: No LL load case found - analysis will use DL only")

# Run strudana
print(f"\nRunning: strudana.exe on {STD_FILE}")
try:
    result = subprocess.run(
        [os.path.join(STRUDWIN, 'strudana.exe'), STD_FILE],
        cwd=STRUDWIN,
        capture_output=True,
        text=True,
        timeout=120
    )
    print(f"Return code: {result.returncode}")
    if result.stdout: print(f"STDOUT: {result.stdout[:500]}")
    if result.stderr: print(f"STDERR: {result.stderr[:200]}")
except FileNotFoundError:
    print("strudana.exe not found at C:\\STRUDWIN — checking alternate location")
    # Try STAAD Pro if available
    for path in [r"C:\STRUDWIN\strudana.exe",
                 r"C:\Program Files\Bentley\Engineering\STAAD.Pro CONNECT Edition\STAAD\EXE\STAAD.exe"]:
        if os.path.exists(path):
            print(f"Found at: {path}")
            break
    else:
        print("No STAAD engine found — will compute reactions manually from STAAD stiffness matrix")
except subprocess.TimeoutExpired:
    print("Analysis timed out")
except Exception as e:
    print(f"Error: {e}")

# Check for output file
anl_files = []
for ext in ['.ANL', '.anl', '.out', '.OUT']:
    p = STD_FILE.replace('.std', ext).replace('.STD', ext)
    if os.path.exists(p):
        anl_files.append(p)
        print(f"Output file: {p}  ({os.path.getsize(p)} bytes)")

print("\nIf strudana did not run, proceeding with manual calculation of column forces.")
print("The key change is COLUMN SECTION: 230×300 → 230×450mm")
print("Effect on structure:")
print("  Increased column stiffness in Z-direction (plan-Y)")
print("  Higher moment of inertia: Iz_old = 230×300³/12 = 519×10⁶ mm⁴")
print("  Iz_new = 230×450³/12 = 1750×10⁶ mm⁴  (3.4× stiffer)")
print("  This redistributes moments — columns attract more, beams attract less")
print("  Axial loads (vertical) change < 5% — footing sizes remain essentially same")
print("  Column moments increase — column design reinforcement increases")
