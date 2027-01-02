// Patch 010 — PEB one-click optimisation ("structure optimisation in single
// click"). The page asks peb/optimize.py to rank the section / haunch / bay
// catalogue and renders the table; the winner is a SIMPLIFIED screening pick
// and must be verified in STAAD. The client computes nothing (C8): every
// utilisation, weight and rank arrives from the Python engine.
import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'

const fmt = (n, digits = 2) =>
  Number.isFinite(Number(n))
    ? new Intl.NumberFormat('en', { maximumFractionDigits: digits }).format(Number(n))
    : '—'

export default function PebOptimize() {
  const [examples, setExamples] = useState([])
  const [name, setName] = useState('')
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)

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

  // One click: the server searches the catalogue and returns the ranked list.
  const run = useCallback(async (projectName) => {
    if (!projectName) return
    setBusy(true)
    setErr(null)
    try {
      setRes(await api.pebOptimize(projectName))
    } catch (e) {
      setRes(null)
      setErr(String(e))
    } finally {
      setBusy(false)
    }
  }, [])

  const select = (e) => {
    setName(e.target.value)
    setRes(null)
  }

  const best = res?.best
  const model = examples.find((e) => e.name === name)

  return (
    <main>
      <h1>PEB structure optimisation</h1>
      <p className="lede">
        Search the column / rafter / haunch / bay catalogue for the lightest portal
        frame that passes the strength and deflection screening check — one click,
        ranked by steel weight.
      </p>
      {err && <p className="crash">Could not optimise: {err}</p>}
      <hr className="rule" />

      <section>
        <div className="sectionHead">
          <h2>Frame</h2>
          {model && (
            <span className="muted">
              span {fmt(model.span)} m · eave {fmt(model.eave)} m · {model.code}
            </span>
          )}
        </div>
        <div className="row">
          <label className="preset">Portfolio
            <select value={name} onChange={select} disabled={!examples.length || busy}>
              {!examples.length && <option value="">Loading…</option>}
              {examples.map((e) => <option key={e.name} value={e.name}>{e.title || e.name}</option>)}
            </select>
          </label>
          <button className="btn-primary" onClick={() => run(name)} disabled={!name || busy}>
            {busy ? 'Searching…' : 'Optimise in one click'}
          </button>
          {res && <a className="dl" href={api.pebOptimizeCsv(name)}>Download candidates CSV</a>}
        </div>
        <p className="note">
          {res?.disclaimer || 'Simplified screening checks only — verify the selected candidate in STAAD before use.'}
        </p>
      </section>

      {best && (
        <section>
          <div className="sectionHead">
            <h2>Best candidate</h2>
            <span className="muted">
              {res.n_passing} of {res.n_candidates} candidates pass · limit{' '}
              {fmt(res.utilization_limit, 2)}
            </span>
          </div>
          <div className="metrics">
            <div>
              <span>Column / rafter</span>
              <strong>{best.column} / {best.rafter}</strong>
            </div>
            <div>
              <span>Haunch / bay spacing</span>
              <strong>×{fmt(best.haunch_factor)} · {fmt(best.bay_spacing)} m</strong>
            </div>
            <div>
              <span>Steel weight</span>
              <strong>{fmt(best.steel_kg, 0)} <small>kg</small></strong>
            </div>
            <div>
              <span>Utilisation</span>
              <strong>{fmt(best.utilization, 3)}</strong>
            </div>
          </div>
        </section>
      )}

      {res && (
        <section>
          <div className="sectionHead">
            <h2>Candidates</h2>
            <span className="muted">{res.ranked.length} ranked (lightest passing first)</span>
          </div>
          <table>
            <thead>
              <tr>
                <th>#</th><th>Column</th><th>Rafter</th><th>Haunch</th>
                <th>Bay m</th><th>Bays</th><th>Length m</th>
                <th>Steel kg</th><th>Util</th><th>Status</th>
              </tr>
            </thead>
            <tbody>
              {res.ranked.map((r) => (
                <tr key={r.name} className={r.rank === 1 ? 'best-row' : undefined}>
                  <td>{r.rank}</td>
                  <td>{r.column}</td>
                  <td>{r.rafter}</td>
                  <td>×{fmt(r.haunch_factor)}</td>
                  <td>{fmt(r.bay_spacing)}</td>
                  <td>{r.n_bays}</td>
                  <td>{fmt(r.building_length_m, 1)}</td>
                  <td className="num">{fmt(r.steel_kg, 0)}</td>
                  <td className="num">{fmt(r.utilization, 3)}</td>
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
      )}
    </main>
  )
}
