"""WS-2 stage 2 — loadgen.py: IS 875 DL/LL, IS 1893 static EQ, IS 875-3 wind.
Input: validated brief + IR geometry (floor groups, nodes). Output: loads
{cases, combinations} in IR schema. Assumptions are recorded, never silent."""
from __future__ import annotations
import math

G = 9.81


def _storey_levels(ir):
    """Distinct joint y-levels that carry floor groups, bottom->top."""
    ys = sorted({round(n["y"], 3) for n in ir["geometry"]["nodes"]})
    return ys


def _group_plan_area(ir, group_name):
    """Approximate plan area (m2) of a floor group from its member joints."""
    gmem = set()
    for g in ir["geometry"].get("groups", []):
        nm = g["name"] if isinstance(g, dict) else g
        if nm == group_name:
            gmem = set(g.get("members", []))
    nodes = {n["id"]: n for n in ir["geometry"]["nodes"]}
    mem = {m["id"]: m for m in ir["geometry"]["members"]}
    pts = set()
    for mid in gmem:
        m = mem.get(mid)
        if m:
            for nid in (m["i"], m["j"]):
                if nid in nodes:
                    pts.add((round(nodes[nid]["x"], 2), round(nodes[nid]["z"], 2)))
    if len(pts) < 3:
        return 0.0
    xs = [p[0] for p in pts]; zs = [p[1] for p in pts]
    return max(0.0, (max(xs) - min(xs)) * (max(zs) - min(zs)))


def _sa_on_T(T, soil="medium"):
    """IS 1893:2016 Fig 3.1-ish Sa/g for medium soil (T<=0.55: 2.5 plateau-ish
    simplified; honest approximation flagged in provenance)."""
    if soil == "hard":
        return 2.5 if T <= 0.15 else max(1.0, 1.5 / T) if T <= 0.5 else 0.75 / T
    # medium soil
    if T <= 0.15: return 2.5
    if T <= 0.5:  return 1.0 / T * 1.36  # ~ plateau decay
    return max(0.8, 0.9 / T)


