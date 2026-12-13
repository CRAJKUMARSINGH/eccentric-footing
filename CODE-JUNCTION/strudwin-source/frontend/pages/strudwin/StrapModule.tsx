import { useEffect, useMemo, useState } from 'react'
import { Button } from '../../lib/shadcn/button'
import { Card, CardContent, CardHeader, CardTitle } from '../../lib/shadcn/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../lib/shadcn/tabs'
import { Download, RotateCcw } from 'lucide-react'
import { runStrap } from '../../utils/footing/strap'
import type { StrapInputs } from '../../utils/footing/strap'
import { fmt } from '../../utils/footing/design'
import { ChecksTable, StatusBanner } from '../ui/ChecksTable'
import { ReportDoc } from '../ui/ReportDoc'
import { PlanView, SectionView } from '../ui/PlanSectionDrawing'
import { buildCsv, checksToRows, reinfToRows, downloadCsv } from '../../utils/csv'
import { registerDesignCapture } from '../ui/SavedDesigns'

export const DEFAULTS: StrapInputs = {
  b1: 2.4,
  l1: 3.2,
  h1: 700,
  col1L: 400,
  col1B: 300,
  e1: 550,
  p1Dead: 450,
  p1Live: 250,
  b2: 2.4,
  l2: 2.8,
  h2: 700,
  col2L: 400,
  col2B: 300,
  p2Dead: 700,
  p2Live: 350,
  strapB: 400,
  strapH: 750,
  strapSpan: 3600,
  gammaD: 1.5,
  gammaL: 1.5,
  sbc: 150,
  soilDensity: 18,
  depthBelowGrade: 1.5,
  fck: 20,
  fy: 415,
  cover: 50,
  barDia: 12,
}

function Num({ label, unit, value, step = 1, onChange }: { label: string; unit: string; value: number; step?: number; onChange: (v: number) => void }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-xs text-muted-foreground">{label}</span>
      <div className="relative">
        <input
          type="number"
          value={Number.isFinite(value) ? value : ''}
          step={step}
          onChange={(e) => onChange(parseFloat(e.target.value) || 0)}
          className="h-8 w-full rounded-md border border-input bg-background px-2.5 pr-10 text-sm"
        />
        <span className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-[11px] text-muted-foreground">{unit}</span>
      </div>
    </div>
  )
}

