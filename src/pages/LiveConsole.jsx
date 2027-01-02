// Patch 010 C1 — STRUDS console route, ported from ecc_console.html.
//
// Receiver-side view of the strudwin.exe pipeline: the read-only state snapshot
// (/api/automation/state), a diagnostics zip (an anchor, not a fetch), a run
// trigger (/api/pipeline/run, refused while one is already running) and the
// run/review lists (/api/runs, /api/review). It never drives STRUDS itself.
import { useEffect, useState } from 'react'
import { api } from '../api.js'

const STATUS_CLASS = {
  RUNNING: 'b-running', WAITING: 'b-waiting', COMPLETED: 'b-completed',
  FAILED: 'b-failed', BLOCKED: 'b-blocked', 'RECOVERY REQUIRED': 'b-recovery',
  IDLE: 'b-idle',
}
const SOLVER_BADGE = {
  READY: 'b-completed', BUSY: 'b-running', UNPINNED: 'b-blocked', UNAVAILABLE: 'b-failed',
}
const dash = (v) => (v === null || v === undefined || v === '') ? '—' : String(v)
const Badge = ({ status }) => (
  <span className={`badge ${STATUS_CLASS[status] || 'b-waiting'}`}>{status || 'WAITING'}</span>
)

export default function Console() {
  const [state, setState] = useState(null)
  const [runs, setRuns] = useState(null)
  const [review, setReview] = useState(null)
  const [err, setErr] = useState(null)
  const [note, setNote] = useState(null)

  const loadState = () =>
    api.automationState()
      .then((s) => { setState(s); setErr(null) })
      .catch((e) => setErr(String(e)))

  const loadLists = () => {
    api.runs().then(setRuns).catch(() => setRuns([]))
    api.review().then(setReview).catch(() => setReview(null))
  }

  useEffect(() => {
    let alive = true
    const tick = () => api.automationState()
      .then((s) => { if (alive) { setState(s); setErr(null) } })
      .catch((e) => { if (alive) setErr(String(e)) })
    tick()
    const id = setInterval(tick, 5000)
    return () => { alive = false; clearInterval(id) }
  }, [])

  useEffect(() => { loadLists() }, [])

  const trigger = () =>
    api.pipelineRun('full')
      .then((r) => { setNote(r.message || `chain ${r.chain}`); loadState() })
      .catch((e) => setNote(String(e)))

  const s = state
  const attention = s && ['BLOCKED', 'FAILED', 'RECOVERY REQUIRED'].includes(s.status)
  const failCount = review?.counts?.fail_members ?? null

  return (
    <main>
      <h1>STRUDS console — receiver side</h1>
      <p className="lede">
        Read-only receiver for the strudwin.exe pipeline. Completion is judged on
        verified outputs, never on a button click; the diagnostics download and
        the run list carry the evidence.
      </p>
      <hr className="rule" />

      <h2>Execution status</h2>
      <div className="panel">
        <div className="row">
          <Badge status={s?.status} />
          <span className="muted">phase</span> <strong>{dash(s?.phase)}</strong>
          <span className="muted">operation</span> <strong>{dash(s?.operation)}</strong>
          <span className="muted">lane</span> <span className="muted">{dash(s?.lane)}</span>
        </div>
        <div className="grid" style={{ marginTop: 16 }}>
          <div className="kv"><div className="k">started</div><div className="v">{dash(s?.started)}</div></div>
          <div className="kv"><div className="k">updated</div><div className="v">{dash(s?.updated)}</div></div>
          <div className="kv"><div className="k">elapsed (s)</div><div className="v">{dash(s?.elapsed_s)}</div></div>
          <div className="kv"><div className="k">events</div><div className="v">{(s?.events || []).length}</div></div>
          <div className="kv"><div className="k">deliverables</div><div className="v">{(s?.deliverables || []).length}</div></div>
          <div className="kv"><div className="k">solver</div><div className="v"><span className={`badge ${SOLVER_BADGE[s?.solver?.state] || 'b-waiting'}`}>{dash(s?.solver?.state)}</span></div></div>
        </div>
        {attention && (
          <p className="crash" style={{ marginTop: 16 }}>
            Attention: the last recorded operation ended in {s.status}. See the
            error panel below; a live run is not necessarily progressing.
          </p>
        )}
      </div>

      <hr className="rule" />

      <h2>Trigger</h2>
      <div className="row">
        <button className="btn-primary" onClick={trigger}>Aggregate latest output</button>
        <a className="dl" href={api.automationDiag()}>Download diagnostics (.zip)</a>
        {note && <span className="muted">{note}</span>}
      </div>
      <p className="muted">
        This refreshes the latest output index; it does not start STRUDS or STAAD.
        Live STRUDS execution requires a separate delegated run and intake file.
      </p>

      <hr className="rule" />

      <h2>Stage pipeline</h2>
      <table>
        <thead><tr><th style={{ width: 48 }}>#</th><th>state</th><th style={{ width: 200 }}>status</th></tr></thead>
        <tbody>
          {(s?.stages || []).map((name, i) => (
            <tr key={name}>
              <td>{i + 1}</td>
              <td className={i === s.stage_index ? 'crash' : undefined}>{name}</td>
              <td><span className={`badge ${i === s.stage_index ? (STATUS_CLASS[s.status] || 'b-waiting') : 'b-idle'}`}>{i === s.stage_index ? (s.status || 'active') : '—'}</span></td>
            </tr>
          ))}
        </tbody>
      </table>

      <hr className="rule" />

      <h2>Error and recovery</h2>
      <table>
        <thead><tr><th>when</th><th>phase</th><th>status</th><th>operation</th></tr></thead>
        <tbody>
          {(s?.failures || []).map((e, i) => (
            <tr key={i}>
              <td>{dash(e.iso || e.ts)}</td>
              <td>{dash(e.phase)}</td>
              <td><Badge status={e.status || 'FAILED'} /></td>
              <td>{dash(e.action)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {!(s?.failures || []).length && <p className="muted">No failed, blocked or recovery events recorded.</p>}

      <hr className="rule" />

      <h2>Runs</h2>
      <table>
        <thead><tr><th>id</th><th>agent</th><th>opened</th><th>status</th><th className="num">receipts</th></tr></thead>
        <tbody>
          {(runs || []).map((run) => (
            <tr key={run.id}>
              <td>{run.id}</td>
              <td className="muted">{dash(run.agent)}</td>
              <td className="muted">{dash(run.opened)}</td>
              <td><span className={`badge ${run.status === 'complete' ? 'b-completed' : run.status === 'open' ? 'b-running' : 'b-waiting'}`}>{dash(run.status)}</span></td>
              <td className="num">{(run.receipts || []).length}</td>
            </tr>
          ))}
          {runs && runs.length === 0 && <tr><td colSpan={5} className="muted">No runs recorded.</td></tr>}
          {!runs && <tr><td colSpan={5} className="muted">Loading…</td></tr>}
        </tbody>
      </table>

      <hr className="rule" />

      <h2>Review</h2>
      {!review && <p className="muted">Loading…</p>}
      {review && (
        <div className="panel">
          <div className="row">
            <span className={`badge ${(review.verdict || review.status) === 'OK' ? 'b-completed' : 'b-failed'}`}>
              {dash(review.verdict || review.status)}
            </span>
            <span className="muted">building</span> <strong>{dash(review.building)}</strong>
            <span className="muted">cycle</span> <span className="muted">{dash(review.version)}</span>
            <span className="muted">generated</span> <span className="muted">{dash(review.generated)}</span>
          </div>
          {failCount !== null && (
            <p className="muted" style={{ marginTop: 16 }}>
              {failCount} member(s) fail the structural safety audit; {review.counts?.warn_findings ?? '—'} warnings recorded.
            </p>
          )}
          {review.error && <p className="crash" style={{ marginTop: 16 }}>{review.error}</p>}
          <h3>Required actions</h3>
          <ol className="home-list">
            {(review.required_actions || []).map((a, i) => <li key={i}>{a}</li>)}
          </ol>
          {review.ui_lint && (
            <p className="muted">
              UI lint: <span className={`badge ${review.ui_lint.status === 'CLEAN' ? 'b-completed' : 'b-failed'}`}>{review.ui_lint.status}</span>{' '}
              violations {review.ui_lint.violations} · surfaces {review.ui_lint.surfaces}
            </p>
          )}
        </div>
      )}

      {err && <p className="crash">Could not read automation state: {err}</p>}
    </main>
  )
}
