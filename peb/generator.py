# -*- coding: utf-8 -*-
"""Deterministic PEB frame generator: input -> STAAD .std text + summary JSON.

Same input always yields byte-identical output (no timestamps, no randomness).
"""
from __future__ import annotations
import math
from .schema import PebInput, SECTIONS, to_dict


def wind_pressure(p: PebInput) -> dict:
    """IS 875 (Part 3): Vz = Vb*k1*k2*k3*k4 ; pz = 0.6*Vz^2 (N/m2)."""
    L = p.loads
    if p.design_code == "ASCE":  # ASCE 7: qz = 0.613 Kz Kzt Kd Ke V^2 (N/m2, V in m/s)
        qz = 0.613 * L.wind_kz * L.wind_kzt * L.wind_kd * L.wind_ke * L.wind_vb ** 2 / 1000.0
        return {"vz": round(L.wind_vb, 3), "pz": round(qz, 4)}
    vz = L.wind_vb * L.wind_k1 * L.wind_k2 * L.wind_k3 * L.wind_k4
    pz = 0.6 * vz * vz / 1000.0  # kN/m2
    return {"vz": round(vz, 3), "pz": round(pz, 4)}


def geometry(p: PebInput) -> dict:
    rise = (p.span / 2) * math.tan(math.radians(p.roof_slope_deg))
    return {"rise": round(rise, 4), "rafter_len": round(math.hypot(p.span / 2, rise), 4)}


def loads_kn_per_m(p: PebInput) -> dict:
    """Line loads on one internal frame (tributary width = bay_spacing)."""
    w = wind_pressure(p)["pz"]
    L, b = p.loads, p.bay_spacing
    return {
        "dead": round(L.dead * b, 4),
        "live": round(L.live * b, 4),
        "wind_wall_windward": round(w * (L.cpe_windward_wall - L.cpi) * b, 4),
        "wind_wall_leeward": round(w * (L.cpe_leeward_wall - L.cpi) * b, 4),
        "wind_roof": round(w * (L.cpe_roof - L.cpi) * b, 4),
    }


def seismic(p: PebInput) -> dict:
    """IS 1893 (Part 1) design horizontal coefficient Ah = (Z/2)(I/R)(Sa/g).
    T = 0.085 h^0.75 (steel frame, Cl 7.6.2); Sa/g for 5% damping (Cl 6.4.2).
    Seismic weight = roof dead + 25% crane vertical (no roof live, Cl 7.3.1/7.3.2)."""
    sm = p.seismic
    t = 0.085 * p.eave_height ** 0.75
    if p.design_code == "ASCE":  # ASCE 7 ELF: Cs = SDS/(R/Ie), capped by SD1/(T R/Ie), min 0.01
        rie = sm.response_reduction / sm.importance
        cs = max(min(sm.sds / rie, sm.sd1 / (t * rie)), 0.01)
        w = p.loads.dead * p.bay_spacing * p.span + 0.25 * (p.crane.vertical_kn + p.crane.min_vertical_kn)
        return {"T": round(t, 4), "sa_g": None, "ah": round(cs, 5),
                "seismic_weight_kn": round(w, 3), "base_shear_kn": round(cs * w, 3)}
    k = {"hard": (1 + 15 * t if t <= 0.10 else 2.5 if t <= 0.40 else 1.0 / t),
         "medium": (1 + 15 * t if t <= 0.10 else 2.5 if t <= 0.55 else 1.36 / t),
         "soft": (1 + 15 * t if t <= 0.10 else 2.5 if t <= 0.67 else 1.67 / t)}[sm.soil]
    sa_g = min(k, 2.5)
    ah = (sm.zone_factor / 2) * (sm.importance / sm.response_reduction) * sa_g
    w = p.loads.dead * p.bay_spacing * p.span + 0.25 * (p.crane.vertical_kn + p.crane.min_vertical_kn)
    return {"T": round(t, 4), "sa_g": round(sa_g, 4), "ah": round(ah, 5),
            "seismic_weight_kn": round(w, 3), "base_shear_kn": round(ah * w, 3)}


