"""Check STRUDS running state."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import struds_ui as s, win32gui, time, os, sys

try:
    h = s.hwnd()
    title = win32gui.GetWindowText(h)
    print(f"STRUDS hwnd={h}  title={title!r}")
    s.focus()
    # List visible MDI children
    children = []
    def enum_cb(ch, _):
        if win32gui.IsWindowVisible(ch):
            cls = win32gui.GetClassName(ch)
            txt = win32gui.GetWindowText(ch)
            if txt or 'Afx' in cls or 'MDICLIENT' in cls.upper():
                children.append((ch, cls, txt))
    win32gui.EnumChildWindows(h, enum_cb, None)
    for ch, cls, txt in children[:30]:
        print(f"  child={ch}  cls={cls!r}  txt={txt!r}")
except Exception as e:
    print(f"STRUDS not running or error: {e}")

# Check .bld file size
bld = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bld"
bak = r"C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bak"
for f in (bld, bak):
    if os.path.exists(f):
        st = os.stat(f)
        print(f"{os.path.basename(f)} = {st.st_size} bytes  mtime={time.ctime(st.st_mtime)}")
    else:
        print(f"{os.path.basename(f)} = NOT FOUND")
