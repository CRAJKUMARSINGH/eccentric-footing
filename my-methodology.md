# STRUDS 2009 Robotic Automation — Methodology & Runbook

Reusable playbook for driving **STRUDS 2009 (Advanced Version)** on Windows without manual GUI work.
All helper scripts live in this folder (`ECCENTRIC FOOTING`).

---

## 1. Launch

- Shortcut: `C:\ProgramData\Microsoft\Windows\Start Menu\Run Struds2009.lnk`
- Real exe: `C:\STRUDWIN\strudwin.exe` (working dir `C:\STRUDWIN`)
- Launch: `powershell Start-Process 'C:\STRUDWIN\strudwin.exe' -WorkingDirectory 'C:\STRUDWIN'`
- Wait ~10 s. Window title: `STRUDS 2009 (Advanced Version)(Mode-Prepro) - [<doc>]`
- Helper EXEs in same folder: `strudana.exe` (analysis), `design.exe`, `postpro.exe`, `strudslock.exe` (license lock — do NOT kill).

## 2. Automation stack (already installed)

Python 3.13 + `pyautogui`, `pywinauto`, `pywin32`, `Pillow`.

Core helper module: **`struds_ui.py`** — provides:
- `struds_window()` / `hwnd()` — find main window (UIA / win32)
- `focus()` — foreground + restore
- `top_menus()`, `open_top_menu()`, `popup_items()`, `menu_click(path)`, `_list_sub(path)` — menu navigation (fragile; prefer WM_COMMAND)
- `dialogs()` — list visible `#32770` dialogs
- `uia_dump_windows(titles=..., depth=...)` — dump UIA control tree with screen rects

## 3. BEST METHOD: send commands by ID (no menu clicking)

STRUDS is MFC → every menu item is a command ID. Post it directly:

```python
import struds_ui as s, win32gui
h = s.hwnd()
win32gui.PostMessage(h, 0x0111, <COMMAND_ID>, 0)   # WM_COMMAND
time.sleep(1.5)
```

Full ID map saved in **`menu_ids.json`** (regenerate with the walk script in §8 if needed).

Key IDs used so far:

| Action | ID |
|---|---|
| File > New | 57600 |
| File > Open | 57601 |
| File > Close (doc) | 40503 |
| File > Save / Save As | 57603 / 57604 |
| File > Building Information | 40680 |
| View > FloorPlan > Set Floor | 40524 |
| Create > Building > GridLines | 40419 |
| Create > Building > Column > Auto Add | 40573 |
| Create > Building > Column > Set Parameters | 40628 |
| Create > Building > Column > Locate | 40574 |
| Create > Building > Element > Straight > Two Point | 40576 |
| Create > Building > Slab > Rectangular | 40517 |
| Create > Building > Slab > Flat Rectangular | 40001 |
| Create > Building > Wall > Define / Attach / Detach | 40547 / 40557 / 45003 |
| Create > Building > Properties > Define > Material / Section | 40610 / 40619 |
| Create > Building > Properties > Attach > Material / Section | 40611 / 40612 |
| Modify > Building > Skeleton | 40167 |
| Modify > Building > All > Copy / Mirror | 40642 / 40639 |
| Load > LoadCases > SpaceFrame | 40634 |
| Load > Self Weight | 45009 |
| Load > Floor Load | 40395 |
| Analysis > Analysis options | 40019 |
| Analysis > Perform Analysis | 40031 |
| Mode > RCC Design | 40207 |
| Mode > Postpro | 40025 |
| RCC Design > Design Parameters | 40187 |
| RCC Design > Design All | 40390 |
| RCC Design > Footing > New / Grouping | 40013 / -1 |
| Display > Lists > Beam / Column / Slab / Node | 40043 / 40668? (see json) |
| Results > Reports > Elemental / Nodal | see json |
| File > Export > Staad (.std) | 40262 |

Commands show **disabled** in the menu until prerequisites exist (e.g., GridLines needs an active floor; RCC Design needs analysis done). Re-check state; WM_COMMAND on a disabled item is ignored.

## 4. Dialog automation rules (IMPORTANT)

- Before clicking anything in a dialog: `win32gui.SetForegroundWindow(dlg_hwnd)` + small sleep, else clicks land on whatever window is on top.
- Read controls two ways:
  - **UIA**: `s.uia_dump_windows(depth=8)` → gives `control_type|name|class|rect`.
  - **win32 raw**: `EnumChildWindows` → class, `GetDlgCtrlID`, `GetWindowText`, `GetWindowRect`. More reliable for text.
- Set edit text without focus: `win32gui.GetDlgItem(dlg, ID)` then `SendMessage(ch, 0x000C, 0, 'text')` (WM_SETTEXT).
- ComboBox items: `CB_GETCOUNT=0x0146`, `CB_GETLBTEXT=0x0148` (wParam=index, lParam=buffer via ctypes.cast), `CB_GETCURSEL=0x0147`, `CB_SETCURSEL=0x014E`.
- Buttons: click center of `GetWindowRect`, or find Button with text 'OK'/'Cancel' and click.
- Multiline/comment edits accept WM_SETTEXT too.

## 5. STARTUP / project-info dialog (File>New and File>Building Information)

Control IDs (same every time):

| Field | Ctrl ID |
|---|---|
| Project Name | 1637 |
| Owner Name | 1663 |
| Job No | 1692 |
| Reference No | 1713 |
| Date Of Project | 1728 |
| Analyst | 1670 |
| Firm | 1675 |
| Address | 1681 |
| (extra field) | 1687 |
| Comment (multiline) | 1676 |
| Code combo | 1133 (only 'Indian Code') |
| Precision edit | 1766 |
| Max X | 1735 |
| Max Y | 1745 |
| Unit combo | 1121 ('m' / 'ft', default 'm') |

