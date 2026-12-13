// Shared demand computation: integrates the eccentric pressure field at the
// critical sections (column faces, d from face, d/2 punching perimeter).

import type { CheckResult, FootingInputs, PressureSummary, Rect } from './types'
import { buildPressure } from './pressure'
import type { PressureModel } from './pressure'

export interface Demands {
  service: PressureModel
  factored: PressureModel
  Pu: number // factored axial load (kN)
  /** Factored cantilever moments at column faces (kN·m per m width). */
  MuAlongL: number // bending spanning L (bars run along L)
  MuAlongB: number // bending spanning B (bars run along B)
  /** Factored one-way shears (kN per m width) at d from the column face. */
  VuAlongL: number
  VuAlongB: number
  /** Factored punching shear at d/2 from the column face (kN). */
  VuPunch: number
  /** Geometry helpers (metres). */
  faceHiL: number
  faceLoL: number
  faceHiB: number
  faceLoB: number
  footingRect: Rect
}

export interface DepthSet {
  dL: number // effective depth for bars along L (mm)
  dB: number // effective depth for bars along B (mm)
}

export interface SectionDemands {
  /** Factored cantilever moments at column faces (kN·m per m width). */
  MuAlongL: number
  MuAlongB: number
  /** Factored one-way shears (kN per m width) at d from the column face. */
  VuAlongL: number
  VuAlongB: number
  /** Factored punching shear at d/2 from the column face (kN). */
  VuPunch: number
  faceHiL: number
  faceLoL: number
  faceHiB: number
  faceLoB: number
}

/** Integrate a pressure model at the critical sections of a column on a
 *  footing of size L × B, column centred at (offLm, offBm) metres. */
export function sectionDemands(
  model: PressureModel,
  colLmm: number,
  colBmm: number,
  offLm: number,
  offBm: number,
  depths: DepthSet,
  L: number,
  B: number,
): SectionDemands {
  const colLm = colLmm / 1000
  const colBm = colBmm / 1000
  const faceHiL = offLm + colLm / 2
  const faceLoL = offLm - colLm / 2
  const faceHiB = offBm + colBm / 2
  const faceLoB = offBm - colBm / 2
  const footingRect: Rect = { x0: -L / 2, x1: L / 2, y0: -B / 2, y1: B / 2 }

  const dLm = depths.dL / 1000
  const dBm = depths.dB / 1000

  const rightRect: Rect = { x0: faceHiL, x1: L / 2, y0: -B / 2, y1: B / 2 }
  const leftRect: Rect = { x0: -L / 2, x1: faceLoL, y0: -B / 2, y1: B / 2 }
  const mHi = model.moment(rightRect, 'x', faceHiL)
  const mLo = -model.moment(leftRect, 'x', faceLoL)
  const MuAlongL = Math.max(mHi, mLo) / B

  const hiRectB: Rect = { x0: -L / 2, x1: L / 2, y0: faceHiB, y1: B / 2 }
  const loRectB: Rect = { x0: -L / 2, x1: L / 2, y0: -B / 2, y1: faceLoB }
  const mHiB = model.moment(hiRectB, 'y', faceHiB)
  const mLoB = -model.moment(loRectB, 'y', faceLoB)
  const MuAlongB = Math.max(mHiB, mLoB) / L

  const shearHi: Rect = { x0: Math.min(faceHiL + dLm, L / 2), x1: L / 2, y0: -B / 2, y1: B / 2 }
  const shearLo: Rect = { x0: -L / 2, x1: Math.max(faceLoL - dLm, -L / 2), y0: -B / 2, y1: B / 2 }
  const VuAlongL = Math.max(model.integrate(shearHi), model.integrate(shearLo)) / B

  const shearHiB: Rect = { x0: -L / 2, x1: L / 2, y0: Math.min(faceHiB + dBm, B / 2), y1: B / 2 }
  const shearLoB: Rect = { x0: -L / 2, x1: L / 2, y0: -B / 2, y1: Math.max(faceLoB - dBm, -B / 2) }
  const VuAlongB = Math.max(model.integrate(shearHiB), model.integrate(shearLoB)) / L

  const half = Math.max(dLm, dBm) / 2
  const box: Rect = {
    x0: Math.max(faceLoL - half, -L / 2),
    x1: Math.min(faceHiL + half, L / 2),
    y0: Math.max(faceLoB - half, -B / 2),
    y1: Math.min(faceHiB + half, B / 2),
  }
  const VuPunch = model.integrate(footingRect) - model.integrate(box)

  return { MuAlongL, MuAlongB, VuAlongL, VuAlongB, VuPunch, faceHiL, faceLoL, faceHiB, faceLoB }
}

/** Effective depths. Bars along L are taken as the bottom layer. */
export function effectiveDepths(inputs: FootingInputs): DepthSet {
  const dL = inputs.footingH - inputs.cover - inputs.barDia / 2
  const dB = dL - inputs.barDia // B-direction bars sit one bar diameter above
  return { dL, dB }
}

