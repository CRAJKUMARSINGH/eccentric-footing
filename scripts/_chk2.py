
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import importlib.util, sys
spec = importlib.util.spec_from_file_location('g', r'e:\Rajkumar\eccentric-footing\generate_edge_footing_designs.py')
g = importlib.util.module_from_spec(spec)
sys.argv = ['x']
spec.loader.exec_module(g)
r = g.design_pad('FG2', 0.450, 0.380, 1611.517, 25.237, 0.0, 'center', [])
print(f'FG2 ok={r["ok_all"]} q={r["qmax_svc"]:.1f} frac={r["bp"]["fraction"]:.3f}')
print(f'  shex={r["shex"]["ok"]}({r["shex"]["tv"]:.0f}/{r["shex"]["tc"]:.0f}) shey={r["shey"]["ok"]}({r["shey"]["tv"]:.0f}/{r["shey"]["tc"]:.0f})')
print(f'  pun={r["pun"]["ok"]} brg={r["brg"]["ok"]} bond={r["bond"]["ok_x"]}{r["bond"]["ok_y"]}')
print(f'  Mux/Mulimx={r["Mux"]<=r["Mulim_x"]} Muy/Mulimy={r["Muy"]<=r["Mulim_y"]}')
print(f'  ex={r["ex"]*1000:.1f}mm ey={r["ey"]*1000:.1f}mm')
