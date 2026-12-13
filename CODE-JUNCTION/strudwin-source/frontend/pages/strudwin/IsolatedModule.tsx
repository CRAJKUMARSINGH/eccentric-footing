import { useEffect, useMemo, useState } from 'react'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../lib/shadcn/tabs'
import { Button } from '../../lib/shadcn/button'
import { Badge } from '../../lib/shadcn/badge'
import { Download, Loader2, RotateCcw, Wand2 } from 'lucide-react'
import type { FootingInputs } from '../../utils/footing/types'
import { runDesign, autoDesign, autoDesignWithMaterials } from '../../utils/footing'
import { fmt } from '../../utils/footing/design'
import { FootingInputPanel, comboIdOf, LOAD_COMBOS } from '../ui/FootingInputPanel'
import { ResultsPanel } from '../ui/ResultsPanel'
import { DesignReport } from '../ui/DesignReport'
import { PlanView, SectionView } from '../ui/PlanSectionDrawing'
import { buildCsv, checksToRows, reinfToRows, downloadCsv } from '../../utils/csv'
import { registerDesignCapture } from '../ui/SavedDesigns'
import { ISOLATED_DEFAULTS } from '../../utils/footing/defaults'

interface Props {
  initialInputs?: FootingInputs | null
  autoRun?: { size: boolean; materials: boolean; kern: boolean } | undefined
}

