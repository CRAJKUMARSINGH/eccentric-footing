import { Label } from '../../lib/shadcn/label'
import { Input } from '../../lib/shadcn/input'
import { Switch } from '../../lib/shadcn/switch'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../../lib/shadcn/select'
import { Card, CardContent, CardHeader, CardTitle } from '../../lib/shadcn/card'
import type { FootingInputs } from '../../utils/footing/types'

export const LOAD_COMBOS: Array<{ id: string; label: string; gammaD: number; gammaL: number; gammaW: number }> = [
  { id: 'DL_LL', label: '1.5 (DL + LL)', gammaD: 1.5, gammaL: 1.5, gammaW: 0 },
  { id: 'DL_LL_WL', label: '1.2 (DL + LL + WL)', gammaD: 1.2, gammaL: 1.2, gammaW: 1.2 },
  { id: 'DL_WL', label: '1.5 (DL + WL)', gammaD: 1.5, gammaL: 0, gammaW: 1.5 },
]

export function comboIdOf(inputs: FootingInputs): string {
  const hit = LOAD_COMBOS.find((c) => c.gammaD === inputs.gammaD && c.gammaL === inputs.gammaL && c.gammaW === (inputs.gammaW ?? 0))
  return hit?.id ?? 'custom'
}

interface NumFieldProps {
  label: string
  unit: string
  value: number
  onChange: (v: number) => void
  step?: number
  min?: number
}

function NumField({ label, unit, value, onChange, step = 1, min = 0 }: NumFieldProps) {
  return (
    <div className="flex flex-col gap-1">
      <Label className="text-xs text-muted-foreground">{label}</Label>
      <div className="relative">
        <Input
          type="number"
          value={Number.isFinite(value) ? value : ''}
          step={step}
          min={min}
          onChange={(e) => {
            const v = parseFloat(e.target.value)
            onChange(Number.isFinite(v) ? v : 0)
          }}
          className="pr-12 h-8 text-sm"
        />
        <span className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-[11px] text-muted-foreground">
          {unit}
        </span>
      </div>
    </div>
  )
}

interface Props {
  inputs: FootingInputs
  setInputs: (patch: Partial<FootingInputs>) => void
  requireKern: boolean
  setRequireKern: (v: boolean) => void
}

export function FootingInputPanel({ inputs, setInputs, requireKern, setRequireKern }: Props) {
  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Footing geometry</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-3">
          <NumField label="Length L (eccentricity axis)" unit="m" value={inputs.footingL} step={0.1} onChange={(v) => setInputs({ footingL: v })} />
          <NumField label="Width B" unit="m" value={inputs.footingB} step={0.1} onChange={(v) => setInputs({ footingB: v })} />
          <NumField label="Thickness h" unit="mm" value={inputs.footingH} step={25} onChange={(v) => setInputs({ footingH: v })} />
          <NumField label="Column along L" unit="mm" value={inputs.colL} step={25} onChange={(v) => setInputs({ colL: v })} />
          <NumField label="Column along B" unit="mm" value={inputs.colB} step={25} onChange={(v) => setInputs({ colB: v })} />
          <NumField label="Column offset along L" unit="mm" value={inputs.colOffsetL} step={10} onChange={(v) => setInputs({ colOffsetL: v })} />
          <NumField label="Column offset along B" unit="mm" value={inputs.colOffsetB} step={10} onChange={(v) => setInputs({ colOffsetB: v })} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Service loads (from column)</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-3">
          <NumField label="Dead load" unit="kN" value={inputs.deadLoad} step={10} onChange={(v) => setInputs({ deadLoad: v })} />
          <NumField label="Live load" unit="kN" value={inputs.liveLoad} step={10} onChange={(v) => setInputs({ liveLoad: v })} />
          <NumField label="Wind / special axial" unit="kN" value={inputs.windLoad} step={10} onChange={(v) => setInputs({ windLoad: v })} />
          <NumField label="Wind moment (along L)" unit="kN·m" value={inputs.windMomentL} step={5} onChange={(v) => setInputs({ windMomentL: v })} />
          <NumField label="Moment → eccentricity along L" unit="kN·m" value={inputs.momentAlongL} step={5} onChange={(v) => setInputs({ momentAlongL: v })} />
          <NumField label="Moment → eccentricity along B" unit="kN·m" value={inputs.momentAlongB} step={5} onChange={(v) => setInputs({ momentAlongB: v })} />
          <div className="col-span-2">
            <Label className="text-xs text-muted-foreground">IS 875 load combination (factored)</Label>
            <Select
              value={comboIdOf(inputs)}
              onValueChange={(id) => {
                const c = LOAD_COMBOS.find((x) => x.id === id)
                if (c) setInputs({ gammaD: c.gammaD, gammaL: c.gammaL, gammaW: c.gammaW })
              }}
            >
              <SelectTrigger className="h-8 text-sm mt-1">
                <SelectValue placeholder="Combination" />
              </SelectTrigger>
              <SelectContent>
                {LOAD_COMBOS.map((c) => (
                  <SelectItem key={c.id} value={c.id} className="text-sm">
                    {c.label}
                  </SelectItem>
                ))}
                <SelectItem value="custom" disabled className="text-sm">
                  Custom factors ({inputs.gammaD}D + {inputs.gammaL}L + {inputs.gammaW ?? 0}W)
                </SelectItem>
              </SelectContent>
            </Select>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Soil</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-3">
          <NumField label="Net allowable bearing pressure" unit="kPa" value={inputs.sbc} step={5} onChange={(v) => setInputs({ sbc: v })} />
          <NumField label="Soil unit weight" unit="kN/m³" value={inputs.soilDensity} step={0.5} onChange={(v) => setInputs({ soilDensity: v })} />
          <NumField label="Founding depth" unit="m" value={inputs.depthBelowGrade} step={0.25} onChange={(v) => setInputs({ depthBelowGrade: v })} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">Materials &amp; reinforcement</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-3">
          <NumField label={inputs.code === 'IS456' ? 'Concrete fck (cube)' : "Concrete fc' (cylinder)"} unit="MPa" value={inputs.fck} step={5} onChange={(v) => setInputs({ fck: v })} />
          <NumField label="Steel fy" unit="MPa" value={inputs.fy} step={5} onChange={(v) => setInputs({ fy: v })} />
          <NumField label="Clear cover (bottom)" unit="mm" value={inputs.cover} step={5} onChange={(v) => setInputs({ cover: v })} />
          <NumField label="Main bar diameter" unit="mm" value={inputs.barDia} step={2} onChange={(v) => setInputs({ barDia: v })} />
          <div className="col-span-2 flex items-center justify-between rounded-md border border-border px-3 py-2">
            <div>
              <Label className="text-xs">Keep resultant within the middle third</Label>
              <p className="text-[11px] text-muted-foreground">Auto-design only chooses sizes with full contact</p>
            </div>
            <Switch checked={requireKern} onCheckedChange={setRequireKern} />
          </div>
        </CardContent>
      </Card>
    </div>
  )
}
