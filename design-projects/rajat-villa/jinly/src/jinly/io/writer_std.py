"""IR -> STAAD .STD writer for the JINLY grammar. Emits only mapped fields;
member/joint lists are compressed to 'a TO b c ...' STAAD syntax."""
from __future__ import annotations


def compress(ids) -> str:
    """Sorted ints -> 'a TO b c d' STAAD list syntax."""
    ids = sorted(set(int(i) for i in ids))
    if not ids:
        return ""
    out, i = [], 0
    while i < len(ids):
        j = i
        while j + 1 < len(ids) and ids[j + 1] == ids[j] + 1:
            j += 1
        run = ids[i:j + 1]
        if len(run) >= 3:
            out.append(f"{run[0]} TO {run[-1]}")
        else:
            out.extend(str(x) for x in run)
        i = j + 1
    return " ".join(out)


def _wrap(prefix, items, per_line=6, suffix=""):
    """Emit 'prefix item; item; ...' records, ~per_line per line."""
    lines = []
    cur = prefix
    for k, it in enumerate(items):
        cur += (" " if cur != prefix else "") + it + ";"
        if (k + 1) % per_line == 0:
            lines.append(cur.rstrip())
            cur = prefix
    if cur != prefix:
        lines.append(cur.rstrip() + suffix)
    return lines


def write_std(ir, path) -> None:
    g = ir["geometry"]
    nodes = {n["id"]: n for n in g["nodes"]}
    members = {int(m["id"]): m for m in g["members"]}
    L = []
    L += ["STAAD SPACE", "START JOB INFORMATION",
          f"JOB NAME {ir['job'].get('temple','JINALAY')} REV{ir['job'].get('rev',0)}",
          "ENGINEER DATE 17-DEC-26", "END JOB INFORMATION",
          "INPUT WIDTH 79", "UNIT METER KN", "JOINT COORDINATES"]
    recs = [f"{n['id']} {n['x']:g} {n['y']:g} {n['z']:g}" for n in sorted(nodes.values(), key=lambda n: n["id"])]
    L += _wrap("", recs)
    L.append("MEMBER INCIDENCES")
    mrecs = [f"{m['id']} {m['i']} {m['j']}" for m in sorted(members.values(), key=lambda m: m["id"])]
    L += _wrap("", mrecs)

    if g.get("groups"):
        L.append("START GROUP DEFINITION")
        L.append("FLOOR")
        for grp in g["groups"]:
            name = grp["name"] if isinstance(grp, dict) else grp
            gmem = grp.get("members", []) if isinstance(grp, dict) else []
            L.append(f"{name} {compress(gmem)}")
        L.append("END GROUP DEFINITION")

    L.append("DEFINE MATERIAL START")
    L.append("ISOTROPIC CONCRETE")
    L.append("E 2.17185E+007")
    L.append("POISSON 0.17")
    L.append("DENSITY 23.5616")
    L.append("ALPHA 1E-005")
    L.append("DAMP 0.05")
    L.append("TYPE CONCRETE")
    L.append(f"STRENGTH FCU {int(ir['codes']['concrete'].get('fck',25)*1000)}")
    L.append("END DEFINE MATERIAL")
    L.append("MEMBER PROPERTY AMERICAN")

    # group member ids by (YD,ZD)
    by_dim = {}
    for mid_s, sec in ir.get("sections", {}).items():
        by_dim.setdefault((sec["YD"], sec["ZD"]), []).append(int(mid_s))
    for (yd, zd), ids in sorted(by_dim.items()):
        L.append(f"{compress(ids)} PRIS YD {yd:g} ZD {zd:g}")
    L.append("UNIT METER KN")
    L.append("MEMBER PROPERTY")
    L.append("CONSTANTS")
    L.append("MATERIAL CONCRETE ALL")
    L.append("SUPPORTS")
    sup = {}
    for s in g.get("supports", []):
        sup.setdefault(s["type"], []).append(s["joint"])
    for typ, ids in sup.items():
        L.append(f"{compress(ids)} {typ}")

    for c in ir["loads"]["cases"]:
        title = c.get("title") or c.get("type", "")
        L.append(f"LOAD {c['id']} LOADTYPE {c.get('type','DEAD')} TITLE {title}")
        for a in c.get("assignments", []):
            if a["kind"] == "selfweight":
                L.append(f"SELFWEIGHT Y {a['value']:g}")
        # aggregate member_uni by value
        uni = {}
        floors = []
        for a in c.get("assignments", []):
            if a["kind"] == "member_uni":
                uni.setdefault(a["value"], []).append(a["member"])
            elif a["kind"] == "floor":
                floors.append(a)
        if uni:
            L.append("MEMBER LOAD")
            for val, mids in sorted(uni.items()):
                L.append(f"{compress(mids)} UNI GY {val:g}")
        if floors:
            L.append("FLOOR LOAD")
            for a in floors:
                L.append(f"{a['group']} FLOAD {a['value']:g} {a['dir']}")

    for cb in ir["loads"].get("combinations", []):
        L.append(f"LOAD COMB {cb['id']} {cb.get('desc','')}")
        pairs = " ".join(f"{cid} {fac:g}" for cid, fac in sorted(cb["factors"].items()))
        L.append(pairs)

    L += ["PERFORM ANALYSIS", "LOAD LIST " + " ".join(str(c["id"]) for c in ir["loads"]["combinations"]),
          "PRINT SUPPORT REACTION ALL", "FINISH"]

    d = ir.get("design", {})
    if d.get("beams") or d.get("columns"):
        L.insert(-3, "START CONCRETE DESIGN")
        L.insert(-3, "CODE INDIAN")
        L.insert(-3, f"FC {int(ir['codes']['concrete'].get('fck',25)*1000)} ALL")
        L.insert(-3, f"FYMAIN {int(ir['codes']['steel'].get('fy',500)*1000)} ALL")
        L.insert(-3, "FYSEC 500000 ALL")
        if d.get("columns"):
            L.insert(-3, f"DESIGN COLUMN {compress(d['columns'])}")
        if d.get("beams"):
            L.insert(-3, f"DESIGN BEAM {compress(d['beams'])}")
        L.insert(-3, "END CONCRETE DESIGN")

    with open(path, "w", encoding="latin-1", newline="\r\n") as f:
        f.write("\r\n".join(L) + "\r\n")
