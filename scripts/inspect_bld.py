"""Inspect .bld binary: find Default Section and column element data."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import struct, re

BLD = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bld"
data = open(BLD, 'rb').read()

def f32(x): return struct.pack('<f', x)

# Find all section name strings
print("=== All section-like strings in .bld ===")
# MFC strings: 2-byte length + UTF-8/ASCII
# Look for known names
for name in [b'C230x450', b'B230x450', b'Default Section', b'CSec1', b'M20', b'Fe415', b'Sec4']:
    offsets = []
    start = 0
    while True:
        idx = data.find(name, start)
        if idx == -1: break
        offsets.append(idx)
        # Show what comes after
        after = data[idx+len(name):idx+len(name)+20]
        before = data[max(0,idx-6):idx]
        print(f"  {name.decode():20s} @ 0x{idx:06X}  before={before.hex()}  after={after.hex()}")
        start = idx + 1

print("\n=== Column element data ===")
print("Looking for CColumnElement pattern...")
tag = b'CColumnElement'
start = 0
count = 0
while count < 5:
    idx = data.find(tag, start)
    if idx == -1: break
    count += 1
    # Show surrounding 80 bytes
    ctx = data[max(0,idx-4):idx+80]
    print(f"  CColumnElement @ 0x{idx:06X}")
    print(f"  {ctx.hex(' ')}")
    # Look for section name within next 100 bytes
    next_data = data[idx:idx+100]
    for sname in [b'C230x450', b'B230x450', b'Default Section', b'CSec']:
        si = next_data.find(sname)
        if si >= 0:
            print(f"  → section: {sname.decode()!r} at +{si}")
    start = idx + 1
print(f"Total CColumnElement: {count}")

# How many Default Section occurrences total
ds_count = data.count(b'Default Section')
c230_count = data.count(b'C230x450')
b230_count = data.count(b'B230x450')
print(f"\n=== Counts ===")
print(f"'Default Section': {ds_count}")
print(f"'C230x450':        {c230_count}")
print(f"'B230x450':        {b230_count}")

# The Default Section dimensions
print("\n=== Default Section context ===")
idx = data.find(b'Default Section')
while idx >= 0:
    ctx = data[max(0,idx-8):idx+40]
    print(f"  0x{idx:06X}: {ctx.hex(' ')}")
    idx = data.find(b'Default Section', idx+1)
    if idx > 0 and data.count(b'Default Section', 0, idx) > 10:
        print("  ... (many more)")
        break
