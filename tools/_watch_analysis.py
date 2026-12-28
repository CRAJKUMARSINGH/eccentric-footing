"""
Watch STB and BLD for analysis completion signals.
Run while STRUDS analysis is in progress.
Polls every 2s for up to 15 min.
"""
import time, os
from pathlib import Path

BLD = Path(r"E:\Rajkumar\eccentric-footing\design-projects\rajat-villa\jinalaya\jinly5s.bld")
STB = Path(r"E:\Rajkumar\eccentric-footing\design-projects\rajat-villa\jinalaya\jinly5s.STB")
ESR = Path(r"E:\Rajkumar\eccentric-footing\design-projects\rajat-villa\jinalaya\jinly5s.ESR")

t0 = time.time()
bld0 = BLD.stat().st_mtime if BLD.exists() else 0
stb0 = STB.stat().st_mtime if STB.exists() else 0

print(f"Watching for analysis completion (up to 15 min)...")
print(f"BLD: {BLD.stat().st_size} B  mtime={time.ctime(bld0)}")
stb_data = STB.read_bytes() if STB.exists() else b""
nz0 = sum(1 for b in stb_data if b != 0)
print(f"STB: {len(stb_data)} B  nonzero={nz0}")

for i in range(450):  # 450 * 2s = 900s = 15 min
    time.sleep(2)
    elapsed = time.time() - t0

    bld_mt = BLD.stat().st_mtime if BLD.exists() else 0
    bld_sz = BLD.stat().st_size  if BLD.exists() else 0
    stb_mt = STB.stat().st_mtime if STB.exists() else 0
    stb_data = STB.read_bytes()   if STB.exists() else b""
    nz = sum(1 for b in stb_data if b != 0)
    esr_exists = ESR.exists()

    changed = []
    if bld_mt != bld0: changed.append(f"BLD mtime changed -> {bld_sz} B")
    if stb_mt != stb0: changed.append(f"STB mtime changed")
    if nz != nz0:      changed.append(f"STB nonzero: {nz0}->{nz}")
    if esr_exists:     changed.append("ESR appeared!")

    if changed or i % 15 == 0:
        print(f"[{elapsed:5.0f}s] BLD={bld_sz}B  STB_nz={nz}  ESR={'YES' if esr_exists else 'no'}  " + " | ".join(changed))

    if nz > 0 or esr_exists or bld_mt != bld0:
        print(f"ANALYSIS COMPLETE at {elapsed:.0f}s")
        break

    bld0 = bld_mt; stb0 = stb_mt; nz0 = nz

print("Done.")
