import { useState } from 'react'
import { Button } from '../lib/shadcn/button'
import { Footprints, Link2, Layers, Boxes, FileUp, Archive } from 'lucide-react'
import type { FootingInputs } from '../utils/footing/types'
import type { CombinedInputs } from '../utils/footing/combined'
import type { StrapInputs } from '../utils/footing/strap'
import { ISOLATED_DEFAULTS } from '../utils/footing/defaults'
import { DEFAULTS as COMBINED_DEFAULTS } from './strudwin/CombinedModule'
import { DEFAULTS as STRAP_DEFAULTS } from './strudwin/StrapModule'
import IsolatedModule from './strudwin/IsolatedModule'
import CombinedModule from './strudwin/CombinedModule'
import StrapModule from './strudwin/StrapModule'
import StaadModule from './strudwin/StaadModule'
import ImportModule from './strudwin/ImportModule'
import { SavedDesigns } from './ui/SavedDesigns'
import { SOURCE_BUNDLE } from '../utils/sourceBundle'
import { makeZip, downloadBlob } from '../utils/zip'
import type { BriefResult } from '../utils/import/txt'

type ModuleId = 'isolated' | 'combined' | 'strap' | 'staad' | 'import'

const MODULES: Array<{ id: ModuleId; label: string; hint: string }> = [
  { id: 'isolated', label: 'Isolated footing', hint: 'Eccentric / concentric' },
  { id: 'combined', label: 'Combined footing', hint: 'Two columns, one pad' },
  { id: 'strap', label: 'Strap footing', hint: 'Property-line column + beam' },
  { id: 'staad', label: 'STAAD generator', hint: 'Shear wall · lift core · stair · sunshade' },
  { id: 'import', label: 'Import & automate', hint: 'TXT brief · DXF · node table · PDF' },
]

const MODULE_ICONS: Record<ModuleId, typeof Footprints> = {
  isolated: Footprints,
  combined: Layers,
  strap: Link2,
  staad: Boxes,
  import: FileUp,
}

export default function StrudwinApp() {
  const [active, setActive] = useState<ModuleId>('isolated')
  const [isolatedInputs, setIsolatedInputs] = useState<FootingInputs>(ISOLATED_DEFAULTS)
  const [combinedInputs, setCombinedInputs] = useState<CombinedInputs>(COMBINED_DEFAULTS)
  const [strapInputs, setStrapInputs] = useState<StrapInputs>(STRAP_DEFAULTS)
  const [loadKey, setLoadKey] = useState(0)
  const [isoAuto, setIsoAuto] = useState<{ size: boolean; materials: boolean; kern: boolean } | undefined>(undefined)
  const [comAuto, setComAuto] = useState<boolean | undefined>(undefined)
  const [staadPreload, setStaadPreload] = useState<BriefResult | null>(null)

  const handleApplyBrief = (res: BriefResult) => {
    if (res.isolated) {
      setIsolatedInputs(res.isolated)
      setIsoAuto(res.autoSize ? { size: true, materials: res.autoMaterials, kern: res.requireKern } : undefined)
      setActive('isolated')
    } else if (res.combined) {
      setCombinedInputs(res.combined)
      setComAuto(res.autoSize || undefined)
      setActive('combined')
    } else if (res.strap) {
      setStrapInputs(res.strap)
      setActive('strap')
    } else if (res.shearWall || res.liftCore || res.stair || res.sunshade) {
      setStaadPreload(res)
      setActive('staad')
    }
    setLoadKey((k) => k + 1)
  }

  const handleLoad = (row: { module: string; inputs: Record<string, unknown> }) => {
    const m = row.module as ModuleId
    if (m === 'isolated') {
      setIsolatedInputs(row.inputs as unknown as FootingInputs)
      setActive('isolated')
    } else if (m === 'combined') {
      setCombinedInputs(row.inputs as unknown as CombinedInputs)
      setActive('combined')
    } else if (m === 'strap') {
      setStrapInputs(row.inputs as unknown as StrapInputs)
      setActive('strap')
    }
    setLoadKey((k) => k + 1)
  }

  return (
    <div className="min-h-screen bg-background text-foreground flex">
      {/* Sidebar */}
      <aside className="w-60 shrink-0 border-r border-border bg-card flex flex-col no-print">
        <div className="px-4 py-4 border-b border-border">
          <h1 className="text-base font-extrabold tracking-tight">STRUDWIN</h1>
          <p className="text-[11px] text-muted-foreground leading-tight mt-0.5">Structural design automation suite · IS 456 / IS 875 · SI units</p>
        </div>
        <nav className="p-2 flex flex-col gap-1">
          {MODULES.map((m) => {
            const Icon = MODULE_ICONS[m.id]
            const on = active === m.id
            return (
              <button
                key={m.id}
                onClick={() => setActive(m.id)}
                className={`flex items-center gap-2.5 rounded-md px-2.5 py-2 text-left transition-colors ${
                  on ? 'bg-primary text-primary-foreground' : 'hover:bg-accent text-foreground'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="min-w-0">
                  <span className="block text-xs font-semibold leading-tight">{m.label}</span>
                  <span className={`block text-[10px] leading-tight ${on ? 'text-primary-foreground/70' : 'text-muted-foreground'}`}>{m.hint}</span>
                </span>
              </button>
            )
          })}
        </nav>
        <div className="mt-auto border-t border-border p-2 flex flex-col gap-2">
          <Button
            size="sm"
            variant="outline"
            className="gap-2 text-xs"
            onClick={() => downloadBlob('strudwin-source.zip', makeZip(SOURCE_BUNDLE.map((e) => ({ name: e.path, content: e.content }))))}
          >
            <Archive className="w-3.5 h-3.5" /> Download project .zip
          </Button>
          <SavedDesigns activeModule={active} onLoad={handleLoad} />
        </div>
      </aside>

      {/* Workspace */}
      <main className="flex-1 min-w-0 overflow-x-hidden">
        {active === 'isolated' && <IsolatedModule key={`iso-${loadKey}`} initialInputs={isolatedInputs} autoRun={isoAuto} />}
        {active === 'combined' && <CombinedModule key={`com-${loadKey}`} initialInputs={combinedInputs} autoRun={comAuto} />}
        {active === 'strap' && <StrapModule key={`str-${loadKey}`} initialInputs={strapInputs} />}
        {active === 'staad' && <StaadModule preload={staadPreload} />}
        {active === 'import' && <ImportModule onApplyBrief={handleApplyBrief} />}
      </main>
    </div>
  )
}
