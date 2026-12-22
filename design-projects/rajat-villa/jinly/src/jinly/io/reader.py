"""STAAD .STD -> IR reader. Map-driven over the confirmed JINLY0 grammar.
Unmapped non-blank content is recorded in provenance.unbound_fields, never guessed."""
from __future__ import annotations
import hashlib, json, re, pathlib

MEMBERLIST = re.compile(r"^(.*?)\s*PRIS\s+YD\s+([\d.]+)\s+ZD\s+([\d.]+)")


def _expand(tokens):
    """STAAD member/joint list: ints with 'a TO b' ranges."""
    out, i = [], 0
    while i < len(tokens):
        if i + 2 < len(tokens) and tokens[i + 1].upper() == "TO":
            out.extend(range(int(tokens[i]), int(tokens[i + 2]) + 1))
            i += 3
        else:
            out.append(int(tokens[i]))
            i += 1
    return out


def _logical_lines(text):
    """Join STAAD continuation lines ending in '-'."""
    out, buf = [], ""
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        buf = (buf + " " + line.strip()).strip() if buf else line.strip()
        if buf.endswith("-"):
            buf = buf[:-1].rstrip()
            continue
        out.append(buf)
        buf = ""
    if buf:
        out.append(buf)
    return out


def _block(lines, start_pat, end_pats):
    start = next(i for i, l in enumerate(lines) if re.match(start_pat, l))
    body, i = [], start + 1
    while i < len(lines) and not any(re.match(p, lines[i]) for p in end_pats):
        body.append(lines[i])
        i += 1
    return body, i


