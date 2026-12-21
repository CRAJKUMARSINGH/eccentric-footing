"""Convert a STAAD.Pro report-echo .std (jinlyN.std) into the STRUDS
round-trip .std dialect — the format STRUDS itself exports (see
design-projects/rajat-villa/input/RAJAT.std), which its File>Import>STAAD.Pro understands.

Differences handled:
  STAAD SPACE <name> header, UNIT METER KNS, one joint/member per line,
  MEMBER PROPERTIES INDIAN / PRI, CONSTANTS E/POISSON/DENSITY,
  LOAD n DL|LL titles, LOAD COMBINATION n + factor rows,
  DESIGN COLUMN/BEAM member lists.

Dropped (no STRUDS .std equivalent): GROUP DEFINITION, FLOOR LOAD,
MEMBER RELEASE, DEFINE MATERIAL, SELFWEIGHT, LOAD LIST/CHANGE reruns,
and any non-DL/LL load case (DEFINE 1893 / 1893 LOAD seismic, WIND) together
with the combinations that reference it. Floor loads are the big loss —
tracked in the report.

Usage: python design-projects/rajat-villa/jinalaya/jinalaya_struds.py [in.std] [out.std]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# STRUDS requires all joints in the first quadrant and supports at y=0.
# Legacy decks (jinly0/jinly1) have the founding/support level at y=-3 ->
# shift +3. Revisions may already be normalized (supports at y=0), so the
# shift is computed from the support joints: supports must land at y=0.
SHIFT_Y = 3.0  # fallback when no support joints are found


def support_shift(d: dict) -> float:
    ys = [d["joints"][n][1] for n in d.get("supports", []) if n in d["joints"]]
    return -min(ys) if ys else SHIFT_Y


def logical_lines(text: str) -> list[str]:
    out: list[str] = []
    for raw in text.splitlines():
        raw = raw.rstrip()
        if out and out[-1].endswith("-"):
            out[-1] = out[-1][:-1] + " " + raw.lstrip()
        else:
            out.append(raw)
    return out


def expand(spec: str) -> list[int]:
    """'171 TO 175 177 180 TO 192' -> [171..175,177,180..192]"""
    toks = spec.split()
    res, i = [], 0
    while i < len(toks):
        try:
            a = int(toks[i])
        except ValueError:
            i += 1
            continue
        if i + 2 < len(toks) and toks[i + 1].upper() == "TO":
            res.extend(range(a, int(toks[i + 2]) + 1))
            i += 3
        else:
            res.append(a)
            i += 1
    return res


def parse_staad(path: Path):
    lines = logical_lines(path.read_text())
    joints: dict[int, tuple[float, float, float]] = {}
    members: dict[int, tuple[int, int]] = {}
    props: list[tuple[list[int], float, float]] = []  # (members, YD, ZD)
    supports: list[int] = []
    releases: list[str] = []
    mat = {}
    loads: dict[int, dict] = {}          # loadno -> {title, member:[(mems,val)], floor:[(grp,val)]}
    combs: list[tuple[int, list[tuple[int, float]]]] = []
    design_beam: list[int] = []
    design_col: list[int] = []
    groups: dict[str, list[int]] = {}

    mode = None
    cur_load = None
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        up = s.upper()

        if up.startswith("JOINT COORDINATES"):
            mode = "joints"; continue
        if up.startswith("MEMBER INCIDENCE"):  # matches INCIDENCE + INCIDENCES
            mode = "members"; continue
        if up.startswith("START GROUP DEFINITION"):
            mode = "groups"; continue
        if up.startswith("END GROUP DEFINITION"):
            mode = None; continue
        if up.startswith("DEFINE MATERIAL"):
            mode = "mat"; continue
        if up.startswith("END DEFINE MATERIAL"):
            mode = None; continue
        if up.startswith("MEMBER PROPERTY"):
            mode = "props"; continue
        if up.startswith("CONSTANTS"):
            mode = None; continue
        if up.startswith("SUPPORTS"):
            mode = "supports"; continue
        if up.startswith("MEMBER RELEASE"):
            mode = "release"; continue
        if up.startswith("LOAD ") and "COMB" not in up:
            m = re.match(r"LOAD\s+(\d+)\s+(?:LOADTYPE\s+(\w+)\s+)?(?:TITLE\s+(.+))?",
                         up)
            if not m:
                mode = None
                continue
            cur_load = int(m.group(1))
            ltype = (m.group(2) or "").upper()
            title = (m.group(3) or f"L{cur_load}").strip()
            loads[cur_load] = {"title": title, "type": ltype,
                               "member": [], "floor": []}
            mode = "loadhead"; continue
        if up.startswith("LOAD COMB"):
            m = re.match(r"LOAD COMB(?:INATION)?\s+(\d+)", up)
            if not m:
                mode = None
                continue
            cn = int(m.group(1))
            combs.append((cn, []))
            mode = "comb"; continue
        if up.startswith("MEMBER LOAD"):
            mode = "memload"; continue
        if up.startswith("FLOOR LOAD"):
            mode = "floorload"; continue
        if up.startswith("START CONCRETE DESIGN"):
            mode = "cd"; continue
        if up.startswith("END CONCRETE DESIGN"):
            mode = None; continue
        if mode in ("cd", "cd_beam", "cd_col") and (
                "DESIGN BEAM" in up or "DESIGN COLUMN" in up):
            if "DESIGN BEAM" in up:
                design_beam.extend(expand(up.split("DESIGN BEAM", 1)[1]))
                mode = "cd_beam"
            else:
                design_col.extend(expand(up.split("DESIGN COLUMN", 1)[1]))
                mode = "cd_col"
            continue
        if mode in ("cd_beam", "cd_col") and up.startswith(
                ("DESIGN", "END", "FC ", "FY", "ENSH", "CODE")):
            mode = "cd"
            continue
        if up.startswith(("PERFORM", "PRINT", "FINISH", "CHANGE", "LOAD LIST",
                          "SELFWEIGHT", "UNIT ")):
            if not up.startswith("SELFWEIGHT"):
                mode = None
            continue

        if mode == "joints":
            for m in re.finditer(r"(\d+)\s+([-\d.Ee+]+)\s+([-\d.Ee+]+)\s+([-\d.Ee+]+)", s):
                joints[int(m.group(1))] = tuple(float(m.group(i)) for i in (2, 3, 4))
        elif mode == "members":
            for m in re.finditer(r"(\d+)\s+(\d+)\s+(\d+)", s):
                members[int(m.group(1))] = (int(m.group(2)), int(m.group(3)))
        elif mode == "groups":
            parts = s.split()
            if parts and parts[0].upper() in ("FLOOR", "FLOOR GROUP"):
                continue
            if parts and not parts[0].lstrip("_").isdigit():
                g = parts[0]
                groups[g] = expand(" ".join(parts[1:]))
        elif mode == "mat":
            for key in ("E", "POISSON", "DENSITY", "FCU"):
                m = re.search(rf"\b{key}\s+([-\d.Ee+]+)", up)
                if m:
                    mat[key] = float(m.group(1))
        elif mode == "props":
            if "PRIS" in up:
                yd = float(re.search(r"YD\s+([-\d.Ee+]+)", up).group(1))
                mz = re.search(r"ZD\s+([-\d.Ee+]+)", up)
                zd = float(mz.group(1)) if mz else yd
                mems = expand(s.split("PRIS")[0])
                props.append((mems, yd, zd))
        elif mode == "supports":
            supports.extend(expand(re.sub(r"\bFIXED\b|\bPINNED\b|\bHINGE\b", "", s, flags=re.I)))
        elif mode == "release":
            releases.append(s)
        elif mode == "loadhead":
            if up.startswith("MEMBER LOAD"):
                mode = "memload"
            elif up.startswith("FLOOR LOAD"):
                mode = "floorload"
            elif up.startswith("SELFWEIGHT"):
                pass
            else:
                mode = None
        elif mode == "memload":
            m = re.match(r"(.+?)\s+UNI\s+GY\s+([-\d.Ee+]+)", s, re.I)
            if m:
                loads[cur_load]["member"].append((expand(m.group(1)), float(m.group(2))))
            else:
                m2 = re.match(r"(.+?)\s+(TRAP|UNI)\s+Y\s+(.+)", s, re.I)
                if m2:
                    loads[cur_load]["member"].append((expand(m2.group(1)), m2.group(0)))
        elif mode == "floorload":
            m = re.match(r"(\S+)\s+FLOAD\s+([-\d.Ee+]+)\s+GY", s, re.I)
            if m:
                loads[cur_load]["floor"].append((m.group(1), float(m.group(2))))
        elif mode == "comb":
            # factor rows: '1 1.1  2 1.1'
            for m in re.finditer(r"(\d+)\s+([-\d.Ee+]+)", s):
                combs[-1][1].append((int(m.group(1)), float(m.group(2))))
        elif mode == "cd":
            if "DESIGN BEAM" in up:
                design_beam.extend(expand(up.split("DESIGN BEAM", 1)[1]))
                mode = "cd_beam"
            elif "DESIGN COLUMN" in up:
                design_col.extend(expand(up.split("DESIGN COLUMN", 1)[1]))
                mode = "cd_col"
        elif mode == "cd_beam":
            if up.startswith(("DESIGN", "END", "FC ", "FY", "ENSH", "CODE")):
                mode = "cd"
                continue
            design_beam.extend(expand(s))
        elif mode == "cd_col":
            if up.startswith(("DESIGN", "END", "FC ", "FY", "ENSH", "CODE")):
                mode = "cd"
                continue
            design_col.extend(expand(s))

    return dict(joints=joints, members=members, props=props, supports=supports,
                groups=groups, loads=loads, combs=combs,
                design_beam=sorted(set(design_beam)),
                design_col=sorted(set(design_col)), mat=mat)


def fmt_members(mems: list[int]) -> str:
    """Pack member numbers with TO ranges, ~70 cols, '-' continuation."""
    mems = sorted(set(mems))
    if not mems:
        return ""
    ranges = []
    i = 0
    while i < len(mems):
        j = i
        while j + 1 < len(mems) and mems[j + 1] == mems[j] + 1:
            j += 1
        if j - i >= 2:
            ranges.append(f"{mems[i]} TO {mems[j]}")
        else:
            ranges.extend(str(m) for m in mems[i:j + 1])
        i = j + 1
    lines, cur = [], ""
    for r in ranges:
        if len(cur) + len(r) + 1 > 66:
            lines.append(cur.rstrip())
            cur = r + " "
        else:
            cur += r + " "
    if cur.strip():
        lines.append(cur.rstrip())
    # STAAD continuation: trailing '-' on all but last
    for i in range(len(lines) - 1):
        lines[i] += " -"
    return "\n".join(lines)


def convert(src: Path, dst: Path, keep_floors: bool = False):
    d = parse_staad(src)
    name = src.stem.upper().replace(".", " ")[:12]
    shift_y = support_shift(d)
    out = ["STAAD SPACE JINLY", "INPUT WIDTH 79", "UNIT METER KN",
           " JOINT COORDINATES "]
    for n in sorted(d["joints"]):
        x, y, z = d["joints"][n]
        out.append(f"{n} {x:.6f} {y + shift_y:.6f} {z:.6f}")
    out.append(" MEMBER INCIDENCES ")
    for m in sorted(d["members"]):
        a, b = d["members"][m]
        out.append(f"{m} {a} {b}")
    if keep_floors and d["groups"]:
        out.append("START GROUP DEFINITION")
        out.append("FLOOR")
        for g in sorted(d["groups"]):
            out.append(f"{g} {fmt_members(d['groups'][g])}")
        out.append("END GROUP DEFINITION")
    out.append("MEMBER PROPERTIES INDIAN")
    for mems, yd, zd in d["props"]:
        out.append(f"{fmt_members(mems)} PRI YD {yd:.3f} ZD {zd:.3f}")
    e = d["mat"].get("E", 21718500.0)
    po = d["mat"].get("POISSON", 0.17)
    den = d["mat"].get("DENSITY", 25.0)
    out += ["CONSTANTS",
            f"E {e:.3f} ALL ",
            f"POISSON  {po:.3f} ALL ",
            f"DENSITY {den:.3f} ALL "]
    out.append("SUPPORTS")
    sup = fmt_members(d["supports"])
    out.append(f"{sup} FIXED" if sup else "")
    # loads — STRUDS .std carries only DL / LL. Seismic (DEFINE 1893 / 1893
    # LOAD) and WIND cases have no STRUDS dialect equivalent, so they are
    # dropped together with every combination that references them.
    floor_dropped = []
    loads_dropped = []
    for ln in sorted(d["loads"]):
        L = d["loads"][ln]
        if L.get("type") in ("SEISMIC", "WIND"):
            loads_dropped.append((ln, L["title"]))
            continue
        title = "DL" if (L.get("type") == "DEAD" or L["title"].upper() == "DL") \
            else "LL"
        out.append(f"LOAD {ln} {title}")
        if L["member"]:
            out.append("MEMBER LOAD ")
            per = {}
            for mems, val in L["member"]:
                if isinstance(val, str):
                    continue  # TRAP etc. — skip exotic
                for m in mems:
                    per.setdefault(m, []).append(val)
            # multiple UNI on same member: emit separate lines
            for m in sorted(per):
                for v in per[m]:
                    out.append(f"{m} UNI GY {v:.6f}")
        if L["floor"]:
            if keep_floors:
                out.append("FLOOR LOAD ")
                for g, v in L["floor"]:
                    out.append(f"{g} FLOAD {v:.6f} GY")
            else:
                floor_dropped.append((ln, L["floor"]))
    skip = {ln for ln, _ in loads_dropped}
    combos_dropped = []
    for cn, facs in d["combs"]:
        if any(l in skip for l, _ in facs):
            combos_dropped.append(cn)
            continue
        out.append(f"LOAD COMBINATION {cn}")
        row = " ".join(f"{l} {f}" for l, f in facs)
        out.append(row)
    out.append("PERFORM ANALYSIS")
    out.append("PRINT ANALYSIS RESULTS")
    out.append("START CONCRETE DESIGN")
    if d["design_col"]:
        out.append("DESIGN COLUMN -")
        out.append(fmt_members(d["design_col"]))
    if d["design_beam"]:
        out.append("DESIGN BEAM -")
        out.append(fmt_members(d["design_beam"]))
    out.append("END CONCRETE DESIGN")
    out.append("FINISH")
    dst.write_text("\n".join(out) + "\n")
    return {"floor_dropped": floor_dropped, "loads_dropped": loads_dropped,
            "combos_dropped": combos_dropped}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    keep_floors = "--floors" in sys.argv
    src = Path(args[0]) if args else Path(__file__).parent / "jinly0.std"
    dst = Path(args[1]) if len(args) > 1 else src.with_name(src.stem + "s.std")
    res = convert(src, dst, keep_floors=keep_floors)
    print("wrote", dst)
    if res["floor_dropped"]:
        print("FLOOR LOADS DROPPED (no STRUDS .std equivalent):")
        for ln, fl in res["floor_dropped"]:
            print("  load", ln, fl)
    if res["loads_dropped"]:
        print("LOAD CASES DROPPED (seismic/wind, no STRUDS .std equivalent):")
        for ln, title in res["loads_dropped"]:
            print(f"  load {ln} '{title}'")
    if res["combos_dropped"]:
        print("COMBINATIONS DROPPED (reference a dropped load case):",
              res["combos_dropped"])
