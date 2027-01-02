// Patch 010 C1 — Component index route, ported from components.html.
//
// "Move, don't rewrite": the client renders, the server computes. GET
// /components lists the struds.components.REGISTRY modules (name -> one-line
// description); POST /component/<name> dispatches one design with a JSON body
// and returns geometry, reinforcement, checks and a feasible verdict. No design
// formula or code-clause constant lives here — only the server's answer.
import { useEffect, useState } from 'react'
import { api } from '../api.js'

const fmt = (v) => {
  if (typeof v === 'number' && Number.isFinite(v)) return String(Number(v.toFixed(4)))
  if (v && typeof v === 'object') return JSON.stringify(v)
  return v === null || v === undefined || v === '' ? '—' : String(v)
}

// Booleans read as the reviewed OK/FAIL badges; everything else as text.
const Cell = ({ v }) =>
  typeof v === 'boolean'
    ? <span className={`badge ${v ? 'b-completed' : 'b-failed'}`}>{v ? 'OK' : 'FAIL'}</span>
    : <>{fmt(v)}</>

// One flat key/value table, mirroring the legacy renderer's per-section table.
const KVTable = ({ obj }) => (
  <table>
    <tbody>
      {Object.entries(obj).map(([k, v]) => (
        <tr key={k}><td>{k}</td><td className="num"><Cell v={v} /></td></tr>
      ))}
    </tbody>
  </table>
)

function Result({ result }) {
  const rows = Object.entries(result).filter(([, v]) => !(v && typeof v === 'object' && !Array.isArray(v)))
  const blocks = Object.entries(result).filter(([, v]) => v && typeof v === 'object' && !Array.isArray(v))
  const feasible = result.feasible
  const label = result.status || (feasible === undefined ? 'Done' : feasible ? 'Feasible' : 'Needs revision')
  const badge = feasible === undefined ? 'b-waiting' : feasible ? 'b-completed' : 'b-failed'
  return (
    <>
      <div className="row" style={{ marginBottom: 16 }}>
        <span className={`badge ${badge}`}>{label}</span>
      </div>
      {rows.length > 0 && <KVTable obj={Object.fromEntries(rows)} />}
      {blocks.map(([key, value]) => (
        <div key={key}>
          <h3>{key}</h3>
          <KVTable obj={value} />
        </div>
      ))}
      <details style={{ marginTop: 16 }}>
        <summary>Full result (JSON)</summary>
        <pre>{JSON.stringify(result, null, 2)}</pre>
      </details>
    </>
  )
}

export default function Components() {
  const [list, setList] = useState(null)
  const [err, setErr] = useState(null)
  const [selected, setSelected] = useState(null)
  const [inputs, setInputs] = useState('{}')
  const [result, setResult] = useState(null)
  const [runErr, setRunErr] = useState(null)
  const [running, setRunning] = useState(false)

  useEffect(() => {
    let alive = true
    api.components()
      .then((d) => { if (alive) setList(d) })
      .catch((e) => { if (alive) setErr(String(e)) })
    return () => { alive = false }
  }, [])

  const names = list ? Object.keys(list) : []

  const open = (name) => {
    setSelected(name)
    setInputs('{}')
    setResult(null)
    setRunErr(null)
  }

  const run = () => {
    let payload = {}
    const text = inputs.trim()
    if (text) {
      try { payload = JSON.parse(text) } catch (e) { setRunErr(`Inputs are not valid JSON: ${e.message}`); return }
    }
    setRunning(true)
    setRunErr(null)
    setResult(null)
    api.component(selected, payload)
      .then((r) => setResult(r))
      .catch((e) => setRunErr(String(e)))
      .finally(() => setRunning(false))
  }

  return (
    <main>
      <h1>Component index</h1>
      <p className="lede">
        The design modules that STRUDWIN does not cover, dispatched one at a time.
        Choose a module, edit its JSON inputs and run its checks on the server.
      </p>
      <hr className="rule" />

      <h2>Modules</h2>
      {err && <p className="crash">Could not read the component index: {err}</p>}
      {!list && !err && <p className="muted">Loading…</p>}
      {list && (
        <table>
          <thead>
            <tr><th>component</th><th>description</th><th style={{ width: 96 }}>action</th></tr>
          </thead>
          <tbody>
            {names.map((name) => (
              <tr key={name}>
                <td>{name}</td>
                <td className="muted">{list[name]}</td>
                <td><button className="btn-outline" onClick={() => open(name)}>Open</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {selected && (
        <>
          <hr className="rule" />
          <h2>Detail — {selected}</h2>
          <div className="panel">
            <p className="muted">{list?.[selected]}</p>
            <label className="field">
              <span>Inputs (JSON, sent as the POST body)</span>
              <textarea
                rows={8}
                spellCheck={false}
                value={inputs}
                onChange={(e) => setInputs(e.target.value)}
                style={{ width: '100%', padding: '8px 12px' }}
              />
            </label>
            <div className="row" style={{ marginTop: 16 }}>
              <button className="btn-primary" onClick={run} disabled={running}>
                {running ? 'Running…' : 'Run checks'}
              </button>
              <span className="muted">POST /component/{selected}</span>
            </div>
            {runErr && <p className="crash" style={{ marginTop: 16 }}>{runErr}</p>}
          </div>

          {result && (
            <div className="panel" style={{ marginTop: 24 }}>
              <Result result={result} />
            </div>
          )}
        </>
      )}
    </main>
  )
}
