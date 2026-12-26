# Design Envelope – {{ project_name }}

**Generated:** {{ timestamp }}
**Engines:** PEB portal-frame + Eccentric Footing
**Status:** {{ overall_status }}

---

## 1. Executive Summary

| Item                      | Value                    |
|---------------------------|--------------------------|
| PEB issue status          | {{ peb_issue_status }}   |
| Footings all OK           | {{ footings_ok }}        |
| Open holds (count)        | {{ n_open_holds }}       |
| Strap beams required      | {{ straps_required }}    |
| Max pad (L×B×D mm)        | {{ max_pad }}            |
| Max PEB utilization       | {{ max_util }}           |

---

## 2. PEB Frame

- **Building:** {{ peb_name }}
- **Location:** {{ location }}
- **Geometry:** Span {{ span }} m · {{ n_bays }} bays @ {{ bay_spacing }} m · Eave {{ eave_height }} m
- **Roof slope:** {{ roof_slope }}°
- **Column / Rafter:** {{ column }} / {{ rafter }}
- **Design code:** {{ design_code }}

### Summary metrics
| Metric              | Value                |
|---------------------|----------------------|
| Frames              | {{ n_frames }}       |
| Base shear (kN)     | {{ base_shear }}     |
| Steel (primary, kg) | {{ steel_kg }}       |

### Maximum support reactions (from PEB summary / estimate)
| Node / Support | N (kN) | Mx (kN·m) | My (kN·m) |
|----------------|--------|-----------|-----------|
{{ reaction_rows }}

---

## 3. Foundation (Eccentric Footings)

- **SBC:** {{ sbc }} kN/m² ({{ sbc_basis }})
- **Founding depth:** {{ founding_depth }} m
- **Source:** {{ geotech_ref }}

### Pad schedule
| Pad / Node | L (mm) | B (mm) | D (mm) | Contact | q_max (kPa) | Single-pad OK | Strap |
|------------|--------|--------|--------|---------|-------------|---------------|-------|
{{ pad_rows }}

---

## 4. Open Engineering Holds

| ID | Severity / Status | Message |
|----|-------------------|---------|
{{ hold_rows }}

---

## 5. Sign-off

| Role            | Name | Licence | Date | Status |
|-----------------|------|---------|------|--------|
| Design Engineer |      |         |      |        |
| Proof Checker   |      |         |      |        |
| Geotechnical    |      |         |      |        |

**Overall release status:** {{ release_status }}

> Sheets and this envelope are **not for construction** until all critical holds are cleared and sign-off is complete.
