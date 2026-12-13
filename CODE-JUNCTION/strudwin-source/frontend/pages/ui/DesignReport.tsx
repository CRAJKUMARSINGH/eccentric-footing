import { Printer } from 'lucide-react'
import type { ReactNode } from 'react'
import { Button } from '../../lib/shadcn/button'
import { Separator } from '../../lib/shadcn/separator'
import { fmt, WITHHOLD_LABEL } from '../../utils/footing/design'
import type { DesignResult } from '../../utils/footing/types'
import './report.css'

function Row({ term, value }: { term: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 text-xs py-0.5">
      <span className="text-muted-foreground">{term}</span>
      <span className="font-mono text-right">{value}</span>
    </div>
  )
}

function Step({ n, title, children }: { n: number; title: string; children: ReactNode }) {
  return (
    <section className="mb-4">
      <h3 className="text-sm font-semibold mb-1">
        {n}. {title}
      </h3>
      <div className="pl-3 border-l-2 border-border space-y-0.5">{children}</div>
    </section>
  )
}

export function DesignReport({ result }: { result: DesignResult }) {
  const { inputs, service, factored, reinfL, reinfB } = result
  const isIS = inputs.code === 'IS456'
  const Ps = inputs.deadLoad + inputs.liveLoad
  const dateStr = new Date().toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })

  return (
    <div className="print-area">
      <div className="flex items-center justify-between mb-3">
        <div>
          <h2 className="text-lg font-bold">Eccentric Footing Design Report</h2>
          <p className="text-xs text-muted-foreground">
            {isIS ? 'IS 456:2000' : 'ACI 318 (SI units)'} · generated {dateStr} ·{' '}
            {result.overallPass ? 'ALL CHECKS PASS' : 'DESIGN FAILS'}
          </p>
        </div>
        <Button variant="outline" size="sm" className="no-print gap-2" onClick={() => window.print()}>
          <Printer className="w-4 h-4" /> Print / PDF
        </Button>
      </div>

      <Step n={1} title="Design data">
        <Row term="Footing L × B × h" value={`${fmt(inputs.footingL, 2)} × ${fmt(inputs.footingB, 2)} × ${fmt(inputs.footingH / 1000, 2)} m`} />
        <Row term="Column (L × B)" value={`${fmt(inputs.colL, 0)} × ${fmt(inputs.colB, 0)} mm`} />
        <Row term="Column offset (L, B)" value={`${fmt(inputs.colOffsetL, 0)}, ${fmt(inputs.colOffsetB, 0)} mm`} />
        <Row term="Concrete" value={`${isIS ? 'fck' : "fc'"} = ${inputs.fck} MPa`} />
        <Row term="Steel" value={`fy = ${inputs.fy} MPa`} />
        <Row term="Cover / main bar" value={`${inputs.cover} mm / ${inputs.barDia} mm Ø`} />
        <Row term="Net SBC" value={`${fmt(inputs.sbc, 1)} kPa`} />
        <Row term="Load factors (D, L)" value={`${inputs.gammaD}, ${inputs.gammaL}`} />
        <Row term="Effective depths" value={`d(L) = ${fmt(result.dL, 0)} mm, d(B) = ${fmt(result.dB, 0)} mm`} />
      </Step>

      <Step n={2} title="Loads and eccentricity">
        <Row term="Service axial P" value={`${fmt(Ps, 1)} kN (D ${fmt(inputs.deadLoad, 0)} + L ${fmt(inputs.liveLoad, 0)})`} />
        <Row term="Service moments" value={`M(L) = ${fmt(inputs.momentAlongL, 1)} kN·m, M(B) = ${fmt(inputs.momentAlongB, 1)} kN·m`} />
        <Row term="Resultant e (service)" value={`eL = ${fmt(service.eL, 3)} m, eB = ${fmt(service.eB, 3)} m`} />
        <Row term="Factored Pu" value={`${fmt(factored.P, 1)} kN`} />
        <Row term="Resultant e (factored)" value={`eL = ${fmt(factored.eL, 3)} m, eB = ${fmt(factored.eB, 3)} m`} />
        <Row term="L/6, B/6 (kern limits)" value={`${fmt(inputs.footingL / 6, 3)} m, ${fmt(inputs.footingB / 6, 3)} m`} />
      </Step>

      <Step n={3} title="Bearing pressure (service, net)">
        <Row term="Regime" value={service.regime} />
        <Row term="q max" value={`${fmt(service.qMax, 1)} kPa`} />
        <Row term="q min" value={`${fmt(service.qMin, 1)} kPa`} />
        <Row term="Contact area" value={`${fmt(service.contactArea, 2)} m²`} />
        <Row term="Kern utilisation 6(eL/L + eB/B)" value={`${fmt(service.kernUtilisation, 2)} (≤ 1 full contact)`} />
        <Row term="Effective-area ratio" value={fmt(service.effectiveAreaRatio, 3)} />
        <Row term="Governing (compressed) corner" value={service.compressedCorner} />
        <Row term="Contact region" value={`${fmt(service.effectiveL, 2)} × ${fmt(service.effectiveB, 2)} m, anchored at compressed corner`} />
        <Row term="Solver shrink steps" value={String(service.steps)} />
        <Row term="Check vs net SBC" value={`${fmt(service.qMax, 1)} ≤ ${fmt(inputs.sbc, 1)} kPa → ${service.status === 'withheld' ? 'WITHHELD' : service.qMax <= inputs.sbc ? 'OK' : 'FAIL'}`} />
        {service.status === 'withheld' && (
          <p className="text-xs text-warning mt-1">⚠ {WITHHOLD_LABEL[service.withholdReason ?? 'unconverged'] ?? 'Contact model withheld.'}</p>
        )}
      </Step>

      <Step n={4} title="Design (factored) pressures">
        <Row term="Regime" value={factored.regime} />
        <Row term="q max (factored)" value={`${fmt(factored.qMax, 1)} kPa`} />
        <Row term="q min (factored)" value={`${fmt(factored.qMin, 1)} kPa`} />
        <p className="text-xs text-muted-foreground mt-1">Critical-section shears and moments are integrated exactly from this pressure field.</p>
      </Step>

      <Step n={5} title={`Flexural design — bars along L (d = ${fmt(result.dL, 0)} mm)`}>
        <Row term="Mu at column face" value={`${fmt(reinfL.Mu, 1)} kN·m/m`} />
        <Row term="As required (incl. min)" value={`${fmt(reinfL.AsReq, 0)} mm²/m (As,min = ${fmt(reinfL.AsMin, 0)})`} />
        <Row term="Provided" value={`${reinfL.barDia} mm @ ${reinfL.spacing} mm c/c = ${fmt(reinfL.AsProv, 0)} mm²/m — ${reinfL.pass ? 'OK' : 'FAIL'}`} />
        <Row term="Bars across width" value={`${reinfL.barsCount} nos.`} />
      </Step>

      <Step n={6} title={`Flexural design — bars along B (d = ${fmt(result.dB, 0)} mm)`}>
        <Row term="Mu at column face" value={`${fmt(reinfB.Mu, 1)} kN·m/m`} />
        <Row term="As required (incl. min)" value={`${fmt(reinfB.AsReq, 0)} mm²/m (As,min = ${fmt(reinfB.AsMin, 0)})`} />
        <Row term="Provided" value={`${reinfB.barDia} mm @ ${reinfB.spacing} mm c/c = ${fmt(reinfB.AsProv, 0)} mm²/m — ${reinfB.pass ? 'OK' : 'FAIL'}`} />
        <Row term="Bars across length" value={`${reinfB.barsCount} nos.`} />
      </Step>

      {result.checks
        .filter((c) => c.name.startsWith('One-way') || c.name.startsWith('Two-way') || c.name.startsWith('Development') || c.name.startsWith('Bearing'))
        .map((c, i) => (
          <Step key={c.name} n={7 + i} title={c.name}>
            <Row term="Demand" value={c.demand} />
            <Row term="Capacity" value={c.capacity} />
            <Row term="Utilisation" value={`${fmt(c.utilization, 2)} → ${c.pass ? 'OK' : 'FAIL'}`} />
            {c.detail && <p className="text-xs text-muted-foreground">{c.detail}</p>}
          </Step>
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
          {result.checks.map((c) => (
            <tr key={c.name} className="border-b border-border/60">
              <td className="py-1 pr-2">{c.name}</td>
              <td className="py-1 pr-2 font-mono">{c.demand}</td>
              <td className="py-1 pr-2 font-mono">{c.capacity}</td>
              <td className="py-1 pr-2 font-mono">{fmt(c.utilization, 2)}</td>
              <td className={`py-1 font-medium ${c.withheld ? 'text-warning' : c.pass ? 'text-success' : 'text-destructive'}`}>
                {c.withheld ? 'WITHHELD' : c.pass ? 'PASS' : 'FAIL'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {result.notes.length > 0 && (
        <div className="mt-4">
          <h3 className="text-sm font-semibold mb-1">Notes</h3>
          {result.notes.map((n, i) => (
            <p key={i} className="text-xs text-muted-foreground">
              • {n}
            </p>
          ))}
        </div>
      )}

      <p className="text-[11px] text-muted-foreground mt-4">
        This report is a preliminary design aid. Pressures use the net approach (footing self-weight and overburden excluded);
        biaxial partial contact is solved with the anchored-rectangle compression-only model
        (linear pressure plane, tension edges shrunk to q = 0). Verify all outputs against the
        governing code and a qualified engineer's review.
      </p>
    </div>
  )
}
