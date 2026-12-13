// IS 456:2000 strength-design checks for an eccentrically loaded footing.

import type { CheckResult, DesignResult, FootingInputs, ReinforcementInfo } from './types'
import { applyWithheld, barArea, computeDemands, effectiveDepths, fmt, pickSpacing, toSummary, WITHHOLD_LABEL } from './design'

/** IS 456 Table 19 design shear strength (SP-24 expression), N/mm2. */
export function tauC_IS(fck: number, pt: number): number {
  const p = Math.min(Math.max(pt, 0.15), 3.0)
  const beta = Math.max(1, (0.8 * fck) / (6.89 * p))
  return (0.85 * Math.sqrt(0.8 * fck) * (Math.sqrt(1 + 5 * beta) - 1)) / (6 * beta)
}

/** Depth factor k for solid slabs (IS 456 cl. 40.2.1.1). */
export function kDepth(h: number): number {
  const table: Array<[number, number]> = [
    [300, 1.0], [350, 0.94], [400, 0.89], [450, 0.84], [500, 0.8],
    [550, 0.76], [600, 0.73], [650, 0.7], [700, 0.67], [750, 0.64],
    [800, 0.62], [850, 0.6], [900, 0.59],
  ]
  if (h <= 300) return 1.0
  if (h >= 900) return 0.59
  for (let i = 1; i < table.length; i++) {
    const [h1, k1] = table[i - 1]!
    const [h2, k2] = table[i]!
    if (h <= h2) return k1 + ((k2 - k1) * (h - h1)) / (h2 - h1)
  }
  return 0.59
}

/** k4 factor for punching shear (IS 456 cl. 31.6.3) from column side ratio. */
export function k4Punch(sideRatio: number): number {
  if (sideRatio <= 2) return 1.0
  return Math.max(0.5, 1 - 0.139 * (sideRatio - 2))
}

/** Bond stress (Table 21.22 values, multiplied by 1.6 for deformed bars in tension). */
function tauBd(fck: number): number {
  const base: Record<number, number> = { 15: 0.8, 20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9 }
  const key = Math.min(40, Math.round(fck / 5) * 5)
  const b = base[key] ?? base[40]!
  return 1.6 * b
}

/** IS development length for a deformed tension bar (mm). */
export function devLengthIS(fck: number, fy: number, dia: number): number {
  return (dia * 0.87 * fy) / (4 * tauBd(fck))
}

function xuMaxRatio(fy: number): number {
  if (fy <= 250) return 0.53
  if (fy <= 440) return 0.48
  return 0.46
}

/** Limiting moment of resistance per metre (kN·m/m). */
export function ruLimit(fck: number, fy: number): number {
  const r = xuMaxRatio(fy)
  return 0.36 * r * (1 - 0.42 * r) * fck
}

/** IS flexural design: returns required steel (mm2/m) and z (mm). */
export function designISFlexure(Mu: number, d: number, fck: number, fy: number): { as: number; z: number; overReinforced: boolean } {
  const mN = Mu * 1e6 // N·mm per metre
  const ru = mN / (1000 * d * d)
  const overReinforced = ru > ruLimit(fck, fy)
  let z = 0.9 * d
  let as = 0
  for (let i = 0; i < 6; i++) {
    as = mN / (0.87 * fy * z)
    const x = (0.87 * fy * as) / (0.36 * fck * 1000)
    z = Math.max(d - 0.42 * x, 0.7 * d)
  }
  return { as, z, overReinforced }
}

