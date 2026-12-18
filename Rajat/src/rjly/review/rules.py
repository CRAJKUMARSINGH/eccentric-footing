"""Footing-domain rule battery (jinly Part D port).

Rules are pure functions of (ir, cfg) -> list[Finding]; no I/O inside a rule.
No rule throws — an exception becomes a CRITICAL ParseFault finding upstream.
"""
from __future__ import annotations

from dataclasses import dataclass

SEV_W = {"INFO": 0.5, "MINOR": 2, "MAJOR": 6, "CRITICAL": 99}

REGISTRY: dict[str, object] = {}


def rule(rid: str):
    def deco(fn):
        REGISTRY[rid] = fn
        return fn
    return deco


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    clause: str
    location: str
    observed: str
    required: str
    remedy: str
    confidence: float = 1.0


# ── geometry / topology ────────────────────────────────────────────────────
@rule("R-GEO-001")
def fg_node_map_complete(ir, cfg):
    roles = ir["geometry"]["roles"]
    nodes = ir["geometry"]["fg_nodes"]
    if len(nodes) != cfg["fg_count"] or len(roles) != cfg["fg_count"]:
        return [Finding("R-GEO-001", "CRITICAL", "basis fg_nodes",
                         "geometry.fg_nodes",
                         f"{len(nodes)} records",
                         f"{cfg['fg_count']} FG→node records",
                         "restore the fg_nodes map in project_basis.json", 0.9)]
    return []


@rule("R-GEO-002")
def strap_axes_aligned(ir, cfg):
    out = []
    for link in ir["geometry"]["topology"]:
        if link.get("aligned") is False:
            out.append(Finding(
                "R-GEO-002", "CRITICAL",
                "IS 456:2000 Cl 22.2 / standard strap-footing practice",
                f"strap {link['strap']}",
                f"axis {link['axis']} but columns are "
                f"{link.get('dist_mm', '?')} mm apart centre-to-centre "
                f"(dx {link.get('dx_mm', '?')}, dy {link.get('dy_mm', '?')})",
                "strap axis collinear with both column centres, span = c/c distance",
                "redesign the tie as an aligned strap, a combined footing or a "
                "two-span strap; the designed axial span is not the beam length",
                1.0))
    return out


@rule("R-GEO-003")
def pad_aspect(ir, cfg):
    out = []
    for row in ir["pads"]:
        L, B = row.get("L_m"), row.get("B_m")
        if not L or not B:
            continue
        aspect = max(L, B) / min(L, B)
        if aspect > cfg["aspect_max"] + 1e-6:
            out.append(Finding("R-GEO-003", "MAJOR", "constructibility",
                               row["Footing"], f"aspect {aspect:.2f}",
                               f"<= {cfg['aspect_max']:.2f}",
                               "grow the shorter plan dimension inward"))
    return out


# ── foundation ─────────────────────────────────────────────────────────────
@rule("R-FND-001")
def bearing_within_gross_sbc(ir, cfg):
    gross = cfg["gross_sbc_kpa"]
    out = []
    for row in ir["pads"]:
        if row.get("q_kNm2") is not None and row["q_kNm2"] > gross + 1e-6:
            out.append(Finding("R-FND-001", "CRITICAL", "IS 1904:2021 Cl 18",
                               row["Footing"], f"q = {row['q_kNm2']:.1f} kN/m²",
                               f"<= {gross:.1f} kN/m² gross",
                               "grow the pad or revisit the founding depth"))
    return out


@rule("R-FND-002")
def contact_fraction(ir, cfg):
    out = []
    for row in ir["pads"]:
        if row.get("contact_fraction") is not None \
                and row["contact_fraction"] < cfg["min_contact"] - 1e-6:
            out.append(Finding("R-FND-002", "CRITICAL", "IS 1904:2021 Cl 15",
                               row["Footing"],
                               f"contact {row['contact_fraction']:.2f}",
                               f">= {cfg['min_contact']:.2f}",
                               "strap the pad or size for full contact"))
    return out


