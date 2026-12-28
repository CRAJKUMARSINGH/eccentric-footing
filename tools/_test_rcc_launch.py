"""
Open jinly5s.bld via the pipeline's phase1_launch, then immediately test
Mode->RCC (before analysis). Reports whether design.exe launches.
"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import run_struds_pipeline as rsp
import win32gui, win32process, psutil

rsp.configure(
    project="design-projects/rajat-villa/jinalaya",
    building="jinly",
    version="5s",
)
rsp.BLD = str(Path("design-projects/rajat-villa/jinalaya/jinly5s.bld").resolve())
rsp.STD = str(Path("design-projects/rajat-villa/jinalaya/jinly5s_out.std").resolve())
rsp.FDS = str(Path("design-projects/rajat-villa/jinalaya/jinly5sD.fds").resolve())
rsp.LOG = str(Path("struds_pipeline_log.txt").resolve())
rsp.DOC_KEY = "JINLY"

print("=== Phase 1: Launch + Open ===")
ok = rsp.phase1_launch()
print("phase1_launch returned:", ok)
print("title:", rsp.doc_title())

if not ok:
    print("FAIL: could not open jinly5s.bld")
    sys.exit(1)

print("\n=== Checking menu states ===")
import ctypes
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
hmenu = win32gui.GetMenu(main_h)
file_sub  = user32.GetSubMenu(hmenu, 0)
mode_sub  = user32.GetSubMenu(hmenu, 8)
rcc_state = user32.GetMenuState(mode_sub, 2, 0x400)
save_state = user32.GetMenuState(file_sub, 7, 0x400)
print(f"File Save grayed={bool(save_state&1)}  Mode RCC grayed={bool(rcc_state&1)}")

print("\n=== Testing Mode->RCC (PostMessage 40207) ===")
win32gui.SetForegroundWindow(main_h)
time.sleep(0.5)
win32gui.PostMessage(main_h, 0x0111, 40207, 0)
print("Waiting 20s for design.exe...")
time.sleep(20)

design = [p for p in psutil.process_iter(["name","pid"])
          if (p.info.get("name") or "").lower() == "design.exe"]
print("design.exe:", design)
titles = []
def cb2(h, _):
    t = win32gui.GetWindowText(h)
    if t: titles.append((t[:70], win32gui.IsWindowVisible(h)))
win32gui.EnumWindows(cb2, None)
for t, v in titles:
    if any(k in t.lower() for k in ("strud","jinly","rcc","design")):
        print(" ", repr(t), "vis=", v)
