"""
Open jinly5s.bld, run full analysis, save, then check:
1. STB nonzero bytes (analysis completion flag)
2. Mode->RCC menu state (is design enabled?)
3. BLD file size change
4. Any analysis errors from MOD3.ERR

Run from repo root: python tools/_analyse_and_check.py
"""
import sys, time, ctypes
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import run_struds_pipeline as rsp
import win32gui, win32process, psutil

BLD = Path("design-projects/rajat-villa/jinalaya/jinly5s.bld").resolve()
STB = BLD.with_suffix(".STB")
ERR = BLD.parent / "MOD3.ERR"

rsp.configure(project="design-projects/rajat-villa/jinalaya", building="jinly", version="5s")
rsp.BLD = str(BLD)
rsp.STD = str(BLD.parent / "jinly5s_out.std")
rsp.FDS = str(BLD.parent / "jinly5sD.fds")
rsp.LOG = str(Path("struds_pipeline_log.txt").resolve())
rsp.DOC_KEY = "JINLY"

print("=== Phase 1: Launch + Open ===")
ok = rsp.phase1_launch()
print("phase1_launch:", ok, " title:", rsp.doc_title())
if not ok:
    print("FAIL"); sys.exit(1)

bld_before = BLD.stat().st_size
stb_before = STB.read_bytes() if STB.exists() else b""

print("\n=== Phase 3: Analyse ===")
ok3 = rsp.phase3_analyse()
print("phase3_analyse returned:", ok3)

bld_after = BLD.stat().st_size if BLD.exists() else 0
stb_after  = STB.read_bytes()  if STB.exists() else b""
stb_nz     = sum(1 for b in stb_after if b != 0)

print(f"\nBLD before={bld_before}B  after={bld_after}B  delta={bld_after-bld_before:+d}B")
print(f"STB nonzero bytes: {stb_nz}")
print(f"MOD3.ERR exists: {ERR.exists()}")
if ERR.exists():
    print("MOD3.ERR:", ERR.read_text(encoding="windows-1252", errors="replace").strip()[:300])

# Check menu state
user32 = ctypes.windll.user32
struds_pids = {p.pid for p in psutil.process_iter(["name"])
               if (p.info.get("name") or "").lower() == "strudwin.exe"}
main_h = None
def cb(h, _):
    global main_h
    try:
        _, pid = win32process.GetWindowThreadProcessId(h)
        if pid in struds_pids and win32gui.GetMenu(h) and win32gui.GetParent(h) == 0:
            main_h = h
    except Exception:
        pass
win32gui.EnumWindows(cb, None)

if main_h:
    hmenu = win32gui.GetMenu(main_h)
    mode_sub  = user32.GetSubMenu(hmenu, 8)
    file_sub  = user32.GetSubMenu(hmenu, 0)
    rcc_state  = user32.GetMenuState(mode_sub, 2, 0x400)
    save_state = user32.GetMenuState(file_sub, 7, 0x400)
    print(f"\nPost-analysis menu: File Save grayed={bool(save_state&1)}  Mode RCC grayed={bool(rcc_state&1)}")
    print("CONCLUSION:", "ANALYSIS OK - RCC DESIGN ENABLED" if not bool(rcc_state&1) else "ANALYSIS FAILED - RCC DESIGN DISABLED")
else:
    print("STRUDS not found after analysis")
