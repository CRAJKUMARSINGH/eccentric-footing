import { useEffect, useMemo, useRef, useState } from 'react'
import { Button } from '../../lib/shadcn/button'
import { Card, CardContent, CardHeader, CardTitle } from '../../lib/shadcn/card'
import { Badge } from '../../lib/shadcn/badge'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../lib/shadcn/tabs'
import { FileUp, FileCode2, Download, Table2, PenLine, BookOpen, CheckCircle2, AlertTriangle } from 'lucide-react'
import { parseBrief } from '../../utils/import/txt'
import type { BriefResult } from '../../utils/import/txt'
import { parseDxf, dxfShapes } from '../../utils/import/dxf'
import type { DxfModel, DxfShape } from '../../utils/import/dxf'
import { parseNodeTable } from '../../utils/import/table'
import type { SlabNode } from '../../utils/import/table'
import { extractPdfText } from '../../utils/import/pdf'
import { generateSlab } from '../../utils/staad/slab'
import { downloadText } from '../../utils/staad/builder'
import { VAR_GUIDE, VAR_EXAMPLE } from '../../utils/import/vars'
import { registerDesignCapture } from '../ui/SavedDesigns'
import { ISOLATED_DEFAULTS } from '../../utils/footing/defaults'

interface Props {
  onApplyBrief: (res: BriefResult) => void
}

type LoadedFile = { name: string; text: string }

