// Combined (two-column) rectangular footing — IS 456:2000, SI units.
//
// Rigid footing on a linear pressure field: the two column loads (plus their
// moments) are combined into a single resultant; the trapezoidal/triangular
// pressure along the length comes from the shared contact solver. Longitudinal
// shear and moment diagrams include the column point loads; transverse design
// treats each column's cantilever across the width.

import type { CheckResult, PressureSummary, ReinforcementInfo } from './types'
import { buildPressure } from './pressure'
import type { PressureModel } from './pressure'
import { designISFlexure, devLengthIS, k4Punch, ruLimit, tauC_IS } from './is456'
import { pickSpacing, sectionDemands, toSummary, effectiveDepths } from './design'
import type { DepthSet } from './design'

export interface CombinedInputs {
  footingB: number // m
  footingL: number // m
  footingH: number // mm
  // Column 1 (left)
  col1L: number // mm along the footing length
  col1B: number // mm across the width
  col1X: number // mm, column-1 centre from the LEFT edge of the footing
  p1Dead: number // kN
  p1Live: number // kN
  m1: number // kN·m service moment (eccentricity along the length)
  // Column 2 (right)
  col2L: number
  col2B: number
  col2X: number // mm from the LEFT edge
  p2Dead: number
  p2Live: number
  m2: number
  // Factors (IS 875 combos)
  gammaD: number
  gammaL: number
  // Soil
  sbc: number
  soilDensity: number
  depthBelowGrade: number
  // Materials
  fck: number
  fy: number
  cover: number
  barDia: number
}

export interface DiagramPoint {
  x: number // m from left edge
  w: number // soil line load (kN/m)
  V: number // shear (kN)
  M: number // bending moment (kN·m)
}

export interface CombinedResult {
  inputs: CombinedInputs
  service: PressureSummary
  factored: PressureSummary
  resultantFromLeft: number // m (service)
  checks: CheckResult[]
  reinf: ReinforcementInfo[]
  diagram: DiagramPoint[]
  peakHogging: { x: number; M: number }
  peakSagging: { x: number; M: number }
  overallPass: boolean
  notes: string[]
}

/** Longitudinal shear/moment diagram for the factored loading.
 *  Single-pass trapezoidal integration; M is continuous, V jumps at each
 *  column point load (just-left / just-right handled explicitly). */
function diagramFine(model: PressureModel, L: number, B: number, cols: Array<{ x: number; Pu: number }>, n = 400) {
  const xs: number[] = []
  for (let i = 0; i <= n; i++) xs.push((i * L) / n)
  const wAt = (x: number) => model.qAt(x - L / 2, 0) * B
  const loadsLeftOf = (x: number) => {
    let s = 0
    for (const c of cols) if (c.x < x - 1e-9) s += c.Pu
    return s
  }
  const loadsAt = (x: number) => {
    let s = 0
    for (const c of cols) if (Math.abs(c.x - x) <= 1e-9) s += c.Pu
    return s
  }
  const pts: DiagramPoint[] = []
  let M = 0
  let pressAcc = 0
  let vPrevPlus = 0
  let peakHogging = { x: 0, M: 0 }
  let peakSagging = { x: 0, M: 0 }
  for (let i = 0; i < xs.length; i++) {
    const x = xs[i] as number
    if (i > 0) {
      const xp = xs[i - 1] as number
      const dxx = x - xp
      pressAcc += ((wAt(xp) + wAt(x)) / 2) * dxx
    }
    const vMinus = pressAcc - loadsLeftOf(x)
    const vPlus = vMinus - loadsAt(x)
    if (i > 0) {
      const xp = xs[i - 1] as number
      M += ((vPrevPlus + vMinus) / 2) * (x - xp)
    }
    pts.push({ x, w: wAt(x), V: vMinus, M })
    if (M < peakHogging.M) peakHogging = { x, M }
    if (M > peakSagging.M) peakSagging = { x, M }
    vPrevPlus = vPlus
  }
  return { pts, peakHogging, peakSagging }
}

