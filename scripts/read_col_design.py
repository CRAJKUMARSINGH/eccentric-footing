"""Extract column design data from STRUDS .cds binary file and beam reports."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import struct, os, re

# Read RAJA011D.bms (Floor 1 beam design) for column group data
# Also scan RAJATD.cds for column section info

folder = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA"

# Try reading the column design from RAJATD.cds as text where possible
cds = open(os.path.join(folder, "RAJATD.cds"), "rb").read()

# Extract readable strings (length-prefixed Pascal-style or null-terminated)
import re
strings = re.findall(b'[\x20-\x7e]{4,}', cds)
useful = []
for s in strings:
    t = s.decode('ascii', errors='replace')
    if any(k in t for k in ['Section','Col','Beam','Floor','230','300','450','525',
                              'FG','M20','Fe415','Design','mm','kN','bar','dia',
                              '#','Ast','pt','Provide','12','16','20','25']):
        useful.append(t)

print("=== Useful strings from RAJATD.cds ===")
for u in useful[:100]:
    print(f"  {u!r}")

# Also read RAJA011D.bms through RAJA041D.bms
print("\n=== Beam design files (column sections visible) ===")
for f in ['RAJA011D.bms','RAJA021D.bms','RAJA031D.bms','RAJA041D.bms']:
    path = os.path.join(folder, f)
    data = open(path, 'rb').read()
    strs = re.findall(b'[\x20-\x7e]{4,}', data)
    print(f"\n--- {f} ---")
    for s in strs[:60]:
        t = s.decode('ascii', errors='replace')
        if any(k in t for k in ['C230','B230','Section','col','Col','230','300',
                                  '450','525','mm','kN','bar','Ast','Provide']):
            print(f"  {t!r}")