Values used for RAJAT VILLA: Name `RAJAT VILLA`, Owner `RAJKUMAR`, Job/Ref `RV-2026-001`, Date `07-12-2026`, Analyst `DEVIN`, MaxX `7.62`, MaxY `12.19`, Precision `3`.

## 6. Skeleton (floors)

- `Modify > Building > Skeleton` (40167) or auto-popup on File>New.
- Default autogen for 4 storeys: Floor1..4, Height 3.300 each, Level 3.3/6.6/9.9/13.2 (level = height from foundation level 0; plan of Floor N sits at level N*3.3).
- Buttons: Autogenerate / Add / Modify / Delete / Copy / Add Level / Close.
- Copy floor plan: `Modify > Building > Skeleton > Copy` (source→destination floor).

## 7. Modeling workflow (verified order from manual + sample project)

Manual extracted at `C:\Users\Rajkumar\Downloads\struds_help\` (1416 HTML pages from STRUDS_Manual.chm via 7-Zip). Key pages: `Modeling - Sample Project.htm` has the canonical step list.

1. File > New → STARTUP dialog → fill → OK (creates doc + skeleton)
2. View > FloorPlan > Set Floor (40524) → pick floor
3. Create > Building > GridLines (40419) → Define Grids dialog:
   - Radio `Uniform Grid Spacing` / `Custom Grids Spacing` (+`Edit Grids`)
   - Edits: No. of X Grid Lines, No. of Y Grid Lines, Spacing X, Spacing Y
   - Reference Point: Ref Co-Ord X/Y; Unit combo; Extended Length edit; Add / OK / Cancel
   - For RAJAT VILLA: X lines=3 @3.81, Y lines=4 @4.0633, ref (0,0)
4. Create > Building > Column > Auto Add (40573) → nodes blink; press `Y`/`N` per node (L/R/U/D for offsets). **10 perimeter columns only** → answer N on the 2 interior nodes.
5. Create > Building > Properties > Define > Section (40619) → dialog: NEW → name, type (Rectangular), W×D → SAVE. Repeat per section (e.g., Col 300×300/300×450, Beam 230×450).
6. Create > Building > Properties > Attach > Section (40612) → pick section, then select elements (Auto Y/N walk like columns).
7. Create > Building > Properties > Define/Attach > Material (40610/40611) → M20 concrete, Fe415 steel.
8. Create > Building > Slab > Rectangular (40517) → pick 2 diagonal points (coords on cmdline or clicks), then slab props dialog: thickness, material density, DEAD LOAD (self-wt), LIVE LOAD, floor finish.
9. Create > Building > Wall > Define (40547) → name, thickness 230, height, material BRK; Attach (40557) → wall onto beams (Auto Y/N).
10. Repeat floor plan on each storey: Modify > Skeleton > Copy floor→floor, Set Floor, attach sections/walls per floor.
11. Load > LoadCases > SpaceFrame (40634) → select cases; Load > Self Weight (45009) checkbox ON.
12. Analysis > Analysis options (40019) → Perform Analysis (40031).
13. Mode > RCC Design (40207) → Design Parameters (40187) → Design All (40390); then Slab/Beam/Column/Footing submenus (IDs in menu_ids.json, mostly enabled after analysis).
14. RCC Design > Footing > New (40013) → isolated footings under columns; Grouping → Individual Footing.
15. File > Save As (57604) → save `.bld` into `RAJAT VILLA\`; File > Export > Staad (40262) for `.std` if needed; reports via RCC Design > * > Reports / HTML Reports / Drafting.

## 8. Regenerating the command map

`menu_ids.json` was built by walking `win32gui.GetMenu(hwnd)` recursively with `GetMenuStringW` (ctypes) — see the script in chat history / rebuild: get HMENU, for each item get text (`GetMenuStringW` MF_BYPOSITION), ID (`GetMenuItemID`), submenu (`GetSubMenu`), state (`GetMenuState`). Do NOT use `win32gui.GetMenuString` (doesn't exist) or UIA for menu text (empty for MFC).

## 9. Known pitfalls (learned the hard way)

- **Multiple MDI docs**: File>New can spawn duplicate STARTUP dialogs/docs (`Strudw1:1`, `Strudw1:2`). Always check `EnumChildWindows` for `Afx:400000:b` class children and activate the right one with `WM_MDIACTIVATE` to MDIClient. Close extras via their titlebar Close button (UIA invoke) — do NOT spam File>Close (it queues save-prompts and can kill the app).
- **STRUDS exits** if you close all docs / send Exit — relaunch takes ~10 s.
- **Window coords**: UIA rects are screen px; pyautogui uses same. After maximize, re-query rects (don't cache).
- **Menu clicks are unreliable** — always prefer WM_COMMAND IDs.
- **Disabled menu items**: check `GetMenuState` low bits (0=enabled) before posting; enable by completing prerequisites or switching Mode.
- **GridLines/Slab/Node items were disabled** on an empty floor — Set Floor first.
- pywin32 `GetMenuItemRect` returns `[flag, (l,t,r,b)]` — parse accordingly.
- PowerShell through this shell eats `$_`/`$var` — use `shell_flavor:"powershell"` or python instead.

## 10. Project folder

- Output dir: `C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\`
- Save `*.bld` + analysis/design reports there. STRUDS may also drop working files next to the .bld; copy final artifacts into RAJAT VILLA.