# Load case numbers
DL, LL, WL1, WL2, EQP, EQN, CLV, CLH = 1, 2, 3, 4, 5, 6, 7, 8


def combinations(code: str = "IS") -> list:
    if code == "ASCE":  # ASCE 7-16 sec 2.3.1 LRFD (E and W already strength-level)
        c = [("1.4D", [(DL, 1.4)]),
             ("1.2D+1.6L", [(DL, 1.2), (LL, 1.6)]),
             ("1.2D+1.6L+CL", [(DL, 1.2), (LL, 1.6), (CLV, 1.6), (CLH, 1.6)]),
             ("1.2D+1.6CL", [(DL, 1.2), (CLV, 1.6), (CLH, 1.6)])]
        for n, w in (("WL1", WL1), ("WL2", WL2)):
            c += [(f"1.2D+1.0{n}+L", [(DL, 1.2), (w, 1.0), (LL, 1.0)]),
                  (f"1.2D+1.0{n}+L+CL", [(DL, 1.2), (w, 1.0), (LL, 1.0), (CLV, 1.0), (CLH, 1.0)]),
                  (f"0.9D+1.0{n}", [(DL, 0.9), (w, 1.0)])]
        for n, e in (("EL+", EQP), ("EL-", EQN)):
            c += [(f"1.2D+1.0{n}+L", [(DL, 1.2), (e, 1.0), (LL, 1.0)]),
                  (f"0.9D+1.0{n}", [(DL, 0.9), (e, 1.0)])]
        return c
    """IS 800:2007 Table 4 limit-state combinations (strength), as (name, [(case, factor)])."""
    c = []
    c.append(("1.5(DL+LL)", [(DL, 1.5), (LL, 1.5)]))
    c.append(("1.5(DL+CL)", [(DL, 1.5), (CLV, 1.5), (CLH, 1.5)]))
    c.append(("1.2(DL+LL+CL)", [(DL, 1.2), (LL, 1.2), (CLV, 1.2), (CLH, 1.2)]))
    for n, w in (("WL1", WL1), ("WL2", WL2)):
        c.append((f"1.5(DL+{n})", [(DL, 1.5), (w, 1.5)]))
        c.append((f"0.9DL+1.5{n}", [(DL, 0.9), (w, 1.5)]))
        c.append((f"1.2(DL+LL+{n})", [(DL, 1.2), (LL, 1.2), (w, 1.2)]))
        c.append((f"1.2(DL+LL+CL+{n})", [(DL, 1.2), (LL, 1.2), (CLV, 1.2), (CLH, 1.2), (w, 1.2)]))
    for n, e in (("EL+", EQP), ("EL-", EQN)):
        c.append((f"1.5(DL+{n})", [(DL, 1.5), (e, 1.5)]))
        c.append((f"0.9DL+1.5{n}", [(DL, 0.9), (e, 1.5)]))
        c.append((f"1.2(DL+LL+{n})", [(DL, 1.2), (LL, 1.2), (e, 1.2)]))
    return c


