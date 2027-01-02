// Patch 012 C1 — ECC Console, ported from ecc_console.html.
//
// Five tabs. The Calculator tab links to the already-ported /calculator route
// rather than re-hosting the legacy client-side solver (patch 010 C8: no design
// formula in a .jsx). Pipeline / Review / Artifacts read the automation state,
// the run list and /api/review; DXF artifacts preview through /preview (C2).
import { useEffect, useState } from 'react'
import { NavLink } from 'react-router-dom'
import LiveConsole from './LiveConsole.jsx'
import { api } from '../api.js'

const TABS = ['Live monitor', 'Calculator', 'Pipeline', 'Components', 'Review', 'Artifacts']

const dash = (v) => (v === null || v === undefined || v === '') ? '—' : String(v)
const isSection = (v) => v && typeof v === 'object' && !Array.isArray(v)
const Rows = ({ obj }) => (
  <tbody>
    {Object.entries(obj).map(([k, v]) => (
      <tr key={k}><td>{k}</td><td>{isSection(v) || Array.isArray(v) ? JSON.stringify(v) : dash(v)}</td></tr>
    ))}
  </tbody>
)

export default function Console() {
  const [tab, setTab] = useState('Pipeline')
  const [state, setState] = useState(null)
  const [runs, setRuns] = useState([])
  const [review, setReview] = useState(null)
  const [err, setErr] = useState(null)

  useEffect(() => {
    let alive = true
    api.automationState().then((s) => alive && setState(s)).catch((e) => alive && setErr(String(e)))
    api.runs().then((r) => alive && setRuns(Array.isArray(r) ? r : [])).catch(() => {})
    api.review().then((r) => alive && setReview(r)).catch(() => {})
    return () => { alive = false }
  }, [])

  const deliverables = state?.deliverables || []

  return (
    <main>
      <h1>ECC Console</h1>
      <p className="lede">
        One page for the pipeline, the component register and the review: the
        calculator lives on its own route.
      </p>
      <hr className="rule" />

      <nav className="tabs">
        {TABS.map((t) => (
          <button key={t} className={`tab${tab === t ? ' active' : ''}`}
                  onClick={() => setTab(t)}>{t}</button>
        ))}
      </nav>

      {err && <p className="crash">Console could not read its data: {err}</p>}

      {tab === 'Live monitor' && <LiveConsole />}

      {tab === 'Calculator' && (
        <p className="note">
          The biaxial footing calculator is its own route:{' '}
          <NavLink to="/calculator">open the calculator →</NavLink>
        </p>
      )}

      {tab === 'Pipeline' && (
        <>
          <h2>Pipeline state</h2>
          <div className="panel">
            <div className="row">
              <span className="badge b-waiting">{dash(state?.status)}</span>
              <span className="muted">phase</span> <strong>{dash(state?.phase)}</strong>
              <span className="muted">source</span> <span className="muted">{dash(state?.state_source)}</span>
            </div>
          </div>
          <h2>Runs</h2>
          <table>
            <thead><tr><th>id</th><th>agent</th><th>opened</th><th>status</th></tr></thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.id}><td>{dash(r.id)}</td><td>{dash(r.agent)}</td>
                  <td>{dash(r.opened)}</td><td>{dash(r.status)}</td></tr>
              ))}
            </tbody>
          </table>
          {!runs.length && <p className="muted">No runs recorded yet.</p>}
          <p><NavLink to="/automation">Open the execution dashboard →</NavLink></p>
        </>
      )}

      {tab === 'Components' && (
        <p className="note">
          Run and file component designs on the dedicated route:{' '}
          <NavLink to="/components">open the component designer →</NavLink>
        </p>
      )}

      {tab === 'Review' && (
        <>
          <h2>Engineering review</h2>
          {review && isSection(review)
            ? <table><Rows obj={review} /></table>
            : <p className="muted">No review data available.</p>}
        </>
      )}

      {tab === 'Artifacts' && (
        <>
          <h2>Deliverables</h2>
          {deliverables.map((d, i) => (
            <div className="panel" key={i}>
              <div className="row">
                <span className="muted">{dash(d.kind)}</span>
                <strong>{dash(d.name)}</strong>
                <span className="muted">{dash(d.size)} B</span>
                <span className="muted">{dash(d.mtime)}</span>
              </div>
              <p className="muted">{dash(d.path)}</p>
              {/\.dxf$/i.test(d.path || '') && (
                <img className="preview" src={api.preview(d.path)} alt={`Preview of ${d.name}`} />
              )}
            </div>
          ))}
          {!deliverables.length && <p className="muted">No deliverables listed.</p>}
        </>
      )}
    </main>
  )
}
