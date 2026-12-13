// Strap (cantilever) footing — two isolated footings tied by a strap beam.
// IS 456:2000, SI units.
//
// Balanced-pressure statics (textbook strap procedure):
//  - The exterior column sits eccentric (property line) by e1 from the centre
//    of footing 1. A strap force F applied downward at the strap section
//    (footing-1 inner edge, distance d = l1/2 + e1 from the column centre)
//    makes the soil pressure under footing 1 uniform:  F·d = P1·e1.
//  - Footing 1 carries P1 + F at uniform pressure q1.
//  - The strap beam carries constant shear F and a hogging moment growing to
//    F·ℓc at the interior column face (ℓc = clear span from strap section to
//    the interior column face).
//  - Footing 2 receives an uplift F at the joint; the beam end moment F·ℓc
//    frames into the interior column (column design), so the footing-2 soil
//    pressure stays uniform under the net load (P2 − F).

import type { CheckResult, PressureSummary, ReinforcementInfo } from './types'
import { buildPressure } from './pressure'
import { designISFlexure, devLengthIS, k4Punch, tauC_IS } from './is456'
import { fmt, pickSpacing, sectionDemands, toSummary } from './design'
import type { DepthSet } from './design'

export interface StrapInputs {
  // Footing 1 (exterior, property-line side)
  b1: number // m
  l1: number // m
  h1: number // mm
  col1L: number // mm
  col1B: number // mm
  e1: number // mm, column offset from footing-1 centre toward the property line
  p1Dead: number
  p1Live: number
  // Footing 2 (interior)
  b2: number
  l2: number
  h2: number
  col2L: number
  col2B: number
  p2Dead: number
  p2Live: number
  // Strap beam
  strapB: number // mm
  strapH: number // mm
  strapSpan: number // mm, centre-to-centre distance between the columns
  gammaD: number
  gammaL: number
  sbc: number
  soilDensity: number
  depthBelowGrade: number
  fck: number
  fy: number
  cover: number
  barDia: number
}

export interface StrapResult {
  inputs: StrapInputs
  footing1: { summary: PressureSummary; checks: CheckResult[]; reinf: ReinforcementInfo[] }
  strapBeam: { F_service: number; F_factored: number; V: number; M: number; clearSpan: number; checks: CheckResult[]; reinf: ReinforcementInfo | null }
  footing2: { summary: PressureSummary; checks: CheckResult[]; reinf: ReinforcementInfo[]; e2: number }
  overallPass: boolean
  notes: string[]
}

const tauCMaxIS = (fck: number): number => {
  const base: Record<number, number> = { 15: 2.5, 20: 2.8, 25: 3.1, 30: 3.3, 35: 3.5, 40: 3.7 }
  const key = Math.min(40, Math.round(fck / 5) * 5)
  return base[key] ?? 3.7
}

