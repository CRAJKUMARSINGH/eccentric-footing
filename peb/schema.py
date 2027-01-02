# -*- coding: utf-8 -*-
"""PEB input schema: validation and defaults. Units: m, kN, kN/m2, degrees."""
from __future__ import annotations
import json
from dataclasses import dataclass, field, asdict
from typing import Optional

# name: (AX m2, strong-axis Izz m4, depth m) - rolled ISMB/ISWB values (IS 808 handbook, rounded; verify)
SECTIONS = {
    "ISMB300": (0.005626, 8.6036e-5, 0.300),
    "ISMB350": (0.006671, 1.36303e-4, 0.350),
    "ISMB400": (0.007846, 2.04584e-4, 0.400),
    "ISMB450": (0.009227, 3.03908e-4, 0.450),
    "ISMB500": (0.011074, 4.86031e-4, 0.500),
    "ISMB550": (0.013211, 6.48936e-4, 0.550),
    "ISMB600": (0.015621, 9.1813e-4, 0.600),
    "ISWB600": (0.021330, 1.0e-3, 0.600),   # ISWB600 values approximate - verify
}


def _builtup(d_mm, bf=250.0, tf=16.0, tw=8.0):
    """Welded I-section from plates (APPROXIMATE geometry, strong axis) -> (A m2, Izz m4, depth m)."""
    hw = d_mm - 2 * tf
    a = 2 * bf * tf + hw * tw
    i = (bf * d_mm ** 3 - (bf - tw) * hw ** 3) / 12.0
    return (a * 1e-6, i * 1e-12, d_mm / 1000.0)


for _d in (700, 800, 900, 1000, 1200):   # BU<depth>: 250x16 flanges, 8 mm web (illustrative)
    SECTIONS[f"BU{_d}"] = _builtup(_d)


@dataclass
class Loads:
    dead: float = 0.15       # kN/m2 sheeting + purlins, on roof plan area
    live: float = 0.57       # kN/m2 roof live (IS 875-2), plan area
    wind_vb: float = 39.0    # m/s basic wind speed (IS 875-3)
    wind_k1: float = 1.0
    wind_k2: float = 1.0
    wind_k3: float = 1.0
    wind_k4: float = 1.0
    cpe_windward_wall: float = 0.7
    cpe_leeward_wall: float = -0.25
    cpe_roof: float = -0.8
    cpi: float = 0.5         # +/- internal pressure coefficient magnitude
    wind_kz: float = 1.0     # ASCE 7 velocity pressure exposure coeff
    wind_kzt: float = 1.0    # ASCE 7 topographic factor
    wind_kd: float = 0.85    # ASCE 7 directionality factor
    wind_ke: float = 1.0     # ASCE 7 ground elevation factor


@dataclass
class Seismic:
    zone_factor: float = 0.16      # Z, IS 1893 (Part 1) Table 3 (zone III)
    importance: float = 1.0        # I
    response_reduction: float = 3.0  # R (steel OMRF)
    soil: str = "medium"           # hard | medium | soft (IS 1893)
    sds: float = 0.40              # ASCE 7 design spectral accel., short period (g)
    sd1: float = 0.20              # ASCE 7 design spectral accel., 1 s (g)


@dataclass
class Crane:
    """EOT crane. Mandatory: capacity_kn > 0."""
    capacity_kn: float = 100.0
    bracket_height: float = 5.0     # crane-bracket level above base (m)
    vertical_kn: float = 120.0      # max wheel load on bracket, loaded side (incl. impact)
    min_vertical_kn: float = 40.0   # min wheel load, far side
    lateral_kn: float = 8.0         # surge (lateral) load per bracket


@dataclass
class Optimization:
    """Catalog and limits for `--optimize`. Lists may be given as 'a;b;c' strings in CSV."""
    columns: list = field(default_factory=lambda: ["ISMB400", "ISMB450", "ISMB500", "ISMB550", "ISMB600"])
    rafters: list = field(default_factory=lambda: ["ISMB300", "ISMB350", "ISMB400", "ISMB450", "ISMB500"])
    haunch_factors: list = field(default_factory=lambda: [1.0, 1.25, 1.5])   # eave depth multiplier
    bay_spacings: list = field(default_factory=lambda: [5.0, 6.0, 7.5, 8.0])
    utilization_limit: float = 1.0
    sway_limit_ratio: float = 180.0      # eave sway <= h / ratio
    deflection_limit_ratio: float = 180.0  # rafter vertical <= span / ratio
    fy_mpa: float = 250.0
    gamma_m0: float = 1.10


