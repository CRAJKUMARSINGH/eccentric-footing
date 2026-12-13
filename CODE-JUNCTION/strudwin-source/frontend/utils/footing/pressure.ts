// Compression-only contact model for a rigid footing on a linear pressure field.
//
// Implements the raj-design eccentric-footing contact solver:
//  - Contact region: rectangle anchored at the compressed corner, Lc <= L, Bc <= B.
//  - Pressure plane q = a + b·x + c·y with origin at the compressed corner,
//    solved from equilibrium by Cramer's rule (stdlib only).
//  - Trial region shrinks on any tension edge by linear extrapolation to q = 0,
//    then re-solves, until all four corner pressures are non-negative.
//  - Guards: resultant at/beyond an edge, zero vertical load, degenerate
//    determinant or non-convergence within the step cap -> withheld.
//
// Regression invariant: with one moment zero and e > D/6 the solver must
// reproduce the exact uniaxial triangle Lc = 3(D/2 - e), q_max = 2P/(B·Lc).
//
// Note: expanded about the footing centre the field is LINEAR
// (q = c0 + cx·x + cy·y) — there is no x·y cross term, because ξ and η enter
// additively, not as a product.

import type { Rect } from './types'

const CONTACT_TOL = 1e-6 // kPa tolerance on corner pressures
const CONTACT_MAX_STEPS = 60

export interface ContactEvidence {
  status: 'ok' | 'withheld'
  reason: 'no_vertical_load' | 'resultant_at_or_beyond_edge' | 'unconverged' | undefined
  steps: number
  /** Contact lengths (m) along L and B, anchored at the compressed corner. */
  Lc: number
  Bc: number
  /** 6·(ex/L + ey/B); <= 1 means full contact (linear-field kern criterion). */
  kernUtilisation: number
  /** Contact area / gross footing area. */
  effectiveAreaRatio: number
  /** Label of the governing (maximum-pressure) corner, e.g. "+L/+B". */
  compressedCorner: string
}

export interface PressureModel {
  P: number
  L: number
  B: number
  eL: number
  eB: number
  regime: string
  qMax: number // kPa
  qMin: number // kPa (0 for partial contact)
  qEffective: number // uniform effective-area pressure (P / contact area)
  contactArea: number
  effectiveL: number
  effectiveB: number
  fullContact: boolean
  evidence: ContactEvidence
  /** Pressure (kPa) at a point; 0 outside the contact region. */
  qAt: (x: number, y: number) => number
  /** Integral of q over the intersection of `rect` with the contact region (kN). */
  integrate: (rect: Rect) => number
  /** Integral of q * (coord - about) over `rect` ∩ contact, coord = x if axis x else y (kN·m). */
  moment: (rect: Rect, axis: 'x' | 'y', about: number) => number
}

/** Linear field in footing coordinates: q = c0 + cx·x + cy·y over its domain. */
interface Field {
  c0: number
  cx: number
  cy: number
  domain: Rect
}

function intersect(a: Rect, b: Rect): Rect | null {
  const x0 = Math.max(a.x0, b.x0)
  const x1 = Math.min(a.x1, b.x1)
  const y0 = Math.max(a.y0, b.y0)
  const y1 = Math.min(a.y1, b.y1)
  if (x1 <= x0 || y1 <= y0) return null
  return { x0, x1, y0, y1 }
}

function fieldIntegral(f: Field, rect: Rect): number {
  const r = intersect(rect, f.domain)
  if (!r) return 0
  const { x0, x1, y0, y1 } = r
  const A = (x1 - x0) * (y1 - y0)
  if (A <= 0) return 0
  return A * (f.c0 + f.cx * ((x0 + x1) / 2) + f.cy * ((y0 + y1) / 2))
}

function fieldMoment(f: Field, rect: Rect, axis: 'x' | 'y', about: number): number {
  const r = intersect(rect, f.domain)
  if (!r) return 0
  const { x0, x1, y0, y1 } = r
  const dx = x1 - x0
  const dy = y1 - y0
  const A = dx * dy
  if (A <= 0) return 0
  const cxBar = (x0 + x1) / 2
  const cyBar = (y0 + y1) / 2
  const coord2Mean = axis === 'x' ? (x1 ** 3 - x0 ** 3) / (3 * dx) : (y1 ** 3 - y0 ** 3) / (3 * dy)
  const qCoord =
    axis === 'x'
      ? A * (f.c0 * cxBar + f.cx * coord2Mean + f.cy * cxBar * cyBar)
      : A * (f.c0 * cyBar + f.cy * coord2Mean + f.cx * cxBar * cyBar)
  return qCoord - about * fieldIntegral(f, rect)
}

