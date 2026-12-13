"""
Set column design parameters in STRUDS:
  MinWidth  = 230mm
  MinDepth  = 450mm  (was 300mm — this is the root cause)
  Constant  = both directions

Then:
  Run Analysis
  Run RCC Design All
  Save
  Export STAAD to verify YD=0.230, ZD=0.450 for columns

Menu ID 40628 = Create > Building > Column > Set Parameters
Dialog controls from STATE.md:
  2152 = MinWidth
  2157 = MinDepth
  2158 = Increment
  2165 = IncAfterFloors
  3132 = Both radio
  3133 = Constant radio
  OK   = 1 (or similar)
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import win32gui, time, ctypes, pyautogui, os, subprocess
import struds_ui as s

pyautogui.FAILSAFE = False
pyautogui.PAUSE    = 0.08

WM_COMMAND = 0x0111
WM_SETTEXT = 0x000C

def post(h, cid, delay=1.0):
    win32gui.PostMessage(h, WM_COMMAND, cid, 0)
    time.sleep(delay)

def safe_ctrl(hwnd, cid):
    try: return win32gui.GetDlgItem(hwnd, cid) or 0
    except: return 0

def click_ctrl(hwnd, cid, delay=0.4):
    c = safe_ctrl(hwnd, cid)
    if c:
        try:
            if win32gui.IsWindowVisible(c):
                r = win32gui.GetWindowRect(c)
                pyautogui.click((r[0]+r[2])//2, (r[1]+r[3])//2)
                time.sleep(delay)
                return True
        except: pass
    return False

def set_edit(hwnd, cid, text):
    c = safe_ctrl(hwnd, cid)
    if c:
        win32gui.SendMessage(c, WM_SETTEXT, 0, str(text))
        return True
    return False

def get_dlg(timeout=4.0):
    t0 = time.time()
    while time.time()-t0 < timeout:
        dlgs = s.dialogs()
        if dlgs: return dlgs[0][0]
        time.sleep(0.25)
    return None

def dismiss(n=8):
    for _ in range(n):
        time.sleep(0.3)
        dlgs = s.dialogs()
        if not dlgs: return
        for dh, dt, dr in dlgs:
            try:
                win32gui.SetForegroundWindow(dh)
                time.sleep(0.1)
                try:
                    c = win32gui.GetDlgItem(dh, 1073)
                    if c: win32gui.SendMessage(c, 0x00F1, 1, 0)
                except: pass
                for bid in [1, 1000, 3002, 2]:
                    if click_ctrl(dh, bid, 0.2): break
            except: pass

BLD = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bld"
STD = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.std"

# ── Ensure STRUDS is running ──────────────────────────────────────
try:
    h = s.hwnd()
    title = win32gui.GetWindowText(h)
    print(f"STRUDS: {title!r}")
except:
    print("STRUDS not running — launching...")
    subprocess.Popen([r"C:\STRUDWIN\strudwin.exe"], cwd=r"C:\STRUDWIN")
    time.sleep(14)
    h = s.hwnd()
    # Open RAJAT.bld
    s.focus(); time.sleep(0.5)
    dismiss(5)
    post(h, 57601, 1.5)
    dlg = get_dlg(4.0)
    if dlg:
        win32gui.SetForegroundWindow(dlg)
        edits = []
        def _ec(c,_):
            if 'Edit' in win32gui.GetClassName(c) and win32gui.IsWindowVisible(c):
                edits.append(c)
        win32gui.EnumChildWindows(dlg, _ec, None)
        if edits:
            win32gui.SendMessage(edits[-1], WM_SETTEXT, 0, BLD)
            time.sleep(0.2)
            for bid in [1, 0x406F]:
                if click_ctrl(dlg, bid, 1.5): break
        dismiss(8)
    h = s.hwnd()
    print(f"Opened: {win32gui.GetWindowText(h)!r}")

s.focus(); time.sleep(0.5)

# If in RCC mode, stay in it — Set Parameters works in both modes
# Actually Set Parameters (40628) is under Create > Building > Column
# which is a Prepro menu. We need to be in Prepro mode.
title = win32gui.GetWindowText(h)
if 'RCC' in title:
    print("Switching to Prepro mode...")
    for cid in [40200, 40201]:
        post(h, cid, 1.0)
        if 'RCC' not in win32gui.GetWindowText(h): break
    dismiss()

# ── Step 1: Set Column Parameters ────────────────────────────────
print("\n[1] Create > Building > Column > Set Parameters (40628)...")
post(h, 40628, 1.5)
dlg = get_dlg(3.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    print(f"  Dialog: {win32gui.GetWindowText(dlg)!r}")

    # Dump all controls to understand dialog
    print("  Controls:")
    def dump(c,_):
        try:
            cid = win32gui.GetDlgCtrlID(c)
            cls = win32gui.GetClassName(c)
            txt = win32gui.GetWindowText(c)
            if win32gui.IsWindowVisible(c):
                print(f"    {cid:6d}  {cls:20s}  {txt!r}")
        except: pass
    win32gui.EnumChildWindows(dlg, dump, None)

    # Set MinWidth = 230, MinDepth = 450
    # Click Constant radio first (3133 = both dims constant)
    if not click_ctrl(dlg, 3133, 0.3):
        click_ctrl(dlg, 3132, 0.3)   # try Both radio

    # Set edit values
    for cid, val in [(2152, '230'), (2157, '450'), (2158, '50'), (2165, '1')]:
        ok = set_edit(dlg, cid, val)
        print(f"  Edit {cid} = {val!r}: {ok}")

    # Dump after setting to verify
    print("  After setting:")
    def dump2(c,_):
        try:
            cid = win32gui.GetDlgCtrlID(c)
            cls = win32gui.GetClassName(c)
            txt = win32gui.GetWindowText(c)
            if 'Edit' in cls and win32gui.IsWindowVisible(c):
                print(f"    Edit {cid}: {txt!r}")
        except: pass
    win32gui.EnumChildWindows(dlg, dump2, None)

    # Try clicking OK — from STATE.md "OK WON'T close via clicks/Enter"
    # Try multiple approaches
    closed = False
    for bid in [1, 1000, 1024]:
        if click_ctrl(dlg, bid, 0.5):
            print(f"  Clicked btn {bid}")
            if get_dlg(0.5) is None:
                closed = True; break
    if not closed:
        # Try Enter key
        pyautogui.press('return')
        time.sleep(0.5)
        if get_dlg(0.5) is None:
            closed = True
    if not closed:
        # Try Tab+Enter
        pyautogui.hotkey('alt', 'o')
        time.sleep(0.5)
        if get_dlg(0.5) is None:
            closed = True
    print(f"  Dialog closed: {closed}")
    dismiss(3)
else:
    print("  [WARN] No Set Parameters dialog — ID 40628 may need Prepro mode")

# ── Step 2: Save ──────────────────────────────────────────────────
print("\n[2] Save...")
post(h, 57603, 2.5)
dismiss(5)
print(f"  .bld = {os.path.getsize(BLD):,} bytes")

# ── Step 3: SpaceFrame ────────────────────────────────────────────
print("\n[3] SpaceFrame Generate...")
post(h, 40646, 10.0)
dismiss(5)

# ── Step 4: Analysis ──────────────────────────────────────────────
print("\n[4] Analysis...")
post(h, 40019, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    c = safe_ctrl(dlg, 1075)
    if c: win32gui.SendMessage(c, 0x00F1, 1, 0)
    click_ctrl(dlg, 1, 0.5)
dismiss(3)

post(h, 40031, 25.0)
dismiss(5)
print("  Analysis done")

# ── Step 5: RCC Design ────────────────────────────────────────────
print("\n[5] Mode > RCC Design...")
post(h, 40207, 2.5)
dismiss(3)
post(h, 40187, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    click_ctrl(dlg, 1, 0.5)
dismiss(3)
print("[6] Design All...")
post(h, 40390, 30.0)
dismiss(5)

# ── Step 6: Save + Export ─────────────────────────────────────────
post(h, 57603, 3.0)
dismiss(5)
print(f"  .bld = {os.path.getsize(BLD):,} bytes")

print("\n[7] Export STAAD...")
post(h, 40262, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    rb = safe_ctrl(dlg, 1130)
    if rb:
        r2 = win32gui.GetWindowRect(rb)
        pyautogui.click((r2[0]+r2[2])//2, (r2[1]+r2[3])//2)
        time.sleep(0.3)
    click_ctrl(dlg, 1, 1.5)
    dismiss(5)

# ── Verify ────────────────────────────────────────────────────────
time.sleep(1.0)
print("\n[8] Verify RAJAT.std...")
content = open(STD).read()
col_lines = [l.strip() for l in content.split('\n') if 'YD 0.230' in l and 'ZD' in l]
print("  Column lines:")
for l in col_lines: print(f"    {l}")

ok = all('ZD 0.450' in l for l in col_lines if l)
print()
if ok:
    print("  SUCCESS: All columns 230x450mm -- left = right")
else:
    print("  PARTIAL/FAIL: Some columns still wrong")
    print("  Try manually: RCC Design > Column > Set Parameters > MinDepth=450 > OK")
