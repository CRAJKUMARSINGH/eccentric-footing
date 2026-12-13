// Node-coordinate table parser (CSV / TSV / whitespace TXT).
// Accepts a header line like "node,x,y[,z]" or headerless numeric rows.

export interface SlabNode {
  id: string
  x: number
  y: number
  z: number
}

export interface TableParse {
  nodes: SlabNode[]
  warnings: string[]
  delimiter: 'comma' | 'tab' | 'space' | 'semicolon'
}

export function parseNodeTable(text: string): TableParse {
  const warnings: string[] = []
  const rows = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean)
  if (rows.length === 0) return { nodes: [], warnings: ['Empty table.'], delimiter: 'comma' }

  // Detect delimiter from the first line
  const first = rows[0] ?? ''
  const delimiter: TableParse['delimiter'] =
    first.includes('\t') ? 'tab' : first.includes(';') ? 'semicolon' : first.includes(',') ? 'comma' : 'space'
  const split = (line: string): string[] => {
    if (delimiter === 'tab') return line.split('\t')
    if (delimiter === 'semicolon') return line.split(';')
    if (delimiter === 'comma') return line.split(',')
    return line.split(/\s+/)
  }

  let start = 0
  let xIdx = 0
  let yIdx = 1
  const headCells = split(first).map((c) => c.trim().toLowerCase())
  const looksHeader = headCells.some((c) => c === 'node' || c === 'x' || c === 'id' || c === 'joint')
  if (looksHeader) {
    start = 1
    const xi = headCells.findIndex((c) => c === 'x')
    const yi = headCells.findIndex((c) => c === 'y')
    if (xi >= 0) xIdx = xi
    if (yi >= 0) yIdx = yi
  } else {
    // Headerless: if every row starts with a strictly increasing integer
    // (1, 2, 3, …), treat that column as a node id, not a coordinate.
    const numericRows = rows.map((r) => split(r).map((c) => parseFloat(c)))
    const idLike = numericRows.every((r, idx) => {
      const first = r[0]
      return first !== undefined && Number.isInteger(first) && first === idx + 1 && r.length >= 3
    })
    if (idLike) {
      xIdx = 1
      yIdx = 2
    }
  }

  const nodes: SlabNode[] = []
  for (let i = start; i < rows.length; i++) {
    const cells = split(rows[i] as string).map((c) => c.trim())
    const x = parseFloat(cells[xIdx] ?? '')
    const y = parseFloat(cells[yIdx] ?? '')
    if (Number.isFinite(x) && Number.isFinite(y)) {
      const idCell = cells.find((c, idx) => idx !== xIdx && idx !== yIdx && c !== '' && !Number.isFinite(parseFloat(c)))
      nodes.push({ id: idCell ?? String(nodes.length + 1), x, y, z: 0 })
    } else {
      warnings.push(`Row ${i + 1} skipped — no readable x/y pair.`)
    }
  }
  if (nodes.length < 4) warnings.push('At least 4 nodes are needed to generate a slab.')
  return { nodes, warnings, delimiter }
}
