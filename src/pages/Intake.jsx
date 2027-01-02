// Patch 010 C1/C7 — Project intake route, ported from new_project.html /
// new_building.html and the /workflow register.
//
// The A–Z design register (workflow.py) is the state machine; this route only
// presents it. GET /api/basis is the canonical design basis the legacy intake
// pages display (net/gross SBC, founding depth, materials). GET /api/workflow
// returns the guide, task modes and component families; POST /api/workflow
// registers, opens and lists projects and revisions. Every decision — and every
// validation reason — comes back from the server.
import { useEffect, useState } from 'react'
import { api } from '../api.js'

const BASIS_FIELDS = [
  ['sbc_net_kNm2', 'net SBC', 'kN/m²'],
  ['sbc_gross_kNm2', 'gross SBC', 'kN/m²'],
  ['df_mm', 'founding depth', 'mm'],
  ['boundary_setback_mm', 'setback', 'mm'],
  ['cover_mm', 'cover', 'mm'],
  ['concrete', 'concrete', ''],
  ['steel', 'steel', ''],
  ['plot_width_mm', 'plot width', 'mm'],
  ['plot_length_mm', 'plot length', 'mm'],
]

const dash = (v) => (v === null || v === undefined || v === '') ? '—' : String(v)

const Field = ({ label, hint, children }) => (
  <label className="field">
    <span>{label}</span>
    {children}
    {hint && <small className="muted">{hint}</small>}
  </label>
)

