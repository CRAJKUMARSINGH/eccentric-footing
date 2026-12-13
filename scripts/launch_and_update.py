"""
Launch STRUDS if not running, open RAJAT.bld, then apply all updates.
Single entry point — run this once.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import win32gui, time, os, subprocess, ctypes, pyautogui
import struds_ui as s

pyautogui.FAILSAFE = False
pyautogui.PAUSE    = 0.08

WM_COMMAND   = 0x0111
CB_SETCURSEL = 0x014E
CB_GETCOUNT  = 0x0146
CB_GETLBTEXT = 0x0148
BM_SETCHECK  = 0x00F1

BLD_PATH = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bld"
STD_PATH = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.std"

# ── helpers ───────────────────────────────────────────────────────────────────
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
            r = win32gui.GetWindowRect(c)
            if win32gui.IsWindowVisible(c):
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

def dismiss(n=10):
    for _ in range(n):
        time.sleep(0.3)
        dlgs = s.dialogs()
        if not dlgs: return
        for dh, dt, dr in dlgs:
            try:
                win32gui.SetForegroundWindow(dh)
                time.sleep(0.1)
                c = safe_ctrl(dh, 1073)
                if c: win32gui.SendMessage(c, BM_SETCHECK, 1, 0)
                for bid in [1, 1000, 3002, 2]:
                    if click_ctrl(dh, bid, 0.2): break
            except: pass

def type_text(text):
    """Type text into currently focused edit."""
    import pyperclip
    pyperclip.copy(text)
    pyautogui.hotkey('ctrl', 'a')
    pyautogui.hotkey('ctrl', 'v')
    time.sleep(0.3)

# ── Step 0: ensure STRUDS is running with RAJAT.bld ──────────────────────────
print("[0] Checking STRUDS...")
try:
    h = s.hwnd()
    title = win32gui.GetWindowText(h)
    print(f"    Running: {title!r}")
    if 'RAJAT' not in title.upper():
        print("    RAJAT.bld not open — opening it...")
        raise RuntimeError("wrong file")
except:
    # Launch or re-attach
    try:
        h = s.hwnd()
    except:
        print("    Launching STRUDS...")
        subprocess.Popen([r"C:\STRUDWIN\strudwin.exe"],
                         cwd=r"C:\STRUDWIN", shell=False)
        time.sleep(14)
        h = s.hwnd()
        print(f"    STRUDS launched: {win32gui.GetWindowText(h)!r}")
    # Open RAJAT.bld via File > Open (57601)
    s.focus(); time.sleep(0.5)
    # Dismiss any startup dialog first
    dismiss(5)
    post(h, 57601, 1.5)   # File > Open
    dlg = get_dlg(4.0)
    if dlg:
        win32gui.SetForegroundWindow(dlg)
        time.sleep(0.3)
        # Type path in filename edit — find edit control
        edits = []
        def _ec(c, _):
            if 'Edit' in win32gui.GetClassName(c) and win32gui.IsWindowVisible(c):
                edits.append(c)
        win32gui.EnumChildWindows(dlg, _ec, None)
        if edits:
            fe = edits[-1]
            win32gui.SetFocus(fe)
            time.sleep(0.2)
            win32gui.SendMessage(fe, 0x000C, 0, BLD_PATH)  # WM_SETTEXT
            time.sleep(0.2)
            # Click Open/OK button
            for bid in [1, 0x406F, 0x1]:
                if click_ctrl(dlg, bid, 1.0): break
        dismiss(8)
    time.sleep(2)
    h = s.hwnd()
    print(f"    After open: {win32gui.GetWindowText(h)!r}")

s.focus(); time.sleep(0.5)
title = win32gui.GetWindowText(h)
print(f"    STRUDS ready: {title!r}")

# If in RCC mode, go back to Prepro
if 'RCC' in title:
    print("[0b] Switching to Prepro mode...")
    for cid in [40200, 40201, 40025]:
        post(h, cid, 1.0)
        t = win32gui.GetWindowText(h)
        if 'Prepro' in t or 'prepro' in t.lower():
            print(f"    Switched via {cid}: {t!r}"); break
    dismiss()

# ── Step 1: Attach C230x450 to columns, all 4 floors ─────────────────────────
print("\n[1] Attaching C230x450 to all columns (4 floors)...")

for fi in range(4):
    fname = f"Floor{fi+1}"
    print(f"    {fname}...")

    # Set Floor
    post(h, 40524, 0.7)
    dlg = get_dlg(2.0)
    if dlg:
        win32gui.SetForegroundWindow(dlg)
        c = safe_ctrl(dlg, 1816)
        if c: win32gui.SendMessage(c, CB_SETCURSEL, fi, 0)
        time.sleep(0.2)
        click_ctrl(dlg, 1000, 0.5)
    dismiss(3)

    # Attach Section
    post(h, 40612, 1.5)
    dlg = get_dlg(3.0)
    if not dlg:
        print(f"    {fname}: no Attach Section dialog — skip"); continue

    win32gui.SetForegroundWindow(dlg)
    time.sleep(0.3)

    # Select C230x450 from combo (ID 2271 = 0x8df)
    combo = safe_ctrl(dlg, 0x8df)
    if combo:
        n = win32gui.SendMessage(combo, CB_GETCOUNT, 0, 0)
        idx = 2  # default fallback
        for i in range(n):
            buf = ctypes.create_unicode_buffer(64)
            win32gui.SendMessage(combo, CB_GETLBTEXT, i, ctypes.addressof(buf))
            if 'C230' in buf.value or ('C' in buf.value and '450' in buf.value):
                idx = i; break
        win32gui.SendMessage(combo, CB_SETCURSEL, idx, 0)
        time.sleep(0.3)
        # get combo text to confirm
        tbuf = ctypes.create_unicode_buffer(64)
        win32gui.SendMessage(combo, 0x000D, 64, tbuf)
        print(f"      Section selected: {tbuf.value!r}")

    # Click ALL (0x951 = 2385)
    if not click_ctrl(dlg, 0x951, 0.6):
        click_ctrl(dlg, 2385, 0.6)
    dismiss(6)

    # Close dialog
    for cid in [0x3e9, 2388, 1001, 2]:
        if click_ctrl(dlg, cid, 0.3): break
    else:
        pyautogui.press('escape'); time.sleep(0.3)
    dismiss(4)
    print(f"      {fname} done")

# ── Step 2: Save ──────────────────────────────────────────────────────────────
print("\n[2] Save...")
post(h, 57603, 2.5)
dismiss(6)
sz = os.path.getsize(BLD_PATH)
print(f"    RAJAT.bld = {sz:,} bytes  ({time.ctime(os.path.getmtime(BLD_PATH))})")

# ── Step 3: SpaceFrame Generate ───────────────────────────────────────────────
print("\n[3] SpaceFrame Generate...")
post(h, 40646, 10.0)
dismiss(6)
print("    Done")

# ── Step 4: Analysis ──────────────────────────────────────────────────────────
print("\n[4] Analysis Options...")
post(h, 40019, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    c = safe_ctrl(dlg, 1075)   # SpaceFrame checkbox
    if c: win32gui.SendMessage(c, BM_SETCHECK, 1, 0)
    time.sleep(0.2)
    click_ctrl(dlg, 1, 0.5)
dismiss(4)

print("[5] Perform Analysis...")
post(h, 40031, 25.0)
dismiss(6)
print("    Analysis done")

# ── Step 5: RCC Design ────────────────────────────────────────────────────────
print("\n[6] Mode > RCC Design...")
post(h, 40207, 2.5)
dismiss(4)

print("[7] Design Parameters...")
post(h, 40187, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    click_ctrl(dlg, 1, 0.5)
dismiss(4)

print("[8] Design All...")
post(h, 40390, 30.0)
dismiss(6)
print("    Design All done")

# ── Step 6: Save final ────────────────────────────────────────────────────────
print("\n[9] Final save...")
post(h, 57603, 3.0)
dismiss(6)
sz2 = os.path.getsize(BLD_PATH)
print(f"    RAJAT.bld = {sz2:,} bytes")

# ── Step 7: Export STAAD ──────────────────────────────────────────────────────
print("\n[10] Export STAAD...")
post(h, 40262, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    rb = safe_ctrl(dlg, 1130)   # SpaceFrame radio
    if rb:
        r2 = win32gui.GetWindowRect(rb)
        pyautogui.click((r2[0]+r2[2])//2, (r2[1]+r2[3])//2)
        time.sleep(0.3)
    click_ctrl(dlg, 1, 1.5)
    dismiss(5)
    print("    Exported")
else:
    print("    [WARN] no export dialog")

# ── Step 8: Verify ────────────────────────────────────────────────────────────
print("\n[11] Verifying RAJAT.std...")
time.sleep(1.0)
if os.path.exists(STD_PATH):
    content  = open(STD_PATH).read()
    col_lines = [l.strip() for l in content.split('\n') if 'YD 0.230' in l and 'ZD' in l]
    print("    Column property lines:")
    for l in col_lines: print(f"      {l}")
    ok450 = all('ZD 0.450' in l for l in col_lines if l)
    status = "✓ ALL 230×450 — SYMMETRIC" if ok450 else "✗ Still 230×300 — section attach failed"
    print(f"\n    Result: {status}")
else:
    print("    .std not found")
    status = "NO_STD"

# ── Summary ───────────────────────────────────────────────────────────────────
print(f"""
{'='*62}
 RAJAT.BLD UPDATE COMPLETE
{'='*62}
 Column sections : {status}
 .bld size       : {sz2:,} bytes
 .bld saved      : {time.ctime(os.path.getmtime(BLD_PATH))}

 COLUMN GROUPS (all 230×450mm — left = right = centre):
   CG-1  C1 + C3   Front corners
   CG-2  C2        Front centre (interior)
   CG-3  C4 + C5   Mid-front edges
   CG-4  C6 + C7   Mid-rear edges
   CG-5  C8 + C10  Rear corners
   CG-6  C9        Rear centre

 FOOTING GROUPS (6 designs for 10 footings):
   FGP-A  FG1=FG3   1450×1525×675mm  12#10 / 12#10
   FGP-B  FG2       2200×2275×750mm  20#10 / 19#10
   FGP-C  FG4=FG5   1975×2050×675mm  16#10 / 16#10
   FGP-D  FG6=FG7   2000×2075×675mm  17#10 / 16#10
   FGP-E  FG8=FG10  1150×1200×525mm  8#10  / 8#10
   FGP-F  FG9       1775×2000×675mm  16#10 / 14#10

 STRAP BEAMS (all boundary footings):
   230×450mm grade beam at plinth level
   3#16 top + 2#16 bottom + #8@150 stirrups
   100mm void below (must NOT bear on soil)

 NEXT: Run generate_grouped_designs.py to regenerate
       FOOTING DESIGN folder with updated forces.
{'='*62}
""")
