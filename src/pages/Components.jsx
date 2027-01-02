// Patch 012 C1 — Component designer, ported from components.html.
//
// Covers the legacy page's whole surface: the component picker (GET
// /components), one design run (POST /component/<name>), saving to the project
// register (POST /project/components) and the draft-register binder exports
// (POST /project/components/<id>/binder). The server computes; this only renders.
import { useEffect, useState } from 'react'
import { api } from '../api.js'

// Field metadata mirrors the legacy SCHEMA: label defaults only, never a design
// value. `sel` marks an enumerated input.
const SCHEMA = {
  combined_footing: [
    ['p1_dead_kn', 400], ['p1_live_kn', 200], ['p2_dead_kn', 400], ['p2_live_kn', 200],
    ['sbc_kpa', 250], ['fck', 20], ['fy', 415], ['cover_mm', 50], ['bar_dia', 12],
    ['length_mm', 5000], ['width_mm', 2400], ['depth_mm', 600],
    ['col1_x_mm', 1000], ['col2_x_mm', 4000],
    ['col1_l_mm', 400], ['col1_b_mm', 300], ['col2_l_mm', 400], ['col2_b_mm', 300],
    ['m1_knm', 0], ['m2_knm', 0],
  ],
  strap_footing: [
    ['p1_dead_kn', 400], ['p1_live_kn', 200], ['p2_dead_kn', 400], ['p2_live_kn', 200],
    ['sbc_kpa', 250], ['fck', 20], ['fy', 415], ['cover_mm', 50], ['bar_dia', 12],
    ['l1_mm', 3200], ['b1_mm', 2400], ['h1_mm', 700],
    ['l2_mm', 2400], ['b2_mm', 2400], ['h2_mm', 600],
    ['col1_l_mm', 400], ['col1_b_mm', 300], ['col2_l_mm', 400], ['col2_b_mm', 300],
    ['e1_mm', 550], ['strap_b_mm', 400], ['strap_h_mm', 750], ['strap_span_mm', 3600],
  ],
  eccentric_footing: [
    ['P_kN', 700], ['Mx_kNm', 7.33], ['My_kNm', 5.81], ['col_x_mm', 230], ['col_y_mm', 300],
    ['length_mm', 2500], ['width_mm', 2500], ['depth_mm', 650],
    ['net_sbc_kpa', 250], ['df_mm', 750],
    ['position', 'center', ['center', 'edge_x', 'edge_y', 'corner']],
  ],
  staircase: [
    ['floor_to_floor_m', 3.30], ['riser_mm', 150], ['tread_mm', 300], ['flight_width_m', 1.20],
    ['waist_mm', 150], ['landing_thk_mm', 150], ['live_kNm2', 3.0], ['finish_kNm2', 0.6],
  ],
  lift_well: [
    ['clear_x_mm', 1800], ['clear_y_mm', 1800], ['wall_mm', 200], ['floor_height_mm', 3300],
    ['levels', 2], ['rated_load_kg', 544], ['car_kg', 700], ['counterweight_kg', 950],
    ['machine_kg', 500], ['seismic_coeff', 0.10], ['lift_factor', 1.5], ['base_thickness_mm', 250],
  ],
  shear_wall: [
    ['thickness_mm', 200], ['wall_length_mm', 1800], ['wall_height_mm', 3300],
    ['Pu_kN', 0], ['Mu_kNm', 0], ['Vu_kN', 0],
  ],
}

const defaults = (name) => Object.fromEntries(
  (SCHEMA[name] || []).map(([k, def]) => [k, def]))

const fmt = (v) => {
  if (v === null || v === undefined || v === '') return '--'
  if (typeof v === 'boolean') return v ? 'OK' : 'FAIL'
  if (typeof v === 'number') return Number.isInteger(v) ? String(v) : v.toFixed(3).replace(/\.?0+$/, '')
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}
const isSection = (v) => v && typeof v === 'object' && !Array.isArray(v)
const Rows = ({ obj }) => (
  <tbody>
    {Object.entries(obj).map(([k, v]) => (
      <tr key={k}><td>{k}</td><td>{fmt(v)}</td></tr>
    ))}
  </tbody>
)