/** Uniform-pressure footing checks (used for both strap footings). */
function uniformFooting(
  label: string,
  Psvc: number,
  Pu: number,
  L: number,
  B: number,
  h: number,
  colL: number,
  colB: number,
  colOffL: number,
  inputs: StrapInputs,
): { summary: PressureSummary; checks: CheckResult[]; reinf: ReinforcementInfo[] } {
  const depths: DepthSet = {
    dL: h - inputs.cover - inputs.barDia / 2,
    dB: h - inputs.cover - inputs.barDia - inputs.barDia / 2,
  }
  const svc = buildPressure(Psvc, 0, 0, L, B)
  const fac = buildPressure(Pu, 0, 0, L, B)
  const sec = sectionDemands(fac, colL, colB, colOffL / 1000, 0, depths, L, B)
  const checks: CheckResult[] = []
  const minAs = 0.0012 * 1000 * h

  const u = svc.qMax / inputs.sbc
  checks.push({
    name: `Bearing — ${label}`,
    demand: `${svc.qMax.toFixed(1)} kPa (uniform)`,
    capacity: `${inputs.sbc} kPa`,
    utilization: u,
    pass: u <= 1,
    detail: `Net load ${Psvc.toFixed(1)} kN over ${(L * B).toFixed(2)} m²`,
  })

  const mk = (dir: 'L' | 'B', Mu: number, d: number): { info: ReinforcementInfo; check: CheckResult } => {
    const flex = designISFlexure(Mu, d, inputs.fck, inputs.fy)
    const as = Math.max(flex.as, minAs)
    const sp = pickSpacing(as, inputs.barDia, Math.min(3 * d, 300))
    const info: ReinforcementInfo = {
      direction: `${label} — ${dir === 'L' ? 'longitudinal (bottom)' : 'transverse (bottom)'}`,
      d,
      Mu,
      AsReq: as,
      AsMin: minAs,
      AsProv: sp.asProv,
      barDia: inputs.barDia,
      spacing: sp.spacing,
      barsCount: Math.max(Math.floor(((dir === 'L' ? B : L) * 1000) / sp.spacing) + 1, 2),
      utilization: as / sp.asProv,
      pass: as <= sp.asProv && !flex.overReinforced,
    }
    const check: CheckResult = {
      name: `Flexure — ${label} (${dir === 'L' ? 'longitudinal' : 'transverse'})`,
      demand: `Mu = ${Mu.toFixed(1)} kN·m/m`,
      capacity: `As,prov = ${sp.asProv.toFixed(0)} mm²/m`,
      utilization: info.utilization,
      pass: info.pass,
      detail: `d = ${d} mm`,
    }
    return { info, check }
  }
  const fL = mk('L', sec.MuAlongL, depths.dL)
  const fB = mk('B', sec.MuAlongB, depths.dB)
  checks.push(fL.check, fB.check)

  const mkShear = (dir: 'L' | 'B', Vu: number, d: number, asProv: number): CheckResult => {
    const tv = (Vu * 1000) / (1000 * d)
    const tc = tauC_IS(inputs.fck, (100 * asProv) / (1000 * d))
    return {
      name: `One-way shear — ${label} (${dir === 'L' ? 'longitudinal' : 'transverse'})`,
      demand: `Vu = ${Vu.toFixed(1)} kN/m (τv = ${tv.toFixed(3)} MPa)`,
      capacity: `τc = ${tc.toFixed(3)} MPa`,
      utilization: tv / tc,
      pass: tv <= tc,
      detail: `Critical at d = ${d} mm from the column face`,
    }
  }
  checks.push(mkShear('L', sec.VuAlongL, depths.dL, fL.info.AsProv))
  checks.push(mkShear('B', sec.VuAlongB, depths.dB, fB.info.AsProv))

  const critL = colL + depths.dL
  const critB = colB + depths.dL
  const k4 = k4Punch(Math.max(critL, critB) / Math.min(critL, critB))
  const bo = 2 * (critL + critB) - 4 * depths.dL + Math.PI * depths.dL
  const tvP = (sec.VuPunch * 1000) / (bo * depths.dL)
  const tcP = k4 * 0.25 * Math.sqrt(inputs.fck)
  checks.push({
    name: `Two-way (punching) shear — ${label}`,
    demand: `Vu = ${sec.VuPunch.toFixed(1)} kN (τv = ${tvP.toFixed(3)} MPa)`,
    capacity: `τc = ${tcP.toFixed(3)} MPa`,
    utilization: tvP / tcP,
    pass: tvP <= tcP,
    detail: `bo = ${bo.toFixed(0)} mm at d/2; k4 = ${k4.toFixed(3)}${colOffL !== 0 ? ' — column eccentric; perimeter may reduce near the edge' : ''}`,
  })

  const a1 = (colL * colB) / 1e6
  const factor = Math.min(2, Math.sqrt((L * B) / a1))
  const sig = (Pu * 1000) / (colL * colB)
  checks.push({
    name: `Bearing at base — ${label}`,
    demand: `${sig.toFixed(2)} MPa`,
    capacity: `${(0.45 * inputs.fck * factor).toFixed(2)} MPa`,
    utilization: sig / (0.45 * inputs.fck * factor),
    pass: sig <= 0.45 * inputs.fck * factor,
    detail: `0.45 fck × √(A2/A1), factor ${factor.toFixed(2)}`,
  })

  return { summary: toSummary(svc), checks, reinf: [fL.info, fB.info] }
}

