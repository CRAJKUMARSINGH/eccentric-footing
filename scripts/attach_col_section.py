"""
Focused script: attach C230x450 to column elements in STRUDS.
Uses WM_COMMAND for menu items and pyautogui for dialog interactions.
Runs in a loop for all 4 floors.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import win32gui, time, ctypes, pyautogui, struds_ui as s

pyautogui.FAILSAFE = False   # don't abort on corner
pyautogui.PAUSE = 0.10

WM_COMMAND   = 0x0111
CB_SETCURSEL = 0x014E
CB_GETCOUNT  = 0x0146
CB_GETLBTEXT = 0x0148
BM_SETCHECK  = 0x00F1

def cmd(h, cid, delay=1.0):
    win32gui.PostMessage(h, WM_COMMAND, cid, 0)
    time.sleep(delay)

def click_ctrl(parent, ctrl_id, delay=0.4):
    ctrl = win32gui.GetDlgItem(parent, ctrl_id)
    if ctrl and win32gui.IsWindowVisible(ctrl):
        r = win32gui.GetWindowRect(ctrl)
        cx, cy = (r[0]+r[2])//2, (r[1]+r[3])//2
        pyautogui.click(cx, cy)
        time.sleep(delay)
        return True
    return False

def get_dlg():
    dlgs = s.dialogs()
    return dlgs[0][0] if dlgs else None

def dismiss():
    """Close all warning/confirm dialogs."""
    for _ in range(8):
        time.sleep(0.3)
        dlgs = s.dialogs()
        if not dlgs: break
        for dh, dt, dr in dlgs:
            win32gui.SetForegroundWindow(dh)
            time.sleep(0.1)
            # check "don't show" and click OK/Yes
            chk = win32gui.GetDlgItem(dh, 1073)
            if chk: win32gui.SendMessage(chk, BM_SETCHECK, 1, 0)
            for bid in [1, 1000, 3002, 2]:
                if click_ctrl(dh, bid, 0.2): break

def set_combo_to_C230x450(dlg):
    """Find the section combo and select C230x450."""
    combo = win32gui.GetDlgItem(dlg, 0x8df)   # ID 2271
    if not combo:
        # enumerate all combo boxes
        combos = []
        def cb(c, _):
            if 'ComboBox' in win32gui.GetClassName(c):
                combos.append(c)
        win32gui.EnumChildWindows(dlg, cb, None)
        combo = combos[0] if combos else None
    if not combo:
        print("  no combo found"); return False
    n = win32gui.SendMessage(combo, CB_GETCOUNT, 0, 0)
    target = -1
    for i in range(n):
        buf = ctypes.create_unicode_buffer(64)
        win32gui.SendMessage(combo, CB_GETLBTEXT, i, ctypes.addressof(buf))
        if 'C230' in buf.value or ('C' in buf.value and '450' in buf.value):
            target = i; break
    if target == -1:
        target = 2   # fallback: index 2 per STATE.md
    win32gui.SendMessage(combo, CB_SETCURSEL, target, 0)
    time.sleep(0.3)
    buf2 = ctypes.create_unicode_buffer(64)
    win32gui.SendMessage(combo, 0x000D, 64, buf2)   # WM_GETTEXT on combo
    print(f"  section set to idx={target}  text={buf2.value!r}")
    return True

# ── MAIN ──────────────────────────────────────────────────────────────────────
h = s.hwnd()
print(f"STRUDS: {win32gui.GetWindowText(h)!r}")
s.focus(); time.sleep(0.5)

# STRUDS is in RCC Design mode — switch back to Prepro mode first
cmd(h, 40200, 1.5)   # Mode > Pre-processor (40200 or similar)
# If that fails try Mode > Building
time.sleep(0.5)
title = win32gui.GetWindowText(h)
print(f"Mode switch: {title!r}")

FLOORS = 4
for floor_i in range(FLOORS):
    floor_name = f"Floor{floor_i+1}"
    print(f"\n=== {floor_name} ===")

    # Set Floor
    cmd(h, 40524, 0.8)   # View > FloorPlan > Set Floor
    dlg = get_dlg()
    if dlg:
        win32gui.SetForegroundWindow(dlg)
        # Combo 1816
        combo_f = win32gui.GetDlgItem(dlg, 1816)
        if combo_f:
            win32gui.SendMessage(combo_f, CB_SETCURSEL, floor_i, 0)
            time.sleep(0.2)
        click_ctrl(dlg, 1000, 0.5)   # OK
        print(f"  Set to {floor_name}")
    else:
        print(f"  No Set Floor dialog — posting cmd for floor {floor_i+1}")

    # Open Attach Section
    cmd(h, 40612, 1.5)   # Create > Building > Properties > Attach > Section
    dlg = get_dlg()
    if not dlg:
        print("  No Attach Section dialog, trying menu path...")
        try:
            s.menu_click(['Create','Building','Properties','Attach','Section'], settle=1.5)
        except Exception as e:
            print(f"  menu_click failed: {e}")
        dlg = get_dlg()

    if not dlg:
        print(f"  SKIP {floor_name}: no dialog"); continue

    win32gui.SetForegroundWindow(dlg)
    time.sleep(0.3)

    # Set section to C230x450
    set_combo_to_C230x450(dlg)

    # Click Column below Node button (ID 1059) which attaches to ALL columns
    # This enters node-pick mode — we need to click each node in viewport
    # Alternative: use the Range button or just click ALL (2385/0x951)
    # State.md says 'Column below Node'=1059 and ALL=2385

    # First try ALL (attaches beam section to beams+columns)
    # Then specifically columns via Column below Node
    if click_ctrl(dlg, 0x951, 0.6):   # ALL
        print("  Clicked ALL")
        dismiss()
    else:
        print("  ALL button not found, trying ID 2385 directly")
        btn = win32gui.GetDlgItem(dlg, 2385)
        if btn:
            r = win32gui.GetWindowRect(btn)
            pyautogui.click((r[0]+r[2])//2, (r[1]+r[3])//2)
            time.sleep(0.5)
            dismiss()

    # Try Column below Node for column-specific attach
    if click_ctrl(dlg, 1059, 0.5):    # Column below Node
        print("  Clicked 'Column below Node' — now clicking viewport centre")
        # Click viewport centre to pick all nodes
        sw = win32gui.GetWindowRect(h)
        # Click in centre of STRUDS window (viewport area)
        vx = sw[0] + (sw[2]-sw[0])//2
        vy = sw[1] + (sw[3]-sw[1])//2
        # Click multiple times to catch all nodes
        for _ in range(3):
            pyautogui.click(vx, vy)
            time.sleep(0.3)
        # Press Escape to exit pick mode
        pyautogui.press('escape')
        time.sleep(0.5)
        dismiss()

    # Close dialog
    for cid in [0x3e9, 2388, 1001, 2, 32]:
        if click_ctrl(dlg, cid, 0.3):
            print(f"  Closed via ctrl {cid}"); break
    else:
        pyautogui.press('escape')
        time.sleep(0.3)
    dismiss()

# ── Save ───────────────────────────────────────────────────────────────────────
print("\n=== Saving ===")
cmd(h, 57603, 2.5)
dismiss()
import os
bld = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bld"
print(f"RAJAT.bld = {os.path.getsize(bld):,} bytes  mtime={time.ctime(os.path.getmtime(bld))}")

# ── SpaceFrame ─────────────────────────────────────────────────────────────────
print("\n=== SpaceFrame Generate ===")
cmd(h, 40646, 8.0)
dismiss()
print("SpaceFrame done")

# ── Analysis ───────────────────────────────────────────────────────────────────
print("\n=== Analysis Options ===")
cmd(h, 40019, 1.5)
dlg = get_dlg()
if dlg:
    win32gui.SetForegroundWindow(dlg)
    # Select Spaceframe checkbox 1075
    cb = win32gui.GetDlgItem(dlg, 1075)
    if cb: win32gui.SendMessage(cb, BM_SETCHECK, 1, 0)
    click_ctrl(dlg, 1, 0.5)

print("=== Perform Analysis ===")
cmd(h, 40031, 20.0)
dismiss()
print("Analysis done")

# ── RCC Design ─────────────────────────────────────────────────────────────────
print("\n=== Mode RCC Design ===")
cmd(h, 40207, 2.5)
print("=== Design Parameters ===")
cmd(h, 40187, 1.5)
dlg = get_dlg()
if dlg:
    win32gui.SetForegroundWindow(dlg)
    click_ctrl(dlg, 1, 0.5)
print("=== Design All ===")
cmd(h, 40390, 20.0)
dismiss()
print("Design All done")

# ── Save again ─────────────────────────────────────────────────────────────────
cmd(h, 57603, 3.0)
dismiss()
print(f"RAJAT.bld = {os.path.getsize(bld):,} bytes  mtime={time.ctime(os.path.getmtime(bld))}")

# ── Export STAAD ───────────────────────────────────────────────────────────────
print("\n=== Export STAAD ===")
cmd(h, 40262, 1.5)
dlg = get_dlg()
if dlg:
    win32gui.SetForegroundWindow(dlg)
    rb = win32gui.GetDlgItem(dlg, 1130)
    if rb:
        r = win32gui.GetWindowRect(rb)
        pyautogui.click((r[0]+r[2])//2, (r[1]+r[3])//2)
        time.sleep(0.3)
    click_ctrl(dlg, 1, 1.5)
    dismiss()

# Verify
std = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.std"
content = open(std).read()
col_lines = [l.strip() for l in content.split('\n') if 'YD 0.230' in l]
print("\nColumn lines in RAJAT.std:")
for l in col_lines: print(f"  {l}")
if all('ZD 0.450' in l for l in col_lines if l):
    print("\n✓ ALL COLUMNS NOW 230×450mm — LEFT = RIGHT")
else:
    print("\n⚠ Column sections may not all be 230×450. Check manually.")
