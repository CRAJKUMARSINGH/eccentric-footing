import type { CheckResult, ReinforcementInfo } from './footing/types'

export interface CsvSection {
  title: string
  rows: Array<[string, string]>
}

/** Build a CSV string from labelled sections (inputs, checks, reinforcement). */
export function buildCsv(sections: CsvSection[]): string {
  const esc = (v: string) => (/[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v)
  const lines: string[] = []
  for (const s of sections) {
    lines.push(esc(s.title))
    for (const [k, v] of s.rows) lines.push(`${esc(k)},${esc(v)}`)
    lines.push('')
  }
  // Checks table form
  return lines.join('\n')
}

export function checksToRows(checks: CheckResult[]): Array<[string, string]> {
  return checks.map((c) => [
    c.name,
    `${c.withheld ? 'WITHHELD' : c.pass ? 'PASS' : 'FAIL'} | demand: ${c.withheld ? '—' : c.demand} | capacity: ${c.withheld ? '—' : c.capacity} | util: ${c.withheld ? '—' : c.utilization.toFixed(3)}${c.detail ? ` | ${c.detail}` : ''}`,
  ])
}

export function reinfToRows(reinf: ReinforcementInfo[]): Array<[string, string]> {
  return reinf.map((r) => [
    r.direction,
    `${r.barDia} mm @ ${r.spacing} mm c/c (${r.barsCount} nos) | As,prov ${r.AsProv.toFixed(0)} mm²/m | As,req ${r.AsReq.toFixed(0)} mm²/m | Mu ${r.Mu.toFixed(1)} kN·m/m | d ${r.d.toFixed(0)} mm`,
  ])
}

/** Trigger a client-side CSV download (no network involved). */
export function downloadCsv(filename: string, csv: string): void {
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
