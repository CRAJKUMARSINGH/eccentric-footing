# -*- coding: utf-8 -*-
"""Illustrative marketing portfolio: 15 sample PEB inputs -> generate + optimise (dry-run) -> docs table.

    python -m peb.samples --all [--out out/samples]

ILLUSTRATIVE SAMPLE DATA ONLY: names, locations, spans and loads are invented examples,
not real projects or client data. BUxxx = approximate built-up I-sections (250x16 flanges, 8 mm web). Wind Vb / seismic Z are typical zone values (IS 875-3 / IS 1893);
confirm for any real site. Checks are simplified - verify in STAAD.
"""
from __future__ import annotations
import argparse, json, os, sys
from .schema import validate, to_dict
from .generator import build_std, build_summary
from .optimize import optimize, write_outputs

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES_DIR = os.path.join(HERE, "samples")
DOC = os.path.join(os.path.dirname(HERE), "docs", "SAMPLE_PORTFOLIO.md")

# key: (display name, location, span, n_bays, bay, eave, slope_deg, Vb, Z, soil, dead, live, crane|None)
_C = lambda cap, br, v, mv, lat: dict(capacity_kn=cap, bracket_height=br, vertical_kn=v, min_vertical_kn=mv, lateral_kn=lat)
SPECS = [
    ("s01_warehouse", "Bhiwandi Warehouse", "Bhiwandi, Maharashtra", 30, 8, 7.5, 8, 5.71, 44, 0.16, "medium", 0.15, 0.57, None),
    ("s02_factory_eot", "Pithampur Auto-Component Factory", "Pithampur, Madhya Pradesh", 24, 10, 6.0, 9, 5.71, 39, 0.16, "medium", 0.20, 0.57, _C(100, 6.0, 120, 40, 8)),
    ("s03_cold_storage", "Nashik Cold Storage", "Nashik, Maharashtra", 20, 8, 6.0, 8, 5.71, 39, 0.16, "medium", 0.35, 0.57, None),
    ("s04_workshop", "Coimbatore Machine Workshop", "Coimbatore, Tamil Nadu", 18, 6, 6.0, 7, 8.0, 39, 0.16, "medium", 0.15, 0.57, _C(50, 5.0, 65, 20, 4)),
    ("s05_showroom", "Ahmedabad Auto Showroom", "Ahmedabad, Gujarat", 15, 5, 6.0, 6, 5.71, 39, 0.16, "hard", 0.25, 0.75, None),
    ("s06_logistics_hub", "Gurugram Logistics Hub", "Gurugram, Haryana", 36, 10, 8.0, 10, 5.71, 47, 0.24, "medium", 0.15, 0.57, None),
    ("s07_agro_shed", "Karnal Agro Processing Shed", "Karnal, Haryana", 16, 7, 6.0, 6, 5.71, 47, 0.24, "medium", 0.12, 0.57, None),
    ("s08_sports_hall", "Pune Indoor Sports Hall", "Pune, Maharashtra", 40, 6, 7.5, 12, 8.0, 39, 0.16, "medium", 0.20, 0.57, None),
    ("s09_hangar", "Nagpur Aircraft Maintenance Hangar", "Nagpur, Maharashtra", 40, 4, 8.0, 12, 5.71, 44, 0.10, "hard", 0.25, 0.57, _C(100, 7.0, 130, 45, 9)),
    ("s10_godown", "Raipur Grain Godown", "Raipur, Chhattisgarh", 12, 10, 6.0, 5, 5.71, 39, 0.10, "hard", 0.12, 0.57, None),
    ("s11_steel_fabrication", "Jamshedpur Heavy Fabrication Shop", "Jamshedpur, Jharkhand", 28, 8, 6.0, 10, 5.71, 39, 0.16, "medium", 0.20, 0.57, _C(200, 4.5, 210, 70, 14)),
    ("s12_coastal_warehouse", "Chennai Port-Side Warehouse", "Chennai, Tamil Nadu", 32, 8, 7.5, 9, 5.71, 50, 0.16, "soft", 0.15, 0.57, None),
    ("s13_pharma_plant", "Baddi Pharma Production Block", "Baddi, Himachal Pradesh", 24, 6, 7.5, 8, 5.71, 39, 0.24, "medium", 0.30, 0.75, None),
    ("s14_cement_packing", "Bhuj Cement Packing Plant", "Bhuj, Gujarat", 26, 7, 7.5, 9, 5.71, 50, 0.36, "medium", 0.15, 0.57, _C(100, 6.5, 120, 40, 8)),
    ("s15_textile_mill", "Tiruppur Textile Mill Shed", "Tiruppur, Tamil Nadu", 22, 9, 6.0, 6, 5.71, 39, 0.16, "medium", 0.18, 0.57, None),
]
_NOMINAL = _C(10, 4.0, 12, 4, 1)
_COLS = ["ISMB500", "ISMB600", "BU700", "BU800", "BU900", "BU1000"]
_RAFS = ["ISMB350", "ISMB400", "ISMB450", "ISMB500", "ISMB600", "BU700", "BU800", "BU900", "BU1000"]
ZONE = {0.10: "II", 0.16: "III", 0.24: "IV", 0.36: "V"}


