"""
Analyse the RAJAT.std to map which members are columns,
their X positions, and confirm left/right symmetry issue.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# From STAAD file:
# Node coordinates (X, Y=height, Z=plan-Y)
# X values: 5.569 (LEFT), 9.379 (CENTRE), 13.189 (RIGHT)
# Column members: YD 0.230 ZD 0.300

# Member incidences from STAAD
members = {}
incidences_text = """3 11 1
4 23 11
7 12 2
8 24 12
11 14 4
12 26 14
15 15 5
19 13 3
20 25 13
23 36 24
26 17 6
27 29 17
30 38 26
33 47 35
35 16 5
36 28 16
40 28 16
45 18 5
47 20 8
48 32 20
51 41 29
54 50 38
58 19 7
59 31 19
61 21 9
63 22 9
64 33 21
66 34 22
74 44 32
77 53 41
80 22 10
81 34 22
83 43 31
85 52 40
87 46 34
94 44 32
97 46 34
99 55 43
102 57 45
106 58 46"""

# Node positions from STAAD
nodes = {
    1:  (5.569,  0.000, -9.734),
    2:  (9.379,  0.000, -9.734),
    3:  (13.189, 0.000, -9.734),
    4:  (5.569,  0.000, -13.794),
    5:  (13.189, 0.000, -13.794),
    6:  (5.569,  0.000, -17.854),
    7:  (13.189, 0.000, -17.854),
    8:  (5.569,  0.000, -21.914),
    9:  (9.379,  0.000, -21.914),
    10: (13.189, 0.000, -21.914),
    11: (5.569,  3.300, -9.734),
    12: (9.379,  3.300, -9.734),
    13: (13.189, 3.300, -9.734),
    14: (5.569,  3.300, -13.794),
    15: (13.189, 3.300, -13.794),   # Note: member 15 goes to node 15
    16: (13.189, 3.300, -13.794),
    17: (5.569,  3.300, -17.854),
    18: (13.189, 3.300, -17.854),
    19: (13.189, 3.300, -17.854),
    20: (5.569,  3.300, -21.914),
    21: (9.379,  3.300, -21.914),
    22: (13.189, 3.300, -21.914),
    23: (5.569,  6.600, -9.734),
    24: (9.379,  6.600, -9.734),
    25: (13.189, 6.600, -9.734),
    26: (5.569,  6.600, -13.794),
    27: (9.379,  6.600, -13.794),
    28: (13.189, 6.600, -13.794),
    29: (5.569,  6.600, -17.854),
    30: (9.379,  6.600, -17.854),
    31: (13.189, 6.600, -17.854),
    32: (5.569,  6.600, -21.914),
    33: (9.379,  6.600, -21.914),
    34: (13.189, 6.600, -21.914),
    35: (5.569,  9.900, -9.734),
    36: (9.379,  9.900, -9.734),
    37: (13.189, 9.900, -9.734),
    38: (5.569,  9.900, -13.794),
    39: (9.379,  9.900, -13.794),
    40: (13.189, 9.900, -13.794),
    41: (5.569,  9.900, -17.854),
    42: (9.379,  9.900, -17.854),
    43: (13.189, 9.900, -17.854),
    44: (5.569,  9.900, -21.914),
    45: (9.379,  9.900, -21.914),
    46: (13.189, 9.900, -21.914),
    47: (5.569,  13.200, -9.734),
    48: (9.379,  13.200, -9.734),
    49: (13.189, 13.200, -9.734),
    50: (5.569,  13.200, -13.794),
    51: (9.379,  13.200, -13.794),
    52: (13.189, 13.200, -13.794),
    53: (5.569,  13.200, -17.854),
    54: (9.379,  13.200, -17.854),
    55: (13.189, 13.200, -17.854),
    56: (5.569,  13.200, -21.914),
    57: (9.379,  13.200, -21.914),
    58: (13.189, 13.200, -21.914),
}

# Column members from STAAD (YD 0.230 ZD 0.300)
col_members = [3,4,7,8,11,12,15,19,20,23,26,27,
               30,33,35,36,40,45,47,48,51,54,58,59,
               61,63,64,66,74,77,80,81,83,85,87,
               94,97,99,102,106]

# Parse member incidences from full STAAD file
member_inc = {}
staad_inc = open(r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.std").read()
import re
# Parse member incidences section
inc_section = re.search(r'MEMBER INCIDENCES(.*?)MEMBER PROPERTIES', staad_inc, re.S)
if inc_section:
    for line in inc_section.group(1).strip().split('\n'):
        parts = line.split()
        if len(parts) == 3:
            m, n1, n2 = int(parts[0]), int(parts[1]), int(parts[2])
            member_inc[m] = (n1, n2)

print(f"Total members: {len(member_inc)}")
print(f"\nColumn members (YD=0.230 ZD=0.300) and their X positions:")
print(f"{'Mem':5} {'N1':4} {'N2':4} {'X_bot':8} {'X_top':8} {'Z':10} {'Floor':10} {'Side'}")
print('-'*70)

X_LEFT   = 5.569
X_CENTRE = 9.379
X_RIGHT  = 13.189

for m in sorted(col_members):
    if m not in member_inc:
        continue
    n1, n2 = member_inc[m]
    if n1 not in nodes or n2 not in nodes:
        continue
    x1,y1,z1 = nodes[n1]
    x2,y2,z2 = nodes[n2]
    x_bot = x1 if y1 < y2 else x2
    y_bot = min(y1,y2)
    y_top = max(y1,y2)
    z = z1
    floor = f"{y_bot:.1f}-{y_top:.1f}m"
    if abs(x_bot - X_LEFT) < 0.1:   side = 'LEFT'
    elif abs(x_bot - X_RIGHT) < 0.1: side = 'RIGHT'
    elif abs(x_bot - X_CENTRE) < 0.1: side = 'CENTRE'
    else: side = f'X={x_bot:.3f}'
    print(f"{m:5} {n1:4} {n2:4} {x_bot:8.3f} {x_bot:8.3f} {z:10.3f} {floor:12} {side}")

print()
print("CURRENT COLUMN SECTION: YD=0.230m ZD=0.300m (230mm in Y/plan-X, 300mm in Z/plan-Y)")
print()
print("PROBLEM: Left columns (X=5.569) and Right columns (X=13.189)")
print("         have SAME section 230x300 — that is geometrically symmetric.")
print("         BUT 230≠300 means the section itself is RECTANGULAR, not square.")
print()
print("WHAT USER MEANS: Both left and right column faces parallel to the building")
print("         X-axis should be the SAME dimension.")
print("         Currently: 230mm in X-direction, 300mm in Y-direction for ALL columns.")
print("         This IS symmetric left-right. The issue is 300mm ≠ 230mm.")
print()
print("CORRECT SECTION for all columns: 230×450mm (as originally intended in STRUDS)")
print("  - 230mm parallel to building X-axis (matches beam width)")
print("  - 450mm parallel to building Y-axis (spans between front/rear)")
print("  This makes left and right IDENTICAL. Currently default is 230×300 (wrong).")