function det3(m: number[][]): number {
  const r0 = m[0] as number[]
  const r1 = m[1] as number[]
  const r2 = m[2] as number[]
  const a = r0[0] as number
  const b = r0[1] as number
  const c = r0[2] as number
  const d = r1[0] as number
  const e = r1[1] as number
  const f = r1[2] as number
  const g = r2[0] as number
  const h = r2[1] as number
  const i = r2[2] as number
  return a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
}

/** Solve q = a + b·ξ + c·η over the trial rectangle (origin at compressed corner). */
function solvePlane(
  A: number,
  Sx: number,
  Sy: number,
  Ixx: number,
  Iyy: number,
  Ixy: number,
  P: number,
  xr: number,
  yr: number,
): { a: number; b: number; c: number } | null {
  const m: number[][] = [
    [A, Sx, Sy],
    [Sx, Ixx, Ixy],
    [Sy, Ixy, Iyy],
  ]
  const det = det3(m)
  if (!isFinite(det) || Math.abs(det) < 1e-12) return null
  const rhs = [P, P * xr, P * yr]
  const replaceCol = (col: number): number[][] =>
    m.map((row, i) => row.map((v, j) => (j === col ? (rhs[i] as number) : v)))
  return {
    a: det3(replaceCol(0)) / det,
    b: det3(replaceCol(1)) / det,
    c: det3(replaceCol(2)) / det,
  }
}

/**
 * Convert a corner-origin plane (q = a + b·ξ + c·η, ξ/η measured inward from
 * the compressed corner) into footing-centre coordinates.
 *   signX = +1 → ξ = L/2 − x ; signX = −1 → ξ = x + L/2 (likewise η).
 *   ⇒ c0 = a + b·L/2 + c·B/2, cx = −signX·b, cy = −signY·c.
 */
function toFootingField(
  a: number,
  b: number,
  c: number,
  signX: number,
  signY: number,
  L: number,
  B: number,
  domain: Rect,
): Field {
  return {
    c0: a + (b * L) / 2 + (c * B) / 2,
    cx: -signX * b,
    cy: -signY * c,
    domain,
  }
}

const zeroField: Field = { c0: 0, cx: 0, cy: 0, domain: { x0: 0, x1: 0, y0: 0, y1: 0 } }

function withheldEvidence(
  reason: NonNullable<ContactEvidence['reason']>,
  kernUtilisation: number,
  compressedCorner: string,
  steps = 0,
): ContactEvidence {
  return { status: 'withheld', reason, steps, Lc: 0, Bc: 0, kernUtilisation, effectiveAreaRatio: 0, compressedCorner }
}

interface SolvedContact {
  a: number
  b: number
  c: number
  Lc: number
  Bc: number
  steps: number
}

/**
 * Fallback for cases where the shrink iteration cycles: nested deterministic
 * search for the largest anchored rectangle whose far corner lies on the q = 0
 * line of its own equilibrium plane (the natural boundary of the shrink path,
 * and the exact uniaxial answer). Returns null when no valid rectangle exists.
 */
