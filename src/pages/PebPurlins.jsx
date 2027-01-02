// Patch 010 — PEB purlin / girt screening. The drawings flag purlin sizing as
// "not included here — to be confirmed from purlin design software", so this
// page compares the two roof-purlin families the video weighs up: a hot-rolled
// square hollow section (IS 800) against a cold-formed Z (IS 801). Every
// section property, utilisation and weight arrives from peb/purlins.py via
// /api/peb/purlins (C8): the client computes nothing.
import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'

const fmt = (n, digits = 2) =>
  Number.isFinite(Number(n))
    ? new Intl.NumberFormat('en', { maximumFractionDigits: digits }).format(Number(n))
    : '—'

const u = { span: 'm', spacing: 'm', dead: 'kPa', live: 'kPa', wind: 'kPa', cost: '/kg' }

function Field({ label, unit, value, set }) {
  return (
    <label className="field">
      <span>{label}</span>
      <span className="entry">
        <input type="number" step="any" value={value} onChange={(e) => set(e.target.value)} />
        <small>{unit}</small>
      </span>
    </label>
  )
}

function RankTable({ title, rows }) {
  return (
    <section>
      <div className="sectionHead">
        <h2>{title}</h2>
        <span className="muted">{rows.length} ranked (lightest passing first)</span>
      </div>
      <table>
        <thead>
          <tr>
            <th>Section</th><th>Depth mm</th><th>Thk mm</th><th>A mm²</th>
            <th>Md kN·m</th><th>M* kN·m</th><th>Defl mm</th>
            <th>Util</th><th>Steel kg</th><th>Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.label} className={r.passed ? undefined : 'muted'}>
              <td>{r.label}</td>
              <td className="num">{fmt(r.d_mm, 0)}</td>
              <td className="num">{fmt(r.t_mm, 1)}</td>
              <td className="num">{fmt(r.A_mm2, 0)}</td>
              <td className="num">{fmt(r.Md_kNm, 2)}</td>
              <td className="num">{fmt(r.M_design_kNm, 2)}</td>
              <td className="num">{fmt(r.defl_mm, 1)}</td>
              <td className="num">{fmt(r.util, 3)}</td>
              <td className="num">{fmt(r.mass_kg, 1)}</td>
              <td>
                <span className={`badge ${r.passed ? 'b-completed' : 'b-failed'}`}>
                  {r.passed ? 'PASS' : 'NO PASS'}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

export default function PebPurlins() {
  const [examples, setExamples] = useState([])
  const [name, setName] = useState('')
  const [f, setF] = useState({ span: '6', spacing: '1.5', dead: '0.15', live: '0.57', wind: '1.0', cost: '0' })
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)

  const set = (k) => (v) => setF((prev) => ({ ...prev, [k]: v }))

  useEffect(() => {
    let alive = true
    api.pebExamples()
      .then((rows) => {
        if (!alive) return
        setExamples(rows)
        setName(rows[0]?.name || '')
      })
      .catch((e) => alive && setErr(String(e)))
    return () => { alive = false }
  }, [])

  // Selecting a portfolio frame fills the span and loads from the server —
  // the same numbers the frame was designed with (bay spacing, roof dead/live,
  // wind uplift = pz·|cpe_roof − cpi|).
  const pick = useCallback(async (projectName) => {
    setName(projectName)
    if (!projectName) return
    setBusy(true)
    setErr(null)
    try {
      const r = await api.pebPurlins({ model: projectName })
      setRes(r)
      setF((prev) => ({
        ...prev,
        span: String(r.span_m), spacing: String(r.spacing_m),
        dead: String(r.roof_dead_kpa), live: String(r.roof_live_kpa),
        wind: String(r.wind_roof_kpa),
      }))
    } catch (e) {
      setRes(null)
      setErr(String(e))
    } finally {
      setBusy(false)
    }
  }, [])

  const run = useCallback(async () => {
    setBusy(true)
    setErr(null)
    try {
      setRes(await api.pebPurlins(f))
    } catch (e) {
      setRes(null)
      setErr(String(e))
    } finally {
      setBusy(false)
    }
  }, [f])

  const bs = res?.best_shs
  const bz = res?.best_z

  return (
    <main>
      <h1>PEB purlin screening</h1>
      <p className="lede">
        The PEB drawings leave purlin sizing to dedicated purlin software — this
        page fills that gap at screening level. For a purlin span, spacing and
        roof load it sizes the two common roof purlins head-to-head: a hot-rolled
        square hollow section (IS 800:2007) and a cold-formed Z (IS 801:1975),
        then compares them by steel weight and cost.
      </p>
      {err && <p className="crash">Could not screen purlins: {err}</p>}
      <hr className="rule" />

      <section>
        <div className="sectionHead">
          <h2>Inputs</h2>
          <span className="muted">IS 800 Table 4: 1.5(DL+LL) vs 0.9DL+1.5WL</span>
        </div>
        <div className="row">
          <label className="preset">Portfolio frame
            <select value={name} onChange={(e) => pick(e.target.value)} disabled={!examples.length || busy}>
              {!examples.length && <option value="">Loading…</option>}
              {examples.map((e) => <option key={e.name} value={e.name}>{e.title || e.name}</option>)}
            </select>
          </label>
          <button className="btn-primary" onClick={run} disabled={busy}>
            {busy ? 'Screening…' : 'Compare purlins'}
          </button>
        </div>
        <div className="fields">
          <Field label="Purlin span" unit={u.span} value={f.span} set={set('span')} />
          <Field label="Purlin spacing" unit={u.spacing} value={f.spacing} set={set('spacing')} />
          <Field label="Roof dead" unit={u.dead} value={f.dead} set={set('dead')} />
          <Field label="Roof live" unit={u.live} value={f.live} set={set('live')} />
          <Field label="Roof wind uplift" unit={u.wind} value={f.wind} set={set('wind')} />
          <Field label="Steel rate" unit={u.cost} value={f.cost} set={set('cost')} />
        </div>
        <p className="note">
          {res?.disclaimer || 'Screening only — confirm the selected purlin in purlin-design software and with a structural engineer.'}
        </p>
      </section>

      {res && (
        <section>
          <div className="sectionHead">
            <h2>Verdict</h2>
            {res.project && <span className="muted">frame loads from {res.project}</span>}
          </div>
          <p className="note">{res.verdict}</p>
          <div className="metrics">
            <div>
              <span>Lightest SHS</span>
              <strong>{bs ? `${bs.label} · ${fmt(bs.util, 3)}` : 'none passes'}</strong>
            </div>
            <div>
              <span>Lightest Z</span>
              <strong>{bz ? `${bz.label} · ${fmt(bz.util, 3)}` : 'none passes'}</strong>
            </div>
            <div>
              <span>Lighter family</span>
              <strong>
                {res.winner || '—'}
                {res.saving_pct != null && <small> · {fmt(res.saving_pct, 1)}%</small>}
              </strong>
            </div>
          </div>
        </section>
      )}

      {res && <RankTable title="Square hollow sections (IS 800)" rows={res.shs} />}
      {res && <RankTable title="Cold-formed Z purlins (IS 801)" rows={res.z} />}
    </main>
  )
}