def build_std(p: PebInput) -> str:
    g, ld, eq = geometry(p), loads_kn_per_m(p), seismic(p)
    ax_c, iz_c, _ = SECTIONS[p.column]
    ax_r, iz_r, _ = SECTIONS[p.rafter]
    ix_c = ix_r = 1.0e-6  # torsion constant placeholder (irrelevant for plane frame)
    h, s, r, cr = p.eave_height, p.span, g["rise"], p.crane
    q = wind_pressure(p)["pz"] * p.bay_spacing
    L = p.loads
    def wl(cpi):  # (windward wall, leeward wall, roof) kN/m; positive = pressure on surface
        return (q * (L.cpe_windward_wall - cpi), q * (L.cpe_leeward_wall - cpi), q * (L.cpe_roof - cpi))
    o = ["STAAD PLANE " + p.name, "START JOB INFORMATION", "ENGINEER DATE 01-JAN-2000",
         "END JOB INFORMATION", "UNIT METER KN", "JOINT COORDINATES",
         "1 0 0 0",
         f"2 0 {h:.4f} 0",
         f"3 {s/2:.4f} {h + r:.4f} 0",
         f"4 {s:.4f} {h:.4f} 0",
         f"5 {s:.4f} 0 0",
         f"6 0 {cr.bracket_height:.4f} 0",
         f"7 {s:.4f} {cr.bracket_height:.4f} 0",
         "MEMBER INCIDENCES",
         "1 1 6", "5 6 2", "2 2 3", "3 3 4", "4 4 7", "6 7 5",
         "MEMBER PROPERTY INDIAN",
         f"1 4 5 6 PRIS AX {ax_c} IX {ix_c} IZ {iz_c}",
         f"2 3 PRIS AX {ax_r} IX {ix_r} IZ {iz_r}",
         "CONSTANTS", "E 2.05E8 ALL", "POISSON 0.3 ALL", "DENSITY 76.82 ALL",
         "SUPPORTS", "1 5 PINNED",
         f"LOAD {DL} DEAD LOAD", "SELFWEIGHT Y -1", "MEMBER LOAD", f"2 3 UNI GY -{ld['dead']}",
         f"LOAD {LL} LIVE LOAD (IS 875-2)", "MEMBER LOAD", f"2 3 UNI GY -{ld['live']}"]
    for case, cpi, tag in ((WL1, L.cpi, "WL1 L-to-R, +cpi"), (WL2, -L.cpi, "WL2 L-to-R, -cpi")):
        ww, lw, rf = wl(cpi)
        # wall pressure +ve pushes wall inward (windward: +X, leeward suction: +X)
        o += [f"LOAD {case} WIND {tag} ({'ASCE 7' if p.design_code == 'ASCE' else 'IS 875-3'})", "MEMBER LOAD",
              f"1 5 UNI GX {ww:.4f}", f"4 6 UNI GX {-lw:.4f}", f"2 3 UNI GY {-rf:.4f}"]
    for case, sgn, tag in ((EQP, 1, "EL +X"), (EQN, -1, "EL -X")):
        o += [f"LOAD {case} SEISMIC {tag} ({'ASCE 7' if p.design_code == 'ASCE' else 'IS 1893'})", "JOINT LOAD",
              f"2 4 FX {sgn * eq['base_shear_kn'] / 2:.4f}"]
    o += [f"LOAD {CLV} CRANE VERTICAL (EOT)", "JOINT LOAD",
          f"6 FY -{cr.vertical_kn}", f"7 FY -{cr.min_vertical_kn}",
          f"LOAD {CLH} CRANE SURGE (EOT)", "JOINT LOAD", f"6 7 FX {cr.lateral_kn}"]
    n = CLH
    for name, terms in combinations(p.design_code):
        n += 1
        o += [f"LOAD COMB {n} {name}", " ".join(f"{c} {f}" for c, f in terms)]
    o += ["PERFORM ANALYSIS", "PRINT SUPPORT REACTION", "PRINT MEMBER FORCES", "FINISH", ""]
    return "\n".join(o)


def build_summary(p: PebInput) -> dict:
    return {
        "input": to_dict(p),
        "wind": wind_pressure(p),
        "geometry": geometry(p),
        "line_loads_kn_per_m": loads_kn_per_m(p),
        "n_frames": p.n_bays + 1,
        "building_length_m": p.bay_spacing * p.n_bays,
        "seismic": seismic(p),
        "design_code": p.design_code,
        "combinations": [n for n, _ in combinations(p.design_code)],
        "has_crane": True,
        "assumptions": [
            "Prismatic sections stand in for tapered built-up members",
            "Pinned bases; single internal frame; Cpe/Cpi user-supplied, not table-derived",
            "Wind load directions simplified; verify against IS 875-3 tables",
            "Seismic: equivalent static, base shear split equally to eaves; check IS 1893 Table 3/Cl 6.4",
            "Combinations follow IS 800:2007 Table 4 strength cases; serviceability not generated",
        ],
    }