function solveContactBySearch(P: number, L: number, B: number, xr: number, yr: number): SolvedContact | null {
  const NB = 48
  const bisectSteps = 40
  let best: SolvedContact | null = null
  let solves = 0
  const bMin = Math.max(yr * 1.001, 1e-3)
  for (let i = 0; i <= NB; i++) {
    const BcT = B - (B - bMin) * (i / NB)
    // g(Lc) = far-corner pressure a + b·Lc + c·Bc for the plane solved at (Lc, BcT).
    const planeAt = (LcT: number) => {
      const At = LcT * BcT
      const sol = solvePlane(At, (At * LcT) / 2, (At * BcT) / 2, (BcT * LcT ** 3) / 3, (LcT * BcT ** 3) / 3, (At * LcT * BcT) / 4, P, xr, yr)
      solves++
      return sol
    }
    const lo = Math.max(xr * 1.001, 1e-3)
    const hi = L
    const sLo = planeAt(lo)
    const sHi = planeAt(hi)
    if (!sLo || !sHi) continue
    const gLo = sLo.a + sLo.b * lo + sLo.c * BcT
    const gHi = sHi.a + sHi.b * hi + sHi.c * BcT
    if (gLo * gHi > 0) continue // no far-corner zero crossing in range
    let llo = lo
    let lhi = hi
    for (let k = 0; k < bisectSteps; k++) {
      const mid = (llo + lhi) / 2
      const s = planeAt(mid)
      if (!s) break
      const g = s.a + s.b * mid + s.c * BcT
      if (gLo > 0) {
        if (g > 0) llo = mid
        else lhi = mid
      } else {
        if (g > 0) lhi = mid
        else llo = mid
      }
    }
    const LcT = (llo + lhi) / 2
    const s = planeAt(LcT)
    if (!s) continue
    // Validate: near corners compressive, far corner on the zero line.
    const tol = 1e-6
    if (s.a < -tol || s.a + s.b * LcT < -tol || s.a + s.c * BcT < -tol) continue
    const area = LcT * BcT
    if (!best || area > best.Lc * best.Bc) {
      best = { a: s.a, b: s.b, c: s.c, Lc: LcT, Bc: BcT, steps: solves }
    }
  }
  return best
}

