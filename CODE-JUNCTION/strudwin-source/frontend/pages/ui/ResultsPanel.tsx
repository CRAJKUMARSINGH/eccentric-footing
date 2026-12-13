import { Badge } from '../../lib/shadcn/badge'
import { Card, CardContent, CardHeader, CardTitle } from '../../lib/shadcn/card'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../../lib/shadcn/table'
import { AlertTriangle, CheckCircle2, XCircle } from 'lucide-react'
import { fmt, WITHHOLD_LABEL } from '../../utils/footing/design'
import type { CheckResult, DesignResult, ReinforcementInfo } from '../../utils/footing/types'
import { PressureDiagram } from './PressureDiagram'
import { FootingSchematic } from './FootingSchematic'

function UtilBar({ u }: { u: number }) {
  const pct = Math.min(u, 1.35) / 1.35
  const color = u <= 1 ? 'bg-success' : 'bg-destructive'
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-24 rounded-full bg-muted overflow-hidden">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${Math.max(pct * 100, 3)}%` }} />
      </div>
      <span className={`text-xs font-mono ${u <= 1 ? 'text-success' : 'text-destructive'}`}>{fmt(u, 2)}</span>
    </div>
  )
}

function CheckRow({ c }: { c: CheckResult }) {
  const icon = c.withheld ? (
    <AlertTriangle className="w-4 h-4 text-warning shrink-0" />
  ) : c.pass ? (
    <CheckCircle2 className="w-4 h-4 text-success shrink-0" />
  ) : (
    <XCircle className="w-4 h-4 text-destructive shrink-0" />
  )
  return (
    <TableRow>
      <TableCell className="py-2">
        <div className="flex items-center gap-2">
          {icon}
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
      <TableCell className="py-2">
        {c.withheld ? <span className="text-xs text-warning">—</span> : <UtilBar u={c.utilization} />}
      </TableCell>
    </TableRow>
  )
}

function ReinfCard({ r }: { r: ReinforcementInfo }) {
  return (
    <Card>
      <CardHeader className="pb-1 pt-4 px-4">
        <CardTitle className="text-xs text-muted-foreground">Reinforcement — {r.direction}</CardTitle>
      </CardHeader>
      <CardContent className="px-4 pb-4">
        <p className="text-lg font-semibold font-mono">
          {r.barDia} mm @ {r.spacing} mm c/c
        </p>
        <p className="text-xs text-muted-foreground mt-1">
          {r.barsCount} bars · As,prov = {fmt(r.AsProv, 0)} mm²/m · As,req = {fmt(r.AsReq, 0)} mm²/m (min {fmt(r.AsMin, 0)})
        </p>
        <p className="text-xs text-muted-foreground">Mu = {fmt(r.Mu, 1)} kN·m/m · d = {fmt(r.d, 0)} mm</p>
      </CardContent>
    </Card>
  )
}

