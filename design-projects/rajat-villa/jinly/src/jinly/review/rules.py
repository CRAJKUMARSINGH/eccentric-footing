from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Callable

SEV = {"INFO":0.5, "MINOR":2, "MAJOR":6, "CRITICAL":99}

@dataclass(frozen=True)
class Finding:
    rule_id: str; severity: str; clause: str; location: str
    observed: str; required: str; remedy: str; confidence: float = 1.0
    def to_dict(self): return asdict(self)

REGISTRY: dict[str, Callable] = {}
def rule(rid: str):
    def deco(fn): REGISTRY[rid] = fn; return fn
    return deco

@rule("R-EQ-001")
def zone_mismatch(ir, cfg) -> list[Finding]:
    want = cfg["seismic"]["zone_factor"]
    got  = ir["codes"]["seismic"].get("z")
    if got is None:
        return [Finding("R-EQ-001","MAJOR","IS 1893:2016 cl.6.2","codes.seismic.z",
                        "absent", f"Z={want}", "state the zone and set Z", 0.6)]
    if abs(got - want) > 1e-6:
        return [Finding("R-EQ-001","CRITICAL","IS 1893:2016 cl.6.2","codes.seismic.z",
                        f"Z={got}", f"Z={want}", "correct Z or the declared zone")]
    return []

@rule("R-EQ-005")
def drift(ir, cfg) -> list[Finding]:
    lim = cfg["seismic"]["drift_limit"]
    out = []
    for st in ir["checks"].get("drift", []):
        ratio = st["drift"] / st["height"]
        if ratio > lim:
            out.append(Finding("R-EQ-005","MAJOR","IS 1893:2016 cl.7.11.1",
                        f"storey {st['id']}", f"{ratio:.5f}h",
                        f"<= {lim:.4f}h", "stiffen: deepen members or add shear wall",
                        st.get("confidence", 0.9)))
    return out

@rule("R-COL-001")
def columns_undesigned(ir, cfg) -> list[Finding]:
    designed = set(ir.get("design", {}).get("columns", []))
    vert = {m["id"] for m in ir["geometry"]["members"]
            if abs(m.get("dz",0)) > 0.9 * m.get("length",1)}
    if not designed:
        return [Finding("R-COL-001","CRITICAL","IS 456 cl.39","design.columns",
                        "no DESIGN COLUMN command","all vertical members",
                        "add DESIGN COLUMN for the full vertical set",0.95)]
    if missing := vert - designed:
        return [Finding("R-COL-001","CRITICAL","IS 456 cl.39",
                        f"members {sorted(missing)}","not in design list",
                        "all vertical members","extend design list",0.95)]
    return []

@rule("R-LOD-001")
def missing_load_cases(ir, cfg) -> list[Finding]:
    cases = {((c.get("title") or "") + " " + (c.get("type") or "")).upper()
             for c in ir["loads"]["cases"]}
    blob = " ".join(cases)
    out = []
    if not any(k in blob for k in ("EQ", "SEISMIC", "1893")):
        out.append(Finding("R-LOD-001", "CRITICAL", "IS 1893 cl.6.3",
                           "loads.cases", "no seismic load case",
                           "EQ case per IS 1893", "add DEFINE 1893 load", 0.95))
    if "WIND" not in blob and "WL" not in blob:
        out.append(Finding("R-LOD-001", "CRITICAL", "IS 875 Pt.3",
                           "loads.cases", "no wind load case",
                           "WL case per IS 875-3", "add wind load case", 0.95))
    return out


@rule("R-LOD-002")
def live_load_floor(ir, cfg) -> list[Finding]:
    ll_min = cfg.get("loads", {}).get("ll_congregation_kNm2", 5.0)
    for c in ir["loads"]["cases"]:
        if (c.get("title") or "").upper() != "LL":
            continue
        for a in c.get("assignments", []):
            grp = (a.get("group") or "").upper()
            if "ROOF" in grp:
                continue
            if a.get("kind") == "floor" and abs(a.get("value", 0)) < ll_min:
                return [Finding("R-LOD-002", "MAJOR", "IS 875 Pt.2 Table 1",
                                f"group {a['group']}", f"LL {abs(a['value'])} kN/m2",
                                f">= {ll_min} congregation", "raise LL or justify",
                                0.9)]
    return []


