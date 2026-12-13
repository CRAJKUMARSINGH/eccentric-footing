
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import types
src = open('generate_edge_footing_designs.py', encoding='utf-8').read().split('# ================= main')[0]
m = types.ModuleType('g'); m.__dict__['__file__'] = 'generate_edge_footing_designs.py'
exec(compile(src, 'g', 'exec'), m.__dict__)

def scan(l, b, Pw, WMx, WMy, modes, aspect_max, frac_min, cap=5.0):
    """min-area pad subject to qmax<=SBC, aspect<=aspect_max, contact>=frac_min."""
    best = None
    for mode in modes:
        lo_x = max(0.40, l + m.OUTER + 0.03); lo_y = max(0.40, b + m.OUTER + 0.03)
        Li = 0
        L = lo_x
        while L <= cap + 1e-9:
            B = lo_y
            while B <= cap + 1e-9:
                if max(L, B) / min(L, B) <= aspect_max + 1e-9:
                    pc, Pt, g = m.case_pressure(L, B, l, b, Pw, WMx, WMy, mode, 0.45, False)
                    if (pc['status'] in ('Full contact', 'Partial contact') and pc['qmax'] <= m.SBC + 1e-6
                            and pc['fraction'] >= frac_min and min(g[2:]) > 0.02):
                        if best is None or L * B < best[0]:
                            best = (L * B, L, B, mode, pc['fraction'], pc['qmax'])
                        break
                B += 0.05
            L += 0.05
    return best

for name, l, b, Pw, WMx, WMy, pos in m.FOOTINGS:
    modes = ['corner'] if pos == 'corner' else ['edge_x', 'edge_y']
    def f(r):
        return 'NONE' if r is None else f'{r[1]*1000:.0f}x{r[2]*1000:.0f} A{r[0]:.2f} {r[3]} cont {r[4]*100:.0f}% qmax {r[5]:.0f}'
    print(f'{name:5} asp<=1.5:{f(scan(l,b,Pw,WMx,WMy,modes,1.5,0.30))}')
    print(f'      asp<=2.0:{f(scan(l,b,Pw,WMx,WMy,modes,2.0,0.30))}')