def build_inputs() -> list:
    out = []
    for key, title, loc, span, nb, bay, eave, slope, vb, z, soil, dl, ll, crane in SPECS:
        d = {"_note": "ILLUSTRATIVE SAMPLE DATA - not a real project", "name": key, "title": title,
             "location": loc, "span": span, "n_bays": nb, "bay_spacing": bay, "eave_height": eave,
             "roof_slope_deg": slope, "loads": {"dead": dl, "live": ll, "wind_vb": vb},
             "seismic": {"zone_factor": z, "soil": soil},
             "optimization": {"columns": _COLS, "rafters": _RAFS}}
        # EOT crane data is mandatory in the schema; "no crane" samples carry a nominal 10 kN service hoist
        d["crane"] = crane or dict(_NOMINAL)
        out.append((key, title, d))
    return out


def crane_cap(d):
    c = d["crane"]
    return None if c == _NOMINAL else c["capacity_kn"]


def load_sample(name: str):
    """Validated ``PebInput`` for one portfolio sample.

    ``name`` is an exact key (``s01_warehouse``) or a unique prefix (``s01``),
    matching the ``--sample s01`` form used by ``tools/design_envelope_run``.
    """
    match = [row for row in build_inputs() if row[0] == name]
    if not match:
        match = [row for row in build_inputs() if row[0].startswith(name)]
    if len(match) != 1:
        raise KeyError(f"load_sample: {name!r} matches {len(match)} samples")
    _key, _title, d = match[0]
    return validate({k: v for k, v in d.items() if k not in ("_note", "title")})


def run_all(out_root: str) -> list:
    os.makedirs(SAMPLES_DIR, exist_ok=True)
    rows = []
    for key, title, d in build_inputs():
        with open(os.path.join(SAMPLES_DIR, key + ".json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(d, f, indent=2)
            f.write("\n")
        clean = {k: v for k, v in d.items() if k not in ("_note", "title")}
        p = validate(clean)
        o = os.path.join(out_root, key)
        for sub in ("01_input", "02_model", "03_summary", "06_optimization"):
            os.makedirs(os.path.join(o, sub), exist_ok=True)
        with open(os.path.join(o, "01_input", "input.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(to_dict(p), f, indent=2, sort_keys=True); f.write("\n")
        with open(os.path.join(o, "02_model", key + ".std"), "w", encoding="utf-8", newline="\n") as f:
            f.write(build_std(p))
        with open(os.path.join(o, "03_summary", "summary.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(build_summary(p), f, indent=2, sort_keys=True); f.write("\n")
        res = optimize(p)
        write_outputs(res, os.path.join(o, "06_optimization"))
        b = res["best"]
        length = b["building_length_m"]
        rows.append({"key": key, "title": title, "loc": d["location"], "span": p.span, "length": length,
                     "eave": p.eave_height, "crane": crane_cap(d),
                     "col": b["column"], "raf": b["rafter"], "haunch": b["haunch_factor"], "bay": b["bay_spacing"],
                     "kg": b["steel_kg"], "kgm2": round(b["steel_kg"] / (p.span * length), 2),
                     "util": b["utilization"], "passed": b["passed"], "vb": p.loads.wind_vb,
                     "zone": ZONE.get(p.seismic.zone_factor, "?")})
    return rows


def write_doc(rows: list, path: str = DOC) -> None:
    L = ["# PEB sample portfolio (ILLUSTRATIVE)", "",
         "> **Illustrative sample data.** Project names, locations, dimensions and loads are invented examples, not real projects.",
         "> Weights come from a **simplified screening check** (`peb/optimize.py`), covering primary frames only (no purlins, girts,",
         "> bracing, sheeting or connections). **Verify every design in STAAD before quoting or use.**", "",
         "Regenerate: `python -m peb.samples --all`", "",
         "| # | Name | Location | Span x Length (m) | Eave (m) | Crane (kN) | Wind Vb / Seismic zone | Best column / rafter | Haunch | Bay (m) | Frame steel kg | kg/m2 | Util |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        crane = f"{r['crane']:.0f} EOT" if r["crane"] else "nominal 10 kN hoist"
        flag = "" if r["passed"] else " (NO PASS)"
        L.append(f"| {i} | {r['title']} | {r['loc']} | {r['span']:g} x {r['length']:g} | {r['eave']:g} | {crane} | "
                 f"{r['vb']:g} m/s / {r['zone']} | {r['col']} / {r['raf']} | x{r['haunch']:g} | {r['bay']:g} | "
                 f"{r['kg']:,.0f} | {r['kgm2']}{flag} | {r['util']} |")
    passed = sum(1 for r in rows if r["passed"])
    L += ["", f"{passed}/{len(rows)} samples have a passing candidate under the simplified check.", "",
          "## Portfolio blurb (reusable)", "",
          "We design pre-engineered steel buildings end to end - from warehouses, factories with EOT cranes and cold stores to "
          "sports halls and hangars, spanning 12 to 40 m. Every building is analysed for dead, live, wind (IS 875), seismic "
          "(IS 1893) and crane loads, with limit-state combinations per IS 800. Our one-click optimisation compares column, "
          "rafter, haunch and frame-spacing options and shortlists the lightest efficient frame, which we then confirm in STAAD "
          "before issuing drawings. The samples above are illustrative; ask us for a quick estimate for your site.", "",
          "_Sample figures are indicative primary-frame screening results, not a quotation or a certified design._", ""]
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(L))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--all", action="store_true", help="regenerate sample JSONs, models, optimisation and docs")
    ap.add_argument("--out", default="out/samples")
    a = ap.parse_args(argv)
    if not a.all:
        ap.error("use --all")
    rows = run_all(a.out)
    write_doc(rows)
    print(f"OK: {len(rows)} samples -> {a.out}; docs/SAMPLE_PORTFOLIO.md written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
