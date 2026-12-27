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
from beam_shear import section_trials
expected=None
for trial in range(40):
 ds=[a for a,t in dialogs() if t=='Maximum percentage error']
 if len(ds)!=1:break
 d=ds[0]
 assert p.find_rcc_window()==h
 dims=int(read(1095)),int(read(1096))
 limit=float(read(1099))
 actual=float(read(1100))
 print(time.ctime(),d,dims,limit,actual,read(1106))
 if limit>4 or actual<=0:break
 if limit<4 and actual<=4:
  click(1098)
  assert checked(1098)==1 and not checked(1084) and g.IsWindowEnabled(c(1099))
  assert g.SendMessage(c(1099),12,0,'4') and float(read(1099))==4
  print('Maximum 4% for one group only')
 elif actual>4:
  if expected!=dims:
   trials=section_trials(*dims)
  target=next(trials)
  if target[0]>450 or target[1]>750:break
  click(1085)
  assert checked(1085)==1 and not checked(1084)
  for i,v in zip((1095,1096),target):
   assert g.IsWindowEnabled(c(i)) and g.SendMessage(c(i),12,0,str(v))
  assert (int(read(1095)),int(read(1096)))==target and float(read(1099))<=4
  print('Current size trial',target)
  expected=target
 else:break
 click(1030)
 time.sleep(1.25)
 if g.IsWindow(d):break
print(dialogs())
