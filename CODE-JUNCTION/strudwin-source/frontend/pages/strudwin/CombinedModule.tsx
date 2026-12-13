import { useEffect, useMemo, useState } from 'react'
import { Button } from '../../lib/shadcn/button'
import { Badge } from '../../lib/shadcn/badge'
import { Card, CardContent, CardHeader, CardTitle } from '../../lib/shadcn/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../lib/shadcn/tabs'
import { Download, Loader2, RotateCcw, Wand2 } from 'lucide-react'
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts'
import { runCombined } from '../../utils/footing/combined'
import type { CombinedInputs } from '../../utils/footing/combined'
import { fmt } from '../../utils/footing/design'
import { ChecksTable, StatusBanner } from '../ui/ChecksTable'
import { ReportDoc } from '../ui/ReportDoc'
import { PlanView, SectionView } from '../ui/PlanSectionDrawing'
import { buildCsv, checksToRows, reinfToRows, downloadCsv } from '../../utils/csv'
import { registerDesignCapture } from '../ui/SavedDesigns'

export const DEFAULTS: CombinedInputs = {
  footingB: 2.2,
  footingL: 5.0,
  footingH: 700,
  col1L: 400,
  col1B: 300,
  col1X: 600,
  p1Dead: 400,
  p1Live: 200,
  m1: 0,
  col2L: 400,
  col2B: 300,
  col2X: 4400,
  p2Dead: 600,
  p2Live: 300,
  m2: 0,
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

export default function CombinedModule({ initialInputs, autoRun }: { initialInputs?: CombinedInputs | null; autoRun?: boolean | undefined }) {
  const [inputs, setInputsState] = useState<CombinedInputs>(initialInputs ?? DEFAULTS)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)

  useEffect(() => {
    registerDesignCapture(() => ({ module: 'combined', code: 'IS456', inputs: inputs as unknown as Record<string, unknown> }))
  }, [inputs])

  useEffect(() => {
    if (initialInputs) setInputsState(initialInputs)
  }, [initialInputs])

  const set = (patch: Partial<CombinedInputs>) => {
    setInputsState((p) => ({ ...p, ...patch }))
    setMsg(null)
  }

  const result = useMemo(() => runCombined(inputs), [inputs])

  // Imported briefs can trigger the auto-size on arrival.
  useEffect(() => {
    if (autoRun) {
      const out = computeAutoSize(inputs)
      if (out) {
        setInputsState((p) => ({ ...p, ...out.patch }))
        setMsg(out.msg)
      } else {
        setMsg('No feasible section found within search limits (B ≤ 6 m, h ≤ 1.5 m).')
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoRun])

  /** Auto-size search; returns the patch to apply and a message. */
  const computeAutoSize = (base: CombinedInputs): { patch: Partial<CombinedInputs>; msg: string } | null => {
    // 1. Balance the left overhang so the resultant sits at mid-length, with
    //    minimum overhangs set by bar development length beyond the end faces.
    const P = base.p1Dead + base.p1Live + base.p2Dead + base.p2Live
    const s = (base.col2X - base.col1X) / 1000
    const ldBars = (base.barDia * 0.87 * base.fy) / (4 * 1.6 * 1.2) // mm
    const overhangMin = (ldBars + 70) / 1000
    const a2 = Math.max(base.footingL - base.col2X / 1000, overhangMin + base.col2L / 2000)
    const a1Balanced = P > 0 ? s * (1 - (2 * (base.p2Dead + base.p2Live)) / P) + a2 : a2
    const a1 = Math.max(a1Balanced, overhangMin + base.col1L / 2000)
    const x1 = Math.round(a1 * 1000)
    const x2 = Math.round((a1 + s) * 1000)
    const L = Math.round((a1 + s + a2) * 100) / 100
    // 2. Smallest B that satisfies bearing, then smallest h that passes strength.
    for (let b = 0.8; b <= 6.001; b += 0.05) {
      const trial = { ...base, col1X: x1, col2X: x2, footingL: L, footingB: Math.round(b * 20) / 20 }
      const r = runCombined(trial)
      if (r.service.status === 'ok' && r.service.qMax <= base.sbc) {
        for (let h = 400; h <= 1500; h += 25) {
          if (runCombined({ ...trial, footingH: h }).overallPass) {
            return {
              patch: { footingB: trial.footingB, footingH: h, footingL: L, col1X: x1, col2X: x2 },
              msg: `Balanced overhang a1 = ${fmt(a1, 2)} m; suggested B = ${fmt(trial.footingB, 2)} m, h = ${h} mm — all checks pass.`,
            }
          }
        }
      }
    }
    return null
  }

  const autoSize = () => {
    setBusy(true)
    setMsg(null)
    setTimeout(() => {
      try {
        const out = computeAutoSize(inputs)
        if (out) {
          set(out.patch)
          setMsg(out.msg)
        } else {
          setMsg('No feasible section found within search limits (B ≤ 6 m, h ≤ 1.5 m).')
        }
      } finally {
        setBusy(false)
      }
    }, 30)
  }

  const diagramData = result.diagram.map((p) => ({
    x: Math.round(p.x * 100) / 100,
    V: Math.round(p.V * 10) / 10,
    M: Math.round(p.M * 10) / 10,
  }))

  const exportCsv = () => {
    const i = inputs
    const csv = buildCsv([
      { title: 'Strudwin — Combined footing (IS 456:2000)', rows: [['Generated', new Date().toISOString()]] },
      {
        title: 'Geometry & loads',
        rows: [
          ['Footing L x B x h (m)', `${i.footingL} x ${i.footingB} x ${i.footingH / 1000}`],
          ['Col1 L x B, from left edge (mm)', `${i.col1L} x ${i.col1B}, ${i.col1X}`],
          ['Col2 L x B, from left edge (mm)', `${i.col2L} x ${i.col2B}, ${i.col2X}`],
          ['P1 DL+LL (kN)', `${i.p1Dead} + ${i.p1Live}`],
          ['P2 DL+LL (kN)', `${i.p2Dead} + ${i.p2Live}`],
          ['Net SBC (kPa)', String(i.sbc)],
          ['fck, fy (MPa)', `${i.fck}, ${i.fy}`],
        ],
      },
      { title: 'Design checks', rows: checksToRows(result.checks) },
      { title: 'Reinforcement', rows: reinfToRows(result.reinf) },
    ])
    downloadCsv('strudwin-combined-footing.csv', csv)
  }

  const x1 = inputs.col1X / 1000
  const x2 = inputs.col2X / 1000

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-2 flex-wrap no-print">
        <Button size="sm" className="gap-2 h-8" data-autosize-combined onClick={autoSize} disabled={busy}>
          {busy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Wand2 className="w-4 h-4" />} Auto-size
        </Button>
        <Button size="sm" variant="outline" className="gap-2 h-8" onClick={() => set(DEFAULTS)}>
          <RotateCcw className="w-4 h-4" /> Reset
        </Button>
        <Button size="sm" variant="outline" className="gap-2 h-8" onClick={exportCsv}>
          <Download className="w-4 h-4" /> CSV
        </Button>
        {msg && (
          <Badge variant="outline" className="text-xs px-3 py-1.5 border-success/40 text-success bg-success/10 whitespace-normal text-left h-auto flex-1 min-w-56">
            {msg}
          </Badge>
        )}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[340px_1fr] gap-5">
        <Card className="no-print h-fit">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Combined footing — geometry &amp; loads</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3">
            <Num label="Length L" unit="m" value={inputs.footingL} step={0.1} onChange={(v) => set({ footingL: v })} />
            <Num label="Width B" unit="m" value={inputs.footingB} step={0.1} onChange={(v) => set({ footingB: v })} />
            <Num label="Thickness h" unit="mm" value={inputs.footingH} step={25} onChange={(v) => set({ footingH: v })} />
            <div className="col-span-2 grid grid-cols-2 gap-3 rounded-md border border-border p-2">
              <span className="col-span-2 text-[11px] font-semibold text-muted-foreground">COLUMN 1 (LEFT)</span>
              <Num label="Size along L" unit="mm" value={inputs.col1L} step={25} onChange={(v) => set({ col1L: v })} />
              <Num label="Size along B" unit="mm" value={inputs.col1B} step={25} onChange={(v) => set({ col1B: v })} />
              <Num label="Centre from left edge" unit="mm" value={inputs.col1X} step={25} onChange={(v) => set({ col1X: v })} />
              <Num label="DL + LL" unit="kN" value={inputs.p1Dead} step={10} onChange={(v) => set({ p1Dead: v })} />
              <Num label="LL" unit="kN" value={inputs.p1Live} step={10} onChange={(v) => set({ p1Live: v })} />
              <Num label="Moment (along L)" unit="kN·m" value={inputs.m1} step={5} onChange={(v) => set({ m1: v })} />
            </div>
            <div className="col-span-2 grid grid-cols-2 gap-3 rounded-md border border-border p-2">
              <span className="col-span-2 text-[11px] font-semibold text-muted-foreground">COLUMN 2 (RIGHT)</span>
              <Num label="Size along L" unit="mm" value={inputs.col2L} step={25} onChange={(v) => set({ col2L: v })} />
              <Num label="Size along B" unit="mm" value={inputs.col2B} step={25} onChange={(v) => set({ col2B: v })} />
              <Num label="Centre from left edge" unit="mm" value={inputs.col2X} step={25} onChange={(v) => set({ col2X: v })} />
              <Num label="DL" unit="kN" value={inputs.p2Dead} step={10} onChange={(v) => set({ p2Dead: v })} />
              <Num label="LL" unit="kN" value={inputs.p2Live} step={10} onChange={(v) => set({ p2Live: v })} />
              <Num label="Moment (along L)" unit="kN·m" value={inputs.m2} step={5} onChange={(v) => set({ m2: v })} />
            </div>
            <Num label="Net SBC" unit="kPa" value={inputs.sbc} step={5} onChange={(v) => set({ sbc: v })} />
            <Num label="fck" unit="MPa" value={inputs.fck} step={5} onChange={(v) => set({ fck: v })} />
            <Num label="fy" unit="MPa" value={inputs.fy} step={5} onChange={(v) => set({ fy: v })} />
            <Num label="Cover" unit="mm" value={inputs.cover} step={5} onChange={(v) => set({ cover: v })} />
            <Num label="γ dead" unit="" value={inputs.gammaD} step={0.05} onChange={(v) => set({ gammaD: v })} />
            <Num label="γ live" unit="" value={inputs.gammaL} step={0.05} onChange={(v) => set({ gammaL: v })} />
          </CardContent>
        </Card>

        <div>
          <Tabs defaultValue="design">
            <TabsList className="mb-4 no-print">
              <TabsTrigger value="design">Results</TabsTrigger>
              <TabsTrigger value="diagram">V / M diagram</TabsTrigger>
              <TabsTrigger value="drawing">Drawing</TabsTrigger>
              <TabsTrigger value="report">Report</TabsTrigger>
            </TabsList>

            <TabsContent value="design">
              <div className="flex flex-col gap-4">
                <StatusBanner
                  pass={result.overallPass}
                  withheld={result.checks.some((c) => c.withheld)}
                  label={result.overallPass ? 'All checks pass' : result.checks.some((c) => c.withheld) ? 'Checks withheld — contact model needs verification' : 'Design fails — revise the section'}
                />
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  {[
                    ['q max (service)', `${fmt(result.service.qMax, 1)} kPa`],
                    ['q min (service)', `${fmt(result.service.qMin, 1)} kPa`],
                    ['Resultant from left', `${fmt(result.resultantFromLeft, 2)} m`],
                    ['Factored Pu', `${fmt(result.factored.P, 0)} kN`],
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
                    <ChecksTable checks={result.checks} />
                  </CardContent>
                </Card>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {result.reinf.map((r) => (
                    <Card key={r.direction}>
                      <CardHeader className="pb-1 pt-4 px-4">
                        <CardTitle className="text-xs text-muted-foreground">{r.direction}</CardTitle>
                      </CardHeader>
                      <CardContent className="px-4 pb-4">
                        <p className="text-lg font-semibold font-mono">
                          {r.barDia} mm @ {r.spacing} mm c/c
                        </p>
                        <p className="text-xs text-muted-foreground mt-1">
                          {r.barsCount} bars · As,prov {fmt(r.AsProv, 0)} mm²/m · As,req {fmt(r.AsReq, 0)} · Mu {fmt(r.Mu, 1)} kN·m/m
                        </p>
                      </CardContent>
                    </Card>
                  ))}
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

            <TabsContent value="diagram">
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Longitudinal shear &amp; moment (factored)</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="h-72 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={diagramData} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
                        <XAxis dataKey="x" tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" tickFormatter={(v: number) => v.toFixed(1)} label={{ value: 'x from left edge (m)', position: 'insideBottomRight', offset: -2, style: { fontSize: 11 } }} />
                        <YAxis tick={{ fontSize: 11 }} stroke="hsl(var(--muted-foreground))" />
                        <Tooltip contentStyle={{ fontSize: 12, background: 'hsl(var(--popover))', border: '1px solid hsl(var(--border))', borderRadius: 8 }} />
                        <Legend wrapperStyle={{ fontSize: 11 }} />
                        <Area type="monotone" dataKey="V" name="Shear V (kN)" stroke="hsl(var(--chart-1))" fill="hsl(var(--chart-1))" fillOpacity={0.12} strokeWidth={2} isAnimationActive={false} />
                        <Area type="monotone" dataKey="M" name="Moment M (kN·m)" stroke="hsl(var(--chart-3))" fill="hsl(var(--chart-3))" fillOpacity={0.12} strokeWidth={2} isAnimationActive={false} />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                  <p className="text-[11px] text-muted-foreground mt-1">
                    Peak hogging {fmt(result.peakHogging.M, 1)} kN·m at x = {fmt(result.peakHogging.x, 2)} m (top steel); peak sagging {fmt(result.peakSagging.M, 1)} kN·m at x = {fmt(result.peakSagging.x, 2)} m (bottom steel).
                  </p>
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="drawing">
              <div className="flex flex-col gap-4">
                <div className="rounded-lg border border-border bg-card p-3">
                  <p className="text-xs font-semibold text-muted-foreground mb-2">PLAN</p>
                  <PlanView
                    spec={{
                      footings: [{ x0: 0, x1: inputs.footingL, y0: -inputs.footingB / 2, y1: inputs.footingB / 2 }],
                      columns: [
                        { cx: x1, cy: 0, w: inputs.col1L / 1000, h: inputs.col1B / 1000, label: 'C1' },
                        { cx: x2, cy: 0, w: inputs.col2L / 1000, h: inputs.col2B / 1000, label: 'C2' },
                      ],
                      dims: [
                        { from: 0, to: x1, label: `a1 = ${fmt(x1, 2)} m`, atY: -inputs.footingB / 2 - 0.35 },
                        { from: x1, to: x2, label: `s = ${fmt(x2 - x1, 2)} m`, atY: -inputs.footingB / 2 - 0.35 },
                        { from: x2, to: inputs.footingL, label: `a2 = ${fmt(inputs.footingL - x2, 2)} m`, atY: -inputs.footingB / 2 - 0.35 },
                        { from: 0, to: inputs.footingL, label: `L = ${fmt(inputs.footingL, 2)} m`, atY: -inputs.footingB / 2 - 0.9 },
                      ],
                    }}
                  />
                </div>
                <div className="rounded-lg border border-border bg-card p-3">
                  <p className="text-xs font-semibold text-muted-foreground mb-2">SECTION</p>
                  <SectionView
                    spec={{
                      width: inputs.footingB,
                      h: inputs.footingH,
                      colWidth: inputs.col1B,
                      cover: inputs.cover,
                      barDia: inputs.barDia,
                      barCount: result.reinf[0]?.barsCount ?? 12,
                      colHeightAbove: 450,
                    }}
                  />
                </div>
              </div>
            </TabsContent>

            <TabsContent value="report">
              <ReportDoc
                title="Combined Footing Design Report"
                subtitle="IS 456:2000 · IS 875 combinations · SI units"
                steps={[
                  {
                    title: 'Design data',
                    rows: [
                      ['Footing L × B × h', `${fmt(inputs.footingL, 2)} × ${fmt(inputs.footingB, 2)} × ${fmt(inputs.footingH / 1000, 2)} m`],
                      ['Column 1 (size; from left edge)', `${inputs.col1L} × ${inputs.col1B} mm; ${fmt(x1, 2)} m`],
                      ['Column 2 (size; from left edge)', `${inputs.col2L} × ${inputs.col2B} mm; ${fmt(x2, 2)} m`],
                      ['Column loads (DL + LL)', `${fmt(inputs.p1Dead + inputs.p1Live, 0)} kN and ${fmt(inputs.p2Dead + inputs.p2Live, 0)} kN`],
                      ['Net SBC / materials', `${inputs.sbc} kPa; M${inputs.fck}, Fe${inputs.fy}`],
                    ],
                  },
                  {
                    title: 'Resultant and bearing',
                    rows: [
                      ['Resultant from left edge (service)', `${fmt(result.resultantFromLeft, 3)} m`],
                      ['Service pressures', `qmax ${fmt(result.service.qMax, 1)} / qmin ${fmt(result.service.qMin, 1)} kPa (${result.service.regime})`],
                      ['Bearing check', `${fmt(result.service.qMax, 1)} ≤ ${inputs.sbc} kPa → ${result.service.qMax <= inputs.sbc ? 'OK' : 'FAIL'}`],
                      ['Factored pressures', `qmax ${fmt(result.factored.qMax, 1)} kPa (${result.factored.regime})`],
                    ],
                  },
                  {
                    title: 'Longitudinal flexure (from V/M diagram)',
                    rows: [
                      ['Peak hogging (top steel)', `${fmt(result.peakHogging.M, 1)} kN·m at x = ${fmt(result.peakHogging.x, 2)} m`],
                      ['Peak sagging (bottom steel)', `${fmt(result.peakSagging.M, 1)} kN·m at x = ${fmt(result.peakSagging.x, 2)} m`],
                      ...result.reinf.slice(0, 2).map((r): [string, string] => [r.direction, `${r.barDia} mm @ ${r.spacing} mm c/c (${fmt(r.AsProv, 0)} mm²/m)`]),
                    ],
                  },
                  {
                    title: 'Transverse design & remaining checks',
                    rows: result.reinf.slice(2).map((r): [string, string] => [r.direction, `${r.barDia} mm @ ${r.spacing} mm c/c (${fmt(r.AsProv, 0)} mm²/m)`]),
                  },
                ]}
                checks={result.checks}
                notes={result.notes}
              />
            </TabsContent>
          </Tabs>
        </div>
      </div>
    </div>
  )
}