@dataclass
class Foundation:
    """Soil / geotechnical inputs for foundation verification.

    Supply ``sbc_kpa`` or ``sbc_t_per_sqm`` (1 t/m² = 9.81 kN/m²).
    Default when neither is specified: 25 t/m² = 245.25 kN/m² (conservative
    medium-hard alluvial soil — confirm with a site investigation report).
    Default founding depth: 0.75 m (confirm with structural / geotech engineer).
    Set ``source_ref`` to the geotechnical report ID/date to clear the hold.
    """
    sbc_kpa: Optional[float] = None           # kN/m²; set this OR sbc_t_per_sqm
    sbc_t_per_sqm: Optional[float] = None     # t/m² display field (1 t/m² = 9.81 kN/m²)
    sbc_basis: str = "net"                     # net | gross
    founding_depth_m: Optional[float] = None  # m; default 0.75 m applied when None
    water_table_m: Optional[float] = None
    fck_mpa: float = 25.0
    fy_mpa: float = 415.0
    soil_unit_weight: float = 18.0            # kN/m3
    pedestal_height_m: float = 0.6
    source_ref: str = ""                      # geotechnical report ID / date
    verified: bool = False


@dataclass
class Connection:
    """Fastener / plate inputs for knee, ridge and base-plate checks."""
    bolt_dia_mm: int = 24
    bolt_grade: str = "8.8"           # 4.6 | 8.8 | 10.9
    bolt_type: str = "HSFG"           # HSFG | bearing
    anchor_dia_mm: int = 24
    anchor_grade: str = "8.8"
    anchor_embed_mm: float = 450.0
    n_anchor_bolts: int = 4
    base_plate_thk_mm: float = 25.0
    end_plate_thk_mm: float = 25.0    # was 20 — increased to clear IS 800 req
    weld_size_mm: float = 8.0
    weld_type: str = "butt"           # butt | fillet  (IS 800 Cl 10.5.7)
    weld_fu_mpa: float = 410.0        # E41/E70 electrode ultimate strength
    knee_bolt_rows: int = 5           # was 4 — 5 rows × 2 cols = 10 bolts
    ridge_bolt_rows: int = 3
    grout_thk_mm: float = 40.0


@dataclass
class SignOff:
    """Responsible engineer sign-off required to release IFC status."""
    engineer: str = "Rajkumar Singh Chauhan"
    licence: str = "F-1293016"           # Fellowship number, Institution of Engineers India
    date: str = ""                        # set to issue date, e.g. "2026-12-22"
    status: str = "Fellow IE(I)"


# Approximate rolled/built-up plate dimensions (mm) & status for checks:
# (bf_mm, tf_mm, tw_mm, table_status)
SECTION_GEOMETRY = {
    "ISMB300": (140.0, 13.1, 7.7,  "IS808-rounded"),
    "ISMB350": (140.0, 14.2, 8.1,  "IS808-rounded"),
    "ISMB400": (140.0, 16.0, 8.9,  "IS808-rounded"),
    "ISMB450": (150.0, 17.4, 9.4,  "IS808-rounded"),
    "ISMB500": (180.0, 17.2, 10.2, "IS808-rounded"),
    "ISMB550": (190.0, 19.3, 11.2, "IS808-rounded"),
    "ISMB600": (210.0, 20.8, 12.0, "IS808-rounded"),
    "ISWB600": (250.0, 21.3, 11.2, "approximate"),
}
for _d in (700, 800, 900, 1000, 1200):
    SECTION_GEOMETRY[f"BU{_d}"] = (250.0, 16.0, 8.0, "illustrative-builtup")


@dataclass
class PebInput:
    name: str = "PEB1"
    location: str = ""             # free text label, e.g. "Pune, Maharashtra"
    design_code: str = "IS"        # IS (IS 875/1893/800) | ASCE (ASCE 7 / AISC LRFD)
    span: float = 24.0
    bay_spacing: float = 6.0
    n_bays: int = 5
    eave_height: float = 8.0
    roof_slope_deg: float = 5.71   # ~1:10
    column: str = "ISMB600"
    rafter: str = "ISMB500"
    position: str = "interior"     # interior | edge_x | edge_y | corner (boundary frame)
    loads: Loads = field(default_factory=Loads)
    seismic: Seismic = field(default_factory=Seismic)
    crane: Crane = field(default_factory=Crane)
    haunch_factor: float = 1.0     # rafter eave-depth multiplier (recorded; not modelled in .std props)
    optimization: Optimization = field(default_factory=Optimization)
    foundation: Foundation = field(default_factory=Foundation)
    connection: Connection = field(default_factory=Connection)
    signoff: SignOff = field(default_factory=SignOff)