export default function IsolatedModule({ initialInputs, autoRun }: Props) {
  const [inputs, setInputsState] = useState<FootingInputs>(initialInputs ?? ISOLATED_DEFAULTS)
  const [requireKern, setRequireKern] = useState(false)
  const [autoMaterials, setAutoMaterials] = useState(false)
  const [autoBusy, setAutoBusy] = useState(false)
  const [autoMsg, setAutoMsg] = useState<string | null>(null)

  useEffect(() => {
    registerDesignCapture(() => ({ module: 'isolated', code: inputs.code, inputs: inputs as unknown as Record<string, unknown> }))
  }, [inputs])

  useEffect(() => {
    if (initialInputs) setInputsState(initialInputs)
  }, [initialInputs])

  const setInputs = (patch: Partial<FootingInputs>) => {
    setInputsState((prev) => ({ ...prev, ...patch }))
    setAutoMsg(null)
  }

  const result = useMemo(() => runDesign(inputs), [inputs])

  /** Run the auto-design search; returns the patch to apply and a message. */
  const runAuto = (base: FootingInputs, useMaterials: boolean, kern: boolean): { patch: Partial<FootingInputs>; msg: string } | null => {
    if (useMaterials) {
      const best = autoDesignWithMaterials(base, { requireKern: kern, grades: [20, 25, 30, 35], steels: [415, 500] })
      if (best) {
        return {
          patch: { footingB: best.footingB, footingL: best.footingL, footingH: best.footingH, barDia: best.barDia, fck: best.fck, fy: best.fy },
          msg: `Suggested ${fmt(best.footingL, 2)} × ${fmt(best.footingB, 2)} × ${fmt(best.footingH / 1000, 2)} m, M${best.fck}/Fe${best.fy}, ${best.barDia} mm Ø bars — concrete ${fmt(best.volume, 2)} m³, all checks pass.`,
        }
      }
      return null
    }
    const best = autoDesign(base, { requireKern: kern })
    if (best) {
      return {
        patch: { footingB: best.footingB, footingL: best.footingL, footingH: best.footingH },
        msg: `Suggested ${fmt(best.footingL, 2)} × ${fmt(best.footingB, 2)} × ${fmt(best.footingH / 1000, 2)} m (concrete ${fmt(best.volume, 2)} m³) — all checks pass.`,
      }
    }
    return null
  }

  // Imported briefs can trigger the automation on arrival.
  useEffect(() => {
    if (autoRun?.size) {
      setRequireKern(autoRun.kern)
      setAutoMaterials(autoRun.materials)
      const out = runAuto(inputs, autoRun.materials, autoRun.kern)
      if (out) {
        setInputsState((p) => ({ ...p, ...out.patch }))
        setAutoMsg(out.msg)
      } else {
        setAutoMsg('Auto-design found no feasible section within the search limits.')
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleAutoDesign = () => {
    setAutoBusy(true)
    setAutoMsg(null)
    setTimeout(() => {
      try {
        const out = runAuto(inputs, autoMaterials, requireKern)
        if (out) {
          setInputsState((p) => ({ ...p, ...out.patch }))
          setAutoMsg(out.msg)
        } else {
          setAutoMsg('No feasible section found within the search limits (B ≤ 12 m, h ≤ 1.5 m). Increase SBC or reduce loads.')
        }
      } finally {
        setAutoBusy(false)
      }
    }, 30)
  }

  const handleReset = () => {
    setInputsState(ISOLATED_DEFAULTS)
    setAutoMsg(null)
  }

  const exportCsv = () => {
    const i = inputs
    const csv = buildCsv([
      {
        title: 'Strudwin — Eccentric isolated footing (IS 456:2000)',
        rows: [
          ['Generated', new Date().toISOString()],
          ['Load combination', LOAD_COMBOS.find((c) => c.id === comboIdOf(i))?.label ?? 'custom'],
        ],
      },
      {
        title: 'Geometry & loads',
        rows: [
          ['Footing L x B x h (m)', `${i.footingL} x ${i.footingB} x ${i.footingH / 1000}`],
          ['Column L x B (mm)', `${i.colL} x ${i.colB}`],
          ['Column offset L, B (mm)', `${i.colOffsetL}, ${i.colOffsetB}`],
          ['DL, LL, WL (kN)', `${i.deadLoad}, ${i.liveLoad}, ${i.windLoad}`],
          ['M along L, B (kN·m)', `${i.momentAlongL}, ${i.momentAlongB}`],
          ['Factors D/L/W', `${i.gammaD}/${i.gammaL}/${i.gammaW ?? 0}`],
          ['Net SBC (kPa)', String(i.sbc)],
          ['fck, fy (MPa)', `${i.fck}, ${i.fy}`],
          ['Cover (mm)', String(i.cover)],
        ],
      },
      { title: 'Design checks (name; status | demand | capacity | utilisation | detail)', rows: checksToRows(result.checks) },
      { title: 'Reinforcement', rows: reinfToRows([result.reinfL, result.reinfB]) },
    ])
    downloadCsv('strudwin-isolated-footing.csv', csv)
  }

  const contact = result.service.status === 'ok'
    ? {
        x0: result.service.eL === 0 ? -inputs.footingL / 2 : (result.service.compressedCorner.includes('−L') ? -inputs.footingL / 2 : inputs.footingL / 2 - result.service.effectiveL),
        x1: result.service.eL === 0 ? inputs.footingL / 2 : (result.service.compressedCorner.includes('−L') ? -inputs.footingL / 2 + result.service.effectiveL : inputs.footingL / 2),
        y0: -inputs.footingB / 2,
        y1: inputs.footingB / 2,
      }
    : undefined

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-2 flex-wrap no-print">
        <Button size="sm" className="gap-2 h-8" onClick={handleAutoDesign} disabled={autoBusy}>
          {autoBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Wand2 className="w-4 h-4" />}
          Auto-design{autoMaterials ? ' (materials too)' : ''}
        </Button>
        <Button size="sm" variant="outline" className="gap-2 h-8" onClick={handleReset}>
          <RotateCcw className="w-4 h-4" /> Reset
        </Button>
        <Button size="sm" variant="outline" className="gap-2 h-8" onClick={exportCsv}>
          <Download className="w-4 h-4" /> CSV
        </Button>
        <Badge variant="outline" className="text-xs h-8 px-3 cursor-pointer" onClick={() => setAutoMaterials((v) => !v)}>
          {autoMaterials ? '✓ ' : ''}Auto-select grade / steel / bars
        </Badge>
        {autoMsg && (
          <Badge variant="outline" className="text-xs px-3 py-1.5 border-success/40 text-success bg-success/10 whitespace-normal text-left h-auto flex-1 min-w-56">
            {autoMsg}
          </Badge>
        )}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-[340px_1fr] gap-5">
        <div className="no-print">
          <FootingInputPanel inputs={inputs} setInputs={setInputs} requireKern={requireKern} setRequireKern={setRequireKern} />
        </div>

        <div>
          <Tabs defaultValue="design">
            <TabsList className="mb-4 no-print">
              <TabsTrigger value="design">Design results</TabsTrigger>
              <TabsTrigger value="drawing">Drawing</TabsTrigger>
              <TabsTrigger value="report">Calculation report</TabsTrigger>
            </TabsList>
            <TabsContent value="design">
              <ResultsPanel result={result} />
            </TabsContent>
            <TabsContent value="drawing">
              <div className="flex flex-col gap-4">
                <div className="rounded-lg border border-border bg-card p-3">
                  <p className="text-xs font-semibold text-muted-foreground mb-2">PLAN — FOOTING AT {fmt(inputs.depthBelowGrade, 2)} m BELOW GRADE</p>
                  <PlanView
                    spec={{
                      footings: [{ x0: 0, x1: inputs.footingL, y0: -inputs.footingB / 2, y1: inputs.footingB / 2 }],
                      columns: [{ cx: inputs.footingL / 2 + inputs.colOffsetL / 1000, cy: inputs.colOffsetB / 1000, w: inputs.colL / 1000, h: inputs.colB / 1000, label: 'COL' }],
                      contact,
                      dims: [
                        { from: 0, to: inputs.footingL, label: `L = ${fmt(inputs.footingL, 2)} m`, atY: -inputs.footingB / 2 - 0.35 },
                        { from: inputs.footingL / 2 + inputs.colOffsetL / 1000 - inputs.colL / 2000, to: inputs.footingL / 2 + inputs.colOffsetL / 1000 + inputs.colL / 2000, label: `${inputs.colL}`, atY: inputs.footingB / 2 + 0.35, side: 'above' },
                        { from: 0, to: inputs.footingL / 2 + inputs.colOffsetL / 1000, label: `${fmt(inputs.footingL / 2 + inputs.colOffsetL / 1000, 2)} m`, atY: -inputs.footingB / 2 - 0.85 },
                      ],
                    }}
                  />
                </div>
                <div className="rounded-lg border border-border bg-card p-3">
                  <p className="text-xs font-semibold text-muted-foreground mb-2">SECTION — BARS ALONG L IN THE BOTTOM LAYER</p>
                  <SectionView
                    spec={{
                      width: inputs.footingB,
                      h: inputs.footingH,
                      colWidth: inputs.colB,
                      cover: inputs.cover,
                      barDia: inputs.barDia,
                      barCount: result.reinfB.barsCount,
                      colHeightAbove: 450,
                    }}
                  />
                </div>
              </div>
            </TabsContent>
            <TabsContent value="report">
              <DesignReport result={result} />
            </TabsContent>
          </Tabs>
        </div>
      </div>
    </div>
  )
}
