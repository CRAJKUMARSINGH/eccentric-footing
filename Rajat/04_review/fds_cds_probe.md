# RAJATD.fds / .cds Binary Probe Report

Generated: 2026-12-17 23:17  
Source: `scripts/probe_fds_cds.py`  
Files: `RAJAT VILLA/RAJATD.fds` (26364 B), `RAJATD.cds` (85504 B)

## Finding summary (R-SRC-002)

### FDS

- Size: 26364 bytes
- Printable string runs (≥5 chars): 102
- 4-byte LE floats in [0.05, 5000] range: 603
- Known schedule value matches: 10 field(s)

#### Strings (first 20)

```
  000008: 'CIndvFootInfoData'
  00001F: 'CColumnIndex'
  000049: 'CColumnElement'
  000065: 'CElement'
  00007B: 'CRCCMaterial'
  0000B7: 'CRectangularSolidSection'
  0000D4: 'CSec1'
  000100: '?,U):'
  000162: 'CNodePt'
  0001BA: 'A33S@'
  0001C7: 'CPlaneFrameAddress'
  00029D: 'A33S@'
  0002DE: 'CSingleColDesignData'
  000318: '^.:@~o'
  00049E: 'gF@9b'
  0004E4: "8'@ff6@"
  000601: '@d]5A'
  00065B: '@pwZ@'
  000666: "'@ef6@"
  000689: 'Sec8q='
```

#### Float candidates (first 20)

| Offset | Value |
|---|---|
| 0x00001C | 128.0469 |
| 0x000078 | 128.0469 |
| 0x0000A0 | -2.0 |
| 0x0000A4 | 2.0 |
| 0x0000B4 | 128.0938 |
| 0x0001B0 | 0.5 |
| 0x0001C4 | 128.0703 |
| 0x00022C | 0.5 |
| 0x000298 | -0.2415 |
| 0x0002B8 | -0.2415 |
| 0x0002F4 | 391.538 |
| 0x0002FC | 3.2719 |
| 0x000300 | 5.9507 |
| 0x000304 | 2.7006 |
| 0x000308 | -1.9915 |
| 0x000310 | 71.2799 |
| 0x000318 | 2.9091 |
| 0x00031C | 1.8393 |
| 0x000320 | 0.8346 |
| 0x000324 | -1.3623 |

#### Known schedule value hits

| Field | Value | Offsets |
|---|---|---|
| P1_FG1_FG3 | 694.227 | [19005, 20641] |
| P1_FG4_FG5 | 1250.567 | [21372, 22103] |
| P1_FG6 | 1283.881 | [22834, 23565] |
| P1_FG9 | 1079.369 | [25027] |
| P1_FG8_FG10 | 409.442 | [24296, 25758] |
| WMy_FG9 | 35.684 | [25031] |
| WMy_FG6 | 36.533 | [22842, 23573] |
| SBC | 250.0 | [18792, 19079, 19742, 19984, 20473, 20715, 21204, 21446, 21935, 22177, 22666, 22908, 23397, 23639, 24128, 24370, 24859, 25101, 25590, 25832, 26142] |
| Df | 0.75 | [19790] |
| col_dim_230 | 0.23 | [229, 14784] |

### CDS

- Size: 85504 bytes
- Printable string runs (≥5 chars): 363
- 4-byte LE floats in [0.05, 5000] range: 1415
- Known schedule value matches: 6 field(s)

#### Strings (first 20)

```
  000008: 'CLoadCombination'
  000020: '1.50 DL + 1.50 LL'
  00003F: 'CLoadCaseInfo'
  00006C: 'CRectangularSolidSection'
  000089: 'CSec1'
  0000B5: '?,U):'
  0000C9: 'B230x450'
  00010C: 'C230x450'
  00017A: '?vGl5'
  00018E: 'CSec5'
  0001CE: 'CSec6'
  00024D: 'Sec8q='
  0002CB: 'Sec10'
  0002DF: '>ff&?\\'
  000354: 'CRCCMaterial'
  000390: 'CRCCSteelMaterial'
  0003A4: 'Fe415'
  0003D1: 'CColGroup'
  0003F9: 'CColumnIndex'
  000423: 'CColumnElement'
```

#### Float candidates (first 20)

| Offset | Value |
|---|---|
| 0x00003C | 128.0508 |
| 0x00004C | 520.0001 |
| 0x000050 | -2.0 |
| 0x000114 | 0.1035 |
| 0x000120 | 0.23 |
| 0x000124 | 0.45 |
| 0x000134 | 1.0 |
| 0x000138 | 1.0 |
| 0x000188 | 512.0859 |
| 0x0001C8 | 512.1016 |
| 0x000208 | 513.0234 |
| 0x000284 | 256.0469 |
| 0x000290 | 0.18 |
| 0x00029C | 0.3 |
| 0x0002A0 | 0.6 |
| 0x0002B0 | 1.0 |
| 0x0002B4 | 1.0 |
| 0x0002D0 | 0.195 |
| 0x0002DC | 0.3 |
| 0x0002E0 | 0.65 |

#### Known schedule value hits

| Field | Value | Offsets |
|---|---|---|
| P1_FG1_FG3 | 694.227 | [77421, 80819] |
| P1_FG4_FG5 | 1250.567 | [75538, 82470] |
| P1_FG6 | 1283.881 | [73659, 84318] |
| P1_FG9 | 1079.369 | [70237, 81611] |
| P1_FG8_FG10 | 409.442 | [21097, 72080] |
| col_dim_230 | 0.23 | [154, 221, 288, 415, 479, 7561, 8677, 9665, 10265, 11029, 24949, 25937, 26537, 27301, 37228, 40968, 41956, 42556, 43320, 56999, 57987, 58587, 59351, 60155, 60451, 69422, 70322, 70635, 72402, 77506, 80904] |

## Interpretation

If no known values match: the design cache likely stores data in a vendor-specific
record format (fixed-width binary structs, possibly with a header record count,
record length prefix, or XOR encoding). The HTML report
(`DETAILED FOOTING DESIGN.html`) remains the sole readable design record.

If hits exist at consistent offsets: the struct layout can be partially reverse-
engineered by triangulating multiple known values and reading the surrounding
bytes as candidate fields (integer counts, section dimensions, bar areas).

## R-SRC-002 disposition

See hit counts above. If zero hits in both files:

**Recommended action:** formally de-scope `RAJATD.fds/.cds` decode from the
RAJT1 sign-off checklist. Cite `DETAILED FOOTING DESIGN.html` (cp1252) and
`RAJATFDR.html` as the sole design record. Record the binary files as
vendor-proprietary and preserve them read-only for any future vendor decode.

If hits exist: escalate to full struct reverse-engineering before sign-off.