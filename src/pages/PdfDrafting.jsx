// Patch 012 C2 — PDF/scan drafting intake, ported from pdf_drafting.html.
//
// Upload a drawing + drafting statements; /drafting (multipart) answers a JSON
// overlay for `preview` and a DXF / JSON file for `export` / `handoff`. The
// server traces the geometry; the browser only overlays the returned vectors.
// (The legacy page's interactive click-to-trace tools stay on the legacy page —
// see docs/migration-parity.md.)
import { useState } from 'react'
import { downloadBlob } from '../download.js'
import { api } from '../api.js'

export default function PdfDrafting() {
  const [drawing, setDrawing] = useState(null)
  const [page, setPage] = useState(1)
  const [instructions, setInstructions] = useState('')
  const [preview, setPreview] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)

  const form = (action) => {
    const fd = new FormData()
    if (drawing) fd.append('drawing', drawing)
    fd.append('page', String(page))
    fd.append('instructions', instructions)
    fd.append('action', action)
    return fd
  }

  const send = (action) => {
    if (!drawing) { setErr('Choose a drawing (PDF, PNG or JPEG).'); return }
    setErr(null); setBusy(true)
    if (action === 'preview') setPreview(null)
    api.drafting(form(action))
      .then((r) => {
        if (r.kind === 'json') { setPreview(r.data); return }
        downloadBlob(r.blob, r.name)
      })
      .catch((e) => setErr(String(e)))
      .finally(() => setBusy(false))
  }

  const loadSample = () => api.draftingSample()
    .then((t) => setInstructions(t)).catch((e) => setErr(String(e)))

  const outlines = Object.entries(preview?.outlines || {}).map(([mark, [kind, points]]) => ({ mark, kind, points }))
  const axes = (preview?.axes || []).map((points) => ({ points }))
  const columns = Object.entries(preview?.columns || {}).map(([mark, [x, y, w, h]]) => ({ mark, x: x - w / 2, y: y - h / 2, w, h }))

  return (
    <main>
      <h1>Drawing intake</h1>
      <p className="lede">
        Upload a CAD or scanned drawing, list the geometry as drafting
        statements, and read back a review DXF or a STRUDS geometry handoff.
      </p>
      <hr className="rule" />

      <div className="grid">
        <div className="kv"><label htmlFor="d-file">Drawing file</label>
          <input id="d-file" type="file" accept=".pdf,.png,.jpg,.jpeg"
                 onChange={(e) => setDrawing(e.target.files?.[0] || null)} /></div>
        <div className="kv"><label htmlFor="d-page">Page (PDF)</label>
          <input id="d-page" inputMode="numeric" value={page}
                 onChange={(e) => setPage(Number(e.target.value) || 1)} /></div>
      </div>

      <div className="kv" style={{ marginTop: 12 }}>
        <label htmlFor="d-instr">Drafting statements</label>
        <textarea id="d-instr" rows={8} value={instructions}
                  onChange={(e) => setInstructions(e.target.value)} />
      </div>

      <div className="row" style={{ marginTop: 12 }}>
        <button className="btn-outline" disabled={busy} onClick={() => send('preview')}>Preview draft</button>
        <button className="btn-outline" disabled={busy} onClick={() => send('export')}>Export review DXF</button>
        <button className="btn-outline" disabled={busy} onClick={() => send('handoff')}>Download STRUDS geometry</button>
        <button className="btn-outline" onClick={loadSample}>Load sample statements</button>
      </div>
      {err && <p className="crash">{err}</p>}
      <p className="muted">
        Interactive click-to-trace tools remain on the{' '}
        <a href="/drafting">legacy drafting page</a>.
      </p>

      {preview && (
        <>
          <hr className="rule" />
          <h2>Preview</h2>
          <div className="sheet-scroll">
            <div className="draft" style={{ position: 'relative', display: 'inline-block' }}>
              {preview.source && (
                <img alt="drawing underlay" style={{ display: 'block', maxWidth: '100%' }}
                     src={`data:image/png;base64,${preview.source}`} />
              )}
              <svg viewBox={`0 0 ${preview.width} ${preview.height}`}
                   style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }}>
                {axes.map((a, i) => (
                  Array.isArray(a?.points)
                    ? <polyline key={`ax${i}`} points={a.points.map((p) => p.join(',')).join(' ')}
                                fill="none" stroke="#0b6ec5" strokeDasharray="6 4" />
                    : null
                ))}
                {outlines.map((o, i) => (
                  Array.isArray(o?.points) ? (
                    o.kind === 'AXIS'
                      ? <polyline key={`o${i}`} points={o.points.map((p) => p.join(',')).join(' ')} fill="none" stroke="#0b6ec5" />
                      : <polygon key={`o${i}`} points={o.points.map((p) => p.join(',')).join(' ')} fill="none" stroke={o.kind === 'OPENING' ? '#0b6ec5' : '#13862e'} />
                  ) : null
                ))}
                {columns.map((c, i) => (
                  <g key={`c${i}`}>
                    <rect x={c.x} y={c.y} width={c.w} height={c.h}
                          fill="none" stroke="#f35815" />
                    <circle cx={c.x + (c.w || 0) / 2} cy={c.y + (c.h || 0) / 2} r="2" fill="#f35815" />
                  </g>
                ))}
              </svg>
            </div>
          </div>
          <p className="muted">
            {preview.width}×{preview.height} px · scale {String(preview.scale ?? '—')} ·{' '}
            {outlines.length} outline(s), {columns.length} column(s)
          </p>
        </>
      )}
    </main>
  )
}
