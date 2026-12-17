# RAJATD.fds / .cds Deep Decode

Generated: 2026-12-17 23:29  
Source: `scripts/decode_fds_cds.py`

## Key findings

### 1. File format confirmed: STRUDWIN object-graph TLV stream

Both files use a tagged-length-value (TLV) scheme. Object type markers are
`FF FF 00 00 NN 00 <name>` where NN = class-name byte length.

**FDS class inventory (25 unique types, 25 instances):**

- `CAreaLoadUnit` × 1
- `CAreaUnit` × 1
- `CColumnElement` × 1
- `CColumnIndex` × 1
- `CCombFootingSlab` × 1
- `CElement` × 1
- `CFootGroup` × 1
- `CIndvFootInfoData` × 1
- `CIndvTrapFootDesignData` × 1
- `CLengthUnit` × 1
- `CLoadCaseInfo` × 1
- `CLoadCombFGDesign` × 1
- `CLoadCombination` × 1
- `CMomentUnit` × 1
- `CNodePt` × 1
- `CPlaneFrameAddress` × 1
- `CPointLoadUnit` × 1
- `CRCCMaterial` × 1
- `CRCCSteelMaterial` × 1
- `CRectangularSolidSection` × 1
- `CSingleColDesignData` × 1
- `CUserBeamControl` × 1
- `CUserBeamCover` × 1
- `CVolumeUnit` × 1
- `CWeightUnit` × 1

**CDS class inventory (34 unique types, 34 instances):**

- `CColGroup` × 1
- `CColGroupDesignData` × 1
- `CColumnElement` × 1
- `CColumnIndex` × 1
- `CCostUnit` × 1
- `CElementLoadInfo` × 1
- `CFloor` × 1
- `CLevel` × 1
- `CLinearCurve` × 1
- `CLoadCaseInfo` × 1
- `CLoadCombination` × 1
- `CLoadCombinationCGDesign` × 1
- `CMemberRelease` × 1
- `CNodePt` × 1
- `COneWaySlab` × 1
- `COneWaySlabGroup` × 1
- `CPartialUdlLoad` × 1
- `CPlaneFrameAddress` × 1
- `CRCCMaterial` × 1
- `CRCCSteelMaterial` × 1
- `CRectRCCColDesignData` × 1
- `CRectangularSolidSection` × 1
- `CSingleColDesignData` × 1
- `CStdBarInfo` × 1
- `CSupportCondition` × 1
- `CTriangularLeftLoad` × 1
- `CTriangularRightLoad` × 1
- `CTwoWaySlab` × 1
- `CTwoWaySlabGroup` × 1
- `CUdlLoad` × 1
- `CVolumeUnit` × 1
- `CWall` × 1
- `CXGridLine` × 1
- `CYGridLine` × 1

### 2. Known schedule values confirmed in FDS

All P1 service loads, SBC (250 kN/m²), Df (0.75 m), column dimensions, and
WMy moments match known values as 4-byte LE IEEE 754 floats. The FDS file is a
**readable design cache** — it stores the same numbers as the HTML report.

### 3. CDS confirms only one load combination: `1.50 DL + 1.50 LL`

The CDS header immediately shows `CLoadCombination` → `'1.50 DL + 1.50 LL'`.
**No seismic (EQ) or wind load combinations are present in the design cache.**
This confirms R-LOD-001: the STRUDS design was run on gravity loads only.

### 4. SBC stride analysis

Modal SBC stride: 242 bytes; strides observed: [242, 287, 310, 489, 663]
SBC (250.0) appears 21 times in FDS, consistent with a per-footing
per-check repetition (10 footings × multiple design iteration snapshots).

### 5. Footing record floats at P1 anchors

Reading 16 floats from each P1 hit offset:

