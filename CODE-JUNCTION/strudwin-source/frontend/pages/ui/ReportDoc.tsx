import { Printer } from 'lucide-react'
import { Button } from '../../lib/shadcn/button'
import { Separator } from '../../lib/shadcn/separator'
import type { CheckResult } from '../../utils/footing/types'

export interface ReportStep {
  title: string
  rows?: Array<[string, string]>
  paragraphs?: string[]
}

interface Props {
  title: string
  subtitle: string
  steps: ReportStep[]
  checks: CheckResult[]
  notes: string[]
}

export function ReportDoc({ title, subtitle, steps, checks, notes }: Props) {
  const dateStr = new Date().toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
  return (
    <div className="print-area">
      <div className="flex items-center justify-between mb-3">
        <div>
          <h2 className="text-lg font-bold">{title}</h2>
          <p className="text-xs text-muted-foreground">{subtitle} · generated {dateStr}</p>
        </div>
        <Button variant="outline" size="sm" className="no-print gap-2" onClick={() => window.print()}>
          <Printer className="w-4 h-4" /> Print / PDF
        </Button>
      </div>

      {steps.map((s, i) => (
        <section key={i} className="mb-4">
          <h3 className="text-sm font-semibold mb-1">
            {i + 1}. {s.title}
          </h3>
          <div className="pl-3 border-l-2 border-border space-y-0.5">
            {s.rows?.map(([term, value], j) => (
              <div key={j} className="flex justify-between gap-4 text-xs py-0.5">
                <span className="text-muted-foreground">{term}</span>
                <span className="font-mono text-right">{value}</span>
              </div>
            ))}
            {s.paragraphs?.map((p, j) => (
              <p key={j} className="text-xs text-muted-foreground pt-1">
                {p}
              </p>
            ))}
          </div>
        </section>
      ))}

      <Separator className="my-4" />
      <h3 className="text-sm font-semibold mb-2">Summary of design checks</h3>
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-border text-left">
            <th className="py-1 pr-2 font-medium">Check</th>
            <th className="py-1 pr-2 font-medium">Demand</th>
            <th className="py-1 pr-2 font-medium">Capacity</th>
            <th className="py-1 pr-2 font-medium">Util.</th>
            <th className="py-1 font-medium">Status</th>
          </tr>
        </thead>
        <tbody>
          {checks.map((c) => (
            <tr key={c.name} className="border-b border-border/60">
              <td className="py-1 pr-2">{c.name}</td>
              <td className="py-1 pr-2 font-mono">{c.withheld ? '—' : c.demand}</td>
              <td className="py-1 pr-2 font-mono">{c.withheld ? '—' : c.capacity}</td>
              <td className="py-1 pr-2 font-mono">{c.withheld ? '—' : c.utilization.toFixed(2)}</td>
              <td className={`py-1 font-medium ${c.withheld ? 'text-warning' : c.pass ? 'text-success' : 'text-destructive'}`}>
                {c.withheld ? 'WITHHELD' : c.pass ? 'PASS' : 'FAIL'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {notes.length > 0 && (
        <div className="mt-4">
          <h3 className="text-sm font-semibold mb-1">Notes</h3>
          {notes.map((n, i) => (
            <p key={i} className="text-xs text-muted-foreground">
              • {n}
            </p>
          ))}
        </div>
      )}

      <p className="text-[11px] text-muted-foreground mt-4">
        This report is a preliminary design aid produced by Strudwin. Verify all outputs against the governing code
        (IS 456:2000 with IS 875 load combinations) and a qualified engineer's review before construction.
      </p>
    </div>
  )
}
