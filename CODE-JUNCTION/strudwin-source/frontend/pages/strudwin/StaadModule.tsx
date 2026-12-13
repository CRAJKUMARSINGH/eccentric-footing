import { useMemo, useEffect, useState } from 'react'
import { Button } from '../../lib/shadcn/button'
import { Card, CardContent, CardHeader, CardTitle } from '../../lib/shadcn/card'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../lib/shadcn/tabs'
import { Download, FileCode2, RotateCcw } from 'lucide-react'
import { generateShearWall, generateLiftCore, generateStaircase, generateSunshade } from '../../utils/staad/generators'
import type { ShearWallInputs, LiftCoreInputs, StairInputs, SunshadeInputs, StaadFile } from '../../utils/staad/generators'
import { downloadText } from '../../utils/staad/builder'
import { registerDesignCapture } from '../ui/SavedDesigns'
import type { BriefResult } from '../../utils/import/txt'

type StaadType = 'shearWall' | 'liftCore' | 'staircase' | 'sunshade'

const SHEAR_WALL_DEFAULTS: ShearWallInputs = {
  wallLength: 4.0, wallHeight: 3.2, thickness: 200, meshX: 8, meshZ: 6, fck: 25,
  topDead: 150, topLive: 60, lateral: 120,
}
const LIFT_CORE_DEFAULTS: LiftCoreInputs = {
  coreLength: 2.6, coreWidth: 2.2, wallThickness: 200, storeyHeight: 3.2, meshX: 5, meshZ: 6, fck: 25,
  floorDead: 450, floorLive: 150, lateral: 180,
}
const STAIR_DEFAULTS: StairInputs = {
  waist: 150, width: 1.5, bottomLanding: 1.3, topLanding: 1.3, rise: 160, tread: 280, steps: 10, fck: 20,
  finishLoad: 2.5, liveLoad: 3,
}
const SUNSHADE_DEFAULTS: SunshadeInputs = {
  bandLength: 9.0, projection: 0.9, thickness: 100, columnSpacing: 3.0, columnSize: 300,
  beamWidth: 230, beamDepth: 450, stubHeight: 2.7, fck: 20, finishLoad: 1.5,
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

export default function StaadModule({ preload }: { preload?: BriefResult | null | undefined }) {
  const [type, setType] = useState<StaadType>(preload?.shearWall ? 'shearWall' : preload?.liftCore ? 'liftCore' : preload?.stair ? 'staircase' : preload?.sunshade ? 'sunshade' : 'shearWall')
  useEffect(() => {
    // The STAAD module holds generated files, not design inputs — disable saving.
    registerDesignCapture(() => null)
    // A brief routed from the Import module generates its file immediately.
    if (preload?.shearWall) setGenerated(generateShearWall(preload.shearWall))
    else if (preload?.liftCore) setGenerated(generateLiftCore(preload.liftCore))
    else if (preload?.stair) setGenerated(generateStaircase(preload.stair))
    else if (preload?.sunshade) setGenerated(generateSunshade(preload.sunshade))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  const [sw, setSw] = useState<ShearWallInputs>(preload?.shearWall ?? SHEAR_WALL_DEFAULTS)
  const [lc, setLc] = useState<LiftCoreInputs>(preload?.liftCore ?? LIFT_CORE_DEFAULTS)
  const [st, setSt] = useState<StairInputs>(preload?.stair ?? STAIR_DEFAULTS)
  const [ss, setSs] = useState<SunshadeInputs>(preload?.sunshade ?? SUNSHADE_DEFAULTS)
  const [generated, setGenerated] = useState<StaadFile | null>(null)

  const file = useMemo<StaadFile | null>(() => {
    if (!generated) return null
    return generated
  }, [generated])

  const set = <T,>(setter: (f: (p: T) => T) => void) => (patch: Partial<T>) => setter((p) => ({ ...p, ...patch }))

  const generate = () => {
    if (type === 'shearWall') setGenerated(generateShearWall(sw))
    else if (type === 'liftCore') setGenerated(generateLiftCore(lc))
    else if (type === 'staircase') setGenerated(generateStaircase(st))
    else setGenerated(generateSunshade(ss))
  }

  const reset = () => {
    if (type === 'shearWall') setSw(SHEAR_WALL_DEFAULTS)
    else if (type === 'liftCore') setLc(LIFT_CORE_DEFAULTS)
    else if (type === 'staircase') setSt(STAIR_DEFAULTS)
    else setSs(SUNSHADE_DEFAULTS)
    setGenerated(null)
  }

  const titles: Record<StaadType, string> = {
    shearWall: 'Shear wall',
    liftCore: 'Lift core',
    staircase: 'Staircase',
    sunshade: 'Sunshade (chhajja)',
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center gap-2 flex-wrap no-print">
        <Button size="sm" className="gap-2 h-8" onClick={generate}>
          <FileCode2 className="w-4 h-4" /> Generate STAAD file
        </Button>
        <Button size="sm" variant="outline" className="gap-2 h-8" onClick={reset}>
          <RotateCcw className="w-4 h-4" /> Reset
        </Button>
        {file && (
          <Button size="sm" variant="outline" className="gap-2 h-8" onClick={() => downloadText(file.filename, file.text)}>
            <Download className="w-4 h-4" /> Download {file.filename}
          </Button>
        )}
      </div>

      <Tabs value={type} onValueChange={(v) => { setType(v as StaadType); setGenerated(null) }}>
        <TabsList className="no-print flex-wrap h-auto">
          {(Object.keys(titles) as StaadType[]).map((t) => (
            <TabsTrigger key={t} value={t} className="text-xs px-3">{titles[t]}</TabsTrigger>
          ))}
        </TabsList>

        <div className="grid grid-cols-1 xl:grid-cols-[360px_1fr] gap-5 mt-4">
          <div className="flex flex-col gap-4 no-print">
            <TabsContent value="shearWall" className="mt-0">
              <Card>
                <CardHeader className="pb-2"><CardTitle className="text-sm">Shear wall — in-plane panel</CardTitle></CardHeader>
                <CardContent className="grid grid-cols-2 gap-3">
                  <Num label="Wall length" unit="m" value={sw.wallLength} step={0.1} onChange={(v) => set<typeof sw>(setSw)({ wallLength: v })} />
                  <Num label="Wall height" unit="m" value={sw.wallHeight} step={0.1} onChange={(v) => set<typeof sw>(setSw)({ wallHeight: v })} />
                  <Num label="Thickness" unit="mm" value={sw.thickness} step={25} onChange={(v) => set<typeof sw>(setSw)({ thickness: v })} />
                  <Num label="fck" unit="MPa" value={sw.fck} step={5} onChange={(v) => set<typeof sw>(setSw)({ fck: v })} />
                  <Num label="Top DL (line load)" unit="kN/m" value={sw.topDead} step={10} onChange={(v) => set<typeof sw>(setSw)({ topDead: v })} />
                  <Num label="Top LL" unit="kN/m" value={sw.topLive} step={10} onChange={(v) => set<typeof sw>(setSw)({ topLive: v })} />
                  <Num label="Lateral load (in-plane)" unit="kN" value={sw.lateral} step={10} onChange={(v) => set<typeof sw>(setSw)({ lateral: v })} />
                  <Num label="Mesh along length" unit="div" value={sw.meshX} step={1} onChange={(v) => set<typeof sw>(setSw)({ meshX: Math.max(2, Math.round(v)) })} />
                  <Num label="Mesh along height" unit="div" value={sw.meshZ} step={1} onChange={(v) => set<typeof sw>(setSw)({ meshZ: Math.max(2, Math.round(v)) })} />
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="liftCore" className="mt-0">
              <Card>
                <CardHeader className="pb-2"><CardTitle className="text-sm">Lift core — U-shaped walls</CardTitle></CardHeader>
                <CardContent className="grid grid-cols-2 gap-3">
                  <Num label="Core length (X)" unit="m" value={lc.coreLength} step={0.1} onChange={(v) => set<typeof lc>(setLc)({ coreLength: v })} />
                  <Num label="Core width (Z)" unit="m" value={lc.coreWidth} step={0.1} onChange={(v) => set<typeof lc>(setLc)({ coreWidth: v })} />
                  <Num label="Wall thickness" unit="mm" value={lc.wallThickness} step={25} onChange={(v) => set<typeof lc>(setLc)({ wallThickness: v })} />
                  <Num label="Storey height" unit="m" value={lc.storeyHeight} step={0.1} onChange={(v) => set<typeof lc>(setLc)({ storeyHeight: v })} />
                  <Num label="Floor DL" unit="kN" value={lc.floorDead} step={10} onChange={(v) => set<typeof lc>(setLc)({ floorDead: v })} />
                  <Num label="Floor LL" unit="kN" value={lc.floorLive} step={10} onChange={(v) => set<typeof lc>(setLc)({ floorLive: v })} />
                  <Num label="Lateral load (along X)" unit="kN" value={lc.lateral} step={10} onChange={(v) => set<typeof lc>(setLc)({ lateral: v })} />
                  <Num label="fck" unit="MPa" value={lc.fck} step={5} onChange={(v) => set<typeof lc>(setLc)({ fck: v })} />
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="staircase" className="mt-0">
              <Card>
                <CardHeader className="pb-2"><CardTitle className="text-sm">Staircase — waist + landings</CardTitle></CardHeader>
                <CardContent className="grid grid-cols-2 gap-3">
                  <Num label="Waist thickness" unit="mm" value={st.waist} step={10} onChange={(v) => set<typeof st>(setSt)({ waist: v })} />
                  <Num label="Flight width" unit="m" value={st.width} step={0.1} onChange={(v) => set<typeof st>(setSt)({ width: v })} />
                  <Num label="Bottom landing" unit="m" value={st.bottomLanding} step={0.1} onChange={(v) => set<typeof st>(setSt)({ bottomLanding: v })} />
                  <Num label="Top landing" unit="m" value={st.topLanding} step={0.1} onChange={(v) => set<typeof st>(setSt)({ topLanding: v })} />
                  <Num label="Riser" unit="mm" value={st.rise} step={10} onChange={(v) => set<typeof st>(setSt)({ rise: v })} />
                  <Num label="Tread" unit="mm" value={st.tread} step={10} onChange={(v) => set<typeof st>(setSt)({ tread: v })} />
                  <Num label="Number of treads" unit="nos" value={st.steps} step={1} onChange={(v) => set<typeof st>(setSt)({ steps: Math.max(2, Math.round(v)) })} />
                  <Num label="fck" unit="MPa" value={st.fck} step={5} onChange={(v) => set<typeof st>(setSt)({ fck: v })} />
                  <Num label="Finishes + steps load" unit="kN/m²" value={st.finishLoad} step={0.25} onChange={(v) => set<typeof st>(setSt)({ finishLoad: v })} />
                  <Num label="Live load (IS 875)" unit="kN/m²" value={st.liveLoad} step={0.5} onChange={(v) => set<typeof st>(setSt)({ liveLoad: v })} />
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="sunshade" className="mt-0">
              <Card>
                <CardHeader className="pb-2"><CardTitle className="text-sm">Sunshade — cantilever chhajja</CardTitle></CardHeader>
                <CardContent className="grid grid-cols-2 gap-3">
                  <Num label="Band length" unit="m" value={ss.bandLength} step={0.5} onChange={(v) => set<typeof ss>(setSs)({ bandLength: v })} />
                  <Num label="Projection" unit="m" value={ss.projection} step={0.1} onChange={(v) => set<typeof ss>(setSs)({ projection: v })} />
                  <Num label="Slab thickness" unit="mm" value={ss.thickness} step={10} onChange={(v) => set<typeof ss>(setSs)({ thickness: v })} />
                  <Num label="Column spacing" unit="m" value={ss.columnSpacing} step={0.25} onChange={(v) => set<typeof ss>(setSs)({ columnSpacing: v })} />
                  <Num label="Column size (square)" unit="mm" value={ss.columnSize} step={25} onChange={(v) => set<typeof ss>(setSs)({ columnSize: v })} />
                  <Num label="Beam width × depth" unit="mm" value={ss.beamWidth} step={10} onChange={(v) => set<typeof ss>(setSs)({ beamWidth: v })} />
                  <Num label="Beam depth" unit="mm" value={ss.beamDepth} step={25} onChange={(v) => set<typeof ss>(setSs)({ beamDepth: v })} />
                  <Num label="Column stub height" unit="m" value={ss.stubHeight} step={0.1} onChange={(v) => set<typeof ss>(setSs)({ stubHeight: v })} />
                  <Num label="fck" unit="MPa" value={ss.fck} step={5} onChange={(v) => set<typeof ss>(setSs)({ fck: v })} />
                  <Num label="Finish load on shade" unit="kN/m²" value={ss.finishLoad} step={0.25} onChange={(v) => set<typeof ss>(setSs)({ finishLoad: v })} />
                </CardContent>
              </Card>
            </TabsContent>
          </div>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">{file ? file.title : `${titles[type]} — STAAD input file`}</CardTitle>
            </CardHeader>
            <CardContent>
              {file ? (
                <div className="flex flex-col gap-3">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-1">
                    {file.summary.map(([k, v]) => (
                      <p key={k} className="text-xs"><span className="text-muted-foreground">{k}: </span><span className="font-mono">{v}</span></p>
                    ))}
                  </div>
                  <pre className="text-[11px] leading-4 font-mono bg-muted rounded-md p-3 overflow-auto max-h-[520px] whitespace-pre">{file.text}</pre>
                  <p className="text-[11px] text-muted-foreground">
                    Download and open directly in STAAD.Pro (File → Open .STD), or paste into the STAAD editor. Includes IS 875 load cases and 1.5(DL+LL) / 1.2(DL+LL+WL) / 1.5(DL+WL) combinations where applicable, followed by PERFORM ANALYSIS.
                  </p>
                </div>
              ) : (
                <p className="text-sm text-muted-foreground">
                  Choose a structure, fill in the parameters and press <strong>Generate STAAD file</strong>. Strudwin builds the
                  nodes, plate/member incidences, IS 456 concrete material, supports, load cases and combinations as a
                  ready-to-run .STD command file.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </Tabs>
    </div>
  )
}