@rule("R-EQ-008")
def shikhar_geometry(ir, cfg) -> list[Finding]:
    groups = [(g["name"] if isinstance(g, dict) else g).lower()
             for g in ir["geometry"].get("groups", [])]
    if not any("shikhar" in g for g in groups):
        return []
    roof = ir["geometry"].get("roof_rl")
    has_geo = any(m.get("y_top",0) > (roof or 0) + 0.5 for m in ir["geometry"]["members"])
    if not has_geo:
        return [Finding("R-EQ-008","CRITICAL","IS 1893 cl.7.1","shikhar",
                        "area load only","geometry with mass and stiffness",
                        "model the drum",0.9)]
    return []


# ---- geometric / integrity ----

@rule("R-GEO-001")
def geometry_integrity(ir, cfg) -> list[Finding]:
    out = []
    nodes = {n["id"] for n in ir["geometry"]["nodes"]}
    seen_j = set()
    for n in ir["geometry"]["nodes"]:
        key = (n["x"], n["y"], n["z"])
        if key in seen_j:
            out.append(Finding("R-GEO-001", "MAJOR", "integrity", f"node {n['id']}",
                               "duplicate coordinates", "unique nodes",
                               "merge or offset duplicate", 0.9))
        seen_j.add(key)
    for m in ir["geometry"]["members"]:
        if m["i"] not in nodes or m["j"] not in nodes:
            out.append(Finding("R-GEO-001", "CRITICAL", "integrity",
                               f"member {m['id']}", "dangling incidence",
                               "both joints exist", "fix incidence", 0.95))
        elif m.get("length", 1) <= 1e-6:
            out.append(Finding("R-GEO-001", "MAJOR", "integrity",
                               f"member {m['id']}", "zero length",
                               "length > 0", "remove or resize", 0.95))
    return out


@rule("R-GEO-002")
def load_path(ir, cfg) -> list[Finding]:
    """Every supported-loaded member must reach a support through members."""
    nodes = {n["id"]: n for n in ir["geometry"]["nodes"]}
    sup_joints = {s["joint"] for s in ir["geometry"].get("supports", [])}
    # joints connected to supports via member graph
    adj = {}
    for m in ir["geometry"]["members"]:
        adj.setdefault(m["i"], set()).add(m["j"])
        adj.setdefault(m["j"], set()).add(m["i"])
    grounded = set(sup_joints)
    frontier = list(sup_joints)
    while frontier:
        j = frontier.pop()
        for nb in adj.get(j, ()):
            if nb not in grounded:
                grounded.add(nb); frontier.append(nb)
    orphans = [m["id"] for m in ir["geometry"]["members"]
               if m["i"] not in grounded or m["j"] not in grounded]
    if orphans:
        return [Finding("R-GEO-002", "CRITICAL", "load path", f"members {orphans[:8]}",
                        "no support path", "all members grounded",
                        "add supports or connect", 0.9)]
    return []


@rule("R-GEO-003")
def member_proportions(ir, cfg) -> list[Finding]:
    out = []
    secs = ir.get("sections", {})
    for m in ir["geometry"]["members"]:
        sec = secs.get(str(m["id"]))
        if not sec or m.get("length", 0) <= 0:
            continue
        depth = sec["YD"]
        # horizontal members only
        if abs(m.get("dy", 0)) > 0.5 * m["length"]:
            continue
        if m["length"] / max(depth, 1e-6) > 12:
            out.append(m["id"])
    if out:
        return [Finding("R-GEO-003", "MINOR", "IS 456 cl.23",
                        f"members {out[:12]}", f"{len(out)} members L/d>12",
                        "<= 12", "deepen or verify deflection", 0.85)]
    return []


# ---- loads ----

@rule("R-LOD-003")
def combination_set(ir, cfg) -> list[Finding]:
    combos = ir["loads"].get("combinations", [])
    cases = {c["id"]: c for c in ir["loads"]["cases"]}
    if not combos:
        return [Finding("R-LOD-003", "CRITICAL", "IS 456 cl.36.3",
                        "loads.combinations", "none", ">= 1 combination",
                        "define load combinations", 0.95)]
    # seismic combos required if seismic case exists
    has_eq = any("EQ" in (c.get("title") or "").upper() for c in cases.values())
    if has_eq:
        eq_ids = {cid for cid, c in cases.items()
                  if "EQ" in (c.get("title") or "").upper()}
        covered = {int(cid) for cb in combos for cid in cb["factors"]}
        if not eq_ids <= covered:
            return [Finding("R-LOD-003", "CRITICAL", "IS 1893 cl.6.3.1.2",
                            "loads.combinations", "no combo with EQ case",
                            "DL±EQ, DL+LL±EQ combos", "add seismic combos", 0.9)]
    return []