export function runCombined(inputs: CombinedInputs): CombinedResult {
  const L = inputs.footingL
  const B = inputs.footingB
  const notes: string[] = []
  const checks: CheckResult[] = []
  const depths: DepthSet = {
    dL: inputs.footingH - inputs.cover - inputs.barDia / 2,
    dB: inputs.footingH - inputs.cover - inputs.barDia - inputs.barDia / 2,
  }

  const P1s = inputs.p1Dead + inputs.p1Live
  const P2s = inputs.p2Dead + inputs.p2Live
  const Ps = P1s + P2s
  const Pu1 = inputs.gammaD * inputs.p1Dead + inputs.gammaL * inputs.p1Live
  const Pu2 = inputs.gammaD * inputs.p2Dead + inputs.gammaL * inputs.p2Live
  const Pu = Pu1 + Pu2
  const amp = Ps > 0 ? Pu / Ps : 1

  // Resultant from the left edge (moments shift it toward the right end).
  const xRs = Ps > 0 ? (P1s * (inputs.col1X / 1000) + P2s * (inputs.col2X / 1000) + inputs.m1 + inputs.m2) / Ps : L / 2
  const eCs = xRs - L / 2
  const xRu = Pu > 0 ? (Pu1 * (inputs.col1X / 1000) + Pu2 * (inputs.col2X / 1000) + amp * (inputs.m1 + inputs.m2)) / Pu : L / 2
  const eCu = xRu - L / 2

  const service = buildPressure(Ps, eCs, 0, L, B)
  const factored = buildPressure(Pu, eCu, 0, L, B)

  const x1 = inputs.col1X / 1000
  const x2 = inputs.col2X / 1000
  const { pts, peakHogging, peakSagging } = diagramFine(factored, L, B, [
    { x: x1, Pu: Pu1 },
    { x: x2, Pu: Pu2 },
  ])

  // ---- Bearing ----
  if (service.evidence.status === 'withheld') {
    checks.push({ name: 'Bearing pressure (service)', demand: '—', capacity: `${inputs.sbc} kPa`, utilization: 0, pass: false, withheld: true, detail: 'Contact model withheld.' })
  } else {
    const u = service.qMax / inputs.sbc
    checks.push({
      name: 'Bearing pressure (service)',
      demand: `${service.qMax.toFixed(1)} kPa`,
      capacity: `${inputs.sbc} kPa`,
      utilization: u,
      pass: u <= 1,
      detail: `${service.regime}; resultant at ${xRs.toFixed(2)} m from left edge (L/2 = ${(L / 2).toFixed(2)} m)`,
    })
  }

  // ---- Longitudinal flexure, bottom (sagging) ----
  const dL = depths.dL
  const minAs = 0.0012 * 1000 * inputs.footingH
  const flexBot = designISFlexure(Math.max(peakSagging.M, 0) / B, dL, inputs.fck, inputs.fy)
  const asBot = Math.max(flexBot.as, minAs)
  const spBot = pickSpacing(asBot, inputs.barDia, Math.min(3 * dL, 300))
  const reinfBot: ReinforcementInfo = {
    direction: 'Longitudinal bottom (sagging)',
    d: dL,
    Mu: Math.max(peakSagging.M, 0) / B,
    AsReq: asBot,
    AsMin: minAs,
    AsProv: spBot.asProv,
    barDia: inputs.barDia,
    spacing: spBot.spacing,
    barsCount: Math.max(Math.floor((B * 1000) / spBot.spacing) + 1, 2),
    utilization: asBot / spBot.asProv,
    pass: asBot <= spBot.asProv && !flexBot.overReinforced,
  }
  checks.push({
    name: 'Flexure — longitudinal bottom',
    demand: `Mu = ${(Math.max(peakSagging.M, 0) / B).toFixed(1)} kN·m/m at x = ${peakSagging.x.toFixed(2)} m`,
    capacity: `As,prov = ${spBot.asProv.toFixed(0)} mm²/m`,
    utilization: reinfBot.utilization,
    pass: reinfBot.pass,
    detail: flexBot.overReinforced ? 'Over-reinforced — increase depth.' : `Ru limit ${ruLimit(inputs.fck, inputs.fy).toFixed(2)} MPa`,
  })

  // ---- Longitudinal flexure, top (hogging between columns) ----
  const flexTop = designISFlexure(Math.abs(Math.min(peakHogging.M, 0)) / B, dL, inputs.fck, inputs.fy)
  const asTop = Math.max(flexTop.as, minAs)
  const spTop = pickSpacing(asTop, inputs.barDia, Math.min(3 * dL, 300))
  const reinfTop: ReinforcementInfo = {
    direction: 'Longitudinal top (hogging)',
    d: dL,
    Mu: Math.abs(Math.min(peakHogging.M, 0)) / B,
    AsReq: asTop,
    AsMin: minAs,
    AsProv: spTop.asProv,
    barDia: inputs.barDia,
    spacing: spTop.spacing,
    barsCount: Math.max(Math.floor((B * 1000) / spTop.spacing) + 1, 2),
    utilization: asTop / spTop.asProv,
    pass: asTop <= spTop.asProv && !flexTop.overReinforced,
  }
  checks.push({
    name: 'Flexure — longitudinal top',
    demand: `Mu = ${(Math.abs(Math.min(peakHogging.M, 0)) / B).toFixed(1)} kN·m/m at x = ${peakHogging.x.toFixed(2)} m`,
    capacity: `As,prov = ${spTop.asProv.toFixed(0)} mm²/m`,
    utilization: reinfTop.utilization,
    pass: reinfTop.pass,
    detail: 'Top steel between the columns over the zero-shear region',
  })

  // ---- Longitudinal one-way shear: |V| at d from each column face ----
  const vCrit = (colX: number, colLen: number) => {
    const faces = [colX - colLen / 2000, colX + colLen / 2000]
    let worst = 0
    for (const f of faces) {
      for (const s of [f - dL / 1000, f + dL / 1000]) {
        // Shear just inside the footing, at distance d from the face.
        const section = Math.min(Math.max(s, 0), L)
        const idx = pts.findIndex((p) => p.x >= section - 1e-9)
        const p = pts[idx ?? 0]
        if (p) worst = Math.max(worst, Math.abs(p.V))
      }
    }
    return worst
  }
  const vLong = Math.max(vCrit(x1, inputs.col1L), vCrit(x2, inputs.col2L))
  const ptLong = (100 * spBot.asProv) / (1000 * dL)
  const tcLong = tauC_IS(inputs.fck, ptLong)
  const tvLong = (vLong * 1000) / (B * 1000 * dL)
  checks.push({
    name: 'One-way shear — longitudinal',
    demand: `Vu = ${vLong.toFixed(1)} kN/m (τv = ${tvLong.toFixed(3)} MPa)`,
    capacity: `τc = ${tcLong.toFixed(3)} MPa`,
    utilization: tvLong / tcLong,
    pass: tvLong <= tcLong,
    detail: `Sections at d = ${dL} mm from column faces; Pt = ${ptLong.toFixed(3)}%`,
  })

  // ---- Transverse design under each column (cantilever across B) ----
  const transverse = (colXm: number, colBmm: number, colLmm: number, label: string): { reinf: ReinforcementInfo; check: CheckResult; shear: CheckResult } => {
    // Average factored pressure over the column footprint.
    let qSum = 0
    const ns = 5
    for (let i = 0; i < ns; i++) {
      for (let j = 0; j < ns; j++) {
        qSum += factored.qAt(colXm - colLmm / 2000 + (colLmm / 1000 * (i + 0.5)) / ns, -B / 2 + (B * (j + 0.5)) / ns)
      }
    }
    const qAvg = qSum / (ns * ns)
    const c = (B - colBmm / 1000) / 2 // transverse cantilever each side (columns centred across B)
    const muT = (qAvg * c * c) / 2 // kN·m/m
    const flexT = designISFlexure(muT, depths.dB, inputs.fck, inputs.fy)
    const asT = Math.max(flexT.as, minAs)
    const spT = pickSpacing(asT, inputs.barDia, Math.min(3 * depths.dB, 300))
    const reinf: ReinforcementInfo = {
      direction: `Transverse bottom — ${label}`,
      d: depths.dB,
      Mu: muT,
      AsReq: asT,
      AsMin: minAs,
      AsProv: spT.asProv,
      barDia: inputs.barDia,
      spacing: spT.spacing,
      barsCount: Math.max(Math.floor((L * 1000) / spT.spacing) + 1, 2),
      utilization: asT / spT.asProv,
      pass: asT <= spT.asProv && !flexT.overReinforced,
    }
    const check: CheckResult = {
      name: `Flexure — transverse (${label})`,
      demand: `Mu = ${muT.toFixed(1)} kN·m/m (q_avg = ${qAvg.toFixed(1)} kPa, cantilever ${c.toFixed(2)} m)`,
      capacity: `As,prov = ${spT.asProv.toFixed(0)} mm²/m`,
      utilization: reinf.utilization,
      pass: reinf.pass,
      detail: `Average pressure over the ${label} footprint; bars across B`,
    }
    // Transverse one-way shear at d from the column face.
    const vuT = qAvg * Math.max(c - depths.dB / 1000, 0)
    const tvT = (vuT * 1000) / (1000 * depths.dB)
    const tcT = tauC_IS(inputs.fck, (100 * spT.asProv) / (1000 * depths.dB))
    const shear: CheckResult = {
      name: `One-way shear — transverse (${label})`,
      demand: `Vu = ${vuT.toFixed(1)} kN/m (τv = ${tvT.toFixed(3)} MPa)`,
      capacity: `τc = ${tcT.toFixed(3)} MPa`,
      utilization: tvT / tcT,
      pass: tvT <= tcT,
      detail: `Critical at d = ${depths.dB} mm from the column face across B`,
    }
    return { reinf, check, shear }
  }

  const t1 = transverse(x1, inputs.col1B, inputs.col1L, 'column 1')
  const t2 = transverse(x2, inputs.col2B, inputs.col2L, 'column 2')
  checks.push(t1.check, t1.shear, t2.check, t2.shear)

  // ---- Punching at each column ----
  const punch = (colXm: number, colLmm: number, colBmm: number, label: string): CheckResult => {
    const sec = sectionDemands(factored, colLmm, colBmm, colXm - L / 2, 0, depths, L, B)
    const critL = colLmm + depths.dL
    const critB = colBmm + depths.dL
    const sideRatio = Math.max(critL, critB) / Math.min(critL, critB)
    const k4 = k4Punch(sideRatio)
    const bo = 2 * (critL + critB) - 4 * depths.dL + Math.PI * depths.dL
    const tv = (sec.VuPunch * 1000) / (bo * depths.dL)
    const tc = k4 * 0.25 * Math.sqrt(inputs.fck)
    return {
      name: `Two-way (punching) shear — ${label}`,
      demand: `Vu = ${sec.VuPunch.toFixed(1)} kN (τv = ${tv.toFixed(3)} MPa)`,
      capacity: `τc = ${tc.toFixed(3)} MPa`,
      utilization: tv / tc,
      pass: tv <= tc,
      detail: `bo = ${bo.toFixed(0)} mm at d/2; k4 = ${k4.toFixed(3)}`,
    }
  }
  checks.push(punch(x1, inputs.col1L, inputs.col1B, 'column 1'))
  checks.push(punch(x2, inputs.col2L, inputs.col2B, 'column 2'))

  // ---- Bearing at column bases ----
  const a2 = L * B
  for (const [label, colLmm, colBmm, pU] of [
    ['column 1', inputs.col1L, inputs.col1B, Pu1],
    ['column 2', inputs.col2L, inputs.col2B, Pu2],
  ] as const) {
    const a1 = (colLmm * colBmm) / 1e6
    const factor = Math.min(2, Math.sqrt(a2 / a1))
    const sig = (pU * 1000) / (colLmm * colBmm)
    const allow = 0.45 * inputs.fck * factor
    checks.push({
      name: `Bearing at base — ${label}`,
      demand: `${sig.toFixed(2)} MPa`,
      capacity: `${allow.toFixed(2)} MPa`,
      utilization: sig / allow,
      pass: sig <= allow,
      detail: `0.45 fck × √(A2/A1), factor ${factor.toFixed(2)}`,
    })
  }

  // ---- Development length (longitudinal bars, measured from the end column faces) ----
  const ld = devLengthIS(inputs.fck, inputs.fy, inputs.barDia)
  const endAvail = Math.min(inputs.col1X / 1000 - inputs.col1L / 2000, (L - inputs.col2X / 1000) - inputs.col2L / 2000) * 1000 - inputs.cover
  checks.push({
    name: 'Development length (ends)',
    demand: `Ld = ${ld.toFixed(0)} mm`,
    capacity: `${endAvail.toFixed(0)} mm from end columns to footing edges`,
    utilization: ld / endAvail,
    pass: ld <= endAvail,
    detail: 'Longitudinal bars anchoring beyond the end column faces',
  })

  // Notes
  const idealL = 2 * xRs + 0.2
  if (Math.abs(eCs) > 0.05 * L) notes.push(`Resultant is ${eCs.toFixed(3)} m off centre. For balanced pressure, footing length ≈ ${idealL.toFixed(2)} m with columns as placed (or shift column positions).`)
  if (!service.fullContact && service.evidence.status === 'ok') notes.push('Partial contact under service loads — check the pressure regime is acceptable.')
  if (x2 - x1 < 0.75) notes.push('Columns are very close — a combined footing is appropriate; ensure the spacing shown matches the drawing.')

  const overallPass = checks.every((c) => c.pass)
  return {
    inputs,
    service: toSummary(service),
    factored: toSummary(factored),
    resultantFromLeft: xRs,
    checks,
    reinf: [reinfBot, reinfTop, t1.reinf, t2.reinf],
    diagram: pts,
    peakHogging,
    peakSagging,
    overallPass,
    notes,
  }
}

// Re-export for the UI layer
export { effectiveDepths }
