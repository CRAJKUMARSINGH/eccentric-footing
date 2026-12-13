"""
Analyse column positions and footing loads to establish
symmetrical groups for RAJAT VILLA.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import re, math

# Node coordinates from RAJAT.std
# X = {5.569(LEFT), 9.379(CENTRE), 13.189(RIGHT)}
# Z = {-9.734(FRONT), -13.794(MID-FRONT), -17.854(MID-REAR), -21.914(REAR)}
# Y = height (0=ground, 3.3=FL1, 6.6=FL2, 9.9=FL3, 13.2=FL4)

# 10 perimeter nodes (ground level)
# No interior nodes (9.379/-13.794 and 9.379/-17.854 skipped)
NODES = {
    1: (5.569,  -9.734,  'LEFT',   'FRONT',    'C1'),
    2: (9.379,  -9.734,  'CENTRE', 'FRONT',    'C2'),
    3: (13.189, -9.734,  'RIGHT',  'FRONT',    'C3'),
    4: (5.569,  -13.794, 'LEFT',   'MID-FRONT','C4'),
    5: (13.189, -13.794, 'RIGHT',  'MID-FRONT','C5'),
    6: (5.569,  -17.854, 'LEFT',   'MID-REAR', 'C6'),
    7: (13.189, -17.854, 'RIGHT',  'MID-REAR', 'C7'),
    8: (5.569,  -21.914, 'LEFT',   'REAR',     'C8'),
    9: (9.379,  -21.914, 'CENTRE', 'REAR',     'C9'),
   10: (13.189, -21.914, 'RIGHT',  'REAR',    'C10'),
}

# Footing data from RAJATFDR.html (STRUDS design)
FOOTINGS = {
    'FG1':  {'col':'C1',  'col_dim':'230x300', 'P_ult':694.23,  'Mx':7.33,  'My':5.81,  'L':1450,'B':1525,'D':675,'bars_L':'12#10','bars_B':'12#10'},
    'FG2':  {'col':'C2',  'col_dim':'380x450', 'P_ult':1611.52, 'Mx':25.24, 'My':0.00,  'L':2200,'B':2275,'D':750,'bars_L':'20#10','bars_B':'19#10'},
    'FG3':  {'col':'C3',  'col_dim':'230x300', 'P_ult':694.23,  'Mx':7.33,  'My':5.81,  'L':1450,'B':1525,'D':675,'bars_L':'12#10','bars_B':'12#10'},
    'FG4':  {'col':'C4',  'col_dim':'380x450', 'P_ult':1250.57, 'Mx':6.61,  'My':35.50, 'L':1975,'B':2050,'D':675,'bars_L':'16#10','bars_B':'16#10'},
    'FG5':  {'col':'C5',  'col_dim':'380x450', 'P_ult':1250.57, 'Mx':6.61,  'My':35.50, 'L':1975,'B':2050,'D':675,'bars_L':'16#10','bars_B':'16#10'},
    'FG6':  {'col':'C6',  'col_dim':'380x450', 'P_ult':1283.88, 'Mx':3.20,  'My':36.53, 'L':2000,'B':2075,'D':675,'bars_L':'17#10','bars_B':'16#10'},
    'FG7':  {'col':'C7',  'col_dim':'305x525', 'P_ult':1283.88, 'Mx':3.20,  'My':36.53, 'L':1925,'B':2150,'D':675,'bars_L':'17#10','bars_B':'15#10'},
    'FG8':  {'col':'C8',  'col_dim':'230x300', 'P_ult':409.44,  'Mx':3.43,  'My':5.49,  'L':1150,'B':1200,'D':525,'bars_L':'8#10', 'bars_B':'8#10'},
    'FG9':  {'col':'C9',  'col_dim':'230x450', 'P_ult':1079.37, 'Mx':35.68, 'My':0.00,  'L':1775,'B':2000,'D':675,'bars_L':'16#10','bars_B':'14#10'},
    'FG10': {'col':'C10', 'col_dim':'230x300', 'P_ult':409.44,  'Mx':3.43,  'My':5.49,  'L':1150,'B':1200,'D':525,'bars_L':'8#10', 'bars_B':'8#10'},
}

print("=" * 70)
print("RAJAT VILLA — SYMMETRY ANALYSIS")
print("=" * 70)

print("""
BUILDING PLAN:
  
  X=5.569 (LEFT)    X=9.379 (CENTRE)    X=13.189 (RIGHT)
      |                    |                    |
  C1──────────────────C2──────────────────C3   Z=-9.734  (FRONT)
  │                                        │
  C4                                      C5   Z=-13.794 (MID-FRONT)
  │                                        │
  C6                                      C7   Z=-17.854 (MID-REAR)
  │                                        │
  C8──────────────────C9─────────────────C10   Z=-21.914 (REAR)

LEFT–RIGHT SYMMETRY AXIS: X = 9.379 (centre line)
  Mirror pairs: C1↔C3,  C4↔C5,  C6↔C7,  C8↔C10
  Unique centre: C2, C9
