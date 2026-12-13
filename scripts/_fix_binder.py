
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import re

mapping = {
    0: 'name', 1: 'fgid', 2: 'cols', 3: 'pos',
    4: 'L', 5: 'B', 6: 'D', 7: 'q',
    8: 'nx', 9: 'spx', 10: 'ny', 11: 'spy',
    14: 'b_col', 15: 'l_col',
    16: 'gf_n', 17: 'gf_d', 18: 'gf_pt',
    19: 'ff_n', 20: 'ff_d', 21: 'ff_pt', 22: 'tie_spc',
    23: 'cant_x', 24: 'd_eff',
}

with open(r'e:\Rajkumar\eccentric-footing\generate_pdf_binder.py','r',encoding='utf-8') as f:
    src = f.read()

def repl(m):
    idx = int(m.group(1))
    key = mapping.get(idx)
    if key:
        return "gd['" + key + "']"
    return "gd['IDX" + str(idx) + "']"

new_src = re.sub(r"gd\[(\d+)\]", repl, src)
with open(r'e:\Rajkumar\eccentric-footing\generate_pdf_binder.py','w',encoding='utf-8') as f:
    f.write(new_src)
print('Done — replaced all gd[N] with gd[key]')
