# PEB sample portfolio (ILLUSTRATIVE)

> **Illustrative sample data.** Project names, locations, dimensions and loads are invented examples, not real projects.
> Weights come from a **simplified screening check** (`peb/optimize.py`), covering primary frames only (no purlins, girts,
> bracing, sheeting or connections). **Verify every design in STAAD before quoting or use.**

Regenerate: `python -m peb.samples --all`

| # | Name | Location | Span x Length (m) | Eave (m) | Crane (kN) | Wind Vb / Seismic zone | Best column / rafter | Haunch | Bay (m) | Frame steel kg | kg/m2 | Util |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Bhiwandi Warehouse | Bhiwandi, Maharashtra | 30 x 60 | 8 | nominal 10 kN hoist | 44 m/s / III | ISMB500 / BU700 | x1.5 | 7.5 | 43,191 | 23.99 | 0.986 |
| 2 | Pithampur Auto-Component Factory | Pithampur, Madhya Pradesh | 24 x 60 | 9 | 100 EOT | 39 m/s / III | ISMB500 / BU700 | x1.25 | 7.5 | 38,124 | 26.48 | 0.939 |
| 3 | Nashik Cold Storage | Nashik, Maharashtra | 20 x 45 | 8 | nominal 10 kN hoist | 39 m/s / III | ISMB500 / ISMB450 | x1.5 | 7.5 | 20,837 | 23.15 | 0.987 |
| 4 | Coimbatore Machine Workshop | Coimbatore, Tamil Nadu | 18 x 32 | 7 | 50 EOT | 39 m/s / III | ISMB500 / ISMB450 | x1.25 | 8 | 13,084 | 22.72 | 0.777 |
| 5 | Ahmedabad Auto Showroom | Ahmedabad, Gujarat | 15 x 30 | 6 | nominal 10 kN hoist | 39 m/s / III | ISMB500 / ISMB400 | x1.25 | 7.5 | 10,170 | 22.6 | 0.845 |
| 6 | Gurugram Logistics Hub | Gurugram, Haryana | 36 x 80 | 10 | nominal 10 kN hoist | 47 m/s / IV | BU900 / BU800 | x1.5 | 8 | 73,618 | 25.56 | 0.955 |
| 7 | Karnal Agro Processing Shed | Karnal, Haryana | 16 x 40 | 6 | nominal 10 kN hoist | 47 m/s / IV | ISMB500 / ISMB400 | x1.25 | 8 | 12,593 | 19.68 | 0.829 |
| 8 | Pune Indoor Sports Hall | Pune, Maharashtra | 40 x 45 | 12 | nominal 10 kN hoist | 39 m/s / III | BU900 / BU1000 | x1.5 | 7.5 | 57,496 | 31.94 | 0.955 |
| 9 | Nagpur Aircraft Maintenance Hangar | Nagpur, Maharashtra | 40 x 30 | 12 | 100 EOT | 44 m/s / II | BU1000 / BU900 | x1.5 | 6 | 48,436 | 40.36 | 0.969 |
| 10 | Raipur Grain Godown | Raipur, Chhattisgarh | 12 x 60 | 5 | nominal 10 kN hoist | 39 m/s / II | ISMB500 / ISMB350 | x1 | 7.5 | 13,774 | 19.13 | 0.589 |
| 11 | Jamshedpur Heavy Fabrication Shop | Jamshedpur, Jharkhand | 28 x 45 | 10 | 200 EOT | 39 m/s / III | BU700 / BU700 | x1.25 | 7.5 | 36,518 | 28.98 | 0.951 |
| 12 | Chennai Port-Side Warehouse | Chennai, Tamil Nadu | 32 x 60 | 9 | nominal 10 kN hoist | 50 m/s / III | BU700 / BU700 | x1.5 | 7.5 | 49,759 | 25.92 | 0.905 |
| 13 | Baddi Pharma Production Block | Baddi, Himachal Pradesh | 24 x 45 | 8 | nominal 10 kN hoist | 39 m/s / IV | ISMB500 / BU700 | x1.25 | 7.5 | 28,411 | 26.31 | 0.923 |
| 14 | Bhuj Cement Packing Plant | Bhuj, Gujarat | 26 x 52.5 | 9 | 100 EOT | 50 m/s / V | BU700 / BU700 | x1 | 7.5 | 37,710 | 27.63 | 0.86 |
| 15 | Tiruppur Textile Mill Shed | Tiruppur, Tamil Nadu | 22 x 52.5 | 6 | nominal 10 kN hoist | 39 m/s / III | ISMB500 / ISMB450 | x1.5 | 7.5 | 22,224 | 19.24 | 0.986 |

15/15 samples have a passing candidate under the simplified check.

## Portfolio blurb (reusable)

We design pre-engineered steel buildings end to end - from warehouses, factories with EOT cranes and cold stores to sports halls and hangars, spanning 12 to 40 m. Every building is analysed for dead, live, wind (IS 875), seismic (IS 1893) and crane loads, with limit-state combinations per IS 800. Our one-click optimisation compares column, rafter, haunch and frame-spacing options and shortlists the lightest efficient frame, which we then confirm in STAAD before issuing drawings. The samples above are illustrative; ask us for a quick estimate for your site.

_Sample figures are indicative primary-frame screening results, not a quotation or a certified design._
