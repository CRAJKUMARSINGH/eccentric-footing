// Shared STAAD.Pro command-file generation helpers.
// Produces standard STAAD input (.STD) text: geometry via plate meshes,
// IS 456 concrete material, supports, IS 875 load cases and combinations.

export class MeshBuilder {
  private coords: Map<string, number> = new Map()
  private xyz: Array<[number, number, number]> = []
  private quads: Array<[number, number, number, number]> = []
  private members: Array<[number, number, number]> = []
  private memberCount = 0

  /** Add a beam/truss member between two joints; returns its 1-based member id. */
  member(j1: number, j2: number): number {
    this.memberCount += 1
    this.members.push([this.memberCount, j1, j2])
    return this.memberCount
  }

  membersBlock(): string {
    return this.members.map((m) => `${m[0]} ${m[1]} ${m[2]};`).join('\n')
  }

  get memberTotal(): number {
    return this.memberCount
  }

  /** Add (or reuse) a node at (x, y, z) in metres; 1-based joint numbering. */
  node(x: number, y: number, z: number): number {
    const key = `${x.toFixed(4)}|${y.toFixed(4)}|${z.toFixed(4)}`
    const existing = this.coords.get(key)
    if (existing !== undefined) return existing
    const id = this.xyz.length + 1
    this.coords.set(key, id)
    this.xyz.push([x, y, z])
    return id
  }

  quad(a: number, b: number, c: number, d: number): void {
    this.quads.push([a, b, c, d])
  }

  /** Rectangular plate strip in the plane defined by two edge vectors. */
  strip(origin: [number, number, number], u: [number, number, number], v: [number, number, number], nu: number, nv: number): void {
    for (let i = 0; i < nu; i++) {
      for (let j = 0; j < nv; j++) {
        const p = (di: number, dj: number): number =>
          this.node(origin[0] + (u[0] * (i + di)) / nu + (v[0] * (j + dj)) / nv, origin[1] + (u[1] * (i + di)) / nu + (v[1] * (j + dj)) / nv, origin[2] + (u[2] * (i + di)) / nu + (v[2] * (j + dj)) / nv)
        const n1 = p(0, 0)
        const n2 = p(1, 0)
        const n3 = p(1, 1)
        const n4 = p(0, 1)
        this.quad(n1, n2, n3, n4)
      }
    }
  }

  get jointCount(): number {
    return this.xyz.length
  }

  get elementCount(): number {
    return this.quads.length
  }

  jointsBlock(): string {
    return this.xyz.map((p, i) => `${i + 1} ${p[0].toFixed(4)} ${p[1].toFixed(4)} ${p[2].toFixed(4)};`).join('\n')
  }

  elementsBlock(): string {
    return this.quads.map((q, i) => `${i + 1} ${q[0]} ${q[1]} ${q[2]} ${q[3]};`).join('\n')
  }

  /** Joint ids grouped by rounded coordinate predicate. */
  jointsWhere(pred: (p: [number, number, number]) => boolean): number[] {
    const ids: number[] = []
    this.xyz.forEach((p, i) => {
      if (pred(p)) ids.push(i + 1)
    })
    return ids
  }
}

export interface LoadCase {
  no: number
  type: 'Dead' | 'Live' | 'Wind' | 'Seismic'
  title: string
  body: string[] // raw STAAD load lines (JOINT LOAD / ELEMENT LOAD / SELFWEIGHT …)
}

/** Concrete E per IS 456 (5000√fck MPa) expressed in kN/m² for UNIT METER KN. */
export function concreteE(fck: number): number {
  return 5000 * Math.sqrt(fck) * 1000
}

