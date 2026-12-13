// Automatic sizing: finds a near-minimum footing (B, L, h) that satisfies the
// bearing and all strength checks for the given loads and materials.

import type { AutoDesignSuggestion, DesignResult, FootingInputs } from './types'
import { runIS456 } from './is456'
import { runACI318 } from './aci318'

export function runDesign(inputs: FootingInputs): DesignResult {
  return inputs.code === 'IS456' ? runIS456(inputs) : runACI318(inputs)
}

const RATIOS = [1.0, 1.2, 1.4, 1.6, 2.0]

/** Auto-select the smallest main bar diameter that passes with sensible spacing (≥ 100 mm). */
export function autoPickBarDia(base: FootingInputs, dias = [10, 12, 16, 20, 25]): { dia: number; result: DesignResult } | null {
  let fallback: { dia: number; result: DesignResult } | null = null
  for (const dia of dias) {
    const res = runDesign({ ...base, barDia: dia })
    if (!res.overallPass) continue
    const tight = Math.min(res.reinfL.spacing, res.reinfB.spacing)
    if (tight >= 100) return { dia, result: res }
    if (!fallback) fallback = { dia, result: res }
  }
  return fallback
}

function pressureOk(inputs: FootingInputs, result: DesignResult): boolean {
  return result.service.qMax <= inputs.sbc && result.service.contactArea > 0
}

export interface AutoMaterialsOptions {
  requireKern: boolean
  /** Preferred concrete grades (MPa), tried in order. */
  grades: number[]
  /** Preferred steel grades (MPa), tried in order. */
  steels: number[]
}

/** Auto-design across preferred material combinations; returns the least-volume
 *  fully-passing design, preferring earlier (economier) grade/steel pairs. */
export function autoDesignWithMaterials(
  base: FootingInputs,
  opts: AutoMaterialsOptions,
): { footingB: number; footingL: number; footingH: number; barDia: number; fck: number; fy: number; volume: number; result: DesignResult } | null {
  let best: { s: AutoDesignSuggestion; fck: number; fy: number; dia: number; volume: number; result: DesignResult } | null = null
  for (const fck of opts.grades) {
    for (const fy of opts.steels) {
      const combo: FootingInputs = { ...base, fck, fy }
      const s = autoDesign(combo, { requireKern: opts.requireKern })
      if (!s || !s.result.overallPass) continue
      const pick = autoPickBarDia({ ...combo, footingB: s.footingB, footingL: s.footingL, footingH: s.footingH })
      if (!pick) continue
      const volume = s.footingB * s.footingL * (s.footingH / 1000)
      if (!best || volume < best.volume) {
        best = { s, fck, fy, dia: pick.dia, volume, result: s.result }
      }
    }
  }
  if (!best) return null
  const final = runDesign({ ...base, fck: best.fck, fy: best.fy, barDia: best.dia, footingB: best.s.footingB, footingL: best.s.footingL, footingH: best.s.footingH })
  return {
    footingB: best.s.footingB,
    footingL: best.s.footingL,
    footingH: best.s.footingH,
    barDia: best.dia,
    fck: best.fck,
    fy: best.fy,
    volume: best.volume,
    result: final,
  }
}

export function autoDesign(
  base: FootingInputs,
  opts: { requireKern: boolean },
): AutoDesignSuggestion | null {
  // Orient the longer dimension along the axis with the larger eccentricity.
  const swap = base.colOffsetB / 1000 + Math.abs(base.momentAlongB) / Math.max(base.deadLoad + base.liveLoad, 1e-6) >
    base.colOffsetL / 1000 + Math.abs(base.momentAlongL) / Math.max(base.deadLoad + base.liveLoad, 1e-6)

  let best: AutoDesignSuggestion | null = null

  for (const ratio of RATIOS) {
    // --- smallest plan size that satisfies bearing (service) ---
    let sizeOk: { b: number; l: number } | null = null
    for (let b = 0.6; b <= 12.0001; b += 0.05) {
      const l = b * ratio
      const trial: FootingInputs = {
        ...base,
        footingB: swap ? l : b,
        footingL: swap ? b : l,
      }
      const res = runDesign(trial)
      if (res.service.contactArea <= 0) continue
      const kernOk = !opts.requireKern || (res.service.fullContact)
      if (res.service.qMax <= base.sbc && kernOk) {
        sizeOk = { b: trial.footingB, l: trial.footingL }
        break
      }
    }
    if (!sizeOk) continue

    // --- smallest thickness that satisfies all strength checks (try a few plan sizes) ---
    for (const bump of [0, 0.15, 0.3, 0.6]) {
      const b = Math.round((sizeOk.b + bump) * 20) / 20
      const l = Math.round(b * ratio * 20) / 20
      let foundThisPlan = false
      for (let h = 300; h <= 1500; h += 25) {
        const trial: FootingInputs = { ...base, footingB: swap ? l : b, footingL: swap ? b : l, footingH: h }
        const res = runDesign(trial)
        if (res.overallPass && pressureOk(trial, res)) {
          const volume = (swap ? l : b) * (swap ? b : l) * (h / 1000)
          if (!best || volume < best.volume) {
            best = { footingB: trial.footingB, footingL: trial.footingL, footingH: h, volume, result: res, kernRequired: opts.requireKern }
          }
          foundThisPlan = true
          break
        }
      }
      if (foundThisPlan) break
    }
  }

  return best
}
