// Parametric STAAD.Pro (.STD) command-file generators for Strudwin:
// shear wall, lift core, staircase, sunshade. SI units (UNIT METER KN).

import { MeshBuilder, emitStaad, edgeShares, jointLoadLines, selfweightLine, elementPressureLines, rangeOf } from './builder'
import type { LoadCase } from './builder'

export interface StaadFile {
  title: string
  filename: string
  text: string
  summary: Array<[string, string]>
}

const bottomEdge = (mesh: MeshBuilder): number[] => mesh.jointsWhere((p) => Math.abs(p[1]) < 1e-6)

// ---------------------------------------------------------------- shear wall

export interface ShearWallInputs {
  wallLength: number // m (in-plane length)
  wallHeight: number // m
  thickness: number // mm
  meshX: number
  meshZ: number
  fck: number
  topDead: number // kN/m vertical line load at top (from floors above)
  topLive: number // kN/m
  lateral: number // kN lateral (wind/seismic) at top, in-plane
}

export function generateShearWall(i: ShearWallInputs): StaadFile {
  const mesh = new MeshBuilder()
  mesh.strip([0, 0, 0], [i.wallLength, 0, 0], [0, i.wallHeight, 0], Math.max(i.meshX, 2), Math.max(i.meshZ, 2))
  const top = mesh.jointsWhere((p) => Math.abs(p[1] - i.wallHeight) < 1e-6).sort((a, b) => a - b)
  const base = bottomEdge(mesh)

  const dl: LoadCase = {
    no: 1,
    type: 'Dead',
    title: 'DL - floor loads above',
    body: [selfweightLine(), ...jointLoadLines(top, edgeShares(top.length, i.topDead * i.wallLength), 'FY', -1)],
  }
  const ll: LoadCase = {
    no: 2,
    type: 'Live',
    title: 'LL - floor loads above',
    body: jointLoadLines(top, edgeShares(top.length, i.topLive * i.wallLength), 'FY', -1),
  }
  const wl: LoadCase = {
    no: 3,
    type: 'Wind',
    title: 'WL - lateral in-plane',
    body: jointLoadLines(top, top.map(() => i.lateral / Math.max(top.length, 1)), 'FX', 1),
  }

  const text = emitStaad({
    structure: 'STAAD SPACE',
    jobName: 'SHEAR WALL',
    fck: i.fck,
    joints: mesh.jointsBlock(),
    elements: mesh.elementsBlock(),
    elementThickness: `1 TO ${mesh.elementCount} TH ${(i.thickness / 1000).toFixed(3)}`,
    supports: `${rangeOf(base)} FIXED`,
    cases: i.lateral > 0 ? [dl, ll, wl] : [dl, ll],
    includeCombos: true,
  })
  return {
    title: 'Shear wall — in-plane plate model',
    filename: 'strudwin-shear-wall.std',
    text,
    summary: [
      ['Wall', `${i.wallLength} × ${i.wallHeight} m, ${i.thickness} mm thick`],
      ['Mesh', `${i.meshX} × ${i.meshZ} = ${mesh.elementCount} plates`],
      ['Loads', `DL ${i.topDead} kN/m, LL ${i.topLive} kN/m, lateral ${i.lateral} kN`],
    ],
  }
}

// ---------------------------------------------------------------- lift core

export interface LiftCoreInputs {
  coreLength: number // m, outer along X (two walls along X)
  coreWidth: number // m, outer along Z (one wall along Z)
  wallThickness: number // mm
  storeyHeight: number // m
  meshX: number
  meshZ: number
  fck: number
  floorDead: number // kN vertical per storey from slab
  floorLive: number // kN
  lateral: number // kN lateral at top along X
}

