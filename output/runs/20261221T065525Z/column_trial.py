from pathlib import Path
import sys,time,traceback
sys.path.insert(0,str(Path.cwd()))
sys.stdout=sys.stderr=open(Path(__file__).with_suffix('.log'),'a',buffering=1)
import win32gui as g, win32process as w, struds_ui as ui,run_struds_pipeline as p
from tools import preflight,run_state
from struds_session import SessionLock
import os; os.environ["PATH"]=r"C:\STRUDWIN;"+os.environ["PATH"]; preflight.require_live()
run_state.require_open(Path(__file__).parent.name)
p.win32gui=g
p.win32process=w
p.s=ui
lock=SessionLock(owner='RAJAT column phase 4 resume')
assert lock.read()["owner"]=="run_struds_pipeline:RAJAT"
import atexit

h=p.find_rcc_window()
assert h and w.GetWindowThreadProcessId(h)[1]==9544
def dialogs():
 return [(d,t) for d,t,_ in ui.dialogs() if t and w.GetWindowThreadProcessId(d)[1]==9544]
import ctypes
d,=[d for d,t in dialogs() if t=='Maximum percentage error']
def c(i):return g.GetDlgItem(d,i)
def read(i):
 b=ctypes.create_unicode_buffer(512)
 g.SendMessage(c(i),13,512,ctypes.addressof(b))
 return b.value
def click(i):
 assert g.IsWindowEnabled(c(i))
 p._click_dialog_button(c(i))
 time.sleep(.4)
def checked(i):return g.SendMessage(c(i),240,0,0)
print(time.ctime(),d,read(1095),read(1096),read(1099),read(1100),read(1106))
assert d==398988 and read(1095)=='230' and read(1096)=='300' and read(1099)=='2'
click(1085)
for i in (1085,1095,1096,1099,1097,1030):print(i,g.IsWindowEnabled(c(i)),read(i))
assert checked(1085)==1 and g.IsWindowEnabled(c(1096)) and g.SendMessage(c(1096),12,0,'350')
assert read(1095)=='230' and read(1096)=='350' and read(1099)=='2' and checked(1085)==1
print("Verified 230 x 350, original 2% limit")
click(1030)
time.sleep(1)
print(dialogs())
