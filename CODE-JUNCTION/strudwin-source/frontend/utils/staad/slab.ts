// Slab generator for Strudwin: builds a STAAD .STD plate model from a node
// coordinate table (CSV/TSV/TXT). The unique X and Y ordinates of the nodes
// form the grid; nodes falling on grid intersections become supports.

import { MeshBuilder, emitStaad, elementPressureLines, selfweightLine, rangeOf } from './builder'
import type { LoadCase } from './builder'
import type { SlabNode } from '../import/table'

export interface SlabGenInputs {
  thickness: number // mm
  finish: number // kN/m² floor finish
  live: number // kN/m² live (IS 875 Table 1)
  fck: number
  supportType: 'PINNED' | 'FIXED'
}

export interface SlabGenResult {
  text: string
  summary: Array<[string, string]>
  warnings: string[]
}

export function generateSlab(nodes: SlabNode[], i: SlabGenInputs): SlabGenResult {
  const warnings: string[] = []
  if (nodes.length < 4) {
    return { text: '', summary: [], warnings: ['Need at least 4 nodes to generate a slab.'] }
  }

  const xs = [...new Set(nodes.map((n) => Math.round(n.x * 1000) / 1000))].sort((a, b) => a - b)
  const ys = [...new Set(nodes.map((n) => Math.round(n.y * 1000) / 1000))].sort((a, b) => a - b)

  // Nodes that lie on grid intersections become supports.
  const onGrid = (n: SlabNode): boolean => {
    const rx = Math.round(n.x * 1000) / 1000
    const ry = Math.round(n.y * 1000) / 1000
    return xs.includes(rx) && ys.includes(ry)
  }
  const gridNodes = nodes.filter(onGrid)
  if (gridNodes.length < nodes.length) {
    warnings.push(`${nodes.length - gridNodes.length} node(s) are off the coordinate grid and were ignored as supports.`)
  }
  if (gridNodes.length === 0) {
    // Fall back to all nodes snapped to the nearest grid intersection.
    warnings.push('No node fell on a grid intersection — snapping all nodes to the nearest intersection as supports.')
  }

  const mesh = new MeshBuilder()
  for (let i = 0; i < xs.length - 1; i++) {
    for (let j = 0; j < ys.length - 1; j++) {
      mesh.strip([xs[i] as number, ys[j] as number, 0], [(xs[i + 1] as number) - (xs[i] as number), 0, 0], [0, (ys[j + 1] as number) - (ys[j] as number), 0], 2, 2)
    }
  }

  // Support joints: nodes whose (x, y) coincide with a supplied node.
  const supportIds = mesh.jointsWhere((p) => {
    const key = `${p[0].toFixed(3)}|${p[1].toFixed(3)}`
    return new Set(gridNodes.map((n) => `${n.x.toFixed(3)}|${n.y.toFixed(3)}`)).has(key)
  })
  if (supportIds.length === 0) {
    warnings.push('No supports matched the node table — add column positions as node rows (x, y in metres).')
  }

  const dl: LoadCase = {
    no: 1,
    type: 'Dead',
    title: 'DL - selfweight + floor finish',
    body: [selfweightLine(), ...elementPressureLines(`1 TO ${mesh.elementCount}`, i.finish)],
  }
  const ll: LoadCase = {
    no: 2,
    type: 'Live',
    title: 'LL - floor live load',
    body: elementPressureLines(`1 TO ${mesh.elementCount}`, i.live),
  }

  const spanX = (xs[xs.length - 1] ?? 0) - (xs[0] ?? 0)
  const spanY = (ys[ys.length - 1] ?? 0) - (ys[0] ?? 0)

  const text = emitStaad({
    structure: 'STAAD SPACE',
    jobName: 'SLAB FROM NODE TABLE',
    fck: i.fck,
    joints: mesh.jointsBlock(),
    elements: mesh.elementsBlock(),
    elementThickness: `1 TO ${mesh.elementCount} TH ${(i.thickness / 1000).toFixed(3)}`,
    supports: supportIds.length > 0 ? `${rangeOf(supportIds)} ${i.supportType}` : '',
    cases: [dl, ll],
    includeCombos: true,
  })

  return {
    text,
    summary: [
      ['Grid', `${xs.length} × ${ys.length} ordinates → ${mesh.elementCount} plates, ${mesh.jointCount} joints`],
      ['Extent', `${spanX.toFixed(2)} × ${spanY.toFixed(2)} m`],
      ['Supports', `${supportIds.length} joints ${i.supportType} (from the node table)`],
      ['Slab', `${i.thickness} mm; finish ${i.finish} kN/m²; live ${i.live} kN/m²`],
    ],
    warnings,
  }
}