/** Integrate pressure demands at all critical sections. */
export function computeDemands(inputs: FootingInputs, depths: DepthSet): Demands {
  const L = inputs.footingL
  const B = inputs.footingB
  const Ps = inputs.deadLoad + inputs.liveLoad + inputs.windLoad
  const Ms = inputs.momentAlongL
  const Mb = inputs.momentAlongB

  const Pu =
    inputs.gammaD * inputs.deadLoad +
    inputs.gammaL * inputs.liveLoad +
    (inputs.gammaW ?? 0) * (inputs.windLoad ?? 0)
  // Moments are entered as total service values; amplify proportionally with the axial blend.
  const amp = Ps > 0 ? Pu / Ps : 1
  const MuL = (Ms + (inputs.windMomentL ?? 0)) * amp
  const MuB = Mb * amp

  const eLs = inputs.colOffsetL / 1000 + (Ps > 0 ? (Ms + (inputs.windMomentL ?? 0)) / Ps : 0)
  const eBs = inputs.colOffsetB / 1000 + (Ps > 0 ? Mb / Ps : 0)
  const eLu = inputs.colOffsetL / 1000 + (Pu > 0 ? MuL / Pu : 0)
  const eBu = inputs.colOffsetB / 1000 + (Pu > 0 ? MuB / Pu : 0)

  const service = buildPressure(Ps, eLs, eBs, L, B)
  const factored = buildPressure(Pu, eLu, eBu, L, B)

  const sec = sectionDemands(factored, inputs.colL, inputs.colB, inputs.colOffsetL / 1000, inputs.colOffsetB / 1000, depths, L, B)
  const footingRect: Rect = { x0: -L / 2, x1: L / 2, y0: -B / 2, y1: B / 2 }
  const { MuAlongL, MuAlongB, VuAlongL, VuAlongB, VuPunch, faceHiL, faceLoL, faceHiB, faceLoB } = sec

  return {
    service,
    factored,
    Pu,
    MuAlongL,
    MuAlongB,
    VuAlongL,
    VuAlongB,
    VuPunch,
    faceHiL,
    faceLoL,
    faceHiB,
    faceLoB,
    footingRect,
  }
}

/** Standard bar areas (mm2). */
export function barArea(dia: number): number {
  return (Math.PI * dia * dia) / 4
}

/** Choose spacing (mm, rounded down to 5) to satisfy As requirement per metre. */
export function pickSpacing(asReqPerM: number, dia: number, maxSpacing: number): { spacing: number; asProv: number } {
  if (asReqPerM <= 0) return { spacing: maxSpacing, asProv: (1000 * barArea(dia)) / maxSpacing }
  const raw = (1000 * barArea(dia)) / asReqPerM
  let spacing = Math.floor(raw / 5) * 5
  spacing = Math.max(spacing, 50)
  spacing = Math.min(spacing, Math.floor(maxSpacing / 5) * 5)
  return { spacing, asProv: (1000 * barArea(dia)) / spacing }
}

export function fmt(n: number, dp = 2): string {
  if (!isFinite(n)) return '—'
  return n.toLocaleString('en-IN', { minimumFractionDigits: dp, maximumFractionDigits: dp })
}

/** Flatten a pressure model into the reportable summary. */
export function toSummary(m: PressureModel): PressureSummary {
  return {
    P: m.P,
    eL: m.eL,
    eB: m.eB,
    regime: m.regime,
    qMax: m.qMax,
    qMin: m.qMin,
    contactArea: m.contactArea,
    effectiveL: m.effectiveL,
    effectiveB: m.effectiveB,
    fullContact: m.fullContact,
    status: m.evidence.status,
    withholdReason: m.evidence.reason,
    kernUtilisation: m.evidence.kernUtilisation,
    effectiveAreaRatio: m.evidence.effectiveAreaRatio,
    compressedCorner: m.evidence.compressedCorner,
    steps: m.evidence.steps,
    qAt: m.qAt,
  }
}

/** Human-readable withheld reasons from the contact model. */
export const WITHHOLD_LABEL: Record<string, string> = {
  no_vertical_load: 'No vertical load — contact model withheld.',
  resultant_at_or_beyond_edge: 'Resultant at or beyond the footing edge — no compression-only contact solution exists.',
  unconverged: 'Contact iteration did not converge within the step cap — model withheld.',
}

/** Mark checks as withheld when the contact model cannot certify them. */
export function applyWithheld(checks: CheckResult[], reason: string | undefined): CheckResult[] {
  if (!reason) return checks
  const label = WITHHOLD_LABEL[reason] ?? 'Contact model withheld.'
  return checks.map((c) =>
    c.withheld ? c : { ...c, withheld: true, pass: false, detail: `Withheld — ${label}` },
  )
}