export function ResultsPanel({ result }: { result: DesignResult }) {
  const { inputs, service, factored } = result
  const anyWithheld = result.checks.some((c) => c.withheld)
  const banner = anyWithheld ? 'withheld' : result.overallPass ? 'pass' : 'fail'
  return (
    <div className="flex flex-col gap-4">
      <div
        className={`flex items-center gap-3 rounded-lg border px-4 py-3 ${
          banner === 'pass'
            ? 'border-success/40 bg-success/10'
            : banner === 'withheld'
              ? 'border-warning/40 bg-warning/10'
              : 'border-destructive/40 bg-destructive/10'
        }`}
      >
        {banner === 'pass' ? (
          <CheckCircle2 className="w-5 h-5 text-success" />
        ) : banner === 'withheld' ? (
          <AlertTriangle className="w-5 h-5 text-warning" />
        ) : (
          <XCircle className="w-5 h-5 text-destructive" />
        )}
        <div className="flex-1">
          <p className={`text-sm font-semibold ${banner === 'pass' ? 'text-success' : banner === 'withheld' ? 'text-warning' : 'text-destructive'}`}>
            {banner === 'pass' ? 'All checks pass' : banner === 'withheld' ? 'Checks withheld — contact model needs verification' : 'Design fails — revise the section'}
          </p>
          <p className="text-xs text-muted-foreground">
            {inputs.code === 'IS456' ? 'IS 456:2000' : 'ACI 318 (SI)'} · {fmt(inputs.footingL, 2)} × {fmt(inputs.footingB, 2)} × {fmt(inputs.footingH / 1000, 2)} m footing
          </p>
        </div>
        <Badge variant="outline" className="font-mono text-xs">
          {inputs.code === 'IS456' ? 'IS 456' : 'ACI 318'}
        </Badge>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Card>
          <CardContent className="p-4">
            <p className="text-[11px] text-muted-foreground uppercase tracking-wide">q max (service)</p>
            <p className="text-lg font-semibold font-mono">{fmt(service.qMax, 1)} <span className="text-xs text-muted-foreground">kPa</span></p>
            <p className="text-[11px] text-muted-foreground">vs SBC {fmt(inputs.sbc, 1)} kPa</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-[11px] text-muted-foreground uppercase tracking-wide">q min (service)</p>
            <p className="text-lg font-semibold font-mono">{fmt(service.qMin, 1)} <span className="text-xs text-muted-foreground">kPa</span></p>
            <p className="text-[11px] text-muted-foreground">{service.fullContact ? 'full contact' : `contact ${fmt(service.contactArea, 2)} m²`}</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-[11px] text-muted-foreground uppercase tracking-wide">Eccentricity e</p>
            <p className="text-lg font-semibold font-mono">{fmt(service.eL, 3)} <span className="text-xs text-muted-foreground">m (L)</span></p>
            <p className="text-[11px] text-muted-foreground">{fmt(service.eB, 3)} m (B) · L/6 = {fmt(inputs.footingL / 6, 3)} m</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-[11px] text-muted-foreground uppercase tracking-wide">Factored Pu / qmax</p>
            <p className="text-lg font-semibold font-mono">{fmt(factored.P, 0)} <span className="text-xs text-muted-foreground">kN</span></p>
            <p className="text-[11px] text-muted-foreground">{fmt(factored.qMax, 1)} kPa · {factored.regime.split(' (')[0]?.toLowerCase()}</p>
          </CardContent>
        </Card>
      </div>

      {service.status === 'withheld' ? (
        <div className="flex items-start gap-2 rounded-md border border-warning/40 bg-warning/10 px-3 py-2">
          <AlertTriangle className="w-4 h-4 text-warning mt-0.5 shrink-0" />
          <p className="text-xs text-foreground">
            {WITHHOLD_LABEL[service.withholdReason ?? 'unconverged'] ?? 'Contact model withheld.'}
            {service.withholdReason === 'resultant_at_or_beyond_edge' &&
              ` Resultant e = ${fmt(service.eL, 3)} m (L), ${fmt(service.eB, 3)} m (B) vs footing half-dimensions ${fmt(inputs.footingL / 2, 2)} / ${fmt(inputs.footingB / 2, 2)} m.`}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 rounded-lg border border-border px-3 py-2 text-xs">
          <div>
            <span className="text-muted-foreground">Kern utilisation: </span>
            <span className="font-mono">{fmt(service.kernUtilisation, 2)}</span>
            <span className="text-muted-foreground"> (≤ 1 full contact)</span>
          </div>
          <div>
            <span className="text-muted-foreground">Effective-area ratio: </span>
            <span className="font-mono">{fmt(service.effectiveAreaRatio, 3)}</span>
          </div>
          <div>
            <span className="text-muted-foreground">Governing corner: </span>
            <span className="font-mono">{service.compressedCorner}</span>
          </div>
          <div>
            <span className="text-muted-foreground">Contact: </span>
            <span className="font-mono">{fmt(service.effectiveL, 2)} × {fmt(service.effectiveB, 2)} m</span>
            <span className="text-muted-foreground"> · {service.steps} step(s)</span>
          </div>
        </div>
      )}

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Soil pressure distribution</CardTitle>
        </CardHeader>
        <CardContent>
          <PressureDiagram result={result} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Plan — critical sections</CardTitle>
        </CardHeader>
        <CardContent>
          <FootingSchematic result={result} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Design checks</CardTitle>
        </CardHeader>
        <CardContent className="px-0">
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
              {result.checks.map((c) => (
                <CheckRow key={c.name} c={c} />
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <ReinfCard r={result.reinfL} />
        <ReinfCard r={result.reinfB} />
      </div>

      {result.notes.length > 0 && (
        <Card>
          <CardHeader className="pb-1">
            <CardTitle className="text-sm">Design notes</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1.5">
            {result.notes.map((n, i) => (
              <p key={i} className="text-xs text-muted-foreground flex gap-2">
                <span className="text-foreground">•</span>
                {n}
              </p>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  )
}
