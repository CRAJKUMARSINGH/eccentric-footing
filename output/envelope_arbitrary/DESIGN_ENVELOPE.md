# Design Envelope – ARBITRARY_WORKSHOP

**Generated:** 2026-12-25 07:35 UTC  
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
| Max pad (L×B×D mm)        | 5600×1800×525            |
| Max PEB utilization       | 0.949           |

---

## 2. PEB Frame

- **Building:** ARBITRARY_WORKSHOP
- **Location:** –
- **Geometry:** Span 22 m · 6 bays @ 7 m · Eave 9 m
- **Roof slope:** 5°
- **Column / Rafter:** ISMB550 / ISMB500
- **Design code:** IS

### Summary metrics
| Metric              | Value                |
|---------------------|----------------------|
| Frames              | 7       |
| Base shear (kN)     | 4.597     |
| Steel (primary, kg) | 23459.4       |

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
| P1 | 5600 | 1800 | 525 | PARTIAL_CONTACT | 103.4 | Yes | No |

---

## 4. Open Engineering Holds

| ID | Severity / Status | Message |
|----|-------------------|---------|
| staad_verification | OPEN_STAAD_PENDING | No run folder supplied. |
| code_checks | OPEN_FAIL | column N-M util 1.23 > 1.0; rafter N-M util 1.80 > 1.0 |
| connection_checks | OPEN_FAIL | end plate 25 mm < req 51.3 mm; knee flange weld util 1.68 > 1.0 [CJP butt weld (IS 800 Cl 10.5.7)] — use full-pen butt weld (set weld_type=butt); ridge bolt interaction 2.12 > 1.0 |
| anchor_layout | OPEN_STAAD_PENDING | Anchor layout screened on portal estimate (interaction=0.04); verify on STAAD. |

---

## 5. Sign-off

| Role            | Name | Licence | Date | Status |
|-----------------|------|---------|------|--------|
| Design Engineer |      |         |      |        |
| Proof Checker   |      |         |      |        |
| Geotechnical    |      |         |      |        |

**Overall release status:** NOT FOR CONSTRUCTION

> Sheets and this envelope are **not for construction** until all critical holds are cleared and sign-off is complete.
