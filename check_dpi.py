import re
from pathlib import Path
src = Path('struds-design-automation/src/struds/draw/sheet.py').read_text(encoding='utf-8')
for m in re.finditer(r'dpi|300', src):
    ctx = src[max(0,m.start()-20):m.start()+50].replace('\n',' ')
    print(f"pos {m.start():5d}: {ctx[:90]}")
