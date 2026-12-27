import win32gui as g, win32process as w
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
import struds_ui as ui, run_struds_pipeline as p
p.win32gui=g
p.win32process=w
h=p.find_rcc_window()
import time
with open('output/runs/20261221T065525Z/retry.log','a',buffering=1) as f:
 last=None
 since=time.monotonic()
 step=0
 for _ in range(720):
  time.sleep(.5)
  if not g.IsWindow(h) or not p.matches_model_title(g.GetWindowText(h)): break
  ds=[d for d,t,_ in ui.dialogs() if t=='Stirrup Detailing' and w.GetWindowThreadProcessId(d)[1]==24092]
  if len(ds)!=1:
   if time.monotonic()-since>25: break
   continue
  d=ds[0]
  msg=g.GetWindowText(g.GetDlgItem(d,1250))
  if not msg.startswith('Beam('): break
  if last!=msg:
   print(msg,file=f)
   last=msg
   step=0
   since=time.monotonic()
   continue
  if time.monotonic()-since<3: continue
  if step>=5: break
  radio,combo,index=[(1078,1251,3),(1078,1251,4),(1248,1252,1),(1248,1252,2),(1248,1252,3)][step]
  step+=1
  g.SendMessage(g.GetDlgItem(d,radio),245,0,0)
  c=g.GetDlgItem(d,combo)
  assert g.IsWindowEnabled(c) and g.SendMessage(c,0x14e,index,0)==index
  g.SendMessage(d,273,combo+(1<<16),c)
  assert g.SendMessage(c,0x147,0,0)==index
  print('selected',combo,index,file=f)
  p._click_dialog_button(g.GetDlgItem(d,1))
  since=time.monotonic()
