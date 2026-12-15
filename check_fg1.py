#!/usr/bin/env python3
"""Inspect FG1 record to understand the boundary projection issue."""
import sys, contextlib, io
sys.path.insert(0, r"e:\Rajkumar\eccentric-footing")
sys.path.insert(0, r"e:\Rajkumar\eccentric-footing\scripts")

from scripts import generate_edge_footing_designs as gen

# design FG1
with contextlib.redirect_stdout(io.StringIO()):
    r = gen.design_pad("FG1", 0.300, 0.230, 462.818, 4.887, 3.876, "corner",
                       gen.STRAPS.get("FG1", []))

print(f"FG1: L={r['L']*1000:.1f}mm B={r['B']*1000:.1f}mm D={r['D']*1000:.1f}mm")
print(f"  xp={r['xp']*1000:.2f}mm yp={r['yp']*1000:.2f}mm")
print(f"  outer_mm={r['outer_mm']} (actual boundary overhang computed)")
print(f"  proj=(xl={r['proj'][0]*1000:.1f}, xr={r['proj'][1]*1000:.1f}, yb={r['proj'][2]*1000:.1f}, yt={r['proj'][3]*1000:.1f})")
print(f"  ok_all={r['ok_all']}")
print(f"  arrangement={r['arrangement']}")

# Measure what pad_geometry would see
import footing_drafting as fd
i, j = fd.grid_node("FG1")
print(f"\nFG1 grid node: i={i} j={j}")
sides = fd._boundary_sides(i, j, "corner")
print(f"Boundary sides: {sides}")
cx, cy = fd._pad_centre_mm(r, i, j)
print(f"Pad centre: cx={cx:.2f}mm cy={cy:.2f}mm")
node_x, node_y = fd.node_xy_mm(i, j)
print(f"Node coords: ({node_x:.1f}, {node_y:.1f})")

L_mm = r['L'] * 1000
B_mm = r['B'] * 1000
l_mm = r['l'] * 1000
b_mm = r['b'] * 1000

pad = fd.PadOutline(cx - L_mm/2, cy - B_mm/2, cx + L_mm/2, cy + B_mm/2)
print(f"\nPad outline: x0={pad.x0:.2f} y0={pad.y0:.2f} x1={pad.x1:.2f} y1={pad.y1:.2f}")

col_x0, col_x1 = node_x - l_mm/2, node_x + l_mm/2
col_y0, col_y1 = node_y - b_mm/2, node_y + b_mm/2
print(f"Col outline: x0={col_x0:.2f} y0={col_y0:.2f} x1={col_x1:.2f} y1={col_y1:.2f}")

projections = {
    "x0": col_x0 - pad.x0,
    "x1": pad.x1 - col_x1,
    "y0": col_y0 - pad.y0,
    "y1": pad.y1 - col_y1,
}
print(f"\nProjections: {projections}")
print(f"COVER_MM = {fd.COVER_MM}")
print(f"PLACE_TOL_MM = {fd.PLACE_TOL_MM}")
for side in sides:
    measured = projections[side]
    print(f"Side {side}: measured={measured:.2f}mm, diff from COVER_MM={abs(measured - fd.COVER_MM):.2f}mm, outer_mm={r['outer_mm']}")