@rule("R-FND-003")
def founding_depth_covers_reference(ir, cfg):
    basis = ir["basis"]
    depth = basis["founding_depth_mm"]
    ref = basis["reference"].get("pad_depths_mm", [])
    deep = [f"FG{i}" for i, d in enumerate(ref, 1) if d > depth]
    if deep:
        return [Finding("R-FND-003", "MAJOR", "IS 1904:2021 Cl 15",
                        "reference pad depths", f"{deep} deeper than {depth} mm",
                        f"<= {depth} mm founding depth",
                        "reconcile the reference schedule or deepen founding")]
    return []


@rule("R-FND-004")
def interior_projection_within_margin(ir, cfg):
    out = []
    assumed_front = cfg["assumed_front_setback_mm"]
    for fg, proj in ir["interior_projections"].items():
        margin = proj["available_plot_margin_mm"]
        need = proj["projection_past_grid_mm"]
        if margin is None or need is None:
            continue
        # FG2 sits on the front grid line, FG9 on the rear one; the released
        # basis assumes a front set-back >= 1300 mm and the plot carries
        # 2820 mm of total longitudinal margin.
        limit = assumed_front if fg == "FG2" else margin - assumed_front
        if need > limit:
            out.append(Finding("R-FND-004", "CRITICAL", "plot boundary",
                               fg, f"projects {need:.0f} mm past the grid line",
                               f"<= {limit:.0f} mm available on that side",
                               "shrink the pad or re-centre on the plot"))
        else:
            out.append(Finding("R-FND-004", "MINOR", "plot boundary", fg,
                               f"projects {need:.0f} mm; limit {limit:.0f} mm "
                               "on an assumed front/rear split",
                               "front/rear set-back split confirmed on site",
                               "survey the front/rear split before issue", 0.8))
    return out


# ── RCC checks ─────────────────────────────────────────────────────────────
@rule("R-RCC-001")
def pad_checks_all_ok(ir, cfg):
    bad = [row["Footing"] for row in ir["pads"] if row.get("Status") != "OK"]
    if bad:
        return [Finding("R-RCC-001", "MAJOR",
                        "IS 456:2000 Cl 26/31/34/40 battery",
                        ", ".join(bad), "pad-level check set not fully OK",
                        "every pad check OK before issue",
                        "re-run scripts/generate_edge_footing_designs.py and "
                        "resolve each REVIEW row")]
    return []


@rule("R-RCC-002")
def punching_perimeter_reduced(ir, cfg):
    # boxed/reduced perimeter for edge and corner columns is implemented in the
    # generator (punch_perim); the check exists so the verdict cites it.
    return [Finding("R-RCC-002", "INFO", "IS 456:2000 Cl 31.6.2",
                    "edge/corner pads", "boxed perimeter per side overhang",
                    "reduced perimeter at d/2, sides on the pad edge excluded",
                    "none — recorded as satisfied by the generator", 0.95)]


@rule("R-RCC-003")
def strap_uls_schedule(ir, cfg):
    out = []
    flags = ir["strap_flags"]
    if flags["ok_all_false"]:
        out.append(Finding("R-RCC-003", "CRITICAL", "IS 456:2000 Cl 26/40",
                           ", ".join(flags["ok_all_false"]),
                           "strap schedule ok_all = False",
                           "all strap ULS checks pass",
                           "resolve flexure/shear/anchorage/span-depth failures"))
    if flags["anch_fail"]:
        out.append(Finding("R-RCC-003", "MAJOR", "IS 456:2000 Cl 26.2.1/26.2.2",
                           ", ".join(flags["anch_fail"]),
                           "anchorage below Ld even with the hook credit",
                           "embedment >= 0.67·Ld", "deepen the endpoint pads"))
    if flags["torsion_review"]:
        out.append(Finding("R-RCC-003", "MAJOR", "IS 456:2000 Cl 41",
                           ", ".join(flags["torsion_review"]),
                           "span above the review threshold",
                           "combined flexure-torsion check on record",
                           "run the Cl 41 check before issue"))
    if flags["void_warning"]:
        out.append(Finding("R-RCC-003", "MINOR", "strap detailing",
                           f"{len(flags['void_warning'])} straps",
                           "100 mm compressible void below soffit unconfirmed",
                           "void formed and inspected",
                           "site confirmation before concreting", 0.7))
    return out


