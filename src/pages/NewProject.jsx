// Patch 012 C1 — Intake, ported from new_project.html (+ a link to the
// server-rendered new_building.html, which stays legacy by the C5.1 escape
// clause: its POST answers HTML, so a client port would only re-fetch HTML).
//
// New project posts the floor workbook as multipart to /new-project and renders
// the JSON handoff (soil, floors, warnings, STAAD inputs) the server returns.
import { useRef, useState } from 'react'
import { downloadBlob } from '../download.js'
import { api } from '../api.js'

const blobDownload = (text, name, type = 'application/json') => {
  downloadBlob(new Blob([text], { type }), name)
}

const isSection = (v) => v && typeof v === 'object' && !Array.isArray(v)

export default function NewProject() {
  const [form, setForm] = useState({
    name: '', brief: '', sbc: '', sbc_unit: 'kPa',
    workbook_unit: 'm', floors: '',
  })
  const [count, setCount] = useState('')
  const [spacing, setSpacing] = useState('')
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const fileRef = useRef(null)

  const set = (k, v) => setForm((prev) => ({ ...prev, [k]: v }))

  const addRepeats = () => {
    const lines = form.floors.split('\n').filter((l) => l.trim())
    const n = parseInt(count, 10)
    const s = parseFloat(spacing)
    if (!lines.length || !Number.isFinite(n) || n < 1 || !Number.isFinite(s)) {
      setErr('Repeat floors needs at least one floor line, an upper-floor count and a spacing.')
      return
    }
    const base = parseFloat((lines[lines.length - 1].split(',')[1] || '').trim())
    if (!Number.isFinite(base)) {
      setErr('Could not read the top slab elevation from the last floor line.')
      return
    }
    const added = Array.from({ length: n }, (_, i) =>
      `F${i + 1}, ${(base + (i + 1) * s).toFixed(3)}, REPEAT`)
    set('floors', [...lines, ...added].join('\n'))
    setErr(null)
  }

  const submit = (e) => {
    e.preventDefault()
    if (!file) { setErr('Choose an .xlsx floor workbook.'); return }
    setErr(null); setBusy(true); setPreview(null)
    const fd = new FormData()
    for (const [k, v] of Object.entries(form)) fd.append(k, v)
    fd.append('workbook', file)
    api.newProject(fd)
      .then((d) => setPreview(d))
      .catch((ex) => setErr(String(ex)))
      .finally(() => setBusy(false))
  }

  const soil = preview?.soil
  const floors = preview?.floors
  const warnings = preview?.warnings || []

  return (
    <main>
      <h1>Project intake</h1>
      <p className="lede">
        Turn a floor workbook and a short brief into a STRUDS project handoff and
        the matching STAAD input drafts.
      </p>
      <hr className="rule" />

      <form onSubmit={submit}>
        <div className="grid">
          <div className="kv"><label htmlFor="i-name">Project name</label>
            <input id="i-name" required value={form.name}
                   onChange={(e) => set('name', e.target.value)} /></div>
          <div className="kv"><label htmlFor="i-sbc">Net allowable bearing</label>
            <input id="i-sbc" required inputMode="decimal" value={form.sbc}
                   onChange={(e) => set('sbc', e.target.value)} /></div>
          <div className="kv"><label htmlFor="i-sbc-unit">Bearing units</label>
            <select id="i-sbc-unit" value={form.sbc_unit}
                    onChange={(e) => set('sbc_unit', e.target.value)}>
              <option value="kPa">kPa (kN/m2)</option>
              <option value="tf/m2">tf/m2</option>
            </select></div>
          <div className="kv"><label htmlFor="i-wb-unit">Workbook coordinate units</label>
            <select id="i-wb-unit" value={form.workbook_unit}
                    onChange={(e) => set('workbook_unit', e.target.value)}>
              <option value="m">Metres</option>
              <option value="mm">Millimetres</option>
              <option value="ft">Feet</option>
            </select></div>
          <div className="kv"><label htmlFor="i-wb">Floor workbook (.xlsx)</label>
            <input id="i-wb" type="file" accept=".xlsx" ref={fileRef} required
                   onChange={(e) => setFile(e.target.files?.[0] || null)} /></div>
        </div>

        <div className="kv" style={{ marginTop: 12 }}>
          <label htmlFor="i-brief">User instructions</label>
          <textarea id="i-brief" rows={3} value={form.brief}
                    onChange={(e) => set('brief', e.target.value)} />
        </div>

        <div className="kv" style={{ marginTop: 12 }}>
          <label htmlFor="i-floors">Floor name, slab elevation (m), worksheet or REPEAT</label>
          <textarea id="i-floors" rows={5} value={form.floors}
                    onChange={(e) => set('floors', e.target.value)} />
        </div>

        <div className="row" style={{ marginTop: 8 }}>
          <input inputMode="numeric" placeholder="Upper floors" value={count}
                 onChange={(e) => setCount(e.target.value)} style={{ width: 120 }} />
          <input inputMode="decimal" placeholder="Spacing (m)" value={spacing}
                 onChange={(e) => setSpacing(e.target.value)} style={{ width: 120 }} />
          <button type="button" className="btn-outline" onClick={addRepeats}>Add repeat floors</button>
        </div>

        <div className="row" style={{ marginTop: 16 }}>
          <button type="submit" className="btn-outline" disabled={busy}>
            {busy ? 'Reading workbook…' : 'Preview project'}
          </button>
        </div>
        {err && <p className="crash">{err}</p>}
      </form>

      {preview && (
        <>
          <hr className="rule" />
          <h2>Handoff preview</h2>
          {preview.analysis_input_missing && (
            <p className="crash">Analysis input incomplete: {preview.analysis_input_missing}</p>
          )}
          {soil && isSection(soil) && (
            <>
              <h3>Soil</h3>
              <table><tbody>
                {Object.entries(soil).map(([k, v]) => (
                  <tr key={k}><td>{k}</td><td>{String(v)}</td></tr>
                ))}
              </tbody></table>
            </>
          )}
          {Array.isArray(floors) && floors.length > 0 && (
            <>
              <h3>Floors</h3>
              <table><tbody>
                {floors.map((f, i) => (
                  <tr key={i}><td>{i + 1}</td><td>{typeof f === 'object' ? JSON.stringify(f) : String(f)}</td></tr>
                ))}
              </tbody></table>
            </>
          )}
          {warnings.map((w, i) => <p key={i} className="muted">warning: {w}</p>)}

          <div className="row" style={{ marginTop: 12 }}>
            <button className="btn-outline"
                    onClick={() => blobDownload(JSON.stringify(preview, null, 2), `${form.name || 'project'}-handoff.json`)}>
              Download project handoff
            </button>
            {preview.staad_geometry_std && (
              <button className="btn-outline"
                      onClick={() => blobDownload(preview.staad_geometry_std, `${form.name || 'project'}-draft.STD`, 'text/plain')}>
                Download STAAD draft input (.STD)
              </button>
            )}
            {preview.staad_analysis_input_std && (
              <button className="btn-outline"
                      onClick={() => blobDownload(preview.staad_analysis_input_std, `${form.name || 'project'}-analysis.STD`, 'text/plain')}>
                Download STAAD analysis input (.STD)
              </button>
            )}
          </div>
          <details>
            <summary className="muted">Full response JSON</summary>
            <pre>{JSON.stringify(preview, null, 2)}</pre>
          </details>
        </>
      )}

      <hr className="rule" />
      <h2>New building</h2>
      <p className="muted">
        The regular-frame building brief is a server-rendered form; it continues
        on the legacy page.
      </p>
      <p><a className="dl" href="/new-building">Open the new-building form →</a></p>
    </main>
  )
}
