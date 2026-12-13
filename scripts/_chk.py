
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import importlib.util, sys
spec = importlib.util.spec_from_file_location('g', r'e:\Rajkumar\eccentric-footing\generate_edge_footing_designs.py')
g = importlib.util.module_from_spec(spec)
sys.argv = ['x']
spec.loader.exec_module(g)
cases = [
    ('FG6', 0.450, 0.380, 1283.881, 3.200, 36.533, 'edge_x'),
    ('FG7', 0.525, 0.305, 1283.881, 3.200, 36.533, 'edge_x'),
    ('FG8', 0.300, 0.230, 409.442, 3.433, 5.492, 'corner'),
    ('FG9', 0.450, 0.230, 1079.369, 35.684, 0.0, 'edge_y'),
    ('FG10', 0.300, 0.230, 409.442, 3.433, 5.492, 'corner'),
]
for name, l, b, P1, Mx, My, pos in cases:
    r = g.design_pad(name, l, b, P1, Mx, My, pos, g.STRAPS[name])
    print(f'--- {name} ok={r["ok_all"]} q={r["qmax_svc"]:.1f} D={r["D"]*1000:.0f}')
    print(f'  frac={r["bp"]["fraction"]:.3f} shex={r["shex"]["ok"]}({r["shex"]["tv"]:.0f}/{r["shex"]["tc"]:.0f}) shey={r["shey"]["ok"]}({r["shey"]["tv"]:.0f}/{r["shey"]["tc"]:.0f})')
    print(f'  pun={r["pun"]["ok"]} brg={r["brg"]["ok"]} bond={r["bond"]["ok_x"]}{r["bond"]["ok_y"]} Mulimx={r["Mux"]<=r["Mulim_x"]} Mulimy={r["Muy"]<=r["Mulim_y"]}')
    for s in r['straps']:
        print(f'  strap {s["target"]} D={s["D"]*1000:.0f}mm over={s["over"]} long={s["long_span"]} span={s["span"]:.2f}')
