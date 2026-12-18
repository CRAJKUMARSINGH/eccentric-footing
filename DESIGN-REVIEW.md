# DESIGN-REVIEW — UI design-system compliance: **BASELINED**

Source of truth: `DESIGN.md` (18 colours, 2px corner token)  
Scanned 12 surface(s); **73 violation(s)**.
Baseline `design_baseline.json`: 73 known, **0 new**, 0 cleared since capture.

| Code | Meaning |
|------|---------|
| D01 | off-palette colour |
| D02 | legacy palette colour |
| D03 | rounded corner beyond token |
| D04 | box-shadow |
| D05 | gradient |
| D06 | non-monospace typeface |

- OK — `index.html`
- **5** in `components.html`:
  - L14 D01: off-palette colour #9a5b12 — not in DESIGN.md
  - L14 D01: off-palette colour #fbe9cf — not in DESIGN.md
  - L15 D01: off-palette colour #a5322a — not in DESIGN.md
  - L15 D01: off-palette colour #f7ddd9 — not in DESIGN.md
  - L33 D01: off-palette colour #d14a10 — not in DESIGN.md
- **6** in `new_project.html`:
  - L50 D01: off-palette colour #d14a10 — not in DESIGN.md
  - L171 D01: off-palette colour #cae2d6 — not in DESIGN.md
  - L171 D01: off-palette colour #21624f — not in DESIGN.md
  - L173 D01: off-palette colour #163a33 — not in DESIGN.md
  - L177 D01: off-palette colour #163a33 — not in DESIGN.md
  - L178 D01: off-palette colour #163a33 — not in DESIGN.md
- **9** in `pdf_drafting.html`:
  - L48 D01: off-palette colour #d14a10 — not in DESIGN.md
  - L157 D01: off-palette colour #00718b — not in DESIGN.md
  - L160 D01: off-palette colour #13824f — not in DESIGN.md
  - L160 D01: off-palette colour #852798 — not in DESIGN.md
  - L160 D01: off-palette colour #00718b — not in DESIGN.md
  - L165 D01: off-palette colour #bf3325 — not in DESIGN.md
  - L166 D01: off-palette colour #bf3325 — not in DESIGN.md
  - L167 D01: off-palette colour #8a2419 — not in DESIGN.md
  - L180 D01: off-palette colour #cc6400 — not in DESIGN.md
- **1** in `deploy_pack.html`:
  - L56 D01: off-palette colour #d14a10 — not in DESIGN.md
- **6** in `footing_calculator.html`:
  - L14 D01: off-palette colour #9a5b12 — not in DESIGN.md
  - L14 D01: off-palette colour #fbe9cf — not in DESIGN.md
  - L16 D01: off-palette colour #5a93a8 — not in DESIGN.md
  - L73 D02: legacy colour #bf4b2a (old orange (rajat theme))
  - L458 D02: legacy colour #bf4b2a (old orange (rajat theme))
  - L460 D02: legacy colour #bf4b2a (old orange (rajat theme))
- **10** in `structcalc_landing.html`:
  - L100 D01: off-palette colour #d14a10 — not in DESIGN.md
  - L182 D02: legacy colour #98420b (old dark-orange)
  - L268 D01: off-palette colour #22463e — not in DESIGN.md
  - L275 D01: off-palette colour #92a89a — not in DESIGN.md
  - L286 D01: off-palette colour #a26724 — not in DESIGN.md
  - L286 D01: off-palette colour #20574a — not in DESIGN.md
  - L288 D01: off-palette colour #173a31 — not in DESIGN.md
  - L472 D01: off-palette colour #996600 — not in DESIGN.md
  - L478 D01: off-palette colour #cc0000 — not in DESIGN.md
  - L479 D01: off-palette colour #996600 — not in DESIGN.md
- **4** in `site/index.html`:
  - L67 D01: off-palette colour #add — not in DESIGN.md
  - L68 D01: off-palette colour #add — not in DESIGN.md
  - L68 D01: off-palette colour #d14a10 — not in DESIGN.md
  - L61 D04: box-shadow 0 0 0 1px var(--link) — elevation is a 1px rule only
- **1** in `site/landing.html`:
  - L27 D01: off-palette colour #d14a10 — not in DESIGN.md
- **1** in `src/style.css`:
  - L38 D04: box-shadow 0 0 0 1px var(--link) — elevation is a 1px rule only
- **26** in `RAJAT VILLA/LIFT DESIGN/RAJAT_VILLA_LIFT_SKETCH.html`:
  - L27 D01: off-palette colour #eef2f6 — not in DESIGN.md
  - L28 D01: off-palette colour #122a3a — not in DESIGN.md
  - L29 D01: off-palette colour #f4f8f9 — not in DESIGN.md
  - L29 D01: off-palette colour #0f766e — not in DESIGN.md
  - L30 D01: off-palette colour #a5322a — not in DESIGN.md
  - L31 D01: off-palette colour #a5322a — not in DESIGN.md
  - L32 D01: off-palette colour #122a3a — not in DESIGN.md
  - L33 D01: off-palette colour #546b79 — not in DESIGN.md
  - L34 D01: off-palette colour #0f766e — not in DESIGN.md
  - L35 D01: off-palette colour #122a3a — not in DESIGN.md
  - L39 D01: off-palette colour #eef2f6 — not in DESIGN.md
  - L40 D01: off-palette colour #d9f0ec — not in DESIGN.md
  - L40 D01: off-palette colour #122a3a — not in DESIGN.md
  - L41 D01: off-palette colour #d9f0ec — not in DESIGN.md
  - L41 D01: off-palette colour #122a3a — not in DESIGN.md
  - L42 D01: off-palette colour #cfdde4 — not in DESIGN.md
  - L42 D01: off-palette colour #122a3a — not in DESIGN.md
  - L43 D01: off-palette colour #a5322a — not in DESIGN.md
  - L44 D01: off-palette colour #546b79 — not in DESIGN.md
  - L44 D01: off-palette colour #546b79 — not in DESIGN.md
  - L44 D01: off-palette colour #546b79 — not in DESIGN.md
  - L44 D01: off-palette colour #546b79 — not in DESIGN.md
  - L45 D01: off-palette colour #122a3a — not in DESIGN.md
  - L46 D01: off-palette colour #0f766e — not in DESIGN.md
  - L47 D01: off-palette colour #122a3a — not in DESIGN.md
  - L48 D01: off-palette colour #a5322a — not in DESIGN.md
- **4** in `struds-design-automation/src/struds/web/static/index.html`:
  - L14 D02: legacy colour #b45309 (old amber)
  - L14 D01: off-palette colour #b91c1c — not in DESIGN.md
  - L46 D01: off-palette colour #d14a10 — not in DESIGN.md
  - L63 D01: off-palette colour #d14a10 — not in DESIGN.md