export function runStrap(inputs: StrapInputs): StrapResult {
  const notes: string[] = []
  const P1s = inputs.p1Dead + inputs.p1Live
  const P2s = inputs.p2Dead + inputs.p2Live
  const Pu1 = inputs.gammaD * inputs.p1Dead + inputs.gammaL * inputs.p1Live
  const Pu2 = inputs.gammaD * inputs.p2Dead + inputs.gammaL * inputs.p2Live

  const d = inputs.l1 / 2 + inputs.e1 / 1000 // column centre → strap section (m)
  const Fs = d > 0 ? (P1s * (inputs.e1 / 1000)) / d : 0
  const Fu = d > 0 ? (Pu1 * (inputs.e1 / 1000)) / d : 0

  const clearSpan = Math.max(inputs.strapSpan / 1000 - inputs.l1 / 2 - inputs.e1 / 1000 - inputs.col2L / 2000, 0)

  // Footing 1: uniform pressure under (P1 + F)
  const f1 = uniformFooting('Footing 1 (exterior)', P1s + Fs, Pu1 + Fu, inputs.l1, inputs.b1, inputs.h1, inputs.col1L, inputs.col1B, inputs.e1, inputs)

  // Strap beam
  const beamChecks: CheckResult[] = []
  const beamD = inputs.strapH - inputs.cover - inputs.barDia / 2
  const mBeam = Fu * clearSpan // hogging at the interior column face
  const flexBeam = designISFlexure(mBeam / (1), beamD, inputs.fck, inputs.fy) // per beam width — moment over full beam width
  // Design over the full beam width (not per metre): scale per-metre result back.
  const muBeamPerM = mBeam / (inputs.strapB / 1000)
  const flexBeamM = designISFlexure(muBeamPerM, beamD, inputs.fck, inputs.fy)
  void flexBeam
  const asMinBeam = (0.85 * inputs.strapB * beamD) / inputs.fy // per beam (cl. 26.5.1.1)
  const asReqBeam = Math.max(flexBeamM.as * (inputs.strapB / 1000), asMinBeam)
  const barsAreaNeeded = asReqBeam
  const barA = (Math.PI * inputs.barDia * inputs.barDia) / 4
  const barsCount = Math.max(Math.ceil(barsAreaNeeded / barA), 2)
  const asProvBeam = barsCount * barA
  beamChecks.push({
    name: 'Strap beam — flexure (hogging at interior column)',
    demand: `Mu = ${mBeam.toFixed(1)} kN·m (V = ${Fu.toFixed(1)} kN constant)`,
    capacity: `${barsCount} × ${inputs.barDia} mm Ø top bars = ${asProvBeam.toFixed(0)} mm²`,
    utilization: barsAreaNeeded / asProvBeam,
    pass: barsAreaNeeded <= asProvBeam && !flexBeamM.overReinforced,
    detail: `Clear span ${clearSpan.toFixed(2)} m; d = ${beamD} mm; As,min = ${asMinBeam.toFixed(0)} mm²`,
  })
  const tvBeam = (Fu * 1000) / (inputs.strapB * beamD)
  const tcMax = tauCMaxIS(inputs.fck)
  beamChecks.push({
    name: 'Strap beam — shear',
    demand: `τv = ${tvBeam.toFixed(3)} MPa (V = ${Fu.toFixed(1)} kN)`,
    capacity: `τc,max = ${tcMax.toFixed(2)} MPa`,
    utilization: tvBeam / tcMax,
    pass: tvBeam <= tcMax,
    detail: 'Provide stirrups for the full design shear; nominal links where τv ≤ τc',
  })
  const ldBeam = devLengthIS(inputs.fck, inputs.fy, inputs.barDia)
  beamChecks.push({
    name: 'Strap beam — development length',
    demand: `Ld = ${ldBeam.toFixed(0)} mm`,
    capacity: `${(clearSpan * 1000).toFixed(0)} mm clear span available`,
    utilization: ldBeam / (clearSpan * 1000),
    pass: ldBeam <= clearSpan * 1000,
    detail: 'Top bars must anchor into the interior column and footing 1',
  })

  // Footing 2: net (P2 − F) at the centre. The strap beam frames into the
  // interior column, so the beam end moment (F·ℓc) is equilibrated by the
  // column frame — the footing soil pressure stays uniform.
  const netS = P2s - Fs
  const netU = Pu2 - Fu
  const f2 = { summary: toSummary(buildPressure(Math.max(netS, 0), 0, 0, inputs.l2, inputs.b2)), checks: [] as CheckResult[], reinf: [] as ReinforcementInfo[], e2: 0 }
  if (netS <= 0 || netU <= 0) {
    f2.checks.push({
      name: 'Footing 2 (interior) — net load',
      demand: 'Strap uplift ≥ interior load',
      capacity: '—',
      utilization: 0,
      pass: false,
      withheld: true,
      detail: 'Interior load cannot balance the strap force — enlarge footing 1, reduce e1, or add ballast.',
    })
    notes.push('Strap uplift exceeds the interior column load: the interior footing cannot balance the system.')
  } else {
    const f2out = uniformFooting('Footing 2 (interior)', netS, netU, inputs.l2, inputs.b2, inputs.h2, inputs.col2L, inputs.col2B, 0, inputs)
    f2.summary = f2out.summary
    f2.reinf = f2out.reinf
    f2.checks = f2out.checks
    notes.push(`The strap end moment (F·ℓc = ${fmt(Fu * clearSpan, 1)} kN·m factored) frames into the interior column — verify the column design for it; the footing-2 soil pressure is uniform under the net load (P2 − F).`)
  }

  if (Fs <= 0) notes.push('No strap force arises with the current eccentricity — the strap is nominal.')

  const all = [...f1.checks, ...beamChecks, ...f2.checks]
  const overallPass = all.every((c) => c.pass)
  return {
    inputs,
    footing1: f1,
    strapBeam: { F_service: Fs, F_factored: Fu, V: Fu, M: mBeam, clearSpan, checks: beamChecks, reinf: null },
    footing2: f2,
    overallPass,
    notes,
  }
}
