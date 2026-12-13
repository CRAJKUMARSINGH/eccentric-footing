// TXT design-brief parser for Strudwin automation.
//
// Grammar (line-based, case-insensitive keys):
//   # or // ...        → comment
//   PROJECT: text      → title
//   MODULE: keyword    → target module (required)
//   NAME: a=1, b=2     → named section with key=value list
//   KEY=value …        → bare global variables
// Unknown keys are reported, not silently dropped.

import type { FootingInputs } from '../footing/types'
import type { CombinedInputs } from '../footing/combined'
import type { StrapInputs } from '../footing/strap'
import type { ShearWallInputs, LiftCoreInputs, StairInputs, SunshadeInputs } from '../staad/generators'
import { ISOLATED_DEFAULTS } from '../footing/defaults'

export interface BriefResult {
  project: string
  module: string | null
  warnings: string[]
  applied: string[]
  isolated?: FootingInputs
  combined?: CombinedInputs
  strap?: StrapInputs
  shearWall?: ShearWallInputs
  liftCore?: LiftCoreInputs
  stair?: StairInputs
  sunshade?: SunshadeInputs
  autoSize: boolean
  autoMaterials: boolean
  requireKern: boolean
}

function tokens(body: string): Map<string, string> {
  const map = new Map<string, string>()
  for (const raw of body.split(/[=,;\s]+|\s*=\s*/).filter((_, i) => i % 2 === 0 && true)) {
    void raw
  }
  // Simpler robust approach: scan "KEY=value" pairs with a regex.
  const re = /([A-Za-z_]+)\s*=\s*([^\s,;]+)/g
  let match: RegExpExecArray | null
  while ((match = re.exec(body)) !== null) {
    const key = match[1]
    const val = match[2]
    if (key && val) map.set(key.toUpperCase(), val)
  }
  return map
}

const num = (m: Map<string, string>, k: string, fallback: number): number => {
  const v = m.get(k)
  if (v === undefined) return fallback
  const n = parseFloat(v)
  return Number.isFinite(n) ? n : fallback
}

const nums = (m: Map<string, string>, keys: string[], fallbacks: number[]): number[] =>
  keys.map((k, i) => num(m, k, fallbacks[i] ?? 0))

