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
lock=SessionLock(owner='RAJAT B5 phase 4 resume')
assert lock.acquire()['acquired']
import atexit
atexit.register(lock.release)
h=p.find_rcc_window()
assert h and w.GetWindowThreadProcessId(h)[1]==24092
def dialogs():
 return [(d,t) for d,t,_ in ui.dialogs() if t and w.GetWindowThreadProcessId(d)[1]==24092]
d,= [d for d,t in dialogs() if t=='Shear Capacity Error']
def c(i):return g.GetDlgItem(d,i)
def read(i):return g.GetWindowText(c(i)) if g.GetClassName(c(i))=='Static' else ui_text(c(i))
def ui_text(handle):
 import ctypes
 b=ctypes.create_unicode_buffer(512)
 g.SendMessage(handle,13,512,ctypes.addressof(b))
 return b.value
def click(i):
 assert g.IsWindowEnabled(c(i)) and g.IsWindowVisible(c(i))
 p._click_dialog_button(c(i))
 time.sleep(.25)
def checked(i):return g.SendMessage(c(i),240,0,0)
print(time.ctime(),read(1266),read(2390))
assert ' Beam B5(' in read(1266) and 'M20' in read(2390) and 'Fe415' in read(2390)
click(1272)
click(1078)
for i in (1272,1078,1079,1080,1277,5795,5797,5582,1268):
 print(i,g.IsWindowVisible(c(i)),g.IsWindowEnabled(c(i)),checked(i) if i<2000 else read(i))
def trial(width,depth):
 assert p.find_rcc_window()==h and ' Beam B5(' in read(1266)
 assert read(5582)=='Rectangular' and checked(1078)==checked(1272)==1
 assert not any(checked(i) for i in (1079,1080,1277))
 for i,value in ((5795,width),(5797,depth)):
  assert g.SendMessage(c(i),12,0,str(value))
 assert (read(5795),read(5797))==(str(width),str(depth))
 print('RAJAT B5 current beam only, verified entries',width,depth)
 click(1268)
 time.sleep(1)
 print('After redesign',dialogs())
trial(300,450)
for _ in range(12):
 for handle,title in dialogs():
  print(handle,title)
  g.EnumChildWindows(handle,lambda a,_: print(g.GetDlgCtrlID(a),g.GetWindowText(a)[:240]) if g.GetWindowText(a) else None,None)
 if dialogs():break
 time.sleep(.5)