@rule("R-LOD-004")
def importance_factor(ir, cfg) -> list[Finding]:
    i_val = ir["codes"].get("seismic", {}).get("i")
    want = cfg.get("seismic", {}).get("importance_i", 1.5)
    if i_val is None:
        return [Finding("R-LOD-004", "MAJOR", "IS 1893 Table 8",
                        "codes.seismic.i", "absent", f"I={want} assembly",
                        "set importance factor or justify", 0.8)]
    if i_val < want - 1e-6:
        return [Finding("R-LOD-004", "MAJOR", "IS 1893 Table 8",
                        "codes.seismic.i", f"I={i_val}", f"I>={want}",
                        "raise I or justify occupancy", 0.9)]
    return []


# ---- seismic ----

@rule("R-EQ-002")
def response_factor(ir, cfg) -> list[Finding]:
    r = ir["codes"].get("seismic", {}).get("r")
    want = cfg.get("seismic", {}).get("response_factor", 5.0)
    if r is None:
        return [Finding("R-EQ-002", "MAJOR", "IS 1893 Table 3.1",
                        "codes.seismic.r", "absent", f"R={want} SMRF",
                        "state R and detailing class", 0.8)]
    if r < want - 1e-6:
        return [Finding("R-EQ-002", "MAJOR", "IS 1893 Table 3.1",
                        "codes.seismic.r", f"R={r}", f"R={want} for SMRF",
                        "verify detailing class or lower R", 0.85)]
    return []


@rule("R-EQ-003")
def torsional_eccentricity(ir, cfg) -> list[Finding]:
    """Plan irregularity: flag absence of torsion provision when footprint
    is non-rectangular (joints not on a bounding rectangle)."""
    xs = [n["x"] for n in ir["geometry"]["nodes"]]
    zs = [n["z"] for n in ir["geometry"]["nodes"]]
    if not xs:
        return []
    corner = {(min(xs), min(zs)), (min(xs), max(zs)),
              (max(xs), min(zs)), (max(xs), max(zs))}
    pts = {(round(n["x"], 3), round(n["z"], 3)) for n in ir["geometry"]["nodes"]}
    interior = pts - corner
    # irregular if many nodes sit well inside the bounding box edge lines
    bx0, bx1, bz0, bz1 = min(xs), max(xs), min(zs), max(zs)
    on_edge = sum(1 for x, z in interior
                  if abs(x - bx0) < 1e-3 or abs(x - bx1) < 1e-3
                  or abs(z - bz0) < 1e-3 or abs(z - bz1) < 1e-3)
    if interior and on_edge / len(interior) < 0.9:
        return [Finding("R-EQ-003", "MAJOR", "IS 1893 Table 5",
                        "geometry.plan", "re-entrant/irregular plan",
                        "torsional analysis or 5% eccentricity",
                        "run 3D torsion or apply accidental eccentricity", 0.7)]
    return []


# ---- concrete ----

@rule("R-RCC-005")
def material_grades(ir, cfg) -> list[Finding]:
    out = []
    fck = ir["codes"]["concrete"].get("fck")
    fy = ir["codes"]["steel"].get("fy")
    if fck is not None and fck < 20:
        out.append(Finding("R-RCC-005", "MAJOR", "IS 456 cl.6.1.1",
                           "codes.concrete.fck", f"fck={fck}", ">= 20",
                           "raise grade", 0.95))
    if fy is not None and fy > 550:
        out.append(Finding("R-RCC-005", "MAJOR", "IS 456 cl.5.3",
                           "codes.steel.fy", f"fy={fy}", "<= 550",
                           "unsupported steel grade", 0.95))
    return out


