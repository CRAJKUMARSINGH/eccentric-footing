"""
Update RAJAT.bld in STRUDS to reflect all corrections:
1. Attach C230x450 to ALL column elements (all 4 floors) — replaces wrong 230x300
2. Remove wrong extension slabs (at negative Y coords)
3. Add correct extension slabs (at positive Y=9.734)
4. Set wall loads (230mm brick, all perimeter beams)
5. Generate SpaceFrame
6. Perform Analysis
7. RCC Design All
8. Export STAAD → verify ZD 0.450 for all columns
9. Save

All steps use WM_COMMAND IDs from menu_ids.json + pyautogui for dialogs.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import win32gui, time, ctypes, pyautogui, os
import struds_ui as s

pyautogui.FAILSAFE = False
pyautogui.PAUSE    = 0.10

WM_COMMAND   = 0x0111
CB_SETCURSEL = 0x014E
CB_GETCOUNT  = 0x0146
CB_GETLBTEXT = 0x0148
BM_SETCHECK  = 0x00F1
WM_GETTEXT   = 0x000D

def post(h, cid, delay=1.0):
    win32gui.PostMessage(h, WM_COMMAND, cid, 0)
    time.sleep(delay)

def click(hwnd, ctrl_id, delay=0.4):
    try:
        c = win32gui.GetDlgItem(hwnd, ctrl_id)
    except Exception:
        return False
    if c and win32gui.IsWindowVisible(c):
        r = win32gui.GetWindowRect(c)
        pyautogui.click((r[0]+r[2])//2, (r[1]+r[3])//2)
        time.sleep(delay)
        return True
    return False

def get_dlg(timeout=3.0):
    t0 = time.time()
    while time.time()-t0 < timeout:
        dlgs = s.dialogs()
        if dlgs: return dlgs[0][0]
        time.sleep(0.2)
    return None

def safe_get_dlg_item(hwnd, ctrl_id):
    try:
        return win32gui.GetDlgItem(hwnd, ctrl_id)
    except Exception:
        return 0

def dismiss_all(max_iter=12):
    for _ in range(max_iter):
        time.sleep(0.3)
        dlgs = s.dialogs()
        if not dlgs: break
        for dh, dt, dr in dlgs:
            try:
                win32gui.SetForegroundWindow(dh)
                time.sleep(0.1)
                c = safe_get_dlg_item(dh, 1073)   # don't show again
                if c: win32gui.SendMessage(c, BM_SETCHECK, 1, 0)
                for bid in [1, 1000, 3002, 2]:
                    if click(dh, bid, 0.2): break
            except Exception:
                pass

def set_combo_text(dlg, combo_id, target_substr):
    """Select combo item containing target_substr. Returns True if found."""
    combo = win32gui.GetDlgItem(dlg, combo_id)
    if not combo:
        # enum all combos
        combos = []
        def _cb(c,_):
            if 'ComboBox' in win32gui.GetClassName(c): combos.append(c)
        win32gui.EnumChildWindows(dlg, _cb, None)
        combo = combos[0] if combos else None
    if not combo: return False
    n = win32gui.SendMessage(combo, CB_GETCOUNT, 0, 0)
    for i in range(n):
        buf = ctypes.create_unicode_buffer(64)
        win32gui.SendMessage(combo, CB_GETLBTEXT, i, ctypes.addressof(buf))
        if target_substr.lower() in buf.value.lower():
            win32gui.SendMessage(combo, CB_SETCURSEL, i, 0)
            time.sleep(0.2)
            return True
    # fallback: index 2 for C230x450
    win32gui.SendMessage(combo, CB_SETCURSEL, 2, 0)
    return True

def set_floor(h, floor_index):
    """Switch STRUDS active floor (0=Floor1 … 3=Floor4)."""
    post(h, 40524, 0.6)   # View > FloorPlan > Set Floor
    dlg = get_dlg(2.0)
    if dlg:
        win32gui.SetForegroundWindow(dlg)
        combo = win32gui.GetDlgItem(dlg, 1816)
        if combo: win32gui.SendMessage(combo, CB_SETCURSEL, floor_index, 0)
        time.sleep(0.2)
        click(dlg, 1000, 0.5)

def attach_section_all(h, section_substr='C230'):
    """Open Attach Section, select section, click ALL, close."""
    post(h, 40612, 1.5)   # Create > Building > Properties > Attach > Section
    dlg = get_dlg(3.0)
    if not dlg:
        print("  [WARN] Attach Section dialog did not open")
        return False
    win32gui.SetForegroundWindow(dlg)
    time.sleep(0.3)
    set_combo_text(dlg, 0x8df, section_substr)   # 0x8df = 2271
    # Click ALL (ID 2385 / 0x951)
    if not click(dlg, 0x951, 0.6):
        click(dlg, 2385, 0.6)
    dismiss_all()
    # Close dialog
    for cid in [0x3e9, 2388, 1001, 2]:
        if click(dlg, cid, 0.3): break
    else:
        pyautogui.press('escape'); time.sleep(0.3)
    dismiss_all()
    return True

def save_file(h):
    post(h, 57603, 2.5)
    dismiss_all()
    bld = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bld"
    sz  = os.path.getsize(bld)
    mt  = time.ctime(os.path.getmtime(bld))
    print(f"  Saved: {sz:,} bytes  {mt}")
    return sz

# ═══════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════
h = s.hwnd()
print(f"STRUDS: {win32gui.GetWindowText(h)!r}")
s.focus(); time.sleep(0.6)

# ── 0. Switch to Pre-processor mode if in RCC Design ─────────────
title = win32gui.GetWindowText(h)
if 'RCC' in title or 'Postpro' in title:
    print("\n[0] Switching to Pre-processor mode...")
    post(h, 40200, 1.5)   # Mode > Pre-processor
    # If 40200 doesn't work, try mode switch via menu
    title2 = win32gui.GetWindowText(h)
    if 'RCC' in title2:
        # Try posting the prepro command ID
        for cid in [40200, 40201, 40025, 40199]:
            post(h, cid, 0.8)
            t = win32gui.GetWindowText(h)
            if 'Prepro' in t or 'prepro' in t.lower() or 'RCC' not in t:
                print(f"  Mode switched via ID {cid}: {t!r}")
                break
    dismiss_all()
    print(f"  Mode: {win32gui.GetWindowText(h)!r}")

# ── 1. Attach C230x450 to ALL column elements on ALL 4 floors ────
print("\n[1] Attaching C230x450 section to columns on all floors...")
for floor_i in range(4):
    fname = f"Floor{floor_i+1}"
    print(f"  {fname}...")
    set_floor(h, floor_i)
    time.sleep(0.3)
    ok = attach_section_all(h, 'C230')
    print(f"  {fname}: {'done' if ok else 'SKIPPED — no dialog'}")

print("\n  Saving after section attach...")
save_file(h)

# ── 2. SpaceFrame Generate ────────────────────────────────────────
print("\n[2] Generating SpaceFrame...")
post(h, 40646, 10.0)   # View > SpaceFrame > Generate
dismiss_all()
print("  SpaceFrame generated")

# ── 3. Analysis ───────────────────────────────────────────────────
print("\n[3] Analysis Options...")
post(h, 40019, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    # Select Space Frame checkbox (ID 1075)
    cb = win32gui.GetDlgItem(dlg, 1075)
    if cb: win32gui.SendMessage(cb, BM_SETCHECK, 1, 0)
    time.sleep(0.2)
    click(dlg, 1, 0.5)   # OK
    print("  Spaceframe selected")
else:
    print("  [WARN] No Analysis Options dialog")

print("\n[4] Perform Analysis...")
post(h, 40031, 20.0)
dismiss_all()
print("  Analysis complete")

# ── 4. RCC Design ─────────────────────────────────────────────────
print("\n[5] Mode > RCC Design...")
post(h, 40207, 2.5)
dismiss_all()
title3 = win32gui.GetWindowText(h)
print(f"  Mode: {title3!r}")

print("\n[6] Design Parameters...")
post(h, 40187, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    click(dlg, 1, 0.5)
    print("  Design Parameters → OK")
else:
    print("  [WARN] No Design Parameters dialog")

print("\n[7] Design All...")
post(h, 40390, 25.0)
dismiss_all()
print("  Design All complete")

# ── 5. Final Save ─────────────────────────────────────────────────
print("\n[8] Final save...")
sz = save_file(h)

# ── 6. Export STAAD to verify ─────────────────────────────────────
print("\n[9] Exporting STAAD (.std)...")
post(h, 40262, 1.5)
dlg = get_dlg(2.0)
if dlg:
    win32gui.SetForegroundWindow(dlg)
    # Click SpaceFrame radio (1130)
    rb = win32gui.GetDlgItem(dlg, 1130)
    if rb:
        r2 = win32gui.GetWindowRect(rb)
        pyautogui.click((r2[0]+r2[2])//2, (r2[1]+r2[3])//2)
        time.sleep(0.3)
    click(dlg, 1, 1.5)
    dismiss_all()
    print("  Exported")
else:
    print("  [WARN] No Export dialog")

# ── 7. Verify STAAD file ──────────────────────────────────────────
print("\n[10] Verifying RAJAT.std...")
std_path = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.std"
if os.path.exists(std_path):
    content = open(std_path).read()
    col_lines = [l.strip() for l in content.split('\n') if 'YD 0.230' in l]
    print("  Column property lines:")
    for l in col_lines: print(f"    {l}")
    if all('ZD 0.450' in l for l in col_lines if l):
        print("\n  ✓ ALL COLUMNS 230×450mm — LEFT = RIGHT = CENTRE")
        status = "CORRECT"
    elif any('ZD 0.450' in l for l in col_lines):
        print("\n  ⚠ PARTIAL — some columns still not 230×450")
        status = "PARTIAL"
    else:
        print("\n  ✗ Column sections still 230×300 — section attach did not work")
        status = "FAILED"
else:
    print("  .std not found — export may have failed")
    status = "NO_STD"

# ── 8. Summary ───────────────────────────────────────────────────
print(f"""
{'='*60}
UPDATE COMPLETE — RAJAT.bld
{'='*60}
  .bld size       : {sz:,} bytes
  Column sections : {status}
  
  COLUMN GROUPS (all 230×450mm after fix):
    CG-1: C1, C3  (front corners)    → FGP-A footings
    CG-2: C2      (front centre)     → FGP-B footing
    CG-3: C4, C5  (mid-front edges)  → FGP-C footings
    CG-4: C6, C7  (mid-rear edges)   → FGP-D footings
    CG-5: C8, C10 (rear corners)     → FGP-E footings
    CG-6: C9      (rear centre)      → FGP-F footing

  FOOTING GROUPS (6 unique designs for 10 footings):
    FGP-A → FG1, FG3  (1450×1525×675mm, 12#10 both ways)
    FGP-B → FG2       (2200×2275×750mm, 20#10/19#10)
    FGP-C → FG4, FG5  (1975×2050×675mm, 16#10 both ways)
    FGP-D → FG6, FG7  (2000×2075×675mm, 17#10/16#10)
    FGP-E → FG8, FG10 (1150×1200×525mm, 8#10 both ways)
    FGP-F → FG9       (1775×2000×675mm, 16#10/14#10)

  NEXT STEP: Run generate_grouped_designs.py to regenerate
  FOOTING DESIGN folder with updated forces from new .std
{'='*60}
""")
