"""
Patch RAJAT.bld directly to change all column section references
from 'C230x450' with wrong dimensions to correct dimensions,
and replace 'Default Section' references on column elements with C230x450.

The STRUDS .bld is a binary MFC serialization file. Key insight from
read_col_design.py: the .bld contains literal strings 'C230x450',
'B230x450', 'Default Section' as length-prefixed Pascal strings.

The column elements all reference 'Default Section' instead of 'C230x450'.
We can patch this by:
1. Reading the binary file
2. Finding all occurrences of b'Default Section' in column element contexts
3. The section name 'C230x450' is 8 chars, 'Default Section' is 15 chars --
   different length, so we cannot do a simple byte substitution.

ALTERNATIVE: The .cds binary shows CRectRCCColDesignData with section data
embedded. The actual section dimensions are stored as floats in the binary.

From STATE.md:
  Section Define dialog stores: b(width), D(depth) as floats
  B230x450: b=0.230, D=0.450
  C230x450: b=0.230, D=0.450  (SAME dimensions, different name in STRUDS)
  
  Current columns: YD=0.230, ZD=0.300 → b=0.230, D=0.300
  Target:          YD=0.230, ZD=0.450 → b=0.230, D=0.450

The float 0.300 as IEEE 754 little-endian = 9A 99 99 3E
The float 0.450 as IEEE 754 little-endian = 66 66 E6 3E
The float 0.230 as IEEE 754 little-endian = 76 E6 6B 3E

We can scan for the pattern: b=0.230, D=0.300 (the wrong column section)
and replace D=0.300 with D=0.450.

BUT we must be careful: beams are YD=0.450, ZD=0.230.
The column section has b(ZD)=0.230, D(YD)=0.300.
The beam section has b(ZD)=0.230, D(YD)=0.450.

In binary, section data is stored as a struct. Let's find the pattern
specific to the column section (small D=0.300) and replace it.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import struct, shutil, os, re

BLD = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bld"
BAK = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT_before_patch.bak"

# Float values as little-endian IEEE 754
def f32(x):
    return struct.pack('<f', x)

f_030 = f32(0.300)   # 9A 99 99 3E
f_045 = f32(0.450)   # 66 66 E6 3E
f_023 = f32(0.230)   # 76 E6 6B 3E
f_045b = f32(0.450)

print(f"Float 0.300 = {f_030.hex()}")
print(f"Float 0.450 = {f_045.hex()}")
print(f"Float 0.230 = {f_023.hex()}")

# Read .bld
data = open(BLD, 'rb').read()
print(f"\n.bld size: {len(data):,} bytes")

# Find the section definition block for the column default section
# The pattern we're looking for in column section definitions:
# b=0.230 immediately followed (in same struct) by D=0.300
# In STRUDS CRectangularSolidSection serialization:
# The struct stores: b, D, Bf, Df, ... as floats
# Pattern: [f(0.230)][f(0.300)] — b_col=0.230, D_col=0.300
pattern_wrong  = f_023 + f_030   # 0.230 then 0.300 (wrong column dim)
pattern_correct= f_023 + f_045   # 0.230 then 0.450 (correct column dim)

# Count occurrences
count_wrong   = data.count(pattern_wrong)
count_correct_beam = data.count(f_030 + f_023)   # beam: D=0.300... wait
# Actually beam is b=0.230, D=0.450 → f(0.230)+f(0.450)
count_beam    = data.count(f_023 + f_045)

print(f"\nPattern b=0.230,D=0.300 (wrong columns): {count_wrong} occurrences")
print(f"Pattern b=0.230,D=0.450 (beams/correct): {count_beam} occurrences")

# Show context around each wrong occurrence
offsets_wrong = []
start = 0
while True:
    idx = data.find(pattern_wrong, start)
    if idx == -1: break
    offsets_wrong.append(idx)
    # Show surrounding bytes
    ctx_start = max(0, idx-16)
    ctx_end   = min(len(data), idx+32)
    ctx       = data[ctx_start:ctx_end]
    print(f"  offset 0x{idx:08X}: ...{ctx.hex(' ')}...")
    start = idx + 1

if count_wrong == 0:
    print("\nNo wrong pattern found — columns may already be correct OR stored differently")
    # Try looking for C230x450 section name and check its dimensions
    sec_name = b'C230x450'
    idx2 = data.find(sec_name)
    if idx2 >= 0:
        print(f"Found 'C230x450' at offset 0x{idx2:X}")
        ctx = data[max(0,idx2-4):idx2+40]
        print(f"  Context: {ctx.hex(' ')}")
    
    # Try different float representations (double precision)
    f64_030 = struct.pack('<d', 0.300)
    f64_045 = struct.pack('<d', 0.450)
    f64_023 = struct.pack('<d', 0.230)
    print(f"\nDouble 0.300 = {f64_030.hex()}")
    print(f"Double 0.450 = {f64_045.hex()}")
    c64 = data.count(f64_023 + f64_030)
    print(f"Pattern double b=0.230,D=0.300: {c64}")
    c64b = data.count(f64_030 + f64_023)
    print(f"Pattern double D=0.300,b=0.230: {c64b}")
else:
    print(f"\nFound {count_wrong} wrong column section occurrences.")
    print(f"These are at offsets: {[hex(o) for o in offsets_wrong]}")
    
    # Backup
    if not os.path.exists(BAK):
        shutil.copy2(BLD, BAK)
        print(f"Backed up to {BAK}")
    
    # Patch
    patched = data.replace(pattern_wrong, pattern_correct)
    patched_count = patched.count(pattern_correct) - count_beam
    
    with open(BLD, 'wb') as f:
        f.write(patched)
    
    print(f"Patched: replaced {count_wrong} occurrences of b=0.230,D=0.300 → b=0.230,D=0.450")
    print(f".bld size after patch: {os.path.getsize(BLD):,} bytes")
    print("\nREMEMBER: Open the patched .bld in STRUDS, run Analysis, RCC Design, Save.")