export function emitStaad(opts: {
  structure: 'STAAD SPACE' | 'STAAD PLANE'
  jobName: string
  fck: number
  joints: string
  elements: string
  elementThickness?: string // e.g. "1 TO 24 TH 0.15" (thickness in m)
  memberProperty?: string // raw member property lines
  members?: string // raw MEMBER INCIDENCES block (already numbered)
  supports: string // raw SUPPORTS lines
  cases: LoadCase[]
  includeCombos: boolean
}): string {
  const lines: string[] = []
  lines.push(opts.structure)
  lines.push('START JOB INFORMATION')
  lines.push(`ENGINEER DATE ${new Date().toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }).toUpperCase()}`)
  lines.push(`JOB NAME STRUDWIN ${opts.jobName}`)
  lines.push('END JOB INFORMATION')
  lines.push('UNIT METER KN')
  lines.push('STRUCTURE GEOMETRY')
  lines.push('JOINT COORDINATES')
  lines.push(opts.joints)
  if (opts.elements) {
    lines.push('ELEMENT INCIDENCES')
    lines.push(opts.elements)
  }
  if (opts.members) {
    lines.push('MEMBER INCIDENCES')
    lines.push(opts.members)
  }
  lines.push('END STRUCTURE GEOMETRY')
  lines.push('DEFINE MATERIAL START')
  lines.push('ISOTROPIC CONCRETE')
  lines.push(`E ${concreteE(opts.fck).toExponential(6)}`)
  lines.push('POISSON 0.17')
  lines.push('DENSITY 25')
  lines.push('ALPHA 1e-005')
  lines.push('DAMP 0.05')
  lines.push('TYPE CONCRETE')
  lines.push(`STRENGTH FCU ${opts.fck * 1000}`)
  lines.push('END DEFINE MATERIAL')
  lines.push('CONSTANTS')
  lines.push('MATERIAL CONCRETE ALL')
  if (opts.memberProperty) {
    lines.push('MEMBER PROPERTY CONCRETE')
    lines.push(opts.memberProperty)
  }
  if (opts.elementThickness) {
    lines.push('ELEMENT PROPERTY CONCRETE')
    lines.push(opts.elementThickness)
  }
  lines.push('SUPPORTS')
  lines.push(opts.supports)
  for (const c of opts.cases) {
    lines.push(`LOAD ${c.no} LOADTYPE ${c.type.toUpperCase()} TITLE ${c.title}`)
    lines.push(...c.body)
  }
  if (opts.includeCombos) {
    const has = (t: string) => opts.cases.some((c) => c.type === t)
    let combNo = 100
    if (has('Dead') && has('Live')) lines.push(`LOAD COMB ${++combNo} 1.5(DL+LL)`, '1 1.5 2 1.5')
    if (has('Dead') && has('Live') && has('Wind')) lines.push(`LOAD COMB ${++combNo} 1.2(DL+LL+WL)`, '1 1.2 2 1.2 3 1.2')
    if (has('Dead') && has('Wind')) lines.push(`LOAD COMB ${++combNo} 1.5(DL+WL)`, '1 1.5 3 1.5')
  }
  lines.push('PERFORM ANALYSIS')
  lines.push('FINISH')
  return lines.join('\n')
}

/** Tributary share for end/interior joints of an edge with total line load w·Len. */
export function edgeShares(count: number, total: number): number[] {
  if (count <= 0) return []
  if (count === 1) return [total]
  const each = total / (count - 1)
  return [each / 2, ...Array(count - 2).fill(each), each / 2]
}

export function jointLoadLines(ids: number[], shares: number[], dir: 'FX' | 'FY' | 'FZ', sign: number): string[] {
  if (ids.length === 0) return []
  return ['JOINT LOAD', ...ids.map((id, i) => `${id} ${dir} ${(sign * (shares[i] as number)).toFixed(3)}`)]
}

export function selfweightLine(): string {
  return 'SELFWEIGHT -1'
}

export function elementPressureLines(range: string, q: number): string[] {
  return ['ELEMENT LOAD', `${range} PR ${(-q).toFixed(3)}`]
}

/** Compact "a TO b" range string for consecutive ids, splitting around gaps. */
export function rangeOf(ids: number[]): string {
  const sorted = [...ids].sort((a, b) => a - b)
  const parts: string[] = []
  let start = sorted[0] as number
  let prev = start
  for (let i = 1; i <= sorted.length; i++) {
    const cur = sorted[i]
    if (cur !== prev + 1) {
      parts.push(start === prev ? `${start}` : `${start} TO ${prev}`)
      start = cur as number
    }
    prev = cur as number
  }
  return parts.join(' ')
}

export function downloadText(filename: string, text: string): void {
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
