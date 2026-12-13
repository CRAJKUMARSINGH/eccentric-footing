import { AlertTriangle, CheckCircle2, XCircle } from 'lucide-react'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../../lib/shadcn/table'
import { fmt } from '../../utils/footing/design'
import type { CheckResult } from '../../utils/footing/types'

function UtilBar({ u }: { u: number }) {
  const pct = Math.min(u, 1.35) / 1.35
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-24 rounded-full bg-muted overflow-hidden">
        <div className={`h-full rounded-full ${u <= 1 ? 'bg-success' : 'bg-destructive'}`} style={{ width: `${Math.max(pct * 100, 3)}%` }} />
      </div>
      <span className={`text-xs font-mono ${u <= 1 ? 'text-success' : 'text-destructive'}`}>{fmt(u, 2)}</span>
    </div>
  )
}

export function ChecksTable({ checks }: { checks: CheckResult[] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead className="pl-4">Check</TableHead>
          <TableHead>Demand</TableHead>
          <TableHead>Capacity</TableHead>
          <TableHead>Utilisation</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {checks.map((c) => (
          <TableRow key={c.name}>
            <TableCell className="py-2">
              <div className="flex items-center gap-2">
                {c.withheld ? (
                  <AlertTriangle className="w-4 h-4 text-warning shrink-0" />
                ) : c.pass ? (
                  <CheckCircle2 className="w-4 h-4 text-success shrink-0" />
                ) : (
                  <XCircle className="w-4 h-4 text-destructive shrink-0" />
                )}
                <div>
                  <p className="text-sm font-medium leading-tight">
                    {c.name}
                    {c.withheld && <span className="ml-2 text-[10px] font-mono uppercase text-warning">withheld</span>}
                  </p>
                  <p className="text-[11px] text-muted-foreground leading-tight">{c.detail}</p>
                </div>
              </div>
            </TableCell>
            <TableCell className="py-2 text-xs font-mono whitespace-nowrap">{c.withheld ? '—' : c.demand}</TableCell>
            <TableCell className="py-2 text-xs font-mono whitespace-nowrap">{c.withheld ? '—' : c.capacity}</TableCell>
            <TableCell className="py-2">{c.withheld ? <span className="text-xs text-warning">—</span> : <UtilBar u={c.utilization} />}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

export function StatusBanner({ pass, withheld, label }: { pass: boolean; withheld: boolean; label: string }) {
  const mode = withheld ? 'withheld' : pass ? 'pass' : 'fail'
  return (
    <div
      className={`flex items-center gap-3 rounded-lg border px-4 py-3 ${
        mode === 'pass' ? 'border-success/40 bg-success/10' : mode === 'withheld' ? 'border-warning/40 bg-warning/10' : 'border-destructive/40 bg-destructive/10'
      }`}
    >
      {mode === 'pass' ? (
        <CheckCircle2 className="w-5 h-5 text-success" />
      ) : mode === 'withheld' ? (
        <AlertTriangle className="w-5 h-5 text-warning" />
      ) : (
        <XCircle className="w-5 h-5 text-destructive" />
      )}
      <p className={`text-sm font-semibold ${mode === 'pass' ? 'text-success' : mode === 'withheld' ? 'text-warning' : 'text-destructive'}`}>{label}</p>
    </div>
  )
}