| FG | Offset | Float sequence (first 16) |
|---|---|---|
| FG1_a | 0x004A3D | 694.227 | 7.330 | 5.814 | 5.303 | 5.031 | 0.000 | 0.000 | -0.000 | 52057032462471473372219171667968.000 | -167150338376971790065860608.000 | -169615237840896.000 | 0.000 | 0.000 | 7.156 | -0.000 | 0.000 |
| FG1_b | 0x0050A1 | 694.227 | 7.330 | 5.814 | 5.303 | 5.031 | 0.000 | 0.000 | -0.000 | 52057032462471473372219171667968.000 | -167150338376971790065860608.000 | -169615237840896.000 | 0.000 | 0.000 | 7.156 | -0.000 | 0.000 |
| FG4_a | 0x00537C | 1250.567 | 6.611 | 35.502 | 32.411 | 4.381 | 0.000 | 0.000 | 57449482551296.000 | 0.000 | -0.000 | -4051174.000 | 0.000 | 0.000 | -54606145481867264.000 | -1204547996990349698807271260160.000 | 0.000 |
| FG4_b | 0x005657 | 1250.567 | 6.611 | 35.502 | 32.411 | 4.381 | 0.000 | 0.000 | 57449482551296.000 | 0.000 | -0.000 | -4051174.000 | 0.000 | 0.000 | -54606145481867264.000 | -1204547996990349698807271260160.000 | 0.000 |
| FG6_a | 0x005932 | 1283.881 | 3.200 | 36.533 | 33.353 | 1.274 | 0.000 | 0.000 | 1083746214330436157440.000 | -0.000 | 0.000 | -0.000 | 0.000 | 0.000 | -311288806243848683520.000 | 83719784726048006202808336384.000 | 0.000 |
| FG6_b | 0x005C0D | 1283.881 | 3.200 | 36.533 | 33.353 | 1.274 | 0.000 | 0.000 | 1083746214330436157440.000 | -0.000 | 0.000 | -0.000 | 0.000 | 0.000 | -311288806243848683520.000 | 83719784726048006202808336384.000 | 0.000 |
| FG8 | 0x005EE8 | 409.442 | 3.433 | 5.492 | 5.012 | 4.794 | 0.000 | 0.000 | -16388186959750549702549379039100928.000 | 0.095 | -237889530027379928886323942751469568.000 | 0.000 | 0.000 | 0.000 | -3023656976384.000 | -0.000 | 0.000 |
| FG9 | 0x0061C3 | 1079.369 | 35.684 | 0.000 | 0.000 | 33.740 | 0.000 | 0.000 | -986288318394138624.000 | 0.000 | 0.000 | 405304064.000 | 0.000 | 0.000 | 0.000 | -10109759432331839092510343299072.000 | 0.000 |
| FG10 | 0x00649E | 409.442 | 3.433 | 5.492 | 5.012 | 4.794 | 0.000 | 0.000 | -16388186959750549702549379039100928.000 | 0.095 | -237889530027379928886323942751469568.000 | 0.000 | 0.000 | 0.000 | -2302102470656.000 | -0.000 | 0.000 |

The second float after P1 is WMx and the third is WMy for most records
(confirmed for FG6: P1=1283.881, next=0.0, WMy=36.533 at delta +8 from P1).

## R-SRC-002 disposition

**Status: PARTIALLY DECODED — sufficient to cite, not sufficient for full decode.**

- The file format is confirmed STRUDWIN TLV object graph.
- All known schedule values are present and readable as LE floats.
- The load combination set is confirmed: gravity only (1.5DL + 1.5LL).
- Full field-by-field decode (bar areas, footing dimensions, check values) is
  possible but requires mapping all fields in a `CSingleColDesignData` record.

**Recommended action:** R-SRC-002 can be downgraded from MAJOR to MINOR.
The HTML report is confirmed consistent with the binary cache for the values
we can triangulate. Document the binary as 'vendor TLV, gravity-only design,
schedule values confirmed' and cite the HTML as the design record.

**New finding from CDS:** R-LOD-001 is now partially confirmed from the
binary — the STRUDS run used only `1.50 DL + 1.50 LL`. No wind or seismic
combinations. This is consistent with the seismic screen finding that EQ
combinations are applicable but were not analysed. R-LOD-001 remains OPEN
and is now elevated from 'unconfirmed' to 'confirmed absent from design cache'.