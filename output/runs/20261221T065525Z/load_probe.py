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
lock=SessionLock(owner='RAJAT beam phase 4 resume')
assert lock.acquire()['acquired']
import atexit
atexit.register(lock.release)
h=p.find_rcc_window()
assert h and w.GetWindowThreadProcessId(h)[1]==24092
def dialogs():
 return [(d,t) for d,t,_ in ui.dialogs() if t and w.GetWindowThreadProcessId(d)[1]==24092]
p.log=lambda message:print(message)
import ctypes
for d,t in dialogs():
 if t!='Select Load Combination':continue
 def child(c,_):
  print(g.GetClassName(c),g.GetDlgCtrlID(c))
  if g.GetClassName(c)=='ListBox':
   n=g.SendMessage(c,395,0,0)
   print(n,'entries, selected',g.SendMessage(c,392,0,0))
   for i in range(min(n,40)):
    b=ctypes.create_unicode_buffer(1024)
    if g.SendMessage(c,394,i,0)<1024:
     g.SendMessage(c,393,i,ctypes.addressof(b))
     print(i,b.value)
 g.EnumChildWindows(d,child,None)