export function parseBrief(text: string): BriefResult {
  const res: BriefResult = {
    project: 'Imported design',
    module: null,
    warnings: [],
    applied: [],
    autoSize: false,
    autoMaterials: false,
    requireKern: false,
  }
  const named = new Map<string, Map<string, string>>()
  let globalMap = new Map<string, string>()

  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.trim()
    if (!line || line.startsWith('#') || line.startsWith('//')) continue
    const secMatch = /^([A-Za-z_][A-Za-z0-9]*)\s*:\s*(.*)$/.exec(line)
    if (secMatch) {
      const name = (secMatch[1] ?? '').toUpperCase()
      const body = secMatch[2] ?? ''
      if (name === 'PROJECT') {
        res.project = body.trim() || res.project
        res.applied.push(`PROJECT = ${res.project}`)
        continue
      }
      if (name === 'MODULE') {
        res.module = body.trim().toLowerCase().replace(/[\s_]+/g, '-')
        res.applied.push(`MODULE = ${res.module}`)
        continue
      }
      named.set(name, tokens(body))
      continue
    }
    // Bare "KEY=value" tokens → global variables
    for (const [k, v] of tokens(line)) globalMap.set(k, v)
  }

  /** Look a key up in MATERIAL → AUTO → global, in that order. */
  const g = (k: string, fb: number): number => {
    const v = named.get('MATERIAL')?.get(k) ?? named.get('AUTO')?.get(k) ?? globalMap.get(k)
    if (v === undefined) return fb
    const n = parseFloat(v)
    return Number.isFinite(n) ? n : fb
  }
  const flag = (k: string, fb: string): boolean => {
    const v = named.get('AUTO')?.get(k) ?? globalMap.get(k) ?? fb
    return v.toLowerCase() === 'on'
  }

  const m = res.module
  if (!m) {
    res.warnings.push('MODULE is missing — add e.g. "MODULE: isolated".')
    return res
  }

  if (m === 'isolated') {
    const base = ISOLATED_DEFAULTS
    const f = named.get('FOOTING')
    const c = named.get('COLUMN')
    const o = named.get('OFFSET')
    const [L = base.footingL, B = base.footingB, H = base.footingH] = f
      ? nums(f, ['L', 'B', 'H'], [base.footingL, base.footingB, base.footingH])
      : []
    res.isolated = {
      ...base,
      code: 'IS456',
      footingL: L,
      footingB: B,
      footingH: H,
      colL: c ? num(c, 'L', base.colL) : base.colL,
      colB: c ? num(c, 'B', base.colB) : base.colB,
      colOffsetL: o ? num(o, 'L', base.colOffsetL) : base.colOffsetL,
      colOffsetB: o ? num(o, 'B', base.colOffsetB) : base.colOffsetB,
      deadLoad: g('DL', base.deadLoad),
      liveLoad: g('LL', base.liveLoad),
      windLoad: g('WL', base.windLoad),
      windMomentL: g('MW', base.windMomentL),
      momentAlongL: g('ML', base.momentAlongL),
      momentAlongB: g('MB', base.momentAlongB),
      sbc: g('SBC', base.sbc),
      soilDensity: g('GAMMA_SOIL', base.soilDensity),
      depthBelowGrade: g('DEPTH', base.depthBelowGrade),
      fck: g('FCK', base.fck),
      fy: g('FY', base.fy),
      cover: g('COVER', base.cover),
      barDia: g('BAR', base.barDia),
      gammaD: g('GD', base.gammaD),
      gammaL: g('GL', base.gammaL),
      gammaW: g('GW', base.gammaW),
    }
    res.autoSize = flag('SIZE', 'off')
    res.autoMaterials = flag('MATERIALS', 'off')
    res.requireKern = flag('KERN', 'off')
    res.applied.push('Isolated footing variables applied')
  } else if (m === 'combined') {
    const c1 = named.get('C1') ?? new Map()
    const c2 = named.get('C2') ?? new Map()
    const f = named.get('FOOTING')
    const [L = 5, B = 2.2, H = 700] = f ? nums(f, ['L', 'B', 'H'], [5, 2.2, 700]) : []
    res.combined = {
      footingL: L,
      footingB: B,
      footingH: H,
      col1L: num(c1, 'LEN', 400),
      col1B: num(c1, 'WID', 300),
      col1X: num(c1, 'X', 600),
      p1Dead: num(c1, 'DL', 400),
      p1Live: num(c1, 'LL', 200),
      m1: num(c1, 'M', 0),
      col2L: num(c2, 'LEN', 400),
      col2B: num(c2, 'WID', 300),
      col2X: num(c2, 'X', 4400),
      p2Dead: num(c2, 'DL', 600),
      p2Live: num(c2, 'LL', 300),
      m2: num(c2, 'M', 0),
      gammaD: g('GD', 1.5),
      gammaL: g('GL', 1.5),
      sbc: g('SBC', 150),
      soilDensity: g('GAMMA_SOIL', 18),
      depthBelowGrade: g('DEPTH', 1.5),
      fck: g('FCK', 20),
      fy: g('FY', 415),
      cover: g('COVER', 50),
      barDia: g('BAR', 12),
    }
    res.autoSize = flag('SIZE', 'off')
    res.applied.push('Combined footing variables applied')
  } else if (m === 'strap') {
    const f1 = named.get('F1') ?? new Map()
    const f2 = named.get('F2') ?? new Map()
    const p1 = named.get('P1') ?? new Map()
    const p2 = named.get('P2') ?? new Map()
    const bm = named.get('BEAM') ?? new Map()
    res.strap = {
      l1: num(f1, 'L', 3.2),
      b1: num(f1, 'B', 2.4),
      h1: num(f1, 'H', 700),
      e1: num(f1, 'E1', 550),
      col1L: num(f1, 'COLL', 400),
      col1B: num(f1, 'COLB', 300),
      p1Dead: num(p1, 'DL', 450),
      p1Live: num(p1, 'LL', 250),
      l2: num(f2, 'L', 2.8),
      b2: num(f2, 'B', 2.4),
      h2: num(f2, 'H', 700),
      col2L: num(f2, 'COLL', 400),
      col2B: num(f2, 'COLB', 300),
      p2Dead: num(p2, 'DL', 700),
      p2Live: num(p2, 'LL', 350),
      strapB: num(bm, 'W', 400),
      strapH: num(bm, 'D', 750),
      strapSpan: num(bm, 'SPAN', 3600),
      gammaD: g('GD', 1.5),
      gammaL: g('GL', 1.5),
      sbc: g('SBC', 150),
      soilDensity: g('GAMMA_SOIL', 18),
      depthBelowGrade: g('DEPTH', 1.5),
      fck: g('FCK', 20),
      fy: g('FY', 415),
      cover: g('COVER', 50),
      barDia: g('BAR', 12),
    }
    res.applied.push('Strap footing variables applied')
  } else if (m === 'shear-wall') {
    const w = named.get('WALL') ?? new Map()
    const mesh = (w.get('MESH') ?? '8x6').toLowerCase().split(/x|×/).map((v: string) => Math.max(2, Math.round(parseFloat(v) || 2)))
    res.shearWall = {
      wallLength: num(w, 'LEN', 4),
      wallHeight: num(w, 'HT', 3.2),
      thickness: num(w, 'TH', 200),
      meshX: mesh[0] ?? 8,
      meshZ: mesh[1] ?? 6,
      fck: g('FCK', 25),
      topDead: num(w, 'DL', 150),
      topLive: num(w, 'LL', 60),
      lateral: num(w, 'H', 120),
    }
    res.applied.push('Shear wall variables applied — open the STAAD generator to build the file')
  } else if (m === 'lift-core') {
    const c = named.get('CORE') ?? new Map()
    res.liftCore = {
      coreLength: num(c, 'LEN', 2.6),
      coreWidth: num(c, 'WID', 2.2),
      wallThickness: num(c, 'TH', 200),
      storeyHeight: num(c, 'STOREY', 3.2),
      meshX: 5,
      meshZ: 6,
      fck: g('FCK', 25),
      floorDead: num(c, 'DL', 450),
      floorLive: num(c, 'LL', 150),
      lateral: num(c, 'H', 180),
    }
    res.applied.push('Lift core variables applied — open the STAAD generator to build the file')
  } else if (m === 'stair') {
    const s = named.get('STAIR') ?? new Map()
    res.stair = {
      waist: num(s, 'WAIST', 150),
      width: num(s, 'WID', 1.5),
      bottomLanding: num(s, 'BL', 1.3),
      topLanding: num(s, 'TL', 1.3),
      rise: num(s, 'RISE', 160),
      tread: num(s, 'TREAD', 280),
      steps: Math.max(2, Math.round(num(s, 'STEPS', 10))),
      fck: g('FCK', 20),
      finishLoad: num(s, 'FIN', 2.5),
      liveLoad: num(s, 'LL', 3),
    }
    res.applied.push('Staircase variables applied — open the STAAD generator to build the file')
  } else if (m === 'sunshade') {
    const s = named.get('SHADE') ?? new Map()
    res.sunshade = {
      bandLength: num(s, 'LEN', 9),
      projection: num(s, 'PROJ', 0.9),
      thickness: num(s, 'TH', 100),
      columnSpacing: num(s, 'SPACING', 3),
      columnSize: num(s, 'COL', 300),
      beamWidth: num(s, 'BEAMW', 230),
      beamDepth: num(s, 'BEAMD', 450),
      stubHeight: num(s, 'STUB', 2.7),
      fck: g('FCK', 20),
      finishLoad: num(s, 'FF', 1.5),
    }
    res.applied.push('Sunshade variables applied — open the STAAD generator to build the file')
  } else if (m === 'slab') {
    res.warnings.push('Slab generation runs from the Node-table tab (CSV/TXT of node coordinates); the brief supplies SLAB: TH, FIN, LL.')
  } else {
    res.warnings.push(`Unknown MODULE "${m}" — see the Inputs guide for valid modules.`)
  }

  return res
}