export function buildPressure(P: number, eLin: number, eBin: number, L: number, B: number): PressureModel {
  const ex = Math.abs(eLin)
  const ey = Math.abs(eBin)
  const A = L * B
  const footing: Rect = { x0: -L / 2, x1: L / 2, y0: -B / 2, y1: B / 2 }

  const kernUtilisation = L > 0 && B > 0 ? 6 * (ex / L + ey / B) : Infinity
  const signX = eLin >= 0 ? 1 : -1
  const signY = eBin >= 0 ? 1 : -1
  const compressedCorner =
    (ex === 0 ? '±L' : signX > 0 ? '+L' : '−L') + ' / ' + (ey === 0 ? '±B' : signY > 0 ? '+B' : '−B')

  let field: Field = zeroField
  let regime = 'Withheld'
  let qMax = 0
  let qMin = 0
  let Lc = 0
  let Bc = 0
  let evidence: ContactEvidence

  if (P <= 0) {
    evidence = withheldEvidence('no_vertical_load', kernUtilisation, compressedCorner)
  } else if (ex >= L / 2 || ey >= B / 2) {
    evidence = withheldEvidence('resultant_at_or_beyond_edge', kernUtilisation, compressedCorner)
  } else if (kernUtilisation <= 1 + 1e-12) {
    // Closed-form full contact: the linear field is compressive at every corner.
    const p = P / A
    const a = p * (1 + (6 * ex) / L + (6 * ey) / B)
    const b = (-12 * P * ex) / (A * L * L)
    const c = (-12 * P * ey) / (A * B * B)
    Lc = L
    Bc = B
    field = toFootingField(a, b, c, signX, signY, L, B, footing)
    regime = 'Trapezoidal (full contact)'
    qMax = a
    qMin = p * (1 - (6 * ex) / L - (6 * ey) / B)
    evidence = {
      status: 'ok',
      reason: undefined,
      steps: 0,
      Lc,
      Bc,
      kernUtilisation,
      effectiveAreaRatio: 1,
      compressedCorner,
    }
  } else {
    // Iterative partial-contact solve.
    let lTrial = L
    let bTrial = B
    let a = 0
    let bb = 0
    let c = 0
    let steps = 0
    let converged = false
    let degenerate = false
    for (; steps < CONTACT_MAX_STEPS; steps++) {
      const At = lTrial * bTrial
      const Sx = (At * lTrial) / 2
      const Sy = (At * bTrial) / 2
      const Ixx = (bTrial * lTrial ** 3) / 3
      const Iyy = (lTrial * bTrial ** 3) / 3
      const Ixy = (At * lTrial * bTrial) / 4
      // Resultant measured from the compressed corner.
      const xr = L / 2 - ex
      const yr = B / 2 - ey
      const sol = solvePlane(At, Sx, Sy, Ixx, Iyy, Ixy, P, xr, yr)
      if (!sol) {
        degenerate = true
        break
      }
      a = sol.a
      bb = sol.b
      c = sol.c
      const cornerX = a + bb * lTrial
      const cornerY = a + c * bTrial
      const cornerXY = a + bb * lTrial + c * bTrial
      if (Math.min(a, cornerX, cornerY, cornerXY) >= -CONTACT_TOL) {
        converged = true
        break
      }
      // Shrink on tension edges by linear extrapolation to q = 0. The η edge
      // is re-evaluated at the (possibly shrunk) ξ boundary so far-corner
      // tension caused by the ξ shrink is not misattributed to η.
      let newL = lTrial
      let newB = bTrial
      if (cornerX < -CONTACT_TOL || cornerXY < -CONTACT_TOL) {
        if (bb >= -1e-12) {
          degenerate = true
          break
        }
        // On the ξ = Lc edge, q(ξ, η) = (a + b·ξ) + c·η.
        const xiZero = c < 0 ? -(a + c * bTrial) / bb : -a / bb
        newL = Math.min(Math.max(xiZero, 0), L)
      }
      const etaEdgeCorner = a + bb * newL + c * bTrial // q at (newL, Bc)
      if (cornerY < -CONTACT_TOL || etaEdgeCorner < -CONTACT_TOL) {
        if (c >= -1e-12) {
          degenerate = true
          break
        }
        // q(ξ, Bc) = (a + c·Bc) + b·ξ: worst at the largest ξ (= newL when b < 0).
        const etaZero = bb < 0 ? -(a + bb * newL) / c : -a / c
        newB = Math.min(Math.max(etaZero, 0), B)
      }
      if (newL <= 1e-9 || newB <= 1e-9) {
        degenerate = true
        break
      }
      lTrial = newL
      bTrial = newB
    }

    if (!converged || degenerate) {
      // Shrink iteration cycled or stalled — fall back to the deterministic
      // far-corner search before withholding.
      const alt = solveContactBySearch(P, L, B, L / 2 - ex, B / 2 - ey)
      if (alt) {
        a = alt.a
        bb = alt.b
        c = alt.c
        lTrial = alt.Lc
        bTrial = alt.Bc
        steps += alt.steps
        converged = true
        degenerate = false
      }
    }

    if (!converged || degenerate) {
      evidence = withheldEvidence('unconverged', kernUtilisation, compressedCorner, steps)
    } else {
      Lc = lTrial
      Bc = bTrial
      const domain: Rect =
        signX > 0
          ? { x0: L / 2 - Lc, x1: L / 2, y0: signY > 0 ? B / 2 - Bc : -B / 2, y1: signY > 0 ? B / 2 : -B / 2 + Bc }
          : { x0: -L / 2, x1: -L / 2 + Lc, y0: signY > 0 ? B / 2 - Bc : -B / 2, y1: signY > 0 ? B / 2 : -B / 2 + Bc }
      field = toFootingField(a, bb, c, signX, signY, L, B, domain)
      regime = 'Partial contact (iterative solve)'
      qMax = a
      qMin = 0
      evidence = {
        status: 'ok',
        reason: undefined,
        steps,
        Lc,
        Bc,
        kernUtilisation,
        effectiveAreaRatio: (Lc * Bc) / A,
        compressedCorner,
      }
    }
  }

  const contactArea = evidence.status === 'ok' ? Lc * Bc : 0
  const qEffective = contactArea > 0 ? P / contactArea : 0

  return {
    P,
    L,
    B,
    eL: ex,
    eB: ey,
    regime,
    qMax,
    qMin,
    qEffective,
    contactArea,
    effectiveL: Lc,
    effectiveB: Bc,
    fullContact: evidence.status === 'ok' && kernUtilisation <= 1 + 1e-12,
    evidence,
    qAt: (x, y) => {
      const inside =
        x >= field.domain.x0 - 1e-9 &&
        x <= field.domain.x1 + 1e-9 &&
        y >= field.domain.y0 - 1e-9 &&
        y <= field.domain.y1 + 1e-9
      if (!inside) return 0
      return Math.max(field.c0 + field.cx * x + field.cy * y, 0)
    },
    integrate: (rect) => fieldIntegral(field, rect),
    moment: (rect, axis, about) => fieldMoment(field, rect, axis, about),
  }
}

/** Minimum footing dimension along an axis to keep the resultant inside the kern (e <= D/6). */
export function kernMinDimension(e: number): number {
  return e <= 0 ? 0 : 6 * e
}