export default function Intake() {
  const [basis, setBasis] = useState(null)
  const [meta, setMeta] = useState(null)
  const [loadErr, setLoadErr] = useState(null)
  const [project, setProject] = useState('')
  const [rev, setRev] = useState('')
  const [designer, setDesigner] = useState('')
  const [mode, setMode] = useState('fresh')
  const [baseline, setBaseline] = useState('')
  const [job, setJob] = useState(null)
  const [error, setError] = useState(null)
  const [busy, setBusy] = useState(false)
  const [jobs, setJobs] = useState(null)

  useEffect(() => {
    let alive = true
    api.basis().then((d) => { if (alive) setBasis(d) }).catch((e) => { if (alive) setLoadErr(String(e)) })
    api.workflow().then((d) => { if (alive) setMeta(d) }).catch((e) => { if (alive) setLoadErr(String(e)) })
    return () => { alive = false }
  }, [])

  const modes = meta?.modes ? Object.entries(meta.modes) : []
  const guide = meta?.guide || {}
  const components = meta?.components || ''

  const register = () => {
    setBusy(true)
    setError(null)
    const body = { action: 'create', project, rev, mode, designer }
    if (mode !== 'fresh') body.baseline = baseline
    api.workflow(body)
      .then((r) => { setJob(r); setBaseline('') })
      .catch((e) => setError(String(e)))
      .finally(() => setBusy(false))
  }

  const open = (p, r) => {
    setBusy(true)
    setError(null)
    api.workflow({ action: 'open', project: p, rev: r })
      .then((res) => { setJob(res); setProject(res.project); setRev(res.rev); setMode(res.mode) })
      .catch((e) => setError(String(e)))
      .finally(() => setBusy(false))
  }

  const listJobs = () => {
    setBusy(true)
    setError(null)
    api.workflow({ action: 'list' })
      .then((r) => setJobs(r.jobs || []))
      .catch((e) => setError(String(e)))
      .finally(() => setBusy(false))
  }

  const canRegister = project.trim().length > 0 && rev.trim().length > 0 && designer.trim().length > 0
    && (mode === 'fresh' || baseline.trim().length > 0)

  return (
    <main>
      <h1>Project intake</h1>
      <p className="lede">
        Register a project and revision against the mandated A–Z design register,
        then follow the guide to closure. The server holds the register; this is a
        presentation of it.
      </p>
      <hr className="rule" />

      {loadErr && <p className="crash">Could not reach the intake API: {loadErr}</p>}

      <section>
        <div className="sectionHead"><h2>Design basis</h2></div>
        {!basis && !loadErr && <p className="muted">Loading…</p>}
        {basis && (
          <div className="grid">
            {BASIS_FIELDS.filter(([k]) => k in basis).map(([k, label, unit]) => (
              <div className="kv" key={k}>
                <div className="k">{label}</div>
                <div className="v">{dash(basis[k])}{unit && ` ${unit}`}</div>
              </div>
            ))}
          </div>
        )}
      </section>

      <hr className="rule" />

      <h2>Step 1 — Task and identity</h2>
      <div className="panel">
        <div className="fields">
          <Field label="Task type">
            <select value={mode} onChange={(e) => setMode(e.target.value)}>
              {modes.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </Field>
          <Field label="Project">
            <span className="entry"><input value={project} onChange={(e) => setProject(e.target.value)} /></span>
          </Field>
          <Field label="Revision">
            <span className="entry"><input value={rev} onChange={(e) => setRev(e.target.value)} /></span>
          </Field>
          <Field label="Responsible designer">
            <span className="entry"><input value={designer} onChange={(e) => setDesigner(e.target.value)} /></span>
          </Field>
          {mode !== 'fresh' && (
            <Field label="Baseline revision" hint="The exact previously issued revision to revise from.">
              <span className="entry"><input value={baseline} onChange={(e) => setBaseline(e.target.value)} /></span>
            </Field>
          )}
        </div>
        <div className="row" style={{ marginTop: 16 }}>
          <button className="btn-primary" onClick={register} disabled={busy || !canRegister}>Register revision</button>
          <span className="muted">POST /api/workflow · action=create</span>
        </div>
        {error && <p className="crash" style={{ marginTop: 16 }}>{error}</p>}
      </div>

      <hr className="rule" />

      <h2>Step 2 — Register state</h2>
      {!job && <p className="muted">Register a revision, or open one from the list below.</p>}
      {job && (
        <div className="panel">
          <div className="row">
            <span className="badge b-running">{dash(job.project)}</span>
            <span className="muted">rev</span> <strong>{dash(job.rev)}</strong>
            <span className="muted">mode</span> <span className="muted">{dash(job.mode)}</span>
            {job.binder_ready && <span className="badge b-completed">binder ready</span>}
          </div>
          <div className="grid" style={{ marginTop: 16 }}>
            <div className="kv"><div className="k">next step</div><div className="v">{job.next ? `${job.next} — ${guide[job.next]?.[0] || ''}` : 'complete'}</div></div>
            <div className="kv"><div className="k">steps recorded</div><div className="v">{Object.keys(job.done || {}).length}</div></div>
            <div className="kv"><div className="k">history</div><div className="v">{(job.history || []).length}</div></div>
          </div>
          {job.blocked && <p className="crash" style={{ marginTop: 16 }}>Blocked: {job.blocked}</p>}
          <table>
            <thead><tr><th>step</th><th>title</th><th>done</th></tr></thead>
            <tbody>
              {Object.keys(guide).map((letter) => (
                <tr key={letter}>
                  <td>{letter}</td>
                  <td className="muted">{guide[letter]?.[0]}</td>
                  <td>{letter in (job.done || {}) ? <span className="badge b-completed">done</span> : letter === job.next ? <span className="badge b-running">current</span> : <span className="badge b-idle">—</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted" style={{ marginTop: 16 }}>Component families: {components || '—'}</p>
        </div>
      )}

      <hr className="rule" />

      <h2>Registered revisions</h2>
      <div className="row" style={{ marginBottom: 8 }}>
        <button className="btn-outline" onClick={listJobs} disabled={busy}>List revisions</button>
        <span className="muted">POST /api/workflow · action=list</span>
      </div>
      <table>
        <thead><tr><th>project</th><th>rev</th><th>mode</th><th>next</th><th style={{ width: 96 }}>action</th></tr></thead>
        <tbody>
          {(jobs || []).map((j, i) => (
            <tr key={i}>
              <td>{j.project}</td>
              <td>{j.rev}</td>
              <td className="muted">{j.mode}</td>
              <td>{dash(j.next)}</td>
              <td><button className="btn-outline" onClick={() => open(j.project, j.rev)}>Open</button></td>
            </tr>
          ))}
          {jobs && jobs.length === 0 && <tr><td colSpan={5} className="muted">No revisions registered.</td></tr>}
          {!jobs && <tr><td colSpan={5} className="muted">Press “List revisions”.</td></tr>}
        </tbody>
      </table>
    </main>
  )
}