export function runIS456(inputs: FootingInputs): DesignResult {
  const depths = effectiveDepths(inputs)
  const dem = computeDemands(inputs, depths)
  const L = inputs.footingL
  const B = inputs.footingB
  const h = inputs.footingH
  const { fck, fy, cover, barDia } = inputs
  const notes: string[] = []
  const checks: CheckResult[] = []

  // ---- Bearing pressure (service, net) ----
  const s = dem.service
  if (s.evidence.status === 'withheld') {
    checks.push({
      name: 'Bearing pressure (service)',
      demand: '—',
      capacity: `${fmt(inputs.sbc, 1)} kPa`,
      utilization: 0,
      pass: false,
      withheld: true,
      detail: WITHHOLD_LABEL[s.evidence.reason ?? 'unconverged'] ?? 'Contact model withheld.',
    })
  } else {
    const bearingUtil = s.qMax / inputs.sbc
    checks.push({
      name: 'Bearing pressure (service)',
      demand: `${fmt(s.qMax, 1)} kPa`,
      capacity: `${fmt(inputs.sbc, 1)} kPa`,
      utilization: bearingUtil,
      pass: bearingUtil <= 1,
      detail: `${s.regime}; resultant e = ${fmt(s.eL, 3)} m (L), ${fmt(s.eB, 3)} m (B); contact area ${fmt(s.contactArea, 2)} m²`,
    })
  }

  // ---- Flexure + reinforcement, L direction (bars in bottom layer) ----
  const dL = depths.dL
  const dB = depths.dB
  const flexL = designISFlexure(dem.MuAlongL, dL, fck, fy)
  const minAs = 0.0012 * 1000 * h // 0.12% of gross (slab-type member)
  const asReqL = Math.max(flexL.as, minAs)
  const maxSpL = Math.min(3 * dL, 300)
  const spL = pickSpacing(asReqL, barDia, maxSpL)
  const reinfL: ReinforcementInfo = {
    direction: 'Along L',
    d: dL,
    Mu: dem.MuAlongL,
    AsReq: asReqL,
    AsMin: minAs,
    AsProv: spL.asProv,
    barDia,
    spacing: spL.spacing,
    barsCount: Math.max(Math.floor((B * 1000) / spL.spacing) + 1, 2),
    utilization: asReqL / spL.asProv,
    pass: asReqL <= spL.asProv && !flexL.overReinforced,
  }

  const flexB = designISFlexure(dem.MuAlongB, dB, fck, fy)
  const asReqB = Math.max(flexB.as, minAs)
  const maxSpB = Math.min(3 * dB, 300)
  const spB = pickSpacing(asReqB, barDia, maxSpB)
  const reinfB: ReinforcementInfo = {
    direction: 'Along B',
    d: dB,
    Mu: dem.MuAlongB,
    AsReq: asReqB,
    AsMin: minAs,
    AsProv: spB.asProv,
    barDia,
    spacing: spB.spacing,
    barsCount: Math.max(Math.floor((L * 1000) / spB.spacing) + 1, 2),
    utilization: asReqB / spB.asProv,
    pass: asReqB <= spB.asProv && !flexB.overReinforced,
  }

  const providedPtL = (100 * spL.asProv) / (1000 * dL)
  const providedPtB = (100 * spB.asProv) / (1000 * dB)

  const mkFlexCheck = (r: ReinforcementInfo, over: boolean, ru: number, ruLim: number): CheckResult => ({
    name: `Flexure — ${r.direction}`,
    demand: `Mu = ${fmt(r.Mu, 1)} kN·m/m (As,req = ${fmt(r.AsReq, 0)} mm²/m)`,
    capacity: `As,prov = ${fmt(r.AsProv, 0)} mm²/m (${r.barDia} mm @ ${r.spacing} mm c/c)`,
    utilization: r.utilization,
    pass: r.pass,
    detail: over
      ? `Over-reinforced: Mu/(bd²) = ${fmt(ru, 3)} > limit ${fmt(ruLim, 3)} MPa — increase depth or strength.`
      : `Mu/(bd²) = ${fmt(ru, 3)} ≤ limit ${fmt(ruLim, 3)} MPa; d = ${r.d} mm`,
  })
  checks.push(mkFlexCheck(reinfL, flexL.overReinforced, dem.MuAlongL * 1e6 / (1000 * dL * dL), ruLimit(fck, fy) * 1))
  checks.push(mkFlexCheck(reinfB, flexB.overReinforced, dem.MuAlongB * 1e6 / (1000 * dB * dB), ruLimit(fck, fy) * 1))

  // ---- One-way shear ----
  // τc per IS 456 Table 19; the solid-slab depth factor is taken as 1.0, per
  // common pad-footing practice for members thicker than 300 mm.
  const tvL = (dem.VuAlongL * 1000) / (1000 * dL)
  const tcL = tauC_IS(fck, providedPtL)
  checks.push({
    name: 'One-way shear — L direction',
    demand: `τv = ${fmt(tvL, 3)} MPa (Vu = ${fmt(dem.VuAlongL, 1)} kN/m)`,
    capacity: `τc = ${fmt(tcL, 3)} MPa`,
    utilization: tvL / tcL,
    pass: tvL <= tcL,
    detail: `Critical at d = ${dL} mm from column face; τc per IS Table 19 (Pt = ${fmt(providedPtL, 3)}%)`,
  })
  const tvB = (dem.VuAlongB * 1000) / (1000 * dB)
  const tcB = tauC_IS(fck, providedPtB)
  checks.push({
    name: 'One-way shear — B direction',
    demand: `τv = ${fmt(tvB, 3)} MPa (Vu = ${fmt(dem.VuAlongB, 1)} kN/m)`,
    capacity: `τc = ${fmt(tcB, 3)} MPa`,
    utilization: tvB / tcB,
    pass: tvB <= tcB,
    detail: `Critical at d = ${dB} mm from column face; τc per IS Table 19 (Pt = ${fmt(providedPtB, 3)}%)`,
  })

  // ---- Two-way (punching) shear ----
  const critSideL = inputs.colL + 2 * (dL / 2)
  const critSideB = inputs.colB + 2 * (dL / 2)
  const sideRatio = Math.max(critSideL, critSideB) / Math.min(critSideL, critSideB)
  const k4 = k4Punch(sideRatio)
  const bo = 2 * (critSideL + critSideB) - 4 * dL + Math.PI * dL // rounded corners (mm)
  const tvP = (dem.VuPunch * 1000) / (bo * dL)
  const tcP = k4 * 0.25 * Math.sqrt(fck)
  checks.push({
    name: 'Two-way (punching) shear',
    demand: `τv = ${fmt(tvP, 3)} MPa (Vu = ${fmt(dem.VuPunch, 1)} kN)`,
    capacity: `τc = ${fmt(tcP, 3)} MPa`,
    utilization: tvP / tcP,
    pass: tvP <= tcP,
    detail: `Critical perimeter at d/2: bo = ${fmt(bo, 0)} mm; k4 = ${fmt(k4, 3)} (side ratio ${fmt(sideRatio, 2)})`,
  })

  // ---- Development length ----
  const ld = devLengthIS(fck, fy, barDia)
  const embedAvail = (L / 2 - dem.faceHiL) * 1000 - cover
  const embedLow = (L / 2 - (-dem.faceLoL)) * 1000 - cover
  const availableEmbed = Math.min(embedAvail, embedLow)
  checks.push({
    name: 'Development length',
    demand: `Ld = ${fmt(ld, 0)} mm (${barDia} mm bar)`,
    capacity: `${fmt(availableEmbed, 0)} mm available beyond critical section`,
    utilization: ld / availableEmbed,
    pass: ld <= availableEmbed,
    detail: `τbd = ${fmt(tauBd(fck), 2)} MPa (incl. 1.6 for deformed bars); measured column face → footing edge, both sides`,
  })

  // ---- Bearing at column base (IS 456 cl. 34.4) ----
  const a1 = (inputs.colL * inputs.colB) / 1e6 // m2
  const a2 = L * B
  const bearingFactor = Math.min(2, Math.sqrt(a2 / a1))
  const sigB = (dem.Pu * 1000) / (inputs.colL * inputs.colB)
  const sigAllow = 0.45 * fck * bearingFactor
  checks.push({
    name: 'Bearing at column–footing interface',
    demand: `${fmt(sigB, 2)} MPa`,
    capacity: `${fmt(sigAllow, 2)} MPa`,
    utilization: sigB / sigAllow,
    pass: sigB <= sigAllow,
    detail: `0.45 fck × √(A2/A1), factor = ${fmt(bearingFactor, 2)} (factored load ${fmt(dem.Pu, 0)} kN)`,
  })

  if (dem.factored.evidence.status === 'withheld') {
    applyWithheld(checks, dem.factored.evidence.reason)
  }

  if (dem.service.evidence.status === 'ok' && dem.service.regime === 'Partial contact (iterative solve)') {
    notes.push(
      `Partial contact: resultant lies beyond the middle third (kern utilisation ${fmt(dem.service.evidence.kernUtilisation, 2)}). Contact ${fmt(dem.service.evidence.Lc, 2)} × ${fmt(dem.service.evidence.Bc, 2)} m at the ${dem.service.evidence.compressedCorner} corner, solved in ${dem.service.evidence.steps} shrink step(s).`,
    )
  }
  if (dem.service.evidence.status === 'ok' && (dem.service.regime !== 'Trapezoidal (full contact)' || dem.service.qMax > inputs.sbc)) {
    const kernL = 6 * dem.service.eL
    const kernB = 6 * dem.service.eB
    if (kernL > L) notes.push(`For full contact along L, footing length should be ≥ ${fmt(kernL, 2)} m (6 × eL).`)
    if (kernB > B) notes.push(`For full contact along B, footing width should be ≥ ${fmt(kernB, 2)} m (6 × eB).`)
  }
  if (dem.factored.evidence.status === 'ok' && !dem.factored.fullContact) {
    notes.push('Strength design uses the partial-contact factored pressure distribution from the contact solver.')
  }

  const overallPass = checks.every((c) => c.pass)
  return {
    code: 'IS456',
    inputs,
    service: toSummary(dem.service),
    factored: toSummary(dem.factored),
    dL,
    dB,
    checks,
    reinfL,
    reinfB,
    punchingPerimeter: bo,
    devLengthL: ld,
    availableEmbedL: availableEmbed,
    overallPass,
    notes,
  }
}

// Re-export for reuse by auto-size
export { barArea }