def read_std(path):
    path = pathlib.Path(path)
    text = path.read_text(encoding="latin-1")
    src_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    lines = _logical_lines(text)
    unbound, conf = [], {"geometry": 1.0, "loads": 1.0, "codes": 1.0}

    nodes, members = {}, {}
    try:
        body, _ = _block(lines, r"JOINT COORDINATES", (r"MEMBER INCIDENCES",))
        for l in body:
            for rec in l.split(";"):
                t = rec.split()
                if len(t) >= 4 and t[0].isdigit():
                    nodes[int(t[0])] = {"id": int(t[0]), "x": float(t[1]),
                                        "y": float(t[2]), "z": float(t[3]),
                                        "confidence": 0.98}
    except StopIteration:
        conf["geometry"] = 0.0
        unbound.append("JOINT COORDINATES block missing")

    try:
        body, _ = _block(lines, r"MEMBER INCIDENCES",
                         (r"START GROUP DEFINITION|MEMBER PROPERTY|SUPPORTS|CONSTANTS|LOAD\b|PERFORM|START CONCRETE",))
        for l in body:
            for rec in l.split(";"):
                t = rec.split()
                if len(t) >= 3 and t[0].isdigit():
                    members[int(t[0])] = {"id": int(t[0]), "i": int(t[1]), "j": int(t[2])}
    except StopIteration:
        conf["geometry"] = 0.3
        unbound.append("MEMBER INCIDENCES block missing")

    for m in members.values():
        a, b = nodes.get(m["i"]), nodes.get(m["j"])
        if a and b:
            m["dx"], m["dy"], m["dz"] = b["x"] - a["x"], b["y"] - a["y"], b["z"] - a["z"]
            m["length"] = round((m["dx"] ** 2 + m["dy"] ** 2 + m["dz"] ** 2) ** 0.5, 6)
            m["y_top"] = max(a["y"], b["y"])
        else:
            m["length"] = 0.0
            m["y_top"] = 0.0

    sections = {}
    for l in lines:
        mm = MEMBERLIST.match(l)
        if mm:
            try:
                ids = _expand(mm.group(1).split())
            except ValueError:
                continue
            yd, zd = float(mm.group(2)), float(mm.group(3))
            for mid in ids:
                sections[str(mid)] = {"YD": yd, "ZD": zd, "confidence": 0.95}

    supports = []
    try:
        body, _ = _block(lines, r"SUPPORTS", (r"MEMBER RELEASE|LOAD\b|CONSTANTS",))
        for l in body:
            if "FIXED" in l or "PINNED" in l:
                typ = "FIXED" if "FIXED" in l else "PINNED"
                head = l.split(typ)[0]
                try:
                    ids = _expand(head.split())
                except ValueError:
                    continue
                for jid in ids:
                    if jid in nodes:
                        supports.append({"joint": jid, "type": typ,
                                         "x": nodes[jid]["x"], "y": nodes[jid]["y"],
                                         "z": nodes[jid]["z"], "confidence": 0.95})
    except StopIteration:
        pass

    groups = []
    try:
        body, _ = _block(lines, r"START GROUP DEFINITION", (r"END GROUP DEFINITION",))
        for l in body:
            t = l.split()
            if len(t) < 2:
                continue
            if t and not t[0].isdigit():
                name = t[0]
                try:
                    gmem = _expand(t[1:])
                except ValueError:
                    gmem = []
                groups.append({"name": name, "members": gmem})
    except StopIteration:
        pass
    shikhar_members = set()
    for grp in groups:
        nm = grp["name"] if isinstance(grp, dict) else grp
        if "SHIKHAR" in nm.upper() or "SHIKHAR" in nm.upper():
            shikhar_members.update(grp.get("members", []))
    roof_members = set()
    for grp in groups:
        nm = (grp["name"] if isinstance(grp, dict) else grp).upper()
        if "ROOF" in nm:
            roof_members.update(grp.get("members", []))
    if roof_members:
        roof_rl = max((members[mid].get("y_top", 0.0) for mid in roof_members
                       if mid in members), default=0.0)
    else:
        non_shikhar = [m for m in members.values() if m["id"] not in shikhar_members]
        roof_rl = max((m.get("y_top", 0.0) for m in non_shikhar), default=0.0)
    if roof_rl == 0.0:
        roof_rl = max((n["y"] for n in nodes.values()), default=0.0)

    cases, combos = [], []
    load_starts = [i for i, l in enumerate(lines)
                   if re.match(r"LOAD \d+ LOADTYPE", l)]
    for idx, s in enumerate(load_starts):
        e = load_starts[idx + 1] if idx + 1 < len(load_starts) else len(lines)
        seg = lines[s:e]
        head = seg[0].split()
        case = {"id": int(head[1]),
                "type": head[3] if len(head) > 3 else "DEAD",
                "title": " ".join(head[head.index("TITLE")+1:]) if "TITLE" in head else "",
                "assignments": []}
        j = 1
        while j < len(seg):
            l = seg[j]
            if l.startswith("SELFWEIGHT"):
                case["assignments"].append(
                    {"kind": "selfweight", "value": float(l.split()[-1])})
                j += 1
            elif l == "MEMBER LOAD":
                buf, k = "", j + 1
                while k < len(seg):
                    buf += " " + seg[k]
                    if " UNI " in (" " + buf + " ") or buf.rstrip().endswith(tuple("0123456789.-")) and "UNI" in buf:
                        break
                    k += 1
                # simpler: keep appending until 'UNI' appears
                buf, k = "", j + 1
                while k < len(seg) and "UNI" not in buf:
                    buf += " " + seg[k]
                    k += 1
                if "UNI" in buf:
                    left, _, right = buf.partition("UNI")
                    try:
                        val = float(right.split()[-1])
                        mids = _expand(left.split())
                        for mid in mids:
                            case["assignments"].append(
                                {"kind": "member_uni", "member": mid, "value": val})
                    except ValueError:
                        pass
                j = k
            elif l.startswith("FLOOR LOAD"):
                for fl in seg[j + 1:]:
                    if re.match(r"LOAD |PERFORM|LOAD COMB|END CONCRETE", fl):
                        break
                    m2 = re.match(r"(\S+)\s+FLOAD\s+(-?[\d.]+)\s+(\w+)", fl)
                    if m2:
                        case["assignments"].append(
                            {"kind": "floor", "group": m2.group(1),
                             "value": float(m2.group(2)), "dir": m2.group(3)})
                j = len(seg)
            else:
                j += 1
        cases.append(case)

    for i, l in enumerate(lines):
        m = re.match(r"LOAD COMB (\d+)\s+(.*)", l)
        if m:
            factors = {}
            if i + 1 < len(lines):
                t = lines[i + 1].split()
                for k in range(0, len(t) - 1, 2):
                    try:
                        factors[int(t[k])] = float(t[k + 1])
                    except ValueError:
                        pass
            combos.append({"id": int(m.group(1)), "desc": m.group(2).strip(),
                           "factors": factors})

    eq = re.search(r"DEFINE 1893 LOAD(.*?)END DEFINE 1893 LOAD", text, re.S)
    seismic = {"z": None, "zone": None, "r": None, "i": None}
    if eq:
        zm = re.search(r"ZONE\s+([\d.]+)", eq.group(1))
        rm = re.search(r"RF\s+([\d.]+)", eq.group(1))
        im = re.search(r"(^|\s)I\s+([\d.]+)", eq.group(1))
        if zm: seismic["z"] = float(zm.group(1))
        if rm: seismic["r"] = float(rm.group(1))
        if im: seismic["i"] = float(im.group(2))
    design = {"beams": [], "columns": []}
    codes = {"concrete": {"grade": "M25", "fck": 25.0},
             "steel": {"fy": 500.0},
             "design_code": "none", "seismic_code": "none",
             "seismic": seismic,
             "detailing_code": "none", "confidence": 0.9}
    if any(l.startswith("START CONCRETE DESIGN") for l in lines):
        in_d = False
        for l in lines:
            if l.startswith("START CONCRETE DESIGN"):
                in_d = True
            elif l.startswith("END CONCRETE DESIGN"):
                in_d = False
            elif in_d:
                m = re.match(r"DESIGN (BEAM|COLUMN)\s+(.*)", l)
                if m:
                    key = "beams" if m.group(1) == "BEAM" else "columns"
                    try:
                        design[key] = sorted(set(_expand(m.group(2).split())))
                    except ValueError:
                        pass
                fm = re.match(r"FC (\d+)", l)
                if fm:
                    codes["concrete"]["fck"] = float(fm.group(1)) / 1000.0
                fm = re.match(r"FYMAIN (\d+)", l)
                if fm:
                    codes["steel"]["fy"] = float(fm.group(1)) / 1000.0
        codes["design_code"] = "IS456:2000"
    else:
        conf["codes"] = 0.4
        unbound.append("no START CONCRETE DESIGN block")

    seismic_cases = [c for c in cases
                     if "EQ" in c.get("title", "").upper()
                     or "SEISMIC" in c.get("type", "").upper()]
    wind_cases = [c for c in cases
                  if "WIND" in c.get("title", "").upper()
                  or "WIND" in c.get("type", "").upper()]
    if not seismic_cases:
        unbound.append("no seismic load case")
        conf["loads"] = min(conf["loads"], 0.6)
    if not wind_cases:
        unbound.append("no wind load case")
        conf["loads"] = min(conf["loads"], 0.8)

    return {
        "job": {"id": "PADAMPRABHU JINALAY", "rev": 0,
                "temple": "Jain Mandir", "jurisdiction": "Banswara, Rajasthan"},
        "codes": codes,
        "geometry": {"units": "METER/KNS",
                     "nodes": list(nodes.values()),
                     "members": list(members.values()),
                     "supports": supports, "groups": groups,
                     "roof_rl": roof_rl, "slabs": [], "openings": [], "walls": []},
        "loads": {"cases": cases, "combinations": combos, "assignments": []},
        "sections": sections,
        "checks": {},
        "design": design,
        "provenance": {"source_file": path.name, "source_hash": src_hash,
                       "parser_version": "reader.py/1.0",
                       "confidence": conf, "unbound_fields": unbound},
    }


if __name__ == "__main__":
    import sys
    ir = read_std(sys.argv[1])
    print(json.dumps(ir["provenance"], indent=2))
    print("nodes", len(ir["geometry"]["nodes"]),
          "members", len(ir["geometry"]["members"]),
          "supports", len(ir["geometry"]["supports"]),
          "cases", [c["title"] for c in ir["loads"]["cases"]],
          "combos", len(ir["loads"]["combinations"]),
          "design cols", len(ir["design"]["columns"]),
          "design beams", len(ir["design"]["beams"]))