export default function StrapModule({ initialInputs }: { initialInputs?: StrapInputs | null }) {
  const [inputs, setInputsState] = useState<StrapInputs>(initialInputs ?? DEFAULTS)

  useEffect(() => {
    registerDesignCapture(() => ({ module: 'strap', code: 'IS456', inputs: inputs as unknown as Record<string, unknown> }))
  }, [inputs])

  useEffect(() => {
    if (initialInputs) setInputsState(initialInputs)
  }, [initialInputs])

  const set = (patch: Partial<StrapInputs>) => setInputsState((p) => ({ ...p, ...patch }))
  const result = useMemo(() => runStrap(inputs), [inputs])

  const exportCsv = () => {
    const csv = buildCsv([
      { title: 'Strudwin — Strap footing (IS 456:2000)', rows: [['Generated', new Date().toISOString()]] },
      {
        title: 'Strap mechanics',
        rows: [
          ['Strap force F (service / factored)', `${fmt(result.strapBeam.F_service, 1)} / ${fmt(result.strapBeam.F_factored, 1)} kN`],
          ['Beam shear / hogging moment', `${fmt(result.strapBeam.V, 1)} kN / ${fmt(result.strapBeam.M, 1)} kN·m`],
          ['Footing-2 resultant eccentricity e2', `${fmt(result.footing2.e2, 3)} m`],
        ],
      },
      { title: 'Design checks', rows: checksToRows([...result.footing1.checks, ...result.strapBeam.checks, ...result.footing2.checks]) },
      { title: 'Reinforcement', rows: reinfToRows([...result.footing1.reinf, ...result.footing2.reinf]) },
    ])
    downloadCsv('strudwin-strap-footing.csv', csv)
  }

  const allChecks = [...result.footing1.checks, ...result.strapBeam.checks, ...result.footing2.checks]
  const anyWithheld = allChecks.some((c) => c.withheld)

  // Plan layout (metres, from the property line at x=0):
  const outerEdgeX = Math.max(inputs.e1 / 1000 + inputs.l1 / 2, 0.01) // property line → footing-1 outer edge... actually footing outer edge sits at the property line
  // Footing 1 occupies from the property line (0) to l1; column-1 centre at l1/2 − e1 from the property line.
  const col1x = inputs.l1 / 2 - inputs.e1 / 1000
  const gap = inputs.strapSpan / 1000 - inputs.l1 / 2 - inputs.e1 / 1000 - inputs.l2 / 2
  const f2x0 = inputs.l1 + gap
  void outerEdgeX

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-2 flex-wrap no-print">
        <Button size="sm" variant="outline" className="gap-2 h-8" onClick={() => set(DEFAULTS)}>
          <RotateCcw className="w-4 h-4" /> Reset
        </Button>
        <Button size="sm" variant="outline" className="gap-2 h-8" onClick={exportCsv}>
          <Download className="w-4 h-4" /> CSV
        </Button>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[340px_1fr] gap-5">
        <Card className="no-print h-fit">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Strap footing — geometry &amp; loads</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3">
            <div className="col-span-2 grid grid-cols-2 gap-3 rounded-md border border-border p-2">
              <span className="col-span-2 text-[11px] font-semibold text-muted-foreground">FOOTING 1 — EXTERIOR (PROPERTY LINE)</span>
              <Num label="Length l1" unit="m" value={inputs.l1} step={0.1} onChange={(v) => set({ l1: v })} />
              <Num label="Width b1" unit="m" value={inputs.b1} step={0.1} onChange={(v) => set({ b1: v })} />
              <Num label="Thickness h1" unit="mm" value={inputs.h1} step={25} onChange={(v) => set({ h1: v })} />
              <Num label="Column offset e1 (to property line)" unit="mm" value={inputs.e1} step={25} onChange={(v) => set({ e1: v })} />
              <Num label="Column along l1" unit="mm" value={inputs.col1L} step={25} onChange={(v) => set({ col1L: v })} />
              <Num label="Column along b1" unit="mm" value={inputs.col1B} step={25} onChange={(v) => set({ col1B: v })} />
              <Num label="DL" unit="kN" value={inputs.p1Dead} step={10} onChange={(v) => set({ p1Dead: v })} />
              <Num label="LL" unit="kN" value={inputs.p1Live} step={10} onChange={(v) => set({ p1Live: v })} />
            </div>
            <div className="col-span-2 grid grid-cols-2 gap-3 rounded-md border border-border p-2">
              <span className="col-span-2 text-[11px] font-semibold text-muted-foreground">FOOTING 2 — INTERIOR</span>
              <Num label="Length l2" unit="m" value={inputs.l2} step={0.1} onChange={(v) => set({ l2: v })} />
              <Num label="Width b2" unit="m" value={inputs.b2} step={0.1} onChange={(v) => set({ b2: v })} />
              <Num label="Thickness h2" unit="mm" value={inputs.h2} step={25} onChange={(v) => set({ h2: v })} />
              <Num label="DL" unit="kN" value={inputs.p2Dead} step={10} onChange={(v) => set({ p2Dead: v })} />
              <Num label="LL" unit="kN" value={inputs.p2Live} step={10} onChange={(v) => set({ p2Live: v })} />
            </div>
            <div className="col-span-2 grid grid-cols-2 gap-3 rounded-md border border-border p-2">
              <span className="col-span-2 text-[11px] font-semibold text-muted-foreground">STRAP BEAM</span>
              <Num label="Width" unit="mm" value={inputs.strapB} step={25} onChange={(v) => set({ strapB: v })} />
              <Num label="Depth" unit="mm" value={inputs.strapH} step={25} onChange={(v) => set({ strapH: v })} />
              <Num label="Column centres" unit="mm" value={inputs.strapSpan} step={50} onChange={(v) => set({ strapSpan: v })} />
            </div>
            <Num label="Net SBC" unit="kPa" value={inputs.sbc} step={5} onChange={(v) => set({ sbc: v })} />
            <Num label="fck" unit="MPa" value={inputs.fck} step={5} onChange={(v) => set({ fck: v })} />
            <Num label="fy" unit="MPa" value={inputs.fy} step={5} onChange={(v) => set({ fy: v })} />
            <Num label="Cover" unit="mm" value={inputs.cover} step={5} onChange={(v) => set({ cover: v })} />
          </CardContent>
        </Card>

        <div>
          <Tabs defaultValue="design">
            <TabsList className="mb-4 no-print">
              <TabsTrigger value="design">Results</TabsTrigger>
              <TabsTrigger value="drawing">Drawing</TabsTrigger>
              <TabsTrigger value="report">Report</TabsTrigger>
            </TabsList>

            <TabsContent value="design">
              <div className="flex flex-col gap-4">
                <StatusBanner pass={result.overallPass} withheld={anyWithheld} label={result.overallPass ? 'All checks pass' : anyWithheld ? 'Checks withheld — see items marked withheld' : 'Design fails — revise the section'} />
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  {[
                    ['Strap force F (service)', `${fmt(result.strapBeam.F_service, 1)} kN`],
                    ['Strap force F (factored)', `${fmt(result.strapBeam.F_factored, 1)} kN`],
                    ['Beam V / M', `${fmt(result.strapBeam.V, 0)} kN / ${fmt(result.strapBeam.M, 0)} kN·m`],
                    ['Footing-2 eccentricity e2', `${fmt(result.footing2.e2, 3)} m`],
                  ].map(([label, value]) => (
                    <Card key={label}>
                      <CardContent className="p-4">
                        <p className="text-[11px] text-muted-foreground uppercase tracking-wide">{label}</p>
                        <p className="text-lg font-semibold font-mono">{value}</p>
                      </CardContent>
                    </Card>
                  ))}
                </div>
                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Design checks</CardTitle>
                  </CardHeader>
                  <CardContent className="px-0">
                    <ChecksTable checks={allChecks} />
                  </CardContent>
                </Card>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {[...result.footing1.reinf, ...result.footing2.reinf].map((r) => (
                    <Card key={r.direction}>
                      <CardHeader className="pb-1 pt-4 px-4">
                        <CardTitle className="text-xs text-muted-foreground">{r.direction}</CardTitle>
                      </CardHeader>
                      <CardContent className="px-4 pb-4">
                        <p className="text-lg font-semibold font-mono">
                          {r.barDia} mm @ {r.spacing} mm c/c
                        </p>
                        <p className="text-xs text-muted-foreground mt-1">
                          {r.barsCount} bars · As,prov {fmt(r.AsProv, 0)} mm²/m · As,req {fmt(r.AsReq, 0)}
                        </p>
                      </CardContent>
                    </Card>
                  ))}
                  <Card>
                    <CardHeader className="pb-1 pt-4 px-4">
                      <CardTitle className="text-xs text-muted-foreground">Strap beam — top reinforcement</CardTitle>
                    </CardHeader>
                    <CardContent className="px-4 pb-4">
                      <p className="text-xs text-muted-foreground mt-1">Hogging moment {fmt(result.strapBeam.M, 1)} kN·m at the interior column face — see check table for bar count.</p>
                    </CardContent>
                  </Card>
                </div>
                {result.notes.length > 0 && (
                  <Card>
                    <CardHeader className="pb-1">
                      <CardTitle className="text-sm">Notes</CardTitle>
                    </CardHeader>
                    <CardContent className="space-y-1.5">
                      {result.notes.map((n, i) => (
                        <p key={i} className="text-xs text-muted-foreground">• {n}</p>
                      ))}
                    </CardContent>
                  </Card>
                )}
              </div>
            </TabsContent>

            <TabsContent value="drawing">
              <div className="flex flex-col gap-4">
                <div className="rounded-lg border border-border bg-card p-3">
                  <p className="text-xs font-semibold text-muted-foreground mb-2">PLAN — PROPERTY LINE AT LEFT</p>
                  <PlanView
                    spec={{
                      footings: [
                        { x0: 0, x1: inputs.l1, y0: -inputs.b1 / 2, y1: inputs.b1 / 2, label: 'F1 (exterior)' },
                        { x0: f2x0, x1: f2x0 + inputs.l2, y0: -inputs.b2 / 2, y1: inputs.b2 / 2, label: 'F2 (interior)' },
                      ],
                      columns: [
                        { cx: col1x, cy: 0, w: inputs.col1L / 1000, h: inputs.col1B / 1000, label: 'C1' },
                        { cx: f2x0 + inputs.l2 / 2, cy: 0, w: inputs.col2L / 1000, h: inputs.col2B / 1000, label: 'C2' },
                      ],
                      beam: { x0: inputs.l1, x1: f2x0 + inputs.l2 / 2, cy: 0, w: inputs.strapB / 1000 },
                      dims: [
                        { from: 0, to: col1x, label: `col-1 centre ${fmt(col1x, 2)} m from PL`, atY: -inputs.b1 / 2 - 0.35 },
                        { from: inputs.l1, to: f2x0, label: `strap clear ${fmt(gap, 2)} m`, atY: -inputs.b1 / 2 - 0.35 },
                        { from: 0, to: f2x0 + inputs.l2, label: `overall ${fmt(f2x0 + inputs.l2, 2)} m`, atY: -inputs.b1 / 2 - 0.9 },
                      ],
                    }}
                  />
                </div>
                <div className="rounded-lg border border-border bg-card p-3">
                  <p className="text-xs font-semibold text-muted-foreground mb-2">SECTION — FOOTING 1</p>
                  <SectionView
                    spec={{
                      width: inputs.b1,
                      h: inputs.h1,
                      colWidth: inputs.col1B,
                      cover: inputs.cover,
                      barDia: inputs.barDia,
                      barCount: result.footing1.reinf[0]?.barsCount ?? 10,
                      colHeightAbove: 450,
                    }}
                  />
                </div>
              </div>
            </TabsContent>

            <TabsContent value="report">
              <ReportDoc
                title="Strap Footing Design Report"
                subtitle="IS 456:2000 · balanced-pressure strap procedure · SI units"
                steps={[
                  {
                    title: 'Design data',
                    rows: [
                      ['Footing 1 (exterior)', `${fmt(inputs.l1, 2)} × ${fmt(inputs.b1, 2)} × ${fmt(inputs.h1 / 1000, 2)} m; column offset e1 = ${fmt(inputs.e1, 0)} mm`],
                      ['Footing 2 (interior)', `${fmt(inputs.l2, 2)} × ${fmt(inputs.b2, 2)} × ${fmt(inputs.h2 / 1000, 2)} m`],
                      ['Column loads (DL + LL)', `${fmt(P1s(inputs), 0)} kN and ${fmt(P2s(inputs), 0)} kN`],
                      ['Strap beam', `${inputs.strapB} × ${inputs.strapH} mm; column centres ${fmt(inputs.strapSpan / 1000, 2)} m`],
                      ['Net SBC / materials', `${inputs.sbc} kPa; M${inputs.fck}, Fe${inputs.fy}`],
                    ],
                  },
                  {
                    title: 'Strap force from balanced-pressure statics',
                    rows: [
                      ['d (column-1 centre → strap section)', `${fmt(inputs.l1 / 2 + inputs.e1 / 1000, 2)} m`],
                      ['F = P1·e1/d (service / factored)', `${fmt(result.strapBeam.F_service, 1)} / ${fmt(result.strapBeam.F_factored, 1)} kN`],
                      ['Footing-1 pressure (uniform)', `${fmt(result.footing1.summary.qMax, 1)} kPa under (P1 + F)`],
                      ['Beam shear / hogging moment', `${fmt(result.strapBeam.V, 1)} kN / ${fmt(result.strapBeam.M, 1)} kN·m over ${fmt(result.strapBeam.clearSpan, 2)} m clear span`],
                      ['Footing-2 net load & eccentricity', `${fmt(result.footing2.summary.P, 1)} kN; e2 = ${fmt(result.footing2.e2, 3)} m`],
                    ],
                  },
                  ...['Footing 1 checks', 'Strap beam checks', 'Footing 2 checks'].map((label, idx) => ({
                    title: label,
                    paragraphs: allChecks
                      .filter((c) => (idx === 0 ? c.name.includes('Footing 1') || (idx === 0 && c.name.includes('exterior')) : idx === 1 ? c.name.includes('Strap beam') : c.name.includes('Footing 2') || c.name.includes('interior')))
                      .map((c) => `${c.name}: ${c.withheld ? 'WITHHELD' : c.pass ? 'PASS' : 'FAIL'} — demand ${c.withheld ? '—' : c.demand}, capacity ${c.withheld ? '—' : c.capacity}, utilisation ${c.withheld ? '—' : c.utilization.toFixed(2)}`),
                  })),
                ]}
                checks={allChecks}
                notes={result.notes}
              />
            </TabsContent>
          </Tabs>
        </div>
      </div>
    </div>
  )
}

// Helpers used in the report rows above
function P1s(i: StrapInputs): number {
  return i.p1Dead + i.p1Live
}
function P2s(i: StrapInputs): number {
  return i.p2Dead + i.p2Live
}