@rule("R-DTL-001")
def beam_proportions(ir, cfg) -> list[Finding]:
    narrow, shallow = [], []
    secs = ir.get("sections", {})
    members = {m["id"]: m for m in ir["geometry"]["members"]}
    for mid in ir.get("design", {}).get("beams", []):
        sec = secs.get(str(mid))
        m = members.get(mid)
        if not sec or not m or m.get("length", 0) <= 0:
            continue
        bw, d = sec["ZD"], sec["YD"]
        if bw < 0.20:
            narrow.append(mid)
        if d < 0.25 * m["length"]:
            shallow.append(mid)
    out = []
    if narrow:
        out.append(Finding("R-DTL-001", "MAJOR", "IS 13920 cl.6.1",
                           f"members {narrow[:15]}", f"{len(narrow)} beams b<200mm",
                           ">= 200mm", "widen beam", 0.85))
    if shallow:
        out.append(Finding("R-DTL-001", "MINOR", "IS 13920 cl.6.1",
                           f"members {shallow[:15]}", f"{len(shallow)} beams d<span/4",
                           "d >= span/4", "deepen or verify", 0.8))
    return out


# ---- foundation / report ----

@rule("R-FND-001")
def soil_parameter(ir, cfg) -> list[Finding]:
    sbc = cfg.get("foundation", {}).get("sbc")
    if sbc is None:
        return [Finding("R-FND-001", "MAJOR", "IS 456 cl.34",
                        "codes.foundation.sbc", "absent",
                        "safe bearing capacity", "supply geotech/SBC", 0.9)]
    return []


@rule("R-REP-001")
def design_basis(ir, cfg) -> list[Finding]:
    out = []
    job = ir.get("job", {})
    for k in ("id", "jurisdiction"):
        if not job.get(k):
            out.append(Finding("R-REP-001", "MINOR", "report", f"job.{k}",
                               "absent", "declared", "state in basis", 0.9))
    codes = ir.get("codes", {})
    if codes.get("design_code") in (None, "none"):
        out.append(Finding("R-REP-001", "MAJOR", "report", "codes.design_code",
                           "absent", "IS 456:2000", "declare design code", 0.9))
    return out


# ---- solver-dependent (need ir.checks from 07_runs) ----

@rule("R-RCC-001")
def flexural_overstress(ir, cfg) -> list[Finding]:
    out = []
    for c in ir.get("checks", {}).get("columns", []):
        util = c.get("ir")
        if util is None:
            continue
        if util >= 1.0:
            out.append(Finding("R-RCC-001", "CRITICAL", "IS 456 cl.39",
                               f"member {c['id']}", f"IR={util:.3f}",
                               "< 1.0", "upsizing section/grade/rebar", 0.9))
        elif util >= 0.95:
            out.append(Finding("R-RCC-001", "MAJOR", "IS 456 cl.39",
                               f"member {c['id']}", f"IR={util:.3f}",
                               "< 0.95 preferred", "review section", 0.9))
    return out


@rule("R-RCC-002")
def shear_overstress(ir, cfg) -> list[Finding]:
    """Approximate beam shear check: tau_v = Vu/(b*d) vs tau_c,max ~ 3.1 MPa."""
    out = []
    for b in ir.get("checks", {}).get("beams", []):
        vu = b.get("vy_max_kN")
        bw, dm = b.get("b_mm"), b.get("d_mm")
        if vu is None or not bw or not dm:
            continue
        tau = vu * 1000.0 / (bw * dm)  # N/mm2
        if tau > 3.1:
            out.append(Finding("R-RCC-002", "CRITICAL", "IS 456 cl.40.2.3.1",
                               f"member {b['id']}", f"tau_v={tau:.2f} MPa",
                               "<= 3.1", "upsizing or shear redesign", 0.8))
    return out


@rule("R-RCC-004")
def cover_check(ir, cfg) -> list[Finding]:
    need = cfg.get("exposure", {}).get("cover_min_mm", 30)
    bad_c = [c["id"] for c in ir.get("checks", {}).get("columns", [])
             if (c.get("cover_mm") or 99) < need]
    bad_b = [b["id"] for b in ir.get("checks", {}).get("beams", [])
             if (b.get("cover_mm") or 99) < need]
    out = []
    if bad_c:
        out.append(Finding("R-RCC-004", "MINOR", "IS 456 cl.26",
                           f"columns {bad_c[:15]}", f"{len(bad_c)} cover<{need}mm",
                           f">= {need}mm", "verify exposure class", 0.7))
    if bad_b:
        out.append(Finding("R-RCC-004", "MINOR", "IS 456 cl.26",
                           f"beams {bad_b[:15]}", f"{len(bad_b)} cover<{need}mm",
                           f">= {need}mm", "verify exposure class", 0.7))
    return out
