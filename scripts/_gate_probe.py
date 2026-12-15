"""Probe the specific failing gates directly."""
import sys
from pathlib import Path
for p in (str(Path(__file__).parent.parent),
          str(Path(__file__).parent.parent / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

from struds.components import eccentric_footing as ef
from struds.components import strap
from struds.errors import CodeViolation, InputError

SBC, DF = 263.5, 1800.0

def _base(**kw):
    a = dict(P_kN=200.0, setback_mm=50.0, gap_mm=1500.0,
             net_sbc_kpa=250.0, df_mm=DF)
    a.update(kw)
    return a


def _strap_base(**kw):
    base = dict(P_kN=200.0, setback_mm=700.0, gap_mm=1500.0,
                position="edge_y", net_sbc_kpa=250.0, df_mm=DF)
    base.update(kw)
    return base


def probe():
    # G72 — beam top steel is the couple, top > bottom
    r = strap.design_strap(**_base())
    top_prov = r["beam"]["top"].get("provided_mm2", 0)
    bot_prov = r["beam"]["bottom"].get("provided_mm2", 0)
    print(f"G72 top={top_prov:.0f} bottom={bot_prov:.0f} expect top>bottom")

    # G73 — feasible strap holds the rear pad down
    r73 = strap.design_strap(**_base())
    print(f"G73 feasible={r73['feasible']} net={r73['rear']['loads']['net_kN']:.1f} governing={r73.get('governing')}")

    # G74 — long gap raises CodeViolation
    try:
        r74 = strap.design_strap(**_base(P_kN=900.0, gap_mm=5500.0))
        print(f"G74 NO RAISE, governing={r74.get('governing')} feasible={r74['feasible']}")
    except CodeViolation as exc:
        print(f"G74 raised CodeViolation governing={exc.field} msg={str(exc)[:60]}")

    # G80 — depth rule is span/10
    r80 = strap.design_strap(**_base())
    e = r80['e_mm']
    gap = r80['gap_mm']
    expected = (e + gap) / strap.STRAP_DEPTH_RATIO
    actual = r80['beam']['depth_rule_mm']
    print(f"G80 depth_rule_mm={actual} expected={(e + gap)/strap.STRAP_DEPTH_RATIO:.0f}")

    # G81 — short beam depth gives beam_depth, not beam_shear
    r81 = strap.design_strap(**_base(beam_depth_mm=350.0))
    print(f"G81 governing={r81.get('governing')} expect beam_depth")

    # G82 — top bars anchored
    r82 = strap.design_strap(**_base())
    print(f"G82 top_anchored={r82['beam']['top_anchored']} avail={r82['beam']['avail_anchor_mm']}")

    # G84 — dev_ok False → needs_strap True
    r84 = ef.design(200.0, net_sbc_kpa=250.0, df_mm=1800.0, position="edge_y",
                    outer_overhang_mm=300.0, iterate=False)
    print(f"G84 dev_ok={r84['checks']['dev_ok']} needs_strap={strap.needs_strap(r84)}")

    # G85 — edge_y anchors on rear width
    r85 = strap.design_strap(**_strap_base())
    rear_y = r85["rear"]["geometry"]["width_mm"] if r85.get("rear") else None
    avail = r85["beam"]["avail_anchor_mm"]
    expected85 = (rear_y / 2 - r85["beam"]["width_mm"] / 2 - 50) if rear_y else None
    print(f"G85 rear_y={rear_y} avail={avail} expected={expected85}")

    # G86 — edge_x anchors on rear length
    r86 = strap.design_strap(**_strap_base(position="edge_x"))
    rear_x = r86["rear"]["geometry"]["length_mm"] if r86.get("rear") else None
    avail86 = r86["beam"]["avail_anchor_mm"]
    expected86 = (rear_x / 2 - r86["beam"]["width_mm"] / 2 - 50) if rear_x else None
    print(f"G86 rear_x={rear_x} avail={avail86} expected={expected86}")

    # G87 — past Mu,lim beam reports beam_flexure
    r87 = strap.design_strap(**_strap_base(P_kN=800.0, setback_mm=300.0, beam_depth_mm=300))
    print(f"G87 governing={r87.get('governing')} expect beam_flexure")

    # G88 — P=900,gap=5500 gives rear_uplift not beam_anchorage
    try:
        r88 = strap.design_strap(**_base(P_kN=900.0, gap_mm=5500.0))
        print(f"G88 governing={r88.get('governing')} feasible={r88['feasible']} expect rear_uplift")
    except CodeViolation as exc:
        print(f"G88 CodeViolation governing={exc.field}")

    # G93 — beam width capped at front pad
    r93a = strap.design_strap(**_strap_base())
    r93b = strap.design_strap(**_strap_base())
    print(f"G93 beam_width={r93a['beam']['width_mm']} front_L={r93a['front']['geometry']['length_mm']}")

    # G95 — front pad failure is its own verdict
    try:
        r95 = strap.design_strap(**_strap_base(max_depth_mm=400))
        print(f"G95 governing={r95.get('governing')} feasible={r95['feasible']}")
    except Exception as exc:
        print(f"G95 exception: {exc}")

    # G97 — under-trigger strap carries advisory
    r97 = strap.design_strap(**_base(setback_mm=300))
    print(f"G97 advisory={'advisory' in r97} feasible={r97['feasible']}")

    # G98 — beam depth past max reports beam_depth
    r98 = strap.design_strap(**_strap_base(beam_depth_mm=2600))
    print(f"G98 governing={r98.get('governing')} expect beam_depth")

    # G99 — rear pad fits rear boundary
    try:
        r99 = strap.design_strap(**_strap_base(rear_boundary_mm=3600.0))
        print(f"G99a governing={r99.get('governing')}")
        r99b = strap.design_strap(**_strap_base(rear_boundary_mm=5200.0))
        if r99b.get("rear"):
            print(f"G99b rear_width={r99b['rear']['geometry']['width_mm']}")
        else:
            print("G99b no rear")
    except Exception as exc:
        print(f"G99 exc: {exc}")

    # G100 — both pads respect dimension cap
    r100 = strap.design_strap(**_strap_base(max_dimension_mm=2500.0))
    if r100.get("front"):
        fl = r100["front"]["geometry"]["length_mm"]
        fw = r100["front"]["geometry"]["width_mm"]
        rl = r100["rear"]["geometry"]["length_mm"] if r100.get("rear") else 0
        rw = r100["rear"]["geometry"]["width_mm"] if r100.get("rear") else 0
        print(f"G100 front={fl}x{fw} rear={rl}x{rw} cap=2500")


if __name__ == "__main__":
    probe()
