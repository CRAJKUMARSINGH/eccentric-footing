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
lock=SessionLock(owner='RAJAT authorised abort phase 4 resume')
assert lock.acquire()['acquired']
import atexit
atexit.register(lock.release)
h=p.find_rcc_window()
assert h and w.GetWindowThreadProcessId(h)[1]==24092
def dialogs():
 return [(d,t) for d,t,_ in ui.dialogs() if t and w.GetWindowThreadProcessId(d)[1]==24092]
assert (594680,'Microsoft Visual C++ Debug Library') in dialogs()
assert p.matches_model_title(g.GetWindowText(h))
button=g.GetDlgItem(594680,3)
assert g.GetWindowText(button).replace('&','')=='Abort'
print(time.ctime(),g.GetWindowText(h),'Abort RAJAT assertion only')
p._click_dialog_button(button)
time.sleep(1)
print('RAJAT window remains',g.IsWindow(h))
