// Patch 010 C1 — PEB detailed drawings viewer, ported from peb_drawings.html.
//
// C3 says the viewer is pure presentation: the browser renders the SVG sheets
// that peb/drawings.py already built, and the exports (PDF / DXF ZIP) stay
// anchor downloads. No sheet geometry is computed here.
import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from '../api.js'

const fmt = (n, digits = 2) =>
  Number.isFinite(Number(n))
    ? new Intl.NumberFormat('en', { maximumFractionDigits: digits }).format(Number(n))
    : '—'

export default function Peb() {
  const [examples, setExamples] = useState([])
  const [name, setName] = useState('')
  const [sheets, setSheets] = useState([])
  const [current, setCurrent] = useState(0)
  const [zoom, setZoom] = useState(1)
  const [allVisible, setAllVisible] = useState(false)
  const [busy, setBusy] = useState(false)
  const [warning, setWarning] = useState(null)
  const [err, setErr] = useState(null)

  // Fetch the screening sheets for one frame: the server builds them, the
  // component only renders what comes back.
  const load = useCallback(async (projectName) => {
    if (!projectName) return
    setBusy(true)
    setErr(null)
    setWarning(null)
    setAllVisible(false)
    try {
      const data = await api.pebDrawings(projectName)
      setSheets(data.sheets || [])
      setWarning(data.warning || null)
      setCurrent(0)
      setZoom(1)
    } catch (e) {
      setSheets([])
      setErr(String(e))
    } finally {
      setBusy(false)
    }
  }, [])

  // Portfolio list, then the sheets for the first frame — chained so the
  // drawings load without waiting on a second render.
  useEffect(() => {
    let alive = true
    api.pebExamples()
      .then((rows) => {
        if (!alive) return
        setExamples(rows)
        const first = rows[0]?.name || ''
        setName(first)
        load(first)
      })
      .catch((e) => alive && setErr(String(e)))
    return () => { alive = false }
  }, [load])

  const select = (e) => {
    setName(e.target.value)
    load(e.target.value)
  }

  // Arrow keys page the sheets, +/- zoom; mirrors the legacy keyboard handler.
  useEffect(() => {
    const onKey = (e) => {
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.target.tagName)) return
      if (e.key === 'ArrowRight' || e.key === 'ArrowDown') setCurrent((i) => Math.min(i + 1, sheets.length - 1))
      if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') setCurrent((i) => Math.max(i - 1, 0))
      if (e.key === '+' || e.key === '=') setZoom((z) => Math.min(3, z + 0.15))
      if (e.key === '-') setZoom((z) => Math.max(0.3, z - 0.15))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [sheets.length])

  const model = useMemo(() => examples.find((e) => e.name === name), [examples, name])
  const sheet = sheets[current]

  const loadSvg = () => {
    if (!sheet) return
    const url = URL.createObjectURL(new Blob([sheet.svg], { type: 'image/svg+xml' }))
    const a = Object.assign(document.createElement('a'), { href: url, download: `${name}_${sheet.slug}.svg` })
    a.click()
    setTimeout(() => URL.revokeObjectURL(url), 30000)
  }

  return (
    <main>
      <h1>PEB detailed drawings</h1>
      <p className="lede">
        Every project in the bundled portfolio produces 15 screening sheets — general
        arrangement, portal frame elevation, member details, connections, base plate,
        purlin and girt layouts, bracing, crane runway and schedules.
      </p>
      {warning && <p className="crash">{warning}</p>}
      <hr className="rule" />

      <section>
        <div className="sectionHead"><h2>Project</h2></div>
        <div className="row">
          <label className="preset">Portfolio
            <select value={name} onChange={select} disabled={!examples.length}>
              {!examples.length && <option value="">Loading…</option>}
              {examples.map((e) => <option key={e.name} value={e.name}>{e.title || e.name}</option>)}
            </select>
          </label>
          {model && (
            <span className="muted">
              span {fmt(model.span)} m · rise {fmt(model.rise)} m · eave {fmt(model.eave)} m ·
              bays {model.bays} × {fmt(model.spacing)} m · {model.code}
            </span>
          )}
        </div>
        <p className="note">
          The client shows the envelope; the frame, loads and drawings are computed once in
          the PEB Python engine (<code>python -m peb.run</code>).
        </p>
      </section>

      <section>
        <div className="sectionHead">
          <h2>Sheets</h2>
          <span className="muted">
            {busy ? 'Generating…' : sheets.length ? `${sheets.length} sheets — ${sheet?.title ?? ''}` : 'No sheets loaded'}
          </span>
        </div>
        <div className="row">
          <a className={sheets.length ? 'dl' : 'muted'} href={name ? api.pebExport(name, 'pdf') : undefined}>Download PDF</a>
          <a className={sheets.length ? 'dl' : 'muted'} href={name ? api.pebExport(name, 'dxf') : undefined}>Download DXF ZIP</a>
          <a className={sheets.length ? 'dl' : 'muted'} href={name ? api.pebInput(name, 'std') : undefined}>STAAD input (.std)</a>
          <button className="btn-outline" onClick={loadSvg} disabled={!sheet}>Download current SVG</button>
          <button className="btn-outline" onClick={() => setAllVisible((v) => !v)} disabled={!sheets.length}>
            {allVisible ? 'Hide all sheets' : 'View all sheets'}
          </button>
          <button className="btn-outline" onClick={() => window.print()} disabled={!sheets.length}>Print / PDF</button>
        </div>

        {err && <p className="crash">Could not load PEB drawings: {err}</p>}
        {!err && !examples.length && !busy && (
          <p className="note">
            Examples unavailable — open this page through the Flask app (<code>python app_server.py</code>).
          </p>
        )}

        {sheets.length > 0 && (
          <div className="peb-layout">
            <ul className="peb-sheets">
              {sheets.map((s, i) => (
                <li key={s.slug + i} className={i === current ? 'active' : undefined}>
                  <button onClick={() => setCurrent(i)}>{s.title}</button>
                </li>
              ))}
            </ul>
            <div className="peb-content">
              <div className="peb-head">
                <span>{sheet?.title}</span>
                <span className="muted">{current + 1} of {sheets.length}</span>
              </div>
              <div className="row peb-zoom">
                <button className="btn-outline" onClick={() => setZoom((z) => Math.max(0.3, z - 0.15))}>−</button>
                <button className="btn-outline" onClick={() => setZoom(1)}>100%</button>
                <button className="btn-outline" onClick={() => setZoom((z) => Math.min(3, z + 0.15))}>+</button>
                <span className="muted">{Math.round(zoom * 100)}%</span>
              </div>
              <div className="peb-canvas">
                <div style={{ width: `${zoom * 100}%` }}>
                  {sheet && <div dangerouslySetInnerHTML={{ __html: sheet.svg }} />}
                </div>
              </div>
            </div>
          </div>
        )}

        {allVisible && sheets.length > 0 && (
          <div className="peb-all">
            {sheets.map((s, i) => (
              <div className="peb-block" key={s.slug + i}>
                <h4>{s.title}</h4>
                <div dangerouslySetInnerHTML={{ __html: s.svg }} />
              </div>
            ))}
          </div>
        )}
      </section>
    </main>
  )
}