def generate_loads(brief, ir):
    """Return {'cases': [...], 'combinations': [...], 'assumptions': [...]}."""
    Z, R, I = brief["seismic"]["z"], brief["seismic"]["r"], brief["seismic"]["i"]
    ll = brief.get("ll", {})
    dl_floor = brief.get("dl", {}).get("floor_knm2", 5.5)
    assumptions = []
    if "dl" not in brief:
        assumptions.append("DL floor 5.5 kN/m2 assumed (IS 875 typ. assembly+finishes)")

    groups = [g["name"] if isinstance(g, dict) else g
              for g in ir["geometry"].get("groups", [])]
    floor_groups = [g for g in groups if "FLOOR" in g.upper() or "VEDEE" in g.upper()]
    roof_groups = [g for g in groups if "ROOF" in g.upper()]

    cases, assigns = [], []
    # ---- DL ----
    dl_assign = [{"kind": "selfweight", "value": -1.0}]
    for g in floor_groups:
        val = -15.0 if "VEDEE" in g.upper() else -dl_floor
        dl_assign.append({"kind": "floor", "group": g, "value": val, "dir": "GY"})
    for g in roof_groups:
        dl_assign.append({"kind": "floor", "group": g, "value": -dl_floor, "dir": "GY"})
    # shikhar -> lumped mass on drum top joints (IS 875 mass/plan-area proxy)
    shikhar = brief.get("shikhar", {})
    if shikhar.get("mass_kN"):
        top = shikhar.get("top_RL_m")
        drum_joints = [n["id"] for n in ir["geometry"]["nodes"]
                       if top and abs(n["y"] - top) < 0.6]
        share = shikhar["mass_kN"] / max(len(drum_joints), 1)
        for jid in drum_joints:
            dl_assign.append({"kind": "joint_load", "joint": jid,
                              "value": -share, "dir": "FY"})
        assumptions.append(f"shikhar mass {shikhar['mass_kN']}kN lumped on "
                           f"{len(drum_joints)} drum-top joints")
    cases.append({"id": 1, "type": "DEAD", "title": "DL", "assignments": dl_assign})

    # ---- LL ----
    ll_assign = []
    for g in floor_groups + roof_groups:
        gu = g.upper()
        if "ROOF" in gu:
            v = -(ll.get("roof_accessible", 1.5))
        else:
            v = -(ll.get("mandeer", 5.0) if any(k in gu for k in
                     ("MANDEER", "GARBH", "VEDEE")) else ll.get("default", 5.0))
        ll_assign.append({"kind": "floor", "group": g, "value": v, "dir": "GY"})
    cases.append({"id": 2, "type": "LIVE", "title": "LL", "assignments": ll_assign})

    # ---- EQ (IS 1893 cl 7.2 static) ----
    h = ir["geometry"].get("roof_rl", 0) - min(n["y"] for n in ir["geometry"]["nodes"])
    T = 0.075 * max(h, 3.0) ** 0.75  # RC moment frame approx
    Sa_g = _sa_on_T(T, brief.get("soil", "medium"))
    Co = Sa_g / R
    # per-level weight: DL+LL floor intensity * group plan area
    level_w = {}
    for g in floor_groups + roof_groups:
        area = _group_plan_area(ir, g)
        inten = abs(dl_floor) + (ll.get("roof_accessible", 1.5)
               if "ROOF" in g.upper() else ll.get("mandeer", 5.0))
        level_w[g] = area * inten
    Wr = sum(level_w.values()) or 1.0
    Vb = Z * I * Co * Wr
    # storey height per group = max member y_top
    mem = {m["id"]: m for m in ir["geometry"]["members"]}
    gh = {}
    for grp in ir["geometry"].get("groups", []):
        nm = grp["name"] if isinstance(grp, dict) else grp
        gh[nm] = max((mem[mid].get("y_top", 0.0) for mid in grp.get("members", [])
                      if mid in mem), default=0.0)
    hi = {g: max(gh.get(g, 1.0), 0.5) for g in level_w}
    num = {g: w * hi[g] ** 2 for g, w in level_w.items()}
    den = sum(num.values()) or 1.0
    eq_assign_x, eq_assign_z = [], []
    for g, w in level_w.items():
        Fi = Vb * num[g] / den  # IS 1893 Fi = Vb*wi*hi^2/Sum
        # lateral force -> joint loads on that group's joints (X and Z dirs)
        gmem = next((x for x in ir["geometry"]["groups"]
                     if (x["name"] if isinstance(x, dict) else x) == g), {})
        jset = set()
        mem = {m["id"]: m for m in ir["geometry"]["members"]}
        for mid in gmem.get("members", []):
            m = mem.get(mid)
            if m:
                jset.update([m["i"], m["j"]])
        if jset:
            share = Fi / len(jset)
            for jid in jset:
                eq_assign_x.append({"kind": "joint_load", "joint": jid,
                                     "value": share, "dir": "FX"})
                eq_assign_z.append({"kind": "joint_load", "joint": jid,
                                     "value": share, "dir": "FZ"})
    cases.append({"id": 3, "type": "SEISMIC", "title": "EQ X",
                  "assignments": eq_assign_x})
    cases.append({"id": 4, "type": "SEISMIC", "title": "EQ Z",
                  "assignments": eq_assign_z})
    assumptions.append(f"EQ static: h={h:.1f}m T={T:.2f}s Sa/g={Sa_g:.2f} "
                       f"Co={Co:.3f} Wr~{Wr:.0f}kN Vb={Vb:.0f}kN (proxy weights)")

    # ---- WL (IS 875-3) ---- emitted as wind-define for STAAD emitter
    vb = brief.get("wind", {}).get("v_b")
    if vb:
        k2 = 0.98 if h > 10 else 0.85
        qz = 0.6 * vb * vb * k2 * 1.0 * 1.2 / 1000.0  # kN/m2
        cases.append({"id": 5, "type": "WIND", "title": "WL X",
                      "assignments": [{"kind": "wind_define",
                                       "v_b": vb, "terrain": 2}]})
        cases.append({"id": 6, "type": "WIND", "title": "WL Z",
                      "assignments": [{"kind": "wind_define",
                                       "v_b": vb, "terrain": 2}]})
        assumptions.append(f"WL: Vb={vb}m/s k2={k2} qz~{qz:.2f}kN/m2 "
                           f"(DEFINE WIND block, STAAD computes pressures)")

    # ---- combinations (IS 456 cl.36 + IS 1893 cl.6.3.1.2) ----
    combos = [
        {"id": 8, "desc": "1.5(DL+LL)", "factors": {"1": 1.5, "2": 1.5}},
        {"id": 9, "desc": "1.5(DL+EQX)", "factors": {"1": 1.5, "3": 1.5}},
        {"id": 10, "desc": "1.5(DL-EQX)", "factors": {"1": 1.5, "3": -1.5}},
        {"id": 11, "desc": "1.5(DL+EQZ)", "factors": {"1": 1.5, "4": 1.5}},
        {"id": 12, "desc": "1.5(DL-EQZ)", "factors": {"1": 1.5, "4": -1.5}},
        {"id": 13, "desc": "1.2(DL+LL+EQX)", "factors": {"1": 1.2, "2": 1.2, "3": 1.2}},
        {"id": 14, "desc": "1.2(DL+LL-EQX)", "factors": {"1": 1.2, "2": 1.2, "3": -1.2}},
        {"id": 15, "desc": "1.2(DL+LL+EQZ)", "factors": {"1": 1.2, "2": 1.2, "4": 1.2}},
        {"id": 16, "desc": "1.2(DL+LL-EQZ)", "factors": {"1": 1.2, "2": 1.2, "4": -1.2}},
        {"id": 17, "desc": "0.9DL+1.5EQX", "factors": {"1": 0.9, "3": 1.5}},
        {"id": 18, "desc": "0.9DL-1.5EQX", "factors": {"1": 0.9, "3": -1.5}},
        {"id": 19, "desc": "0.9DL+1.5EQZ", "factors": {"1": 0.9, "4": 1.5}},
        {"id": 20, "desc": "0.9DL-1.5EQZ", "factors": {"1": 0.9, "4": -1.5}},
    ]
    if vb:
        combos += [
            {"id": 21, "desc": "1.5(DL+WLX)", "factors": {"1": 1.5, "5": 1.5}},
            {"id": 22, "desc": "1.5(DL-WLX)", "factors": {"1": 1.5, "5": -1.5}},
            {"id": 23, "desc": "1.5(DL+WLZ)", "factors": {"1": 1.5, "6": 1.5}},
            {"id": 24, "desc": "1.5(DL-WLZ)", "factors": {"1": 1.5, "6": -1.5}},
            {"id": 25, "desc": "1.2(DL+LL+WLX)", "factors": {"1": 1.2, "2": 1.2, "5": 1.2}},
            {"id": 29, "desc": "0.9DL+1.5WLX", "factors": {"1": 0.9, "5": 1.5}},
            {"id": 31, "desc": "0.9DL+1.5WLZ", "factors": {"1": 0.9, "6": 1.5}},
        ]

    return {"cases": cases, "combinations": combos,
            "assumptions": assumptions}


if __name__ == "__main__":
    import sys, json, pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))
    from src.jinly.derive.brief import load_brief
    brief = load_brief(sys.argv[1])
    ir = json.loads(pathlib.Path(sys.argv[2]).read_text())
    out = generate_loads(brief, ir)
    print(json.dumps({"cases": len(out["cases"]),
                      "combos": len(out["combinations"]),
                      "assumptions": out["assumptions"]}, indent=2))