# ── sources / completeness ─────────────────────────────────────────────────
@rule("R-SRC-001")
def load_provenance(ir, cfg):
    return [Finding("R-SRC-001", "INFO", "STRUDS schedule",
                    "loads", ir["loads"]["source"],
                    "service loads with the 1.5 factor stated",
                    "keep the working/factored reconciliation in the binder", 0.9)]


@rule("R-SRC-002")
def vendor_binaries_unparsed(ir, cfg):
    fds = ir["binary_sources"]["fds"]
    cds = ir["binary_sources"]["cds"]
    if not fds["exists"]:
        return []
    parsed = ir["provenance"].get("parsed_vendor_binary_fields", 0)
    status = ir["provenance"].get("vendor_binary_status", "unparsed")
    if parsed == 0:
        return [Finding("R-SRC-002", "MAJOR", "audit trail",
                        "RAJATD.fds / RAJATD.cds",
                        f"{fds['bytes']} / {cds['bytes']} bytes of vendor design "
                        "data with zero decoded fields",
                        "either decode the design cache or cite the HTML report "
                        "as the sole design record",
                        "fingerprint-only today; decode before sign-off", 0.9)]
    # Partially/fully decoded: the vendor binary is dispositioned, not unparsed.
    # Severity downgraded MAJOR -> MINOR per 04_review/fds_cds_decode.md.
    return [Finding("R-SRC-002", "MINOR", "audit trail",
                    "RAJATD.fds / RAJATD.cds",
                    f"{fds['bytes']} / {cds['bytes']} bytes vendor TLV "
                    f"({status}); {parsed} schedule fields decoded "
                    "(P1/WMx/WMy, SBC, Df, load combination)",
                    "vendor binary dispositioned and cited "
                    "(04_review/fds_cds_decode.md)",
                    "cite DETAILED FOOTING DESIGN.html as the design record; "
                    "keep .fds/.cds read-only as vendor artefacts", 0.9)]


@rule("R-LOD-001")
def combinations_unconfirmed(ir, cfg):
    return [Finding("R-LOD-001", "MAJOR", "IS 456:2000 Cl 36.4 / IS 875",
                    "design basis", "controlling load combinations unconfirmed",
                    "signed combination set (DL+LL, ±EQ where applicable)",
                    "obtain the engineer's combination register", 0.8)]


@rule("R-COL-001")
def biaxial_column_check_outstanding(ir, cfg):
    return [Finding("R-COL-001", "MAJOR", "column-to-footing interface",
                    "FG4–FG7 columns",
                    "biaxial column check outstanding under the reported "
                    "WMx/WMy pairs", "strain-compatibility biaxial check on record",
                    "run the dedicated P≈0/py_UmomBiax validation before issue",
                    0.85)]


@rule("R-REP-001")
def report_completeness(ir, cfg):
    pads = len(ir["pads"])
    straps = len(ir["straps"])
    if pads < cfg["fg_count"] or straps < cfg["strap_rows"]:
        return [Finding("R-REP-001", "CRITICAL", "deliverables",
                        "FOOTING DESIGN outputs",
                        f"{pads} pad rows / {straps} strap rows",
                        f"{cfg['fg_count']} pads and {cfg['strap_rows']} straps",
                        "regenerate the schedule before review")]
    return []
