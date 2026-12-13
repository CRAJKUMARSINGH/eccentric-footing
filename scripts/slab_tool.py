
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import win32gui, ctypes, time, pyautogui
from ctypes import wintypes
u=ctypes.windll.user32

def _h():
    h=[0]
    def cb(hw,_):
        if 'STRUDS' in (win32gui.GetWindowText(hw) or ''): h[0]=hw
    win32gui.EnumWindows(cb,None); return h[0]

def _findedit(parent,cid):
    r=[0]
    def cb(ch,_):
        if win32gui.GetClassName(ch)=='Edit' and win32gui.GetDlgCtrlID(ch)==cid: r[0]=ch
    win32gui.EnumChildWindows(parent,cb,None); return r[0]

def _findcid(parent,cid):
    r=[0]
    def cb(ch,_):
        if win32gui.GetDlgCtrlID(ch)==cid: r[0]=ch
    win32gui.EnumChildWindows(parent,cb,None); return r[0]

def cmdlog():
    h=_h(); cmd=_findedit(h,1505)
    buf=ctypes.create_unicode_buffer(600)
    u.SendMessageW(cmd,0x000D,600,ctypes.cast(buf,ctypes.c_void_p))
    return buf.value

def type_cmd(text):
    h=_h(); cmd=_findedit(h,1505); r=win32gui.GetWindowRect(cmd)
    u.ShowWindow(h,9); u.SetForegroundWindow(h); time.sleep(0.3)
    pyautogui.click(r[0]+40, r[3]-8); time.sleep(0.25)
    pyautogui.write(text,interval=0.04); time.sleep(0.2)
    pyautogui.press('enter'); time.sleep(0.5)

def slab_props_ok():
    """Wait for SLAB PROPERTIES dialog, fix fields, click OK."""
    # wait for dialog
    for _ in range(20):
        dlgs=[]
        def cb(hw,_):
            if 'SLAB PROPERTIES' in (win32gui.GetWindowText(hw) or ''): dlgs.append(hw)
        win32gui.EnumWindows(cb,None)
        if dlgs: break
        time.sleep(0.3)
    if not dlgs: return False
    dlg=dlgs[0]
    # fix fields to defaults (guard against stray input)
    for cid,val in [(1645,'100'),(1703,'25'),(1665,'2.5'),(1652,'2'),(1658,'1'),(1518,'0'),(1731,'0'),(1750,'0')]:
        e=_findedit(dlg,cid)
        if e: u.SendMessageW(e,0x000C,0,val)
    time.sleep(0.3)
    ok=_findcid(dlg,1000)
    ro=win32gui.GetWindowRect(ok)
    u.SetForegroundWindow(dlg); time.sleep(0.3)
    pyautogui.click((ro[0]+ro[2])//2,(ro[1]+ro[3])//2); time.sleep(1.0)
    return True

def make_slab(p1, dims):
    type_cmd(p1)
    type_cmd(dims)
    return slab_props_ok()
