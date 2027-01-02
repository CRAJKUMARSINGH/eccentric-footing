// Patch 012 C2 — PEB drawings viewer, ported from peb_drawings.html.
//
// Sheets arrive as server-rendered SVG strings (GET /api/peb/drawings/<name>),
// so the browser only displays; PDF and DXF-ZIP are ordinary downloads.
import { useEffect, useState } from 'react'
import { downloadBlob } from '../download.js'
import { api } from '../api.js'

export default function PebDrawings() {
  const [examples, setExamples] = useState([])
  const [name, setName] = useState('')
  const [data, setData] = useState(null)
  const [current, setCurrent] = useState(0)
  const [zoom, setZoom] = useState(1)
  const [err, setErr] = useState(null)

  useEffect(() => {
    api.pebExamples()
      .then((rows) => {
        setExamples(rows)
        const first = rows[0]?.name || ''
        setName(first)
        if (first) generate(first)
      })
      .catch((e) => setErr(String(e)))
  }, [])

  const generate = (which) => {
    const project = which || name
    if (!project) return
    setErr(null); setData(null); setCurrent(0); setZoom(1)
    api.pebDrawings(project)
      .then((d) => setData(d))
      .catch((e) => setErr(String(e)))
  }

  const sheets = data?.sheets || []
  const sheet = sheets[current]

  const downloadSvg = () => {
    if (!sheet) return
    downloadBlob(new Blob([sheet.svg], { type: 'image/svg+xml' }), `${data.project}_${sheet.slug}.svg`)
  }

  return (
    <main>
      <h1>PEB detailed drawings</h1>
      <p className="lede">
        Screening drawing sheets for the pre-engineered building examples. Verify
        every sheet in STAAD before construction.
      </p>
      <hr className="rule" />

      <div className="row">
        <label htmlFor="project">Project</label>
        <select id="project" value={name} onChange={(e) => setName(e.target.value)}>
          <option value="">— select —</option>
          {examples.map((e) => <option key={e.name} value={e.name}>{e.title || e.name}</option>)}
        </select>
        <button className="btn-outline" disabled={!name} onClick={() => generate()}>
          Generate drawings
        </button>
        {data && (
          <>
            <a className="dl" href={api.pebExport(name, 'pdf')}>Download PDF</a>
            <a className="dl" href={api.pebExport(name, 'dxf')}>Download DXF ZIP</a>
          </>
        )}
      </div>
      {err && <p className="crash">{err}</p>}
      {data?.warning && <p className="muted">{data.warning}</p>}

      {sheet && (
        <>
          <hr className="rule" />
          <div className="row">
            <button className="btn-outline" onClick={() => setCurrent((i) => Math.max(0, i - 1))}
                    disabled={current === 0}>‹ prev</button>
            <strong>{sheet.title}</strong>
            <span className="muted">sheet {current + 1} / {sheets.length}</span>
            <button className="btn-outline" onClick={() => setCurrent((i) => Math.min(sheets.length - 1, i + 1))}
                    disabled={current === sheets.length - 1}>next ›</button>
            <span className="pipe">|</span>
            <button className="btn-outline" onClick={() => setZoom((z) => Math.max(0.3, +(z - 0.1).toFixed(2)))}>−</button>
            <span className="muted">{Math.round(zoom * 100)}%</span>
            <button className="btn-outline" onClick={() => setZoom((z) => Math.min(3, +(z + 0.1).toFixed(2)))}>+</button>
            <button className="btn-outline" onClick={downloadSvg}>Download SVG (current)</button>
          </div>

          <div className="sheet-scroll">
            <div className="sheet" style={{ width: `${zoom * 100}%` }}
                 dangerouslySetInnerHTML={{ __html: sheet.svg }} />
          </div>

          <div className="row" style={{ flexWrap: 'wrap' }}>
            {sheets.map((s, i) => (
              <button key={s.slug} className={`tab${i === current ? ' active' : ''}`}
                      onClick={() => setCurrent(i)}>{i + 1}</button>
            ))}
          </div>
        </>
      )}
    </main>
  )
}
