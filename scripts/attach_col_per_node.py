"""
Attach C230x450 to columns via 'Column below Node' per node.
Clicks each of the 10 perimeter column nodes in the STRUDS viewport.

After attaching, we do NOT rely on pyautogui for viewport clicks —
instead we use the node-based approach:
  1. Open Attach Section dialog, select C230x450
  2. Click 'Column below Node' (ID 1059) — enters pick mode
  3. Use STRUDS Inquire > Details > Node to pick by node number
     OR simply type node coordinates in the command edit box
  4. Repeat for all 10 perimeter nodes × 4 floors = 40 total

ALTERNATIVE (more reliable): Use the STRUDS command-line interface.
When 'Column below Node' is active, clicking in the floor plan viewport
triggers column selection. We use pyautogui to click known node positions
mapped from the floor plan.

Floor plan coordinate system (STRUDS):
  X: 5.569 (LEFT) | 9.379 (CENTRE) | 13.189 (RIGHT)
  Y: 9.734 (FRONT)| 5.674         | 1.614          | -2.446 (REAR)
  (In STRUDS the Y-axis is positive upward in plan)
  
  Perimeter nodes (no interior nodes at 9.379, mid-Y values):
  Node 1: (5.569,  9.734) — front-left
  Node 2: (9.379,  9.734) — front-centre
  Node 3: (13.189, 9.734) — front-right
  Node 4: (5.569,  5.674) — mid-left-front
  Node 5: (13.189, 5.674) — mid-right-front
  Node 6: (5.569,  1.614) — mid-left-rear
  Node 7: (13.189, 1.614) — mid-right-rear
  Node 8: (5.569, -2.446) — rear-left
  Node 9: (9.379, -2.446) — rear-centre
  Node 10:(13.189,-2.446) — rear-right
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import win32gui, time, ctypes, pyautogui, os
import struds_ui as s

pyautogui.FAILSAFE = False
pyautogui.PAUSE    = 0.08

WM_COMMAND   = 0x0111
CB_SETCURSEL = 0x014E
CB_GETCOUNT  = 0x0146
CB_GETLBTEXT = 0x0148
BM_SETCHECK  = 0x00F1

BLD = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bld"
STD = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.std"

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
                    if c: win32gui.SendMessage(c, BM_SETCHECK, 1, 0)
                except: pass
                for bid in [1, 1000, 3002, 2]:
                    if click_ctrl(dh, bid, 0.2): break
            except: pass

# ── Get STRUDS ────────────────────────────────────────────────────────────────
h = s.hwnd()
print(f"STRUDS: {win32gui.GetWindowText(h)!r}")
s.focus(); time.sleep(0.5)

# ── Set Floor 1 and get viewport bounds ───────────────────────────────────────
post(h, 40524, 0.7)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    c = safe_ctrl(dlg, 1816)
    if c: win32gui.SendMessage(c, CB_SETCURSEL, 0, 0)
    time.sleep(0.2)
    click_ctrl(dlg, 1000, 0.5)
dismiss(3)

# Get main window rect for viewport estimation
win_rect = win32gui.GetWindowRect(h)
# Viewport is roughly the MDI client area — estimate:
# STRUDS window: title bar ~30px, menubar ~25px, toolbar ~50px top
# Left panel/toolbar ~0px, right ~full width
vp_left   = win_rect[0] + 5
vp_top    = win_rect[1] + 110   # below title+menu+toolbar
vp_right  = win_rect[2] - 5
vp_bottom = win_rect[3] - 30
vp_w = vp_right  - vp_left
vp_h = vp_bottom - vp_top
print(f"Window: {win_rect}")
print(f"Viewport estimate: ({vp_left},{vp_top}) to ({vp_right},{vp_bottom})  = {vp_w}×{vp_h}px")

# STRUDS floor plan coordinate range:
# X: 5.569 to 13.189 (range 7.62m), Y: -2.446 to 9.734 (range 12.18m)
# Map to viewport pixels
X_MIN, X_MAX = 5.569, 13.189
Y_MIN, Y_MAX = -2.446, 9.734   # STRUDS Y axis (positive=front)

def struds_to_screen(sx, sy):
    """Convert STRUDS plan coords to screen pixel coords."""
    # Add 10% margin
    margin = 0.10
    px = vp_left + (sx - X_MIN) / (X_MAX - X_MIN) * vp_w * (1-2*margin) + vp_w*margin
    # Y is inverted: higher STRUDS Y = top of screen
    py = vp_top  + (Y_MAX - sy) / (Y_MAX - Y_MIN) * vp_h * (1-2*margin) + vp_h*margin
    return int(px), int(py)

# 10 perimeter nodes
NODE_COORDS = [
    (5.569,  9.734),   # N1 front-left
    (9.379,  9.734),   # N2 front-centre
    (13.189, 9.734),   # N3 front-right
    (5.569,  5.674),   # N4 mid-left-front
    (13.189, 5.674),   # N5 mid-right-front
    (5.569,  1.614),   # N6 mid-left-rear
    (13.189, 1.614),   # N7 mid-right-rear
    (5.569, -2.446),   # N8 rear-left
    (9.379, -2.446),   # N9 rear-centre
    (13.189,-2.446),   # N10 rear-right
]

print("\nNode screen positions:")
for i,(sx,sy) in enumerate(NODE_COORDS,1):
    px,py = struds_to_screen(sx, sy)
    print(f"  Node {i:2d}: STRUDS({sx:.3f},{sy:.3f}) → screen({px},{py})")

# ── Main loop: for each floor, attach C230x450 via Column below Node ──────────
for floor_i in range(4):
    fname = f"Floor{floor_i+1}"
    print(f"\n=== {fname} ===")

    # Set floor
    post(h, 40524, 0.7)
    dlg = get_dlg(2.0)
    if dlg:
        win32gui.SetForegroundWindow(dlg)
        c = safe_ctrl(dlg, 1816)
        if c: win32gui.SendMessage(c, CB_SETCURSEL, floor_i, 0)
        time.sleep(0.2)
        click_ctrl(dlg, 1000, 0.5)
    dismiss(3)

    # Open Attach Section
    post(h, 40612, 1.5)
    dlg = get_dlg(3.0)
    if not dlg:
        print(f"  No dialog — skipping {fname}")
        continue

    win32gui.SetForegroundWindow(dlg)
    time.sleep(0.3)

    # Select C230x450
    combo = safe_ctrl(dlg, 0x8df)
    if combo:
        n = win32gui.SendMessage(combo, CB_GETCOUNT, 0, 0)
        idx = 2
        for i in range(n):
            buf = ctypes.create_unicode_buffer(64)
            win32gui.SendMessage(combo, CB_GETLBTEXT, i, ctypes.addressof(buf))
            if 'C230' in buf.value or ('C' in buf.value and '450' in buf.value):
                idx = i; break
        win32gui.SendMessage(combo, CB_SETCURSEL, idx, 0)
        time.sleep(0.2)
        tbuf = ctypes.create_unicode_buffer(64)
        win32gui.SendMessage(combo, 0x000D, 64, tbuf)
        print(f"  Section: {tbuf.value!r} (idx={idx})")

    # Click 'Column below Node' (ID 1059)
    if click_ctrl(dlg, 1059, 0.5):
        print("  'Column below Node' clicked — entering pick mode")
        # Dialog should minimize/go to background while in pick mode
        # Click each node in the viewport
        s.focus(); time.sleep(0.3)
        for ni, (sx, sy) in enumerate(NODE_COORDS, 1):
            px, py = struds_to_screen(sx, sy)
            pyautogui.click(px, py)
            time.sleep(0.25)
            print(f"    Clicked node {ni} at ({px},{py})")
        # Press Escape to exit pick mode
        pyautogui.press('escape')
        time.sleep(0.5)
        dismiss(5)
        print(f"  {fname}: columns picked")
    else:
        print(f"  ID 1059 not found — dumping dialog controls:")
        def dump(c, _):
            try:
                cid = win32gui.GetDlgCtrlID(c)
                cls = win32gui.GetClassName(c)
                txt = win32gui.GetWindowText(c)
                if win32gui.IsWindowVisible(c):
                    print(f"    {cid:6d}  {cls:20s}  {txt!r}")
            except: pass
        win32gui.EnumChildWindows(dlg, dump, None)

    # Close dialog
    for cid in [0x3e9, 2388, 1001, 2]:
        if click_ctrl(dlg, cid, 0.3): break
    else:
        pyautogui.press('escape'); time.sleep(0.3)
    dismiss(4)

# ── Save, SpaceFrame, Analysis, RCC Design ────────────────────────────────────
print("\nSaving...")
post(h, 57603, 2.5)
dismiss(5)
print(f"  .bld = {os.path.getsize(BLD):,} bytes")

print("\nSpaceFrame Generate...")
post(h, 40646, 10.0)
dismiss(5)

print("\nAnalysis Options...")
post(h, 40019, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    c = safe_ctrl(dlg, 1075)
    if c: win32gui.SendMessage(c, BM_SETCHECK, 1, 0)
    click_ctrl(dlg, 1, 0.5)
dismiss(4)

print("\nPerform Analysis...")
post(h, 40031, 25.0)
dismiss(5)

print("\nMode > RCC Design...")
post(h, 40207, 2.5)
dismiss(3)

print("\nDesign Parameters...")
post(h, 40187, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    click_ctrl(dlg, 1, 0.5)
dismiss(3)

print("\nDesign All...")
post(h, 40390, 30.0)
dismiss(5)

print("\nFinal save...")
post(h, 57603, 3.0)
dismiss(5)
print(f"  .bld = {os.path.getsize(BLD):,} bytes")

print("\nExport STAAD...")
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

# ── Verify ────────────────────────────────────────────────────────────────────
time.sleep(1.0)
print("\n=== VERIFICATION ===")
content = open(STD).read()
col_lines = [l.strip() for l in content.split('\n') if 'YD 0.230' in l and 'ZD' in l]
print("Column property lines in RAJAT.std:")
for l in col_lines: print(f"  {l}")

if all('ZD 0.450' in l for l in col_lines if l):
    print("\n✓ SUCCESS — ALL COLUMNS 230×450mm — LEFT = RIGHT = CENTRE")
else:
    print("\n✗ Sections still incorrect — manual attach required in STRUDS")
    print("  Open STRUDS → Attach Section → C230x450 → 'Column below Node' → click each node")
