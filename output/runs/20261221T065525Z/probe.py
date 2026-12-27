import win32gui as g, win32process as w
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
import struds_ui as ui, run_struds_pipeline as p
p.win32gui=g
p.win32process=w
h=p.find_rcc_window()
assert h and w.GetWindowThreadProcessId(h)[1]==24092
d=next(d for d,t,_ in ui.dialogs() if t=='Stirrup Detailing' and w.GetWindowThreadProcessId(d)[1]==24092)
with open('output/runs/20261221T065525Z/control.log','w') as f:
 for i in [1078,1248,1249,1253,1251,1252]:
  c=g.GetDlgItem(d,i)
  print(i,g.GetWindowText(c),g.IsWindowEnabled(c),g.SendMessage(c,0x147 if i in (1251,1252) else 240,0,0),g.SendMessage(c,0x146,0,0) if i in (1251,1252) else '',file=f)
 import ctypes
 for i in (1251,1252):
  c=g.GetDlgItem(d,i)
  for j in range(g.SendMessage(c,0x146,0,0)):
   b=ctypes.create_unicode_buffer(512)
   g.SendMessage(c,0x148,j,ctypes.addressof(b))
   print(i,j,repr(b.value),file=f)