export default function Components() {
  const [list, setList] = useState({})
  const [name, setName] = useState('')
  const [values, setValues] = useState({})
  const [result, setResult] = useState(null)
  const [err, setErr] = useState(null)
  const [jsonInputs, setJsonInputs] = useState('{}')
  const [mark, setMark] = useState('')
  const [saved, setSaved] = useState(null)
  const [binders, setBinders] = useState(null)

  useEffect(() => {
    api.components()
      .then((d) => {
        setList(d)
        const first = Object.keys(d)[0] || ''
        setName(first)
        setValues((prev) => prev[first] ? prev : { ...prev, [first]: defaults(first) })
      })
      .catch((e) => setErr(String(e)))
  }, [])

  const pick = (n) => {
    setName(n)
    setResult(null); setErr(null); setSaved(null); setBinders(null); setJsonInputs('{}')
    setValues((prev) => prev[n] ? prev : { ...prev, [n]: defaults(n) })
  }
  const setField = (k, v) => setValues((prev) => ({ ...prev, [name]: { ...prev[name], [k]: v } }))

  const payload = () => {
    if (!SCHEMA[name]) {
      const parsed = JSON.parse(jsonInputs)
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error('Inputs must be a JSON object.')
      return parsed
    }
    const raw = values[name] || {}
    const out = {}
    for (const [k, v] of Object.entries(raw)) {
      if (v === '' || v === null || v === undefined) continue
      out[k] = (typeof v === 'string' && /^-?[\d.]+$/.test(v)) ? Number(v) : v
    }
    return out
  }

  const run = (override) => {
    setErr(null); setBinders(null)
    let input
    try { input = override ? { ...payload(), ...override } : payload() }
    catch (e) { setErr(String(e)); return }
    api.component(name, input)
      .then((r) => setResult(r))
      .catch((e) => { setResult(null); setErr(String(e)) })
  }

  const save = () => {
    setErr(null)
    let input
    try { input = payload() } catch (e) { setErr(String(e)); return }
    api.saveComponent({ kind: name, mark, inputs: input })
      .then((r) => setSaved(r.component))
      .catch((e) => setErr(String(e)))
  }
  const build = () => {
    setErr(null)
    api.buildBinder(saved.id, ['A', 'B'])
      .then((r) => setBinders(r.files || {}))
      .catch((e) => setErr(String(e)))
  }

  // Legacy strap-footing transition: a bearing failure off-centre offers the
  // two-column option, seeded from the pad inputs.
  const eccBearingFail = name === 'eccentric_footing' && result && result.feasible === false
    && (values.eccentric_footing?.position || 'center') !== 'center'
  const toStrap = () => {
    const e = values.eccentric_footing || {}
    const pos = e.position
    const off = (v) => (pos === 'edge_x' || pos === 'corner') ? v : 0
    const offY = (v) => (pos === 'edge_y' || pos === 'corner') ? v : 0
    pick('strap_footing')
    setValues((prev) => ({ ...prev, strap_footing: {
      ...defaults('strap_footing'),
      p1_dead_kn: e.P_kN, p2_dead_kn: e.P_kN,
      e1_mm: off(e.col_x_mm) || offY(e.col_y_mm) || e.col_x_mm,
      ...(e.sbc_gross_kpa ? { sbc_kpa: e.sbc_gross_kpa } : {}),
    } }))
  }

  const sections = result ? Object.entries(result).filter(([, v]) => isSection(v)) : []
  const scalars = result ? Object.entries(result).filter(([, v]) => !isSection(v)) : []
  const fields = SCHEMA[name] || []

  return (
    <main>
      <h1>Component designer</h1>
      <p className="lede">
        Run one component's design checks and, if it passes, file it in the
        project register. Every number is computed by the Python modules behind{' '}
        <code>/component/&lt;name&gt;</code>.
      </p>
      <hr className="rule" />

      <div className="row">
        <label htmlFor="component">Type</label>
        <select id="component" value={name} onChange={(e) => pick(e.target.value)}>
          {Object.entries(list).map(([k, desc]) => <option key={k} value={k}>{k}</option>)}
        </select>
        <span className="muted">{list[name] || ''}</span>
      </div>

      <h2>Inputs</h2>
      <div className="grid">
        {fields.map(([k, def, opts]) => (
          <div className="kv" key={k}>
            <label htmlFor={`f-${k}`}>{k}</label>
            {opts ? (
              <select id={`f-${k}`} value={values[name]?.[k] ?? def}
                      onChange={(e) => setField(k, e.target.value)}>
                {opts.map((o) => <option key={o} value={o}>{o}</option>)}
              </select>
            ) : (
              <input id={`f-${k}`} value={values[name]?.[k] ?? ''} inputMode="decimal"
                     onChange={(e) => setField(k, e.target.value)} />
            )}
          </div>
        ))}
      </div>
      {!fields.length && <label className="field">Inputs (JSON)<textarea value={jsonInputs} onChange={(e) => setJsonInputs(e.target.value)} rows={8} /></label>}

      <div className="row" style={{ marginTop: 16 }}>
        <button className="btn-outline" onClick={() => run()}>Run checks</button>
        {eccBearingFail && (
          <button className="btn-outline" onClick={toStrap}>Review strap footing option</button>
        )}
      </div>
      {err && <p className="crash">{err}</p>}

      {result && (
        <>
          <hr className="rule" />
          <h2>
            Result{' '}
            <span className={`badge ${result.feasible === false ? 'b-failed' : 'b-completed'}`}>
              {result.feasible === false ? 'NEEDS REVISION' : 'DONE'}
            </span>
          </h2>
          {scalars.length > 0 && (
            <table><Rows obj={Object.fromEntries(scalars)} /></table>
          )}
          {sections.map(([k, v]) => (
            <div key={k}>
              <h3>{k}</h3>
              {Array.isArray(v)
                ? <pre>{JSON.stringify(v, null, 2)}</pre>
                : <table><Rows obj={v} /></table>}
            </div>
          ))}
          <details>
            <summary className="muted">Full JSON</summary>
            <pre>{JSON.stringify(result, null, 2)}</pre>
          </details>

          <hr className="rule" />
          <h2>File to project</h2>
          <div className="row">
            <input placeholder="Project mark" value={mark} onChange={(e) => setMark(e.target.value)} />
            <button className="btn-outline" onClick={save}>Add to project</button>
            {saved && <button className="btn-outline" onClick={build}>Build draft register PDFs</button>}
          </div>
          {saved && <p className="muted">Saved as <strong>{saved.id}</strong> ({saved.mark || 'no mark'}).</p>}
          {binders && Object.entries(binders).map(([k, f]) => (
            <p key={k}><a className="dl" href={api.download(f.file)}>Binder {k} — {f.file}</a></p>
          ))}
        </>
      )}
    </main>
  )
}
