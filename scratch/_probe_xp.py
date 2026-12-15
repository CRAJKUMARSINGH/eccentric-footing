"""Probe: show the actual boundary projections for all RAJAT records."""
import sys
sys.path.insert(0, r"E:\Rajkumar\eccentric-footing")
import contextlib, io
from scripts import generate_edge_footing_designs as gen

pads = []
with contextlib.redirect_stdout(io.StringIO()):
    for name, l, b, P1, WMx, WMy, pos in gen.FOOTINGS:
        pads.append(gen.design_pad(name, l, b, P1, WMx, WMy, pos, gen.STRAPS.get(name, [])))
    n2, l2, b2, P1_2, WMx2, WMy2, mode2 = gen.FG2
    pads.append(gen.design_pad(n2, l2, b2, P1_2, WMx2, WMy2, mode2, []))

print(f"{'name':6} {'pos':8} {'L':6} {'B':6} {'l':6} {'b':6} {'xp':8} {'yp':8}  boundary_proj_x  boundary_proj_y  ok_all")
for r in pads:
    name = r['name']
    L, B, l, b = r['L'], r['B'], r['l'], r['b']
    xp, yp = r['xp'], r['yp']
    pos = r['pos']
    # boundary projection = L/2 + xp - l/2 (for edge_x/corner) or B/2 + yp - b/2
    # = ov  (the outer_overhang used by the generator)
    bpx = L/2 + xp - l/2 if pos in ('edge_x','corner') else None
    bpy = B/2 + yp - b/2 if pos in ('edge_y','corner') else None
    print(f"{name:6} {pos:8} {L:6.3f} {B:6.3f} {l:6.3f} {b:6.3f} {xp:8.4f} {yp:8.4f}  "
          f"{(bpx*1000 if bpx is not None else float('nan')):8.1f} mm  "
          f"{(bpy*1000 if bpy is not None else float('nan')):8.1f} mm  "
          f"{r.get('ok_all')}")
