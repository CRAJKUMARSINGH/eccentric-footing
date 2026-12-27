import win32gui as g,win32process as w,ctypes
from pathlib import Path
h=464524
assert w.GetWindowThreadProcessId(h)[1]==9544 and g.GetWindowText(h)=='Maximum percentage error'
with Path(__file__).with_suffix('.log').open('w') as f:
 def read(c,_):
  b=ctypes.create_unicode_buffer(2048)
  g.SendMessage(c,13,2048,ctypes.addressof(b))
  if g.GetClassName(c)!='Button' or g.SendMessage(c,240,0,0)==1:
   print(g.GetDlgCtrlID(c),g.IsWindowEnabled(c),b.value,file=f)
 g.EnumChildWindows(h,read,None)
