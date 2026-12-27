# Design Envelope – ARBITRARY_WORKSHOP_HEAVY2

**Generated:** 2026-12-25 07:37 UTC  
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
| Max pad (L×B×D mm)        | 5850×1800×625            |
| Max PEB utilization       | –           |

---

## 2. PEB Frame

- **Building:** ARBITRARY_WORKSHOP_HEAVY2
- **Location:** –
- **Geometry:** Span 22 m · 5 bays @ 8 m · Eave 9 m
- **Roof slope:** 5°
- **Column / Rafter:** ISWB600 / ISMB600
- **Design code:** IS

### Summary metrics
| Metric              | Value                |
|---------------------|----------------------|
| Frames              | 6       |
| Base shear (kN)     | 4.993     |
| Steel (primary, kg) | –       |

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
| P1 | 5850 | 1800 | 625 | PARTIAL_CONTACT | 108.0 | Yes | No |

---

## 4. Open Engineering Holds

| ID | Severity / Status | Message |
|----|-------------------|---------|
| staad_verification | OPEN_STAAD_PENDING | No run folder supplied. |
| code_checks | OPEN_STAAD_PENDING | Preliminary check on portal estimate: max util 0.93 (confirm with STAAD member forces & LTB restraint). |
| connection_checks | OPEN_STAAD_PENDING | Connection checks ran on portal estimate; confirm with STAAD forces. |
| anchor_layout | OPEN_STAAD_PENDING | Anchor layout screened on portal estimate (interaction=0.02); verify on STAAD. |

---

## 5. Sign-off

| Role            | Name | Licence | Date | Status |
|-----------------|------|---------|------|--------|
| Design Engineer |      |         |      |        |
| Proof Checker   |      |         |      |        |
| Geotechnical    |      |         |      |        |

**Overall release status:** NOT FOR CONSTRUCTION

> Sheets and this envelope are **not for construction** until all critical holds are cleared and sign-off is complete.
