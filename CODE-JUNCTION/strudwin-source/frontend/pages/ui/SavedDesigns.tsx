import { useEffect, useState } from 'react'
import { Button } from '../../lib/shadcn/button'
import { Input } from '../../lib/shadcn/input'
import { Label } from '../../lib/shadcn/label'
import { Textarea } from '../../lib/shadcn/textarea'
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '../../lib/shadcn/dialog'
import { ScrollArea } from '../../lib/shadcn/scroll-area'
import { Badge } from '../../lib/shadcn/badge'
import { FolderOpen, Plus, Save, Trash2 } from 'lucide-react'
import { useDeleteDesign, useGetDesign, useListDesigns, useSaveDesign } from '../../hooks/backend/strudwin'

export interface SavedDesignRow {
  id: number
  name: string
  module: string
  code: string
  notes: string | null
  created_at: string
  updated_at: string
}

interface Props {
  activeModule: string
  onLoad: (row: { id: number; name: string; module: string; inputs: Record<string, unknown> }) => void
}

export function SavedDesigns({ activeModule, onLoad }: Props) {
  const list = useListDesigns()
  const get = useGetDesign()
  const save = useSaveDesign()
  const del = useDeleteDesign()
  const [open, setOpen] = useState(false)
  const [name, setName] = useState('')
  const [notes, setNotes] = useState('')
  const [saveErr, setSaveErr] = useState<string | null>(null)

  useEffect(() => {
    list.trigger()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const refresh = () => {
    list.trigger()
  }

  const handleSave = () => {
    const payload = captureCurrentDesign()
    if (!payload) {
      setSaveErr('Open a footing module first — the STAAD generator holds model files, not savable design inputs.')
      return
    }
    setSaveErr(null)
    save
      .trigger({
        params: {
          name: name.trim() || `Design ${new Date().toLocaleString('en-IN')}`,
          module: payload.module,
          code: payload.code,
          notes: notes.trim() || undefined,
          inputs: payload.inputs,
        },
      })
      .then(() => {
        setOpen(false)
        setName('')
        setNotes('')
        refresh()
      })
  }

  const handleLoad = async (id: number) => {
    const res = await get.trigger({ params: { id } })
    const row = Array.isArray(res) ? (res[0] as unknown) : (res as unknown)
    if (row && typeof row === 'object' && 'inputs' in row) {
      const r = row as { id: number; name: string; module: string; inputs: Record<string, unknown> }
      onLoad(r)
    }
  }

  const handleDelete = async (id: number) => {
    await del.trigger({ params: { id } })
    refresh()
  }

  const rows = (list.data ?? []) as SavedDesignRow[]

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground flex items-center gap-1.5">
          <FolderOpen className="w-3.5 h-3.5" /> Saved designs
        </span>
        <Dialog open={open} onOpenChange={setOpen}>
          <DialogTrigger asChild>
            <Button size="sm" variant="outline" className="h-7 gap-1.5 text-xs">
              <Plus className="w-3.5 h-3.5" /> Save current
            </Button>
          </DialogTrigger>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle className="text-sm">Save current design</DialogTitle>
            </DialogHeader>
            <div className="flex flex-col gap-3">
              <div className="flex flex-col gap-1">
                <Label className="text-xs">Name</Label>
                <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. PL column F2, SBC 150" className="h-8 text-sm" />
              </div>
              <div className="flex flex-col gap-1">
                <Label className="text-xs">Notes</Label>
                <Textarea value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Site, structure, remarks…" className="text-sm min-h-16" />
              </div>
              <Button size="sm" className="gap-2 self-end" disabled={save.loading} onClick={handleSave}>
                <Save className="w-4 h-4" /> {save.loading ? 'Saving…' : 'Save design'}
              </Button>
              {saveErr && <p className="text-xs text-destructive">{saveErr}</p>}
            </div>
          </DialogContent>
        </Dialog>
      </div>
      <ScrollArea className="h-52 rounded-md border border-border">
        <div className="p-2 flex flex-col gap-1.5">
          {rows.length === 0 && <p className="text-xs text-muted-foreground px-1 py-2">No saved designs yet.</p>}
          {rows.map((r) => (
            <div key={r.id} className={`group flex items-center gap-2 rounded-md border px-2 py-1.5 ${r.module === activeModule ? 'border-primary/40' : 'border-border'}`}>
              <button className="flex-1 text-left min-w-0" onClick={() => handleLoad(r.id)}>
                <p className="text-xs font-medium truncate">{r.name}</p>
                <p className="text-[10px] text-muted-foreground truncate">
                  {r.module} · {r.code} · {new Date(r.updated_at).toLocaleDateString('en-IN')}
                </p>
              </button>
              {r.module !== activeModule && <Badge variant="outline" className="text-[9px] px-1 py-0 shrink-0">other</Badge>}
              <button aria-label={`Delete ${r.name}`} onClick={() => handleDelete(r.id)} className="opacity-0 group-hover:opacity-100 transition-opacity text-muted-foreground hover:text-destructive">
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>
      </ScrollArea>
    </div>
  )
}

/// Registered by the active module so "Save current" captures its live state.
let captureFn: (() => { module: string; code: string; inputs: Record<string, unknown> } | null) | null = null
export function registerDesignCapture(fn: typeof captureFn) {
  captureFn = fn
}
function captureCurrentDesign() {
  return captureFn ? captureFn() : null
}
