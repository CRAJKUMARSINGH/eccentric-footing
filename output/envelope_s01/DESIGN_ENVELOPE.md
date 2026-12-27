# Design Envelope – CI Smoke S01

**Generated:** 2026-12-25 06:03 UTC  
**Engines:** PEB portal-frame + Eccentric Footing  
**Status:** HOLDS OPEN

---

## 1. Executive Summary

| Item                      | Value                    |
|---------------------------|--------------------------|
| PEB issue status          | SCREENING-ONLY   |
| Footings all OK           | Yes        |
| Open holds (count)        | 5       |
| Strap beams required      | No    |
| Max pad (L×B×D mm)        | 6000×4350×400            |
| Max PEB utilization       | 0.986           |

---

## 2. PEB Frame

- **Building:** s01_warehouse
- **Location:** –
- **Geometry:** Span 30 m · 8 bays @ 7.5 m · Eave 8 m
- **Roof slope:** 5.71°
- **Column / Rafter:** ISMB500 / BU700
- **Design code:** IS

### Summary metrics
| Metric              | Value                |
|---------------------|----------------------|
| Frames              | 9       |
| Base shear (kN)     | 2.517     |
| Steel (primary, kg) | 43190.9       |

### Maximum support reactions (from PEB summary / estimate)
| Node / Support | N (kN) | Mx (kN·m) | My (kN·m) |
|----------------|--------|-----------|-----------|
| – | – | – | – |

---

## 3. Foundation (Eccentric Footings)

- **SBC:** 245.25 kN/m² (net)
- **Founding depth:** 0.75 m
- **Source:** –

### Pad schedule
| Pad / Node | L (mm) | B (mm) | D (mm) | Contact | q_max (kPa) | Single-pad OK | Strap |
|------------|--------|--------|--------|---------|-------------|---------------|-------|
| P1 | 6000 | 4350 | 400 | PARTIAL_CONTACT | 72.7 | Yes | No |

---

## 4. Open Engineering Holds

| ID | Severity / Status | Message |
|----|-------------------|---------|
| staad_verification | OPEN_STAAD_PENDING | No run folder supplied. |
| code_checks | OPEN_FAIL | column N-M util 1.59 > 1.0; rafter N-M util 2.42 > 1.0 |
| connection_checks | OPEN_FAIL | knee bolt interaction 4.68 > 1.0 (10 bolts M24 gr.8.8); end plate 25 mm < req 69.3 mm; knee flange weld util 3.11 > 1.0 [CJP butt weld (IS 800 Cl 10.5.7)] — use full-pen butt weld (set weld_type=butt); ridge bolt interaction 8.44 > 1.0 |
| anchor_layout | OPEN_FAIL | embed 450 mm < req 550 mm |
| soil_foundation | OPEN_ENGINEER_SIGNOFF | Pad 1.4x1.4x0.45 m checks pass on DEFAULT SBC 245.2 kN/m² (25.00 t/m²), Df=0.75 m (q=143.1 kN/m² / 14.59 t/m², FOS_ot=2.25, FOS_sl=1.52). NOTE: pad gravity counterweight FOS for uplift = 0.25 < 1.5; anchor bolts must carry net uplift 154.9 kN service (verify anchor hold). SBC=25 t/m² (245.25 kN/m²) and Df=0.75 m are DEFAULT values — confirm with a site investigation report and set foundation.source_ref, foundation.sbc_t_per_sqm (or sbc_kpa) and foundation.founding_depth_m in the input file. |

---

## 5. Sign-off

| Role            | Name | Licence | Date | Status |
|-----------------|------|---------|------|--------|
| Design Engineer |      |         |      |        |
| Proof Checker   |      |         |      |        |
| Geotechnical    |      |         |      |        |

**Overall release status:** NOT FOR CONSTRUCTION

> Sheets and this envelope are **not for construction** until all critical holds are cleared and sign-off is complete.