export function generateLiftCore(i: LiftCoreInputs): StaadFile {
  const mesh = new MeshBuilder()
  const t = i.wallThickness / 1000
  // Wall A: along X at z = 0 (mid-plane)
  mesh.strip([0, 0, 0], [i.coreLength, 0, 0], [0, i.storeyHeight, 0], Math.max(i.meshX, 2), Math.max(i.meshZ, 2))
  // Wall B: along X at z = coreWidth
  mesh.strip([0, 0, i.coreWidth], [i.coreLength, 0, 0], [0, i.storeyHeight, 0], Math.max(i.meshX, 2), Math.max(i.meshZ, 2))
  // Wall C: along Z at x = coreLength (mid-plane), spanning between the two X walls
  mesh.strip([i.coreLength, 0, 0], [0, 0, i.coreWidth], [0, i.storeyHeight, 0], Math.max(i.meshZ, 2), Math.max(i.meshZ, 2))

  const top = mesh.jointsWhere((p) => Math.abs(p[1] - i.storeyHeight) < 1e-6).sort((a, b) => a - b)
  const base = bottomEdge(mesh)

  const dl: LoadCase = {
    no: 1,
    type: 'Dead',
    title: 'DL - floor load',
    body: [selfweightLine(), ...jointLoadLines(top, edgeShares(top.length, i.floorDead), 'FY', -1)],
  }
  const ll: LoadCase = {
    no: 2,
    type: 'Live',
    title: 'LL - floor load',
    body: jointLoadLines(top, edgeShares(top.length, i.floorLive), 'FY', -1),
  }
  const wl: LoadCase = {
    no: 3,
    type: 'Wind',
    title: 'WL - lateral along X',
    body: jointLoadLines(top, top.map(() => i.lateral / Math.max(top.length, 1)), 'FX', 1),
  }

  const text = emitStaad({
    structure: 'STAAD SPACE',
    jobName: 'LIFT CORE',
    fck: i.fck,
    joints: mesh.jointsBlock(),
    elements: mesh.elementsBlock(),
    elementThickness: `1 TO ${mesh.elementCount} TH ${t.toFixed(3)}`,
    supports: `${rangeOf(base)} FIXED`,
    cases: i.lateral > 0 ? [dl, ll, wl] : [dl, ll],
    includeCombos: true,
  })
  return {
    title: 'Lift core — U-shaped wall assembly (one storey)',
    filename: 'strudwin-lift-core.std',
    text,
    summary: [
      ['Core', `${i.coreLength} × ${i.coreWidth} m, walls ${i.wallThickness} mm, storey ${i.storeyHeight} m`],
      ['Mesh', `${mesh.elementCount} plates, ${mesh.jointCount} joints`],
      ['Loads', `floor DL ${i.floorDead} kN, LL ${i.floorLive} kN, lateral ${i.lateral} kN`],
      ['Idealisation', 'Wall mid-planes meet at the corner line; door openings not modelled — add locally in STAAD if required'],
    ],
  }
}

// ---------------------------------------------------------------- staircase

export interface StairInputs {
  waist: number // mm
  width: number // m
  bottomLanding: number // m
  topLanding: number // m
  rise: number // mm per step
  tread: number // mm per step
  steps: number // number of treads in the flight
  fck: number
  finishLoad: number // kN/m² finishes + steps equivalent
  liveLoad: number // kN/m² (IS 875: stairs)
}

export function generateStaircase(i: StairInputs): StaadFile {
  const mesh = new MeshBuilder()
  const run = (i.steps * i.tread) / 1000
  const rise = (i.steps * i.rise) / 1000
  // Bottom landing (z = 0), inclined flight, top landing (z = rise)
  mesh.strip([0, 0, 0], [i.bottomLanding, 0, 0], [0, i.width, 0], 2, 2)
  mesh.strip([i.bottomLanding, 0, 0], [run, 0, rise], [0, i.width, 0], Math.max(i.steps, 4), 2)
  mesh.strip([i.bottomLanding + run, 0, rise], [i.topLanding, 0, 0], [0, i.width, 0], 2, 2)

  // Support: outer ends of both landings (landing-edge joints)
  const supStart = mesh.jointsWhere((p) => Math.abs(p[0]) < 1e-6).sort((a, b) => a - b)
  const supEnd = mesh.jointsWhere((p) => Math.abs(p[0] - (i.bottomLanding + run + i.topLanding)) < 1e-6).sort((a, b) => a - b)

  const dl: LoadCase = {
    no: 1,
    type: 'Dead',
    title: 'DL - selfweight + finishes/steps',
    body: [selfweightLine(), ...elementPressureLines(`1 TO ${mesh.elementCount}`, i.finishLoad)],
  }
  const ll: LoadCase = {
    no: 2,
    type: 'Live',
    title: 'LL - stairs (IS 875)',
    body: elementPressureLines(`1 TO ${mesh.elementCount}`, i.liveLoad),
  }

  const text = emitStaad({
    structure: 'STAAD SPACE',
    jobName: 'STAIRCASE FLIGHT',
    fck: i.fck,
    joints: mesh.jointsBlock(),
    elements: mesh.elementsBlock(),
    elementThickness: `1 TO ${mesh.elementCount} TH ${(i.waist / 1000).toFixed(3)}`,
    supports: `${rangeOf(supStart)} FIXED\n${rangeOf(supEnd)} FIXED`,
    cases: [dl, ll],
    includeCombos: true,
  })
  return {
    title: 'Staircase — waist slab + landings (plate model)',
    filename: 'strudwin-staircase.std',
    text,
    summary: [
      ['Flight', `${i.steps} treads × ${i.tread} mm / ${i.rise} mm rise; waist ${i.waist} mm; width ${i.width} m`],
      ['Geometry', `bottom landing ${i.bottomLanding} m, run ${run.toFixed(2)} m, top landing ${i.topLanding} m, storey rise ${rise.toFixed(2)} m`],
      ['Loads', `finish/steps ${i.finishLoad} kN/m², live ${i.liveLoad} kN/m²`],
    ],
  }
}