def validate(d: dict) -> PebInput:
    """Build a PebInput from a dict; raise ValueError on any problem."""
    d = dict(d)
    loads = Loads(**d.pop("loads", {}))
    seismic = Seismic(**d.pop("seismic", {}))
    crane = Crane(**d.pop("crane", {}))
    foundation = Foundation(**d.pop("foundation", {}))
    # Resolve sbc_t_per_sqm → sbc_kpa (1 t/m² = 9.81 kN/m²) when only
    # the t/m² field is supplied.
    if foundation.sbc_kpa is None and foundation.sbc_t_per_sqm is not None:
        foundation.sbc_kpa = round(foundation.sbc_t_per_sqm * 9.81, 2)
    # Apply defaults: 25 t/m² = 245.25 kN/m² and 0.75 m depth when not specified.
    if foundation.sbc_kpa is None:
        foundation.sbc_kpa = round(25.0 * 9.81, 2)   # 245.25 kN/m²
        foundation.sbc_t_per_sqm = 25.0
    if foundation.sbc_t_per_sqm is None:
        foundation.sbc_t_per_sqm = round(foundation.sbc_kpa / 9.81, 2)
    if foundation.founding_depth_m is None:
        foundation.founding_depth_m = 0.75
    connection = Connection(**d.pop("connection", {}))
    signoff = SignOff(**d.pop("signoff", {}))
    od = dict(d.pop("optimization", {}))
    for k in ("columns", "rafters", "haunch_factors", "bay_spacings"):
        if k in od and not isinstance(od[k], list):
            od[k] = [od[k]]
    try:
        p = PebInput(loads=loads, seismic=seismic, crane=crane,
                     optimization=Optimization(**od), foundation=foundation,
                     connection=connection, signoff=signoff, **d)
    except TypeError as e:
        raise ValueError(f"bad input field: {e}") from e
    errs = []
    if p.design_code not in ("IS", "ASCE"): errs.append("design_code must be IS or ASCE")
    if not 6 <= p.span <= 90: errs.append("span must be 6..90 m")
    if not 3 <= p.bay_spacing <= 12: errs.append("bay_spacing must be 3..12 m")
    if p.n_bays < 1: errs.append("n_bays must be >= 1")
    if not 3 <= p.eave_height <= 30: errs.append("eave_height must be 3..30 m")
    if not 1 <= p.roof_slope_deg <= 30: errs.append("roof_slope_deg must be 1..30")
    if p.position not in ("interior", "edge_x", "edge_y", "corner"):
        errs.append("position must be interior|edge_x|edge_y|corner")
    for k in ("column", "rafter"):
        if getattr(p, k) not in SECTIONS:
            errs.append(f"{k} must be one of {sorted(SECTIONS)}")
    if p.loads.wind_vb <= 0: errs.append("wind_vb must be > 0")
    if p.crane.capacity_kn <= 0: errs.append("crane.capacity_kn must be > 0 (EOT crane is mandatory)")
    if not 0 < p.crane.bracket_height < p.eave_height:
        errs.append("crane.bracket_height must be within (0, eave_height)")
    if min(p.crane.vertical_kn, p.crane.min_vertical_kn, p.crane.lateral_kn) < 0:
        errs.append("crane loads must be >= 0")
    o = p.optimization
    for k in ("columns", "rafters"):
        bad = [x for x in getattr(o, k) if x not in SECTIONS]
        if bad or not getattr(o, k): errs.append(f"optimization.{k} unknown/empty: {bad}")
    if not o.haunch_factors or min(o.haunch_factors) < 1.0: errs.append("optimization.haunch_factors must be >= 1.0")
    if not o.bay_spacings or min(o.bay_spacings) <= 0: errs.append("optimization.bay_spacings must be > 0")
    if not 0 < o.utilization_limit <= 1.0: errs.append("optimization.utilization_limit must be in (0, 1]")
    if p.haunch_factor < 1.0: errs.append("haunch_factor must be >= 1.0")
    sm = p.seismic
    if sm.soil not in ("hard", "medium", "soft"): errs.append("seismic.soil must be hard|medium|soft")
    if not 0.1 <= sm.zone_factor <= 0.36: errs.append("seismic.zone_factor must be 0.10..0.36")
    if sm.response_reduction <= 0 or sm.importance <= 0: errs.append("seismic I and R must be > 0")
    fn = p.foundation
    if fn.sbc_basis not in ("net", "gross"):
        errs.append("foundation.sbc_basis must be net|gross")
    if fn.sbc_kpa is not None and fn.sbc_kpa <= 0:
        errs.append("foundation.sbc_kpa must be > 0")
    if fn.founding_depth_m is not None and fn.founding_depth_m <= 0:
        errs.append("foundation.founding_depth_m must be > 0")
    if fn.fck_mpa <= 0 or fn.fy_mpa <= 0:
        errs.append("foundation.fck_mpa and fy_mpa must be > 0")
    cn = p.connection
    cn.bolt_grade = str(cn.bolt_grade)
    cn.anchor_grade = str(cn.anchor_grade)
    if cn.bolt_grade not in ("4.6", "8.8", "10.9"):
        errs.append("connection.bolt_grade must be 4.6|8.8|10.9")
    if cn.anchor_grade not in ("4.6", "8.8", "10.9"):
        errs.append("connection.anchor_grade must be 4.6|8.8|10.9")
    if cn.bolt_type not in ("HSFG", "bearing"):
        errs.append("connection.bolt_type must be HSFG|bearing")
    if hasattr(cn, 'weld_type') and cn.weld_type not in ("butt", "fillet"):
        errs.append("connection.weld_type must be butt|fillet")
    if cn.n_anchor_bolts < 4 or cn.n_anchor_bolts % 2 != 0:
        errs.append("connection.n_anchor_bolts must be an even integer >= 4")
    if min(cn.bolt_dia_mm, cn.anchor_dia_mm, cn.anchor_embed_mm,
           cn.base_plate_thk_mm, cn.end_plate_thk_mm, cn.weld_size_mm) <= 0:
        errs.append("connection dimensions must be > 0")
    if errs:
        raise ValueError("; ".join(errs))
    return p