export default function ImportModule({ onApplyBrief }: Props) {
  const [type, setType] = useState<'brief' | 'table' | 'dxf' | 'guide'>('brief')
  const [loaded, setLoaded] = useState<LoadedFile | null>(null)
  const [pasted, setPasted] = useState('')
  const [brief, setBrief] = useState<BriefResult | null>(null)
  const [dxf, setDxf] = useState<{ model: DxfModel; shapes: DxfShape[]; scale: number } | null>(null)
  const [nodes, setNodes] = useState<SlabNode[] | null>(null)
  const [nodeWarn, setNodeWarn] = useState<string[]>([])
  const [slabParams, setSlabParams] = useState({ thickness: 150, finish: 2, live: 3, fck: 20, supportType: 'PINNED' as 'PINNED' | 'FIXED' })
  const [slabFile, setSlabFile] = useState<{ text: string; summary: Array<[string, string]> } | null>(null)
  const [pdfWarn, setPdfWarn] = useState<string[]>([])
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    registerDesignCapture(() => null)
  }, [])

  const readFile = async (file: File) => {
    setPdfWarn([])
    const ext = file.name.toLowerCase().split('.').pop() ?? ''
    if (ext === 'pdf') {
      const res = await extractPdfText(file)
      if (res.ok) {
        setLoaded({ name: file.name, text: res.text })
        setBrief(parseBrief(res.text))
        setType('brief')
      } else {
        setPdfWarn(res.warnings)
      }
      return
    }
    if (ext === 'dwg' || ext === 'xlsx' || ext === 'xls') {
      setPdfWarn([
        ext === 'dwg'
          ? 'DWG is a closed binary format — in AutoCAD/LibreCAD use SAVEAS → "AutoCAD R12/LT2 ASCII DXF" and import the DXF here.'
          : 'Excel files: save the sheet as CSV (File → Save As → CSV UTF-8) and import that — the node table accepts CSV directly.',
      ])
      return
    }
    const text = await file.text()
    setLoaded({ name: file.name, text })
    if (ext === 'dxf') {
      const model = parseDxf(text)
      const shapes = dxfShapes(model)
      const maxDim = shapes.length > 0 ? Math.max(...shapes.map((s) => s.bbox.x1 - s.bbox.x0)) : 0
      setDxf({ model, shapes, scale: maxDim > 50 ? 0.001 : 1 })
      setType('dxf')
    } else if (ext === 'csv' || ext === 'tsv') {
      const t = parseNodeTable(text)
      setNodes(t.nodes)
      setNodeWarn(t.warnings)
      setType('table')
    } else {
      setBrief(parseBrief(text))
      setType('brief')
    }
  }

  const runBrief = () => {
    const res = parseBrief(pasted || loaded?.text || '')
    setBrief(res)
  }

  // ---- DXF mapping ----
  const dxfMapped = useMemo(() => {
    if (!dxf || dxf.shapes.length === 0) return null
    const scale = dxf.scale
    const footingShape = dxf.shapes[0]
    if (!footingShape) return null
    const fb = footingShape.bbox
    const footing = {
      L: Math.abs(fb.x1 - fb.x0) * scale,
      B: Math.abs(fb.y1 - fb.y0) * scale,
      cx: ((fb.x0 + fb.x1) / 2) * scale,
      cy: ((fb.y0 + fb.y1) / 2) * scale,
    }
    // Column: largest circle if present, else the smallest loop other than the footing.
    const circles = dxf.shapes.filter((s) => s.kind === 'circle')
    let colShape: DxfShape | undefined
    if (circles.length > 0) colShape = circles[circles.length - 1]
    else if (dxf.shapes.length > 1) colShape = dxf.shapes[dxf.shapes.length - 1]
    let col = { L: 300, B: 300, cx: footing.cx, cy: footing.cy }
    if (colShape) {
      const cb = colShape.bbox
      col = {
        L: Math.abs(cb.x1 - cb.x0) * scale,
        B: Math.abs(cb.y1 - cb.y0) * scale,
        cx: ((cb.x0 + cb.x1) / 2) * scale,
        cy: ((cb.y0 + cb.y1) / 2) * scale,
      }
    }
    return {
      footing,
      col,
      offsetL: (col.cx - footing.cx) * 1000,
      offsetB: (col.cy - footing.cy) * 1000,
      inputs: {
        ...ISOLATED_DEFAULTS,
        footingL: Math.round(footing.L * 100) / 100,
        footingB: Math.round(footing.B * 100) / 100,
        colL: Math.round(col.L * 10) / 10,
        colB: Math.round(col.B * 10) / 10,
        colOffsetL: Math.round((col.cx - footing.cx) * 1000),
        colOffsetB: Math.round((col.cy - footing.cy) * 1000),
      },
    }
  }, [dxf])

  const runSlab = () => {
    if (!nodes || nodes.length < 4) return
    const res = generateSlab(nodes, slabParams)
    setSlabFile({ text: res.text, summary: res.summary })
    setNodeWarn([...nodeWarn, ...res.warnings])
  }

  // ---- DXF preview SVG ----
  const dxfView = useMemo(() => {
    if (!dxf) return null
    const s = dxf.model
    const pts = [...s.loops.flatMap((l) => l.points), ...s.lines.flat(), ...s.circles.map((c) => ({ x: c.cx + c.r, y: c.cy }), ...s.circles.map((c) => ({ x: c.cx - c.r, y: c.cy })))]
    if (pts.length === 0) return null
    const xs = pts.map((p) => p.x)
    const ys = pts.map((p) => p.y)
    const x0 = Math.min(...xs) - 1
    const x1 = Math.max(...xs) + 1
    const y0 = Math.min(...ys) - 1
    const y1 = Math.max(...ys) + 1
    return { x0, x1, y0, y1 }
  }, [dxf])

  return (
    <div className="flex flex-col gap-4">
      {/* Drop zone */}
      <div
        className="rounded-lg border-2 border-dashed border-border bg-card px-4 py-5 text-center no-print cursor-pointer hover:border-primary/50 transition-colors"
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault()
          const f = e.dataTransfer.files[0]
          if (f) void readFile(f)
        }}
      >
        <FileUp className="w-6 h-6 mx-auto text-muted-foreground mb-1" />
        <p className="text-sm font-medium">Drop a file here or click to browse</p>
        <p className="text-xs text-muted-foreground mt-0.5">
          .txt design brief · .csv / .tsv node table (slab generation) · .dxf drawing · .pdf brief (best-effort text) — .dwg must be exported to DXF first
        </p>
        <input
          ref={inputRef}
          type="file"
          accept=".txt,.csv,.tsv,.dxf,.pdf,.md"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0]
            if (f) void readFile(f)
          }}
        />
      </div>

      {pdfWarn.length > 0 && (
        <div className="rounded-md border border-warning/40 bg-warning/10 px-3 py-2 flex gap-2 no-print">
          <AlertTriangle className="w-4 h-4 text-warning mt-0.5 shrink-0" />
          <div className="text-xs space-y-1">{pdfWarn.map((w, i) => <p key={i}>{w}</p>)}</div>
        </div>
      )}

      <Tabs value={type} onValueChange={(v) => setType(v as typeof type)}>
        <TabsList className="no-print flex-wrap h-auto">
          <TabsTrigger value="brief" className="text-xs px-3 gap-1.5"><PenLine className="w-3.5 h-3.5" />Design brief (TXT)</TabsTrigger>
          <TabsTrigger value="table" className="text-xs px-3 gap-1.5"><Table2 className="w-3.5 h-3.5" />Node table → slab</TabsTrigger>
          <TabsTrigger value="dxf" className="text-xs px-3 gap-1.5"><FileCode2 className="w-3.5 h-3.5" />DXF drawing</TabsTrigger>
          <TabsTrigger value="guide" className="text-xs px-3 gap-1.5"><BookOpen className="w-3.5 h-3.5" />Inputs guide</TabsTrigger>
        </TabsList>

        {/* ---- Design brief ---- */}
        <TabsContent value="brief">
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-sm">Design brief — paste or load a .txt / .pdf</CardTitle></CardHeader>
              <CardContent className="flex flex-col gap-3">
                <textarea
                  value={pasted || loaded?.text || ''}
                  onChange={(e) => setPasted(e.target.value)}
                  spellCheck={false}
                  className="text-[11px] font-mono bg-muted rounded-md p-3 min-h-56 whitespace-pre"
                  placeholder={VAR_EXAMPLE}
                />
                <div className="flex gap-2">
                  <Button size="sm" className="gap-2" onClick={runBrief}>
                    <FileCode2 className="w-4 h-4" /> Parse brief
                  </Button>
                  {loaded && <Badge variant="outline" className="text-xs px-2">{loaded.name}</Badge>}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-sm">Parse result</CardTitle></CardHeader>
              <CardContent className="flex flex-col gap-3">
                {!brief && <p className="text-sm text-muted-foreground">Parse a brief to see what will be applied.</p>}
                {brief && (
                  <>
                    <div className="space-y-1">
                      {brief.applied.map((a, i) => (
                        <p key={i} className="text-xs flex items-center gap-1.5"><CheckCircle2 className="w-3.5 h-3.5 text-success shrink-0" />{a}</p>
                      ))}
                    </div>
                    {brief.warnings.length > 0 && (
                      <div className="space-y-1">
                        {brief.warnings.map((w, i) => (
                          <p key={i} className="text-xs flex items-start gap-1.5"><AlertTriangle className="w-3.5 h-3.5 text-warning mt-0.5 shrink-0" />{w}</p>
                        ))}
                      </div>
                    )}
                    {brief.isolated && (
                      <div className="grid grid-cols-2 gap-x-4 gap-y-1 rounded-md border border-border p-2">
                        {[
                          ['Footing L × B × h', `${brief.isolated.footingL} × ${brief.isolated.footingB} × ${brief.isolated.footingH} m/mm`],
                          ['Column', `${brief.isolated.colL} × ${brief.isolated.colB} mm @ offset ${brief.isolated.colOffsetL}, ${brief.isolated.colOffsetB}`],
                          ['DL / LL / WL', `${brief.isolated.deadLoad} / ${brief.isolated.liveLoad} / ${brief.isolated.windLoad} kN`],
                          ['ML / MB', `${brief.isolated.momentAlongL} / ${brief.isolated.momentAlongB} kN·m`],
                          ['SBC', `${brief.isolated.sbc} kPa`],
                          ['M / Fe / cover / bar', `M${brief.isolated.fck} / Fe${brief.isolated.fy} / ${brief.isolated.cover} mm / ${brief.isolated.barDia} mm`],
                          ['Auto-size / kern / materials', `${brief.autoSize ? 'on' : 'off'} / ${brief.requireKern ? 'on' : 'off'} / ${brief.autoMaterials ? 'on' : 'off'}`],
                        ].map(([k, v]) => (
                          <p key={k} className="text-xs"><span className="text-muted-foreground">{k}: </span><span className="font-mono">{v}</span></p>
                        ))}
                      </div>
                    )}
                    <Button
                      size="sm"
                      className="gap-2 self-start"
                      disabled={!brief.module || (!brief.isolated && !brief.combined && !brief.strap && !brief.shearWall && !brief.liftCore && !brief.stair && !brief.sunshade)}
                      onClick={() => onApplyBrief(brief)}
                    >
                      Apply to module & run
                    </Button>
                    {(brief.autoSize || brief.autoMaterials) && (
                      <p className="text-[11px] text-muted-foreground">Auto-design will run on arrival{brief.autoMaterials ? ' (incl. grade/steel/bar selection)' : ''}.</p>
                    )}
                  </>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* ---- Node table → slab ---- */}
        <TabsContent value="table">
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-sm">Node table — CSV / TSV / whitespace (x, y in metres)</CardTitle></CardHeader>
              <CardContent className="flex flex-col gap-3">
                <textarea
                  value={loaded?.text && nodes ? loaded.text : ''}
                  onChange={(e) => {
                    const t = parseNodeTable(e.target.value)
                    setNodes(t.nodes.length >= 1 ? t.nodes : null)
                    setNodeWarn(t.warnings)
                  }}
                  spellCheck={false}
                  className="text-[11px] font-mono bg-muted rounded-md p-3 min-h-40 whitespace-pre"
                  placeholder={'node,x,y\n1,0,0\n2,5,0\n3,5,4\n4,0,4'}
                />
                <p className="text-[11px] text-muted-foreground">
                  Paste an Excel range straight from Excel (tab-separated) or a CSV export. Column positions become slab supports; the coordinate grid becomes the plate mesh.
                </p>
                <div className="grid grid-cols-2 gap-3">
                  <label className="text-xs text-muted-foreground flex flex-col gap-1">Thickness (mm)
                    <input type="number" value={slabParams.thickness} step={10} onChange={(e) => setSlabParams((p) => ({ ...p, thickness: parseFloat(e.target.value) || 0 }))} className="h-8 rounded-md border border-input bg-background px-2.5 text-sm" />
                  </label>
                  <label className="text-xs text-muted-foreground flex flex-col gap-1">Finish (kN/m²)
                    <input type="number" value={slabParams.finish} step={0.25} onChange={(e) => setSlabParams((p) => ({ ...p, finish: parseFloat(e.target.value) || 0 }))} className="h-8 rounded-md border border-input bg-background px-2.5 text-sm" />
                  </label>
                  <label className="text-xs text-muted-foreground flex flex-col gap-1">Live (kN/m²)
                    <input type="number" value={slabParams.live} step={0.5} onChange={(e) => setSlabParams((p) => ({ ...p, live: parseFloat(e.target.value) || 0 }))} className="h-8 rounded-md border border-input bg-background px-2.5 text-sm" />
                  </label>
                  <label className="text-xs text-muted-foreground flex flex-col gap-1">fck (MPa)
                    <input type="number" value={slabParams.fck} step={5} onChange={(e) => setSlabParams((p) => ({ ...p, fck: parseFloat(e.target.value) || 0 }))} className="h-8 rounded-md border border-input bg-background px-2.5 text-sm" />
                  </label>
                  <label className="text-xs text-muted-foreground flex flex-col gap-1 col-span-2">Column support type
                    <select value={slabParams.supportType} onChange={(e) => setSlabParams((p) => ({ ...p, supportType: e.target.value as 'PINNED' | 'FIXED' }))} className="h-8 rounded-md border border-input bg-background px-2.5 text-sm">
                      <option value="PINNED">PINNED</option>
                      <option value="FIXED">FIXED</option>
                    </select>
                  </label>
                </div>
                <Button size="sm" className="gap-2 self-start" disabled={!nodes || nodes.length < 4} onClick={runSlab}>
                  <FileCode2 className="w-4 h-4" /> Generate slab STAAD file
                </Button>
                {nodeWarn.length > 0 && (
                  <div className="space-y-1">{nodeWarn.map((w, i) => <p key={i} className="text-xs text-warning flex gap-1.5"><AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" />{w}</p>)}</div>
                )}
                {nodes && nodes.length >= 4 && <p className="text-xs">{nodes.length} nodes parsed.</p>}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-sm">Generated slab model</CardTitle></CardHeader>
              <CardContent>
                {!slabFile && <p className="text-sm text-muted-foreground">Parse a node table and generate to preview the STAAD file.</p>}
                {slabFile && (
                  <div className="flex flex-col gap-3">
                    <div className="grid grid-cols-1 gap-y-1">{slabFile.summary.map(([k, v]) => <p key={k} className="text-xs"><span className="text-muted-foreground">{k}: </span><span className="font-mono">{v}</span></p>)}</div>
                    <pre className="text-[11px] font-mono bg-muted rounded-md p-3 overflow-auto max-h-96 whitespace-pre">{slabFile.text}</pre>
                    <Button size="sm" variant="outline" className="gap-2 self-start" onClick={() => downloadText('strudwin-slab.std', slabFile.text)}>
                      <Download className="w-4 h-4" /> Download strudwin-slab.std
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* ---- DXF ---- */}
        <TabsContent value="dxf">
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-sm">Drawing preview</CardTitle></CardHeader>
              <CardContent className="flex flex-col gap-3">
                {dxf && dxfView ? (
                  <>
                    <svg viewBox={`${dxfView.x0} ${dxfView.y0} ${dxfView.x1 - dxfView.x0} ${dxfView.y1 - dxfView.y0}`} className="w-full h-72 border border-border rounded-md bg-card">
                      {dxf.model.loops.map((lp, i) => (
                        <polyline key={`l${i}`} points={lp.points.map((p) => `${p.x},${p.y}`).join(' ')} fill="none" stroke="hsl(var(--foreground))" strokeWidth={0.04} transform={`translate(0,${dxfView.y0 + dxfView.y1}) scale(1,-1)`} />
                      ))}
                      {dxf.model.circles.map((c, i) => (
                        <circle key={`c${i}`} cx={c.cx} cy={-c.cy} r={c.r} fill="none" stroke="hsl(var(--foreground))" strokeWidth={0.04} />
                      ))}
                      {dxf.model.texts.map((t, i) => (
                        <text key={`t${i}`} x={t.x} y={-t.y} style={{ fontSize: 0.25 }} fill="hsl(var(--muted-foreground))">{t.text}</text>
                      ))}
                    </svg>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-muted-foreground">Drawing units:</span>
                      {[
                        ['1', 'metres'],
                        ['0.001', 'millimetres'],
                      ].map(([val, label]) => (
                        <Button key={val} size="sm" variant={dxf.scale === parseFloat(val as string) ? 'default' : 'outline'} className="h-7 text-xs" onClick={() => setDxf((d) => (d ? { ...d, scale: parseFloat(val as string) } : d))}>
                          {label as string}
                        </Button>
                      ))}
                    </div>
                    <div className="max-h-40 overflow-auto rounded-md border border-border p-2 space-y-1">
                      {dxf.shapes.map((s, i) => (
                        <p key={i} className="text-xs font-mono">
                          {s.label} — {(s.bbox.x1 - s.bbox.x0).toFixed(3)} × {(s.bbox.y1 - s.bbox.y0).toFixed(3)} {dxf.scale === 0.001 ? 'mm' : 'm'}
                        </p>
                      ))}
                    </div>
                  </>
                ) : (
                  <p className="text-sm text-muted-foreground">Import an ASCII DXF to preview it here. Export from CAD as R12/ASCII DXF; DXF Y-axis points up — the preview flips it to screen orientation.</p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-2"><CardTitle className="text-sm">Map to a footing design</CardTitle></CardHeader>
              <CardContent className="flex flex-col gap-3">
                {!dxfMapped && <p className="text-sm text-muted-foreground">Largest closed outline becomes the footing; the largest circle (or smallest other loop) becomes the column. Refine after import.</p>}
                {dxfMapped && (
                  <>
                    <div className="grid grid-cols-2 gap-x-4 gap-y-1 rounded-md border border-border p-2">
                      <p className="text-xs"><span className="text-muted-foreground">Footing L × B: </span><span className="font-mono">{dxfMapped.footing.L.toFixed(3)} × {dxfMapped.footing.B.toFixed(3)} m</span></p>
                      <p className="text-xs"><span className="text-muted-foreground">Column L × B: </span><span className="font-mono">{dxfMapped.col.L.toFixed(3)} × {dxfMapped.col.B.toFixed(3)} m</span></p>
                      <p className="text-xs col-span-2"><span className="text-muted-foreground">Column offset from footing centre: </span><span className="font-mono">{dxfMapped.offsetL.toFixed(0)}, {dxfMapped.offsetB.toFixed(0)} mm</span></p>
                    </div>
                    <Button size="sm" className="gap-2 self-start" onClick={() => onApplyBrief({ project: 'From DXF', module: 'isolated', warnings: [], applied: ['Geometry mapped from DXF drawing'], isolated: dxfMapped.inputs, autoSize: false, autoMaterials: false, requireKern: false })}>
                      Send geometry to Isolated module
                    </Button>
                    <p className="text-[11px] text-muted-foreground">Loads, soil and materials stay at the module defaults — edit them after import.</p>
                  </>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* ---- Guide ---- */}
        <TabsContent value="guide">
          <Card>
            <CardHeader className="pb-2"><CardTitle className="text-sm">Accepted inputs &amp; variable guide</CardTitle></CardHeader>
            <CardContent className="flex flex-col gap-4">
              <div className="rounded-md bg-muted p-3">
                <p className="text-xs font-semibold mb-1">Example brief</p>
                <pre className="text-[11px] font-mono whitespace-pre-wrap">{VAR_EXAMPLE}</pre>
              </div>
              {VAR_GUIDE.map((sec) => (
                <div key={sec.section}>
                  <p className="text-xs font-semibold mb-1">{sec.section}</p>
                  <div className="rounded-md border border-border divide-y divide-border">
                    {sec.entries.map((e) => (
                      <div key={e.key} className="grid grid-cols-[80px_1fr_90px] gap-2 px-2 py-1 text-xs">
                        <span className="font-mono font-semibold">{e.key}</span>
                        <span className="text-muted-foreground">{e.meaning}</span>
                        <span className="font-mono text-muted-foreground text-right">{e.unit}</span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
              <p className="text-[11px] text-muted-foreground">The full input documentation lives in the project README.md — the same grammar, file formats and worked examples.</p>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  )
}
