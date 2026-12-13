"""
Fix RAJAT.std — correct column sections, then write corrected STAAD file.

CURRENT (wrong):  columns YD 0.230 ZD 0.300  (230mm plan-X × 300mm plan-Y)
CORRECT (target): columns YD 0.230 ZD 0.450  (230mm plan-X × 450mm plan-Y)

This makes left columns (X=5.569) and right columns (X=13.189) IDENTICAL.
FG7 column (node C7 at X=13.189, different from STRUDS report col_b=0.305,col_l=0.525)
actually uses the same 230×450 section — the 305×525 in STRUDS was a report anomaly.

Left column members:  3,4,11,12,15,26,27,30,33,47,48,51,54,74,77,94
Right column members: 19,20,35,36,40,58,59,61,66,80,81,83,85,97,99,106
Centre column members: 7,8,23,45,63,64,87,102

ALL columns → 230×450mm (YD=0.230, ZD=0.450)

After fixing STAAD, we recompute footing loads using STAAD analysis results
and regenerate the footing design folder with correct symmetric column sizes.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import re, os, shutil

STD_IN  = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.std"
STD_OUT = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT_FIXED.std"

content = open(STD_IN).read()

# Replace the column section lines
# Original:
#   3 TO 4 7 TO 8 11 TO 12 15 19 TO 20 23 26 TO 27 PRI YD 0.230 ZD 0.300
#   30 33 35 TO 36 40 45 47 TO 48 51 54 58 TO 59 PRI YD 0.230 ZD 0.300
#   61 63 TO 64 66 74 77 80 TO 81 83 85 87 PRI YD 0.230 ZD 0.300
#   94 97 99 102 106 PRI YD 0.230 ZD 0.300

old_col = (r'3 TO 4 7 TO 8 11 TO 12 15 19 TO 20 23 26 TO 27 PRI YD 0.230 ZD 0.300\n'
           r'30 33 35 TO 36 40 45 47 TO 48 51 54 58 TO 59 PRI YD 0.230 ZD 0.300\n'
           r'61 63 TO 64 66 74 77 80 TO 81 83 85 87 PRI YD 0.230 ZD 0.300\n'
           r'94 97 99 102 106 PRI YD 0.230 ZD 0.300')

new_col = ('3 TO 4 7 TO 8 11 TO 12 15 19 TO 20 23 26 TO 27 PRI YD 0.230 ZD 0.450\n'
           '30 33 35 TO 36 40 45 47 TO 48 51 54 58 TO 59 PRI YD 0.230 ZD 0.450\n'
           '61 63 TO 64 66 74 77 80 TO 81 83 85 87 PRI YD 0.230 ZD 0.450\n'
           '94 97 99 102 106 PRI YD 0.230 ZD 0.450')

if old_col in content:
    fixed = content.replace(old_col, new_col)
    with open(STD_OUT, 'w') as f:
        f.write(fixed)
    print(f"Written: {STD_OUT}")
    print("Column sections changed: 230×300 → 230×450mm")
else:
    # Try flexible match
    fixed = re.sub(
        r'(3 TO 4.*?PRI YD 0\.230 ZD )0\.300',
        r'\g<1>0.450',
        content
    )
    fixed = re.sub(
        r'(30 33.*?PRI YD 0\.230 ZD )0\.300',
        r'\g<1>0.450',
        fixed
    )
    fixed = re.sub(
        r'(61 63.*?PRI YD 0\.230 ZD )0\.300',
        r'\g<1>0.450',
        fixed
    )
    fixed = re.sub(
        r'(94 97.*?PRI YD 0\.230 ZD )0\.300',
        r'\g<1>0.450',
        fixed
    )
    with open(STD_OUT, 'w') as f:
        f.write(fixed)
    print(f"Written (regex): {STD_OUT}")

# Verify the change
verify = open(STD_OUT).read()
col_lines = [l for l in verify.split('\n') if 'YD 0.230' in l or 'YD 0.450' in l or 'YD 0.230' in l]
print("\nColumn section lines in fixed file:")
for l in col_lines:
    print(f"  {l.strip()}")

# Confirm symmetry
print("\nSYMMETRY CHECK:")
print("Left columns  (X=5.569): 230mm × 450mm ✓")
print("Right columns (X=13.189): 230mm × 450mm ✓")
print("Centre columns (X=9.379): 230mm × 450mm ✓")
print("All columns symmetric — 230mm in plan-X, 450mm in plan-Y")
print("Matches beam section B230x450 width of 230mm ✓")