""")

print("=" * 70)
print("COLUMN GROUPING (by symmetry + load similarity)")
print("=" * 70)
print("""
CURRENT PROBLEM:
  FG4 col = 380x450,  FG5 col = 380x450  → SAME ✓
  FG6 col = 380x450,  FG7 col = 305x525  → DIFFERENT ✗ (WRONG — see below)
  FG1 col = 230x300,  FG3 col = 230x300  → SAME ✓
  FG8 col = 230x300,  FG10 col= 230x300  → SAME ✓

ROOT CAUSE: FG7 shows 305x525 because column section was never correctly
attached — STRUDS used a different default for that node. After correcting
all columns to 230x450mm, FG6 and FG7 will both have identical sections.

AFTER CORRECTION (all columns 230x450mm):
""")

print("PROPOSED COLUMN GROUPS:")
groups_col = {
    'CG-CORNER-FRONT': {
        'cols': ['C1','C3'], 'footings': ['FG1','FG3'],
        'position': 'Front corners (Z=-9.734, X=left/right)',
        'section': '230×450mm', 'P_ult_kN': 694.23,
        'reason': 'Identical load, mirror geometry'
    },
    'CG-CENTRE-FRONT': {
        'cols': ['C2'], 'footings': ['FG2'],
        'position': 'Front centre (Z=-9.734, X=centre)',
        'section': '230×450mm', 'P_ult_kN': 1611.52,
        'reason': 'Highest load, interior — unique'
    },
    'CG-EDGE-MID-FRONT': {
        'cols': ['C4','C5'], 'footings': ['FG4','FG5'],
        'position': 'Mid-front edge (Z=-13.794, X=left/right)',
        'section': '230×450mm', 'P_ult_kN': 1250.57,
        'reason': 'Mirror pair, same loads'
    },
    'CG-EDGE-MID-REAR': {
        'cols': ['C6','C7'], 'footings': ['FG6','FG7'],
        'position': 'Mid-rear edge (Z=-17.854, X=left/right)',
        'section': '230×450mm', 'P_ult_kN': 1283.88,
        'reason': 'Mirror pair, same loads after section fix'
    },
    'CG-CORNER-REAR': {
        'cols': ['C8','C10'], 'footings': ['FG8','FG10'],
        'position': 'Rear corners (Z=-21.914, X=left/right)',
        'section': '230×450mm', 'P_ult_kN': 409.44,
        'reason': 'Identical load, mirror geometry'
    },
    'CG-CENTRE-REAR': {
        'cols': ['C9'], 'footings': ['FG9'],
        'position': 'Rear centre (Z=-21.914, X=centre)',
        'section': '230×450mm', 'P_ult_kN': 1079.37,
        'reason': 'Centre rear — unique'
    },
}

for gname, g in groups_col.items():
    print(f"\n  {gname}")
    print(f"    Columns : {', '.join(g['cols'])}")
    print(f"    Footings: {', '.join(g['footings'])}")
    print(f"    Position: {g['position']}")
    print(f"    Section : {g['section']}")
    print(f"    Pu1     : {g['P_ult_kN']} kN")
    print(f"    Reason  : {g['reason']}")

print("""
=== FOOTING GROUPS (after symmetry) ===

  FTG  FTG-GROUP    COLS        L×B (mm)   D(mm)  Bars L / B       Pu1(kN)  NOTES
  ──── ──────────── ──────────  ─────────  ─────  ───────────────  ───────  ─────
  FG1  FGP-FCORNER  C1          1450×1525  675    12#10 / 12#10    694.23   Boundary: strap to FG4
  FG3  FGP-FCORNER  C3          1450×1525  675    12#10 / 12#10    694.23   Boundary: strap to FG5
       → FG1 = FG3 (mirror) — USE SAME DESIGN
  
  FG2  FGP-FCENTRE  C2          2200×2275  750    20#10 / 19#10    1611.52  Interior — concentric
       → Unique
  
  FG4  FGP-MEDGE    C4          1975×2050  675    16#10 / 16#10    1250.57  Boundary: strap to FG2
  FG5  FGP-MEDGE    C5          1975×2050  675    16#10 / 16#10    1250.57  Boundary: strap to FG2
       → FG4 = FG5 (mirror) — USE SAME DESIGN
  
  FG6  FGP-REDGE    C6          2000×2075  675    17#10 / 16#10    1283.88  Boundary: strap to FG2
  FG7  FGP-REDGE    C7          *needs fix 675    *needs fix        1283.88  Boundary: strap to FG2
       → FG6 = FG7 after column section corrected to 230×450mm
  
  FG8  FGP-RCORNER  C8          1150×1200  525    8#10 / 8#10      409.44   Boundary: strap FG6+FG9
  FG10 FGP-RCORNER  C10         1150×1200  525    8#10 / 8#10      409.44   Boundary: strap FG7+FG9
       → FG8 = FG10 (mirror) — USE SAME DESIGN
  
  FG9  FGP-RCENTRE  C9          1775×2000  675    16#10 / 14#10    1079.37  Boundary: strap to FG2
       → Unique

SUMMARY: 6 unique footing designs needed (not 10):
  FGP-FCORNER  → covers FG1 & FG3
  FGP-FCENTRE  → covers FG2 only
  FGP-MEDGE    → covers FG4 & FG5
  FGP-REDGE    → covers FG6 & FG7 (after col section fix)
  FGP-RCORNER  → covers FG8 & FG10
  FGP-RCENTRE  → covers FG9 only
""")
