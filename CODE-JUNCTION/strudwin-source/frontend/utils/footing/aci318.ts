// ACI 318 (SI units) strength-design checks for an eccentrically loaded footing.

import type { CheckResult, DesignResult, FootingInputs, ReinforcementInfo } from './types'
import { applyWithheld, computeDemands, effectiveDepths, fmt, pickSpacing, toSummary, WITHHOLD_LABEL } from './design'

const PHI_SHEAR = 0.75
const PHI_FLEX = 0.9
const PHI_BEARING = 0.65

/** ACI simplified development length for deformed bars ≤ 36 mm (25.4.2.4), mm. */
export function devLengthACI(fy: number, fck: number, db: number): number {
  const ld = (fy * 1.0 * 1.0 * db) / (1.1 * 1.0 * Math.sqrt(fck))
  return Math.max(ld, 300)
}

/** ACI flexural design: required As (mm2/m) via iteration on stress-block depth. */
function designACIFlexure(Mu: number, d: number, fck: number, fy: number): { as: number; overReinforced: boolean } {
  const mN = Mu * 1e6 // N·mm/m
  let a = 0.2 * d
  let as = 0
  for (let i = 0; i < 8; i++) {
    as = mN / (PHI_FLEX * fy * (d - a / 2))
    a = (as * fy) / (0.85 * fck * 1000)
  }
  // Net tensile strain check (compression-controlled limit at 0.003 strain diagram):
  const rho = as / (1000 * d)
  const rhoBal = (0.85 * fck * 0.85) / fy * (600 / (600 + fy)) * 0.85 // ≈ balanced; conservative proxy
  const overReinforced = rho > 0.9 * rhoBal
  return { as, overReinforced }
}

export function runACI318(inputs: FootingInputs): DesignResult {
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

  // ---- Flexure + reinforcement ----
  const dL = depths.dL
  const dB = depths.dB
  const minAsFactor = Math.max(0.0018, (0.0014 * 420) / fy)
  const minAs = minAsFactor * 1000 * h

  const flexL = designACIFlexure(dem.MuAlongL, dL, fck, fy)
  const asReqL = Math.max(flexL.as, minAs)
  const maxSpL = Math.min(3 * dL, 450) // ACI 7.7.2.3 (slab) spacing limits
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

  const flexB = designACIFlexure(dem.MuAlongB, dB, fck, fy)
  const asReqB = Math.max(flexB.as, minAs)
  const maxSpB = Math.min(3 * dB, 450)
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

  const mkFlexCheck = (r: ReinforcementInfo, over: boolean): CheckResult => ({
    name: `Flexure — ${r.direction}`,
    demand: `Mu = ${fmt(r.Mu, 1)} kN·m/m (As,req = ${fmt(r.AsReq, 0)} mm²/m)`,
    capacity: `As,prov = ${fmt(r.AsProv, 0)} mm²/m (${r.barDia} mm @ ${r.spacing} mm c/c)`,
    utilization: r.utilization,
    pass: r.pass,
    detail: over
      ? 'Section approaches the compression-controlled limit — increase depth or concrete strength.'
      : `φ = 0.9; d = ${r.d} mm; As,min = ${fmt(minAs, 0)} mm²/m`,
  })
  checks.push(mkFlexCheck(reinfL, flexL.overReinforced))
  checks.push(mkFlexCheck(reinfB, flexB.overReinforced))

  // ---- One-way shear ----
  const vcOneWay = 0.17 * Math.sqrt(fck) * 1000 * dL // N per metre width
  const phiVcOneWay = (PHI_SHEAR * vcOneWay) / 1000 // kN/m
  checks.push({
    name: 'One-way shear — L direction',
    demand: `Vu = ${fmt(dem.VuAlongL, 1)} kN/m`,
    capacity: `φVc = ${fmt(phiVcOneWay, 1)} kN/m`,
    utilization: dem.VuAlongL / phiVcOneWay,
    pass: dem.VuAlongL <= phiVcOneWay,
    detail: `Critical at d = ${dL} mm from column face; Vc = 0.17√fc'·bw·d (SI), φ = 0.75`,
  })
  const phiVcOneWayB = (PHI_SHEAR * 0.17 * Math.sqrt(fck) * 1000 * dB) / 1000
  checks.push({
    name: 'One-way shear — B direction',
    demand: `Vu = ${fmt(dem.VuAlongB, 1)} kN/m`,
    capacity: `φVc = ${fmt(phiVcOneWayB, 1)} kN/m`,
    utilization: dem.VuAlongB / phiVcOneWayB,
    pass: dem.VuAlongB <= phiVcOneWayB,
    detail: `Critical at d = ${dB} mm from column face; Vc = 0.17√fc'·bw·d (SI), φ = 0.75`,
  })

  // ---- Two-way (punching) shear ----
  const critL = inputs.colL + 2 * (dL / 2)
  const critB = inputs.colB + 2 * (dL / 2)
  const bo = 2 * (critL + critB) - 4 * dL + Math.PI * dL
  const betaC = Math.max(critL, critB) / Math.min(critL, critB)
  const alphaS = 40 // interior column condition
  const vc2 = Math.min(
    0.17 * (1 + 2 / betaC) * Math.sqrt(fck),
    0.083 * ((2 + 4 / alphaS)) * Math.sqrt(fck),
    0.33 * Math.sqrt(fck),
  )
  const phiVc2 = (PHI_SHEAR * vc2 * bo * dL) / 1000 // kN
  checks.push({
    name: 'Two-way (punching) shear',
    demand: `Vu = ${fmt(dem.VuPunch, 1)} kN`,
    capacity: `φVc = ${fmt(phiVc2, 1)} kN`,
    utilization: dem.VuPunch / phiVc2,
    pass: dem.VuPunch <= phiVc2,
    detail: `bo = ${fmt(bo, 0)} mm at d/2; βc = ${fmt(betaC, 2)}, αs = ${alphaS}; governing vc = ${fmt(vc2, 3)} MPa`,
  })

  // ---- Development length ----
  const ld = devLengthACI(fy, fck, barDia)
  const embedAvail = (L / 2 - dem.faceHiL) * 1000 - cover
  const embedLow = (L / 2 + dem.faceLoL) * 1000 - cover
  const availableEmbed = Math.min(embedAvail, embedLow)
  checks.push({
    name: 'Development length',
    demand: `ld = ${fmt(ld, 0)} mm (${barDia} mm bar)`,
    capacity: `${fmt(availableEmbed, 0)} mm available beyond critical section`,
    utilization: ld / availableEmbed,
    pass: ld <= availableEmbed,
    detail: 'ACI 25.4.2.4 simplified expression (ψt = ψe = λ = 1); measured column face → footing edge',
  })

  // ---- Bearing at column base (ACI 22.8 / 14th-era 10.14) ----
  const a1 = (inputs.colL * inputs.colB) / 1e6
  const a2 = L * B
  const bearingFactor = Math.min(2, Math.sqrt(a2 / a1))
  const bearingCapacity = (PHI_BEARING * 0.85 * fck * a1 * 1e6 * bearingFactor) / 1000 // kN
  checks.push({
    name: 'Bearing at column–footing interface',
    demand: `${fmt(dem.Pu, 0)} kN`,
    capacity: `${fmt(bearingCapacity, 0)} kN`,
    utilization: dem.Pu / bearingCapacity,
    pass: dem.Pu <= bearingCapacity,
    detail: `φ·0.85·fc'·A1·√(A2/A1), factor = ${fmt(bearingFactor, 2)}, φ = 0.65`,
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
    code: 'ACI318',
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
