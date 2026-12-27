# Design Envelope – ARBITRARY_WORKSHOP_OPT

**Generated:** 2026-12-25 07:36 UTC  
**Engines:** PEB portal-frame + Eccentric Footing  
**Status:** HOLDS OPEN

---

## 1. Executive Summary

| Item                      | Value                    |
|---------------------------|--------------------------|
| PEB issue status          | SCREENING-ONLY   |
| Footings all OK           | Yes        |
| Open holds (count)        | 4       |
| Strap beams required      | No    |
| Max pad (L×B×D mm)        | 5950×1800×575            |
| Max PEB utilization       | 0.95           |

---

## 2. PEB Frame

- **Building:** ARBITRARY_WORKSHOP_OPT
- **Location:** –
- **Geometry:** Span 22 m · 5 bays @ 8 m · Eave 9 m
- **Roof slope:** 5°
- **Column / Rafter:** ISMB500 / ISMB500
- **Design code:** IS

### Summary metrics
| Metric              | Value                |
|---------------------|----------------------|
| Frames              | 6       |
| Base shear (kN)     | 4.993     |
| Steel (primary, kg) | 21612.0       |

### Maximum support reactions (from PEB summary / estimate)
| Node / Support | N (kN) | Mx (kN·m) | My (kN·m) |
|----------------|--------|-----------|-----------|
| – | – | – | – |

---

## 3. Foundation (Eccentric Footings)

- **SBC:** 180.0 kN/m² (net)
- **Founding depth:** 1.0 m
- **Source:** GEOTECH-DEMO-2026-01

### Pad schedule
| Pad / Node | L (mm) | B (mm) | D (mm) | Contact | q_max (kPa) | Single-pad OK | Strap |
|------------|--------|--------|--------|---------|-------------|---------------|-------|
| P1 | 5950 | 1800 | 575 | PARTIAL_CONTACT | 104.6 | Yes | No |

---

## 4. Open Engineering Holds

| ID | Severity / Status | Message |
|----|-------------------|---------|
| staad_verification | OPEN_STAAD_PENDING | No run folder supplied. |
| code_checks | OPEN_FAIL | column N-M util 1.39 > 1.0; rafter N-M util 1.43 > 1.0 |
| connection_checks | OPEN_FAIL | knee bolt interaction 1.05 > 1.0 (10 bolts M24 gr.8.8); end plate 25 mm < req 47.4 mm; knee flange weld util 1.45 > 1.0 [CJP butt weld (IS 800 Cl 10.5.7)] — use full-pen butt weld (set weld_type=butt); ridge bolt interaction 2.21 > 1.0 |
| anchor_layout | OPEN_FAIL | embed 400 mm < req 409 mm |

---

## 5. Sign-off

| Role            | Name | Licence | Date | Status |
|-----------------|------|---------|------|--------|
| Design Engineer |      |         |      |        |
| Proof Checker   |      |         |      |        |
| Geotechnical    |      |         |      |        |

**Overall release status:** NOT FOR CONSTRUCTION

> Sheets and this envelope are **not for construction** until all critical holds are cleared and sign-off is complete.
