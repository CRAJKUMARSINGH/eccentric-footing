"""Probe the typed facade to get the actual golden numbers it produces."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent / "src"))

from struds.components.eccentric_footing import (
    ColumnStub, Constraints, ContactStatus, DesignRequest, Loads,
    Material, Soil, design_typed
)
from struds.errors import CodeViolation

SOIL = Soil(sbc_kpa=250.0, gamma_soil=18.0)
MAT  = Material(fck=25.0, fy=415.0)

def req(col_bx, col_by, N, Mx=0.0, My=0.0, position="interior",
        overhang=50.0, start_L=None, start_B=None, start_D=None):
    return DesignRequest(
        column=ColumnStub(bx=col_bx, by=col_by, cover_mm=50.0),
        loads=Loads(N=N, Mx=Mx, My=My),
        soil=SOIL,
        material=MAT,
        constraints=Constraints(
            position=position,
            outer_overhang_mm=overhang,
            max_depth_mm=750.0,
            max_plan_mm=6000.0,
            max_iterations=200,
        ),
        start_L=start_L, start_B=start_B, start_D=start_D,
    )

CASES = [
    ("FG1_FG3_corner", req(230, 300, 1019.858, Mx=1.5*7.330, My=1.5*5.814, position="corner")),
    ("FG9_interior",   req(230, 450, 1628.669, Mx=1.5*35.684, My=0.0, position="interior", overhang=50.0)),
    ("FG2_interior",   req(230, 300,  694.227, Mx=1.5*7.330,  My=1.5*5.814, position="interior", overhang=50.0)),
    # Edge cases - expect CodeViolation
    ("FG4_FG5_edge",   req(380, 450, 1917.451, Mx=1.5*6.611, My=1.5*35.502, position="edge_x", overhang=50.0)),
    ("FG6_edge",       req(380, 450, 1984.881, Mx=1.5*3.200, My=1.5*36.533, position="edge_x", overhang=50.0)),
    ("FG7_edge",       req(305, 525, 1984.881, Mx=1.5*3.200, My=1.5*36.533, position="edge_x", overhang=50.0)),
    ("FG8_FG10_edge",  req(230, 300,  603.863, Mx=1.5*3.433, My=1.5*5.492,  position="edge_x", overhang=50.0)),
]

for label, r in CASES:
    try:
        result = design_typed(r)
        c = result.raw["checks"]
        print(f"{label:20s}  L={result.L:.0f} B={result.B:.0f} D={result.D:.0f} d={result.d_eff:.0f}")
        print(f"  status={result.pressure.status.name}  qmax={result.pressure.q_max_kpa:.1f}  qmin={result.pressure.q_min_kpa:.1f}  cf={result.pressure.contact_fraction:.3f}")
        print(f"  one_way_ok={result.shear.one_way_ok}  punch_ok={result.shear.punching_ok}")
        print(f"  As_x={result.rebar.As_x_mm2:.0f}  As_y={result.rebar.As_y_mm2:.0f}  bar={result.rebar.bar_suggestion}")
        print(f"  single_ok={result.single_pad_ok}  strap={result.strap_recommended}")
    except CodeViolation as e:
        print(f"{label:20s}  CodeViolation field={e.field!r}")
    except Exception as e:
        print(f"{label:20s}  ERROR: {e!r}")
