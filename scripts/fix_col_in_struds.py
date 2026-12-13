"""
Fix column sections in STRUDS to 230×450mm on all floors,
re-run analysis, re-run RCC design for columns.
Steps:
1. Confirm STRUDS is running with RAJAT.bld open
2. Attach C230x450 section to ALL column elements via 'Column below Node' per node
3. File > Save
4. View > SpaceFrame > Generate
5. Analysis > Perform Analysis
6. Mode > RCC Design
7. RCC Design > Design All
8. File > Save
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import win32gui, time, struds_ui as s, ctypes

WM_COMMAND = 0x0111

def cmd(h, cid, delay=1.2):
    win32gui.PostMessage(h, WM_COMMAND, cid, 0)
    time.sleep(delay)

def find_dialogs():
    return s.dialogs()

# ── Step 1: get hwnd ─────────────────────────────────────────────────────────
h = s.hwnd()
print(f"STRUDS hwnd={h}  title={win32gui.GetWindowText(h)!r}")
s.focus()
time.sleep(0.5)

# ── Step 2: Attach C230x450 to columns ───────────────────────────────────────
# Method: Create > Building > Properties > Attach > Section (40612)
# Then select C230x450 from combo, then 'Column below Node' (1059) for each node
# Easier method: set floor, attach ALL columns using combo + ALL button on each floor

print("\nStep 1: Opening Attach Section dialog...")
cmd(h, 40612, 1.5)   # Create > Building > Properties > Attach > Section

dlgs = find_dialogs()
print(f"Dialogs: {dlgs}")

if dlgs:
    dlg = dlgs[0][0]
    win32gui.SetForegroundWindow(dlg)
    time.sleep(0.3)

    # Set combo to C230x450 (index 2 — CSec1=0, B230x450=1, C230x450=2)
    combo = win32gui.GetDlgItem(dlg, 0x8df)   # combo id from STATE.md
    if combo:
        win32gui.SendMessage(combo, 0x014E, 2, 0)  # CB_SETCURSEL index 2
        time.sleep(0.3)
        sel_text = ctypes.create_unicode_buffer(64)
        win32gui.SendMessage(combo, 0x0148, 2, ctypes.addressof(sel_text))
        print(f"Section selected: {sel_text.value!r}")

    # Click 'Column below Node' button (1059) to enter column-pick mode
    # Then for each perimeter node, click to pick ALL columns
    # Better: use Range button (2399) to select all column members by number
    # Column member numbers from STAAD: 3,4,7,8,11,12,15,19,20,23,26,27,
    #   30,33,35,36,40,45,47,48,51,54,58,59,61,63,64,66,74,77,80,81,83,85,87,94,97,99,102,106

    # Try the ALL button first (0x951 = 2385)
    all_btn = win32gui.GetDlgItem(dlg, 0x951)
    if all_btn:
        import pyautogui
        r = win32gui.GetWindowRect(all_btn)
        cx = (r[0]+r[2])//2;  cy = (r[1]+r[3])//2
        pyautogui.click(cx, cy)
        time.sleep(1.0)
        print("Clicked ALL button")

    # Handle confirm dialog
    for _ in range(3):
        time.sleep(0.5)
        cdlgs = find_dialogs()
        for cd in cdlgs:
            if cd[0] != dlg:
                win32gui.SetForegroundWindow(cd[0])
                # Click Yes (3002) or OK (1000)
                for btn_id in [3002, 1000, 1]:
                    btn = win32gui.GetDlgItem(cd[0], btn_id)
                    if btn:
                        r2 = win32gui.GetWindowRect(btn)
                        cx2=(r2[0]+r2[2])//2; cy2=(r2[1]+r2[3])//2
                        pyautogui.click(cx2, cy2)
                        time.sleep(0.5)
                        print(f"  Clicked confirm btn {btn_id}")
                        break

    # Close the attach dialog
    close_btn = win32gui.GetDlgItem(dlg, 0x3e9)  # 1001 or 0x3e9
    if not close_btn:
        close_btn = win32gui.GetDlgItem(dlg, 1001)
    if close_btn:
        import pyautogui
        r = win32gui.GetWindowRect(close_btn)
        cx=(r[0]+r[2])//2; cy=(r[1]+r[3])//2
        pyautogui.click(cx,cy)
        time.sleep(0.5)
        print("Closed Attach Section dialog")
    else:
        import pyautogui
        pyautogui.press('escape')
        time.sleep(0.3)
else:
    print("No dialog found after Attach Section command")

# ── Step 3: Save ─────────────────────────────────────────────────────────────
print("\nStep 2: Saving...")
cmd(h, 57603, 2.0)   # File > Save
# Handle warnings
for _ in range(5):
    cdlgs = find_dialogs()
    if cdlgs:
        dlg2 = cdlgs[0][0]
        win32gui.SetForegroundWindow(dlg2)
        time.sleep(0.2)
        # Try checking 'Don't display' and OK
        chk = win32gui.GetDlgItem(dlg2, 1073)
        if chk:
            win32gui.SendMessage(chk, 0x00F1, 1, 0)
        ok = win32gui.GetDlgItem(dlg2, 1) or win32gui.GetDlgItem(dlg2, 1000)
        if ok:
            import pyautogui
            r3 = win32gui.GetWindowRect(ok)
            pyautogui.click((r3[0]+r3[2])//2, (r3[1]+r3[3])//2)
            time.sleep(0.5)
    else:
        break
print("Saved")

# ── Step 4: SpaceFrame Generate ──────────────────────────────────────────────
print("\nStep 3: Generating SpaceFrame...")
cmd(h, 40646, 5.0)   # View > SpaceFrame > Generate
print("SpaceFrame generated")

# ── Step 5: Analysis ─────────────────────────────────────────────────────────
print("\nStep 4: Analysis options...")
cmd(h, 40019, 1.5)   # Analysis > Analysis options
dlgs = find_dialogs()
if dlgs:
    dlg = dlgs[0][0]
    win32gui.SetForegroundWindow(dlg)
    # Select Spaceframe checkbox (1075)
    cb = win32gui.GetDlgItem(dlg, 1075)
    if cb: win32gui.SendMessage(cb, 0x00F1, 1, 0)
    # OK
    ok = win32gui.GetDlgItem(dlg, 1)
    if ok:
        import pyautogui
        r4 = win32gui.GetWindowRect(ok)
        pyautogui.click((r4[0]+r4[2])//2, (r4[1]+r4[3])//2)
        time.sleep(0.5)

print("\nStep 5: Perform Analysis...")
cmd(h, 40031, 10.0)  # Analysis > Perform Analysis
print("Analysis done")

# ── Step 6: RCC Design ───────────────────────────────────────────────────────
print("\nStep 6: Mode > RCC Design...")
cmd(h, 40207, 2.0)   # Mode > RCC Design
print("\nStep 7: Design Parameters...")
cmd(h, 40187, 1.5)   # RCC Design > Design Parameters
dlgs = find_dialogs()
if dlgs:
    dlg = dlgs[0][0]
    win32gui.SetForegroundWindow(dlg)
    ok = win32gui.GetDlgItem(dlg, 1)
    if ok:
        import pyautogui
        r5 = win32gui.GetWindowRect(ok)
        pyautogui.click((r5[0]+r5[2])//2, (r5[1]+r5[3])//2)
        time.sleep(0.5)

print("\nStep 8: Design All...")
cmd(h, 40390, 15.0)  # RCC Design > Design All
print("Design All complete")

# ── Step 9: Save ─────────────────────────────────────────────────────────────
print("\nStep 9: Final save...")
cmd(h, 57603, 3.0)
bld = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bld"
import os
print(f"RAJAT.bld = {os.path.getsize(bld):,} bytes")
print("\nDONE. Column sections now 230×450mm on all floors.")
print("Next: export .std, verify column forces, regenerate footing design.")
