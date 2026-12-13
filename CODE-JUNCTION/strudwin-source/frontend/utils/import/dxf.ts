// Minimal ASCII DXF entity parser for Strudwin.
// Extracts LINE, LWPOLYLINE, POLYLINE/VERTEX, CIRCLE and TEXT/MTEXT entities
// from the ENTITIES section, chains collinear LINEs into closed loops, and
// reports bounding boxes so drawings can drive footing/column inputs.

export interface DxfPoint {
  x: number
  y: number
}

export interface DxfLoop {
  points: DxfPoint[]
  closed: boolean
}

export interface DxfCircle {
  cx: number
  cy: number
  r: number
}

export interface DxfText {
  x: number
  y: number
  text: string
}

export interface DxfModel {
  loops: DxfLoop[]
  circles: DxfCircle[]
  texts: DxfText[]
  lines: Array<[DxfPoint, DxfPoint]>
  warnings: string[]
}

interface ReaderState {
  x?: number | undefined
  y?: number | undefined
  x2?: number | undefined
  y2?: number | undefined
  r?: number | undefined
  verts: DxfPoint[]
  closed?: boolean | undefined
  text?: string | undefined
}

export function parseDxf(content: string): DxfModel {
  const model: DxfModel = { loops: [], circles: [], texts: [], lines: [], warnings: [] }
  const lines = content.split(/\r?\n/)
  // Group-code pairs: even lines = code, odd = value.
  let inEntities = false
  let current: { type: string; state: ReaderState } | null = null

  for (let i = 0; i + 1 < lines.length; i += 2) {
    const codeLine = lines[i]?.trim() ?? ''
    const value = lines[i + 1]?.trim() ?? ''
    const code = parseInt(codeLine, 10)
    if (!Number.isFinite(code)) {
      // Desync — try to resynchronise by scanning for the next pair.
      i--
      continue
    }
    if (code === 0) {
      if (value === 'SECTION') {
        // peek ahead two lines for the section name
        const name = lines[i + 3]?.trim()
        inEntities = name === 'ENTITIES'
        continue
      }
      if (value === 'ENDSEC') {
        flushEntity(current, model)
        inEntities = false
        current = null
        continue
      }
      if (!inEntities) continue
      // Flush the previous entity
      flushEntity(current, model)
      current = { type: value, state: { verts: [] } }
      continue
    }
    if (!inEntities || !current) continue
    const s = current.state
    if (code === 10) {
      // For polylines, a new x starts a new vertex — flush the pending one.
      if (current.type === 'LWPOLYLINE' && s.x !== undefined && s.y !== undefined) {
        s.verts.push({ x: s.x, y: s.y })
        s.y = undefined
      }
      s.x = parseFloat(value)
    } else if (code === 20) s.y = parseFloat(value)
    else if (code === 11) s.x2 = parseFloat(value)
    else if (code === 21) s.y2 = parseFloat(value)
    else if (code === 40 && current.type === 'CIRCLE') s.r = parseFloat(value)
    else if (code === 70 && current.type === 'LWPOLYLINE') s.closed = (parseInt(value, 10) & 1) === 1
    else if (code === 1 && (current.type === 'TEXT' || current.type === 'MTEXT')) s.text = (s.text ?? '') + value
  }
  flushEntity(current, model)

  // Chain loose LINEs into closed loops.
  const remaining = [...model.lines]
  const tol = 1e-6
  const close = (a: DxfPoint, b: DxfPoint) => Math.abs(a.x - b.x) < tol && Math.abs(a.y - b.y) < tol
  while (remaining.length >= 3) {
    const chain: Array<[DxfPoint, DxfPoint]> = []
    chain.push(remaining.shift() as [DxfPoint, DxfPoint])
    let extended = true
    while (extended) {
      extended = false
      const tail = chain[chain.length - 1]?.[1]
      const head = chain[0]?.[0]
      if (!tail || !head) break
      if (close(tail, head) && chain.length >= 3) {
        model.loops.push({ points: chain.map((c) => c[0]), closed: true })
        for (const c of chain) {
          const idx = remaining.indexOf(c)
          if (idx >= 0) remaining.splice(idx, 1)
        }
        break
      }
      for (let k = 0; k < remaining.length; k++) {
        const seg = remaining[k]
        if (!seg) continue
        if (close(tail, seg[0])) {
          chain.push(seg)
          remaining.splice(k, 1)
          extended = true
          break
        }
        if (close(tail, seg[1])) {
          chain.push([seg[1], seg[0]])
          remaining.splice(k, 1)
          extended = true
          break
        }
      }
    }
  }

  if (model.loops.length === 0 && model.circles.length === 0) {
    model.warnings.push('No closed polylines, chained line loops or circles found — export the drawing as ASCII DXF (AutoCAD: DXFOUT / "AutoCAD R12/LT2 ASCII DXF") and ensure the plan entities are in the ENTITIES section.')
  }
  return model
}

function flushEntity(cur: { type: string; state: ReaderState } | null, model: DxfModel): void {
  if (!cur) return
  const s = cur.state
  if (cur.type === 'LINE' && s.x !== undefined && s.y !== undefined && s.x2 !== undefined && s.y2 !== undefined) {
    model.lines.push([{ x: s.x, y: s.y }, { x: s.x2, y: s.y2 }])
  } else if (cur.type === 'LWPOLYLINE') {
    // Push the final pending vertex
    if (s.x !== undefined && s.y !== undefined) s.verts.push({ x: s.x, y: s.y })
    if (s.verts.length > 0) model.loops.push({ points: [...s.verts], closed: s.closed ?? false })
  } else if (cur.type === 'POLYLINE') {
    // Open a marker loop; subsequent VERTEX entities append to it.
    model.loops.push({ points: [], closed: false })
  } else if (cur.type === 'VERTEX' && s.x !== undefined && s.y !== undefined) {
    const last = model.loops[model.loops.length - 1]
    if (last && !last.closed) last.points.push({ x: s.x, y: s.y })
  } else if (cur.type === 'CIRCLE' && s.x !== undefined && s.y !== undefined && s.r !== undefined) {
    model.circles.push({ cx: s.x, cy: s.y, r: s.r })
  } else if ((cur.type === 'TEXT' || cur.type === 'MTEXT') && s.text && s.x !== undefined && s.y !== undefined) {
    model.texts.push({ x: s.x, y: s.y, text: s.text })
  }
}

export interface DxfShape {
  kind: 'loop' | 'circle'
  bbox: { x0: number; y0: number; x1: number; y1: number }
  label: string
  ref: number
}

export function dxfShapes(model: DxfModel): DxfShape[] {
  const shapes: DxfShape[] = []
  model.loops.forEach((lp, i) => {
    if (lp.points.length < 3) return
    const xs = lp.points.map((p) => p.x)
    const ys = lp.points.map((p) => p.y)
    const bbox = { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) }
    shapes.push({
      kind: 'loop',
      bbox,
      label: `Polyline ${i + 1} — ${lp.points.length} pts`,
      ref: i,
    })
  })
  model.circles.forEach((c, i) => {
    shapes.push({
      kind: 'circle',
      bbox: { x0: c.cx - c.r, x1: c.cx + c.r, y0: c.cy - c.r, y1: c.cy + c.r },
      label: `Circle ${i + 1} — Ø ${(2 * c.r).toFixed(3)}`,
      ref: i,
    })
  })
  return shapes.sort((a, b) => (b.bbox.x1 - b.bbox.x0) * (b.bbox.y1 - b.bbox.y0) - (a.bbox.x1 - a.bbox.x0) * (a.bbox.y1 - a.bbox.y0))
}
