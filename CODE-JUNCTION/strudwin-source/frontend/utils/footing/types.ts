// Shared types for the eccentric footing design engine

export type DesignCode = 'IS456' | 'ACI318'

export interface FootingInputs {
  code: DesignCode
  // Footing geometry
  footingB: number // footing width B (m) — across the short direction
  footingL: number // footing length L (m) — along the eccentricity axis
  footingH: number // footing thickness h (mm)
  // Column geometry
  colB: number // column dimension along B (mm)
  colL: number // column dimension along L (mm)
  colOffsetL: number // column centre offset from footing centre along L (mm, + = toward high-pressure side)
  colOffsetB: number // column centre offset from footing centre along B (mm)
  // Service (unfactored) loads from column — IS 875 combinations
  deadLoad: number // axial DL (kN)
  liveLoad: number // axial LL (kN)
  windLoad: number // axial wind/special load (kN), usually 0
  windMomentL: number // wind/special moment along L (kN·m)
  momentAlongL: number // service moment whose eccentricity acts along L (kN·m)
  momentAlongB: number // service moment whose eccentricity acts along B (kN·m)
  // Load factors (set by the IS 875 combination preset)
  gammaD: number
  gammaL: number
  gammaW: number
  // Soil
  sbc: number // net allowable bearing pressure (kN/m2 = kPa)
  soilDensity: number // backfill / soil unit weight (kN/m3), informational
  depthBelowGrade: number // footing founding depth (m), informational
  // Materials
  fck: number // cube (IS) / cylinder (ACI) concrete strength (MPa)
  fy: number // steel yield strength (MPa)
  cover: number // clear cover to bottom reinforcement (mm)
  barDia: number // main bar diameter (mm)
  distDia: number // distribution / secondary bar diameter (mm)
}

/** Axis-aligned rectangle in footing plan coordinates (metres).
 *  Origin at footing centre; x runs along L, y runs along B. */
export interface Rect {
  x0: number
  x1: number
  y0: number
  y1: number
}

export interface CheckResult {
  name: string
  demand: string
  capacity: string
  utilization: number // demand/capacity
  pass: boolean
  withheld?: boolean // true when the contact model cannot certify this check
  detail?: string
}

export interface ReinforcementInfo {
  direction: string
  d: number // effective depth used (mm)
  Mu: number // factored design moment (kN·m/m)
  AsReq: number // mm2/m
  AsMin: number // mm2/m
  AsProv: number // mm2/m
  barDia: number
  spacing: number // provided centre-to-centre spacing (mm)
  barsCount: number // total bars across the perpendicular width
  utilization: number
  pass: boolean
}

export interface PressureSummary {
  P: number // resultant vertical load (kN)
  eL: number // resultant eccentricity along L (m)
  eB: number // resultant eccentricity along B (m)
  regime: string
  qMax: number // kPa
  qMin: number // kPa (0 when contact is partial)
  contactArea: number // m2
  effectiveL: number // m — contact length along L
  effectiveB: number // m — contact length along B
  fullContact: boolean
  status: 'ok' | 'withheld'
  withholdReason: 'no_vertical_load' | 'resultant_at_or_beyond_edge' | 'unconverged' | undefined
  kernUtilisation: number // 6(ex/L + ey/B), <= 1 = full contact
  effectiveAreaRatio: number // contact area / gross area
  compressedCorner: string
  steps: number
  /** Pressure (kPa) at plan point (x along L, y along B, metres from footing centre). */
  qAt: (x: number, y: number) => number
}

export interface DesignResult {
  code: DesignCode
  inputs: FootingInputs
  service: PressureSummary
  factored: PressureSummary
  dL: number // effective depth for L-direction bars (mm)
  dB: number // effective depth for B-direction bars (mm)
  checks: CheckResult[]
  reinfL: ReinforcementInfo
  reinfB: ReinforcementInfo
  punchingPerimeter: number // bo (mm)
  devLengthL: number // required development length (mm)
  availableEmbedL: number // available bar extension beyond critical section (mm)
  overallPass: boolean
  notes: string[]
}

export interface AutoDesignSuggestion {
  footingB: number
  footingL: number
  footingH: number
  volume: number // m3
  result: DesignResult
  kernRequired: boolean
}