// ---------------------------------------------------------------- sunshade

export interface SunshadeInputs {
  bandLength: number // m along the building
  projection: number // m cantilever projection
  thickness: number // mm
  columnSpacing: number // m
  columnSize: number // mm square
  beamWidth: number // mm
  beamDepth: number // mm
  stubHeight: number // m, column clear height below the shade
  fck: number
  finishLoad: number // kN/m² on the shade
}

export function generateSunshade(i: SunshadeInputs): StaadFile {
  const mesh = new MeshBuilder()
  const z0 = i.stubHeight
  // Cantilever plate: from the beam face (y = beamWidth/2) projecting +Y
  const yFace = i.beamWidth / 2000
  mesh.strip([0, yFace, z0], [i.bandLength, 0, 0], [0, i.projection, 0], Math.max(Math.round(i.bandLength / 0.5), 4), 2)

  const nCols = Math.max(Math.floor(i.bandLength / i.columnSpacing) + 1, 2)
  const actualSpacing = i.bandLength / (nCols - 1)
  const beamNodes: number[] = []
  for (let c = 0; c < nCols; c++) {
    const top = mesh.node(c * actualSpacing, 0, z0)
    const base = mesh.node(c * actualSpacing, 0, 0)
    mesh.member(base, top) // column stub
    beamNodes.push(top)
  }
  for (let b = 0; b < beamNodes.length - 1; b++) {
    mesh.member(beamNodes[b] as number, beamNodes[b + 1] as number) // floor beam
  }

  const baseJoints = mesh.jointsWhere((p) => Math.abs(p[2]) < 1e-6).sort((a, b) => a - b)
  const nColMembers = nCols
  const nBeamMembers = nCols - 1

  const dl: LoadCase = {
    no: 1,
    type: 'Dead',
    title: 'DL - selfweight + finishes',
    body: [selfweightLine(), ...elementPressureLines(`1 TO ${mesh.elementCount}`, i.finishLoad)],
  }

  const text = emitStaad({
    structure: 'STAAD SPACE',
    jobName: 'SUNSHADE (CHHAJJA)',
    fck: i.fck,
    joints: mesh.jointsBlock(),
    elements: mesh.elementsBlock(),
    members: mesh.membersBlock(),
    elementThickness: `1 TO ${mesh.elementCount} TH ${(i.thickness / 1000).toFixed(3)}`,
    memberProperty: `1 TO ${nColMembers} PRI ${(i.columnSize / 1000).toFixed(3)} ${(i.columnSize / 1000).toFixed(3)}\n${nColMembers + 1} TO ${nColMembers + nBeamMembers} PRI ${(i.beamWidth / 1000).toFixed(3)} ${(i.beamDepth / 1000).toFixed(3)}`,
    supports: `${rangeOf(baseJoints)} FIXED`,
    cases: [dl],
    includeCombos: false,
  })
  return {
    title: 'Sunshade (chhajja) — cantilever slab on floor beam',
    filename: 'strudwin-sunshade.std',
    text,
    summary: [
      ['Shade', `${i.bandLength} m band × ${i.projection} m projection, ${i.thickness} mm thick`],
      ['Frame', `${nCols} columns @ ${actualSpacing.toFixed(2)} m, beam ${i.beamWidth} × ${i.beamDepth} mm`],
      ['Loads', `finish ${i.finishLoad} kN/m² + selfweight`],
      ['Note', 'Cantilever plates share nodes with the beam line; check beam torsion/flexure in STAAD concrete design'],
    ],
  }
}