def _coerce(v: str):
    v = v.strip()
    if v.lower() == "none":
        return None
    if v.lower() == "true":
        return True
    if v.lower() == "false":
        return False
    if ";" in v:
        return [_coerce(x) for x in v.split(";") if x.strip()]
    for fn in (int, float):
        try:
            return fn(v)
        except ValueError:
            pass
    return v


def unflatten(flat: dict) -> dict:
    """Form-sheet keys ('loads.dead', 'crane.capacity_kn', 'span') -> nested dict."""
    out: dict = {}
    for k, v in flat.items():
        if v is None or (isinstance(v, str) and not v.strip()):
            continue  # blank cell = use default
        v = _coerce(v) if isinstance(v, str) else v
        parts = k.strip().split(".")
        if len(parts) > 2:
            raise ValueError(f"bad key '{k}' (use group.field)")
        if len(parts) == 2:
            out.setdefault(parts[0], {})[parts[1]] = v
        else:
            out[parts[0]] = v
    return out


def load_file(path: str) -> PebInput:
    """Load .json (nested or flat dotted keys) or .csv (two columns: key,value)."""
    if path.lower().endswith(".csv"):
        import csv
        with open(path, encoding="utf-8", newline="") as f:
            rows = [r for r in csv.reader(f) if len(r) >= 2 and r[0].strip() and not r[0].startswith("#")]
        if rows and rows[0][0].strip().lower() == "key":
            rows = rows[1:]
        return validate(unflatten({r[0]: r[1] for r in rows}))
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if any("." in k for k in d):
        d = unflatten(d)
    return validate(d)


def flat_template() -> dict:
    """Every input field with its SAMPLE default (placeholders, not project data)."""
    out = {}
    for k, v in to_dict(PebInput()).items():
        if isinstance(v, dict):
            out.update({f"{k}.{kk}": ("" if vv is None else vv) for kk, vv in v.items() if not isinstance(vv, dict)})
            for kk, vv in v.items():
                if isinstance(vv, dict):
                    out.update({f"{k}.{kk}.{k3}": ("" if v3 is None else v3) for k3, v3 in vv.items()})
        else:
            out[k] = "" if v is None else v
    return out


def to_dict(p: PebInput) -> dict:
    return asdict(p)
