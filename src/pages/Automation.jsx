// Patch 009 R4 — Automation dashboard, ported from automation.html.
//
// Consumes the three endpoints that already exist (/api/automation/state,
// /api/automation/diagnostics, /api/pipeline/run). automation_state.py promises
// "never raises: a missing artefact yields an empty field", so this component
// renders empty states directly instead of defensive gymnastics.
//
// The lane trigger surfaces the "lane" field patch 008 B1.2 added to
// /api/pipeline/run. Read-only by default: it never drives STRUDS itself,
// it asks the server to run the default (preflight-only) lane.
import { useEffect, useState } from 'react'
import { api } from '../api.js'

const STATUS_CLASS = {
  RUNNING: 'b-running', WAITING: 'b-waiting', COMPLETED: 'b-completed',
  FAILED: 'b-failed', BLOCKED: 'b-blocked', 'RECOVERY REQUIRED': 'b-recovery',
  IDLE: 'b-idle',
}
const dash = (v) => (v === null || v === undefined || v === '') ? '—' : String(v)
const Badge = ({ status }) => (
  <span className={`badge ${STATUS_CLASS[status] || 'b-waiting'}`}>{status || 'WAITING'}</span>
)
// Patch 011 E5 — the solver verdict maps onto the existing badge classes.
const SOLVER_BADGE = {
  READY: 'b-completed', BUSY: 'b-running', UNPINNED: 'b-blocked', UNAVAILABLE: 'b-failed',
}

export default function Automation() {
  const [state, setState] = useState(null)
  const [err, setErr] = useState(null)
  const [lane, setLane] = useState(null)

  useEffect(() => {
    let alive = true
    const tick = () => api.automationState()
      .then((s) => { if (alive) { setState(s); setErr(null) } })
      .catch((e) => { if (alive) setErr(String(e)) })
    tick()
    const id = setInterval(tick, 3000)
    return () => { alive = false; clearInterval(id) }
  }, [])

  const trigger = (chain) =>
    api.pipelineRun(chain).then((r) => setLane(r.lane ?? chain)).catch((e) => setErr(String(e)))

  const s = state
  const attention = s && ['BLOCKED', 'FAILED', 'RECOVERY REQUIRED'].includes(s.status)

  return (
    <main>
      <h1>STRUDS automation — execution dashboard</h1>
      <p className="lede">
        Execution-stage indicator, live log and deliverables browser for the
        strudwin.exe pipeline. Status is derived from
        <code> output/pipeline_run.jsonl</code>.
      </p>
      <hr className="rule" />

      <h2>Execution status</h2>
      <div className="panel">
        <div className="row">
          <Badge status={s?.status} />
          <span className="muted">phase</span> <strong>{dash(s?.phase)}</strong>
          <span className="muted">source</span> <span className="muted">{dash(s?.state_source)}</span>
        </div>
        <div className="grid" style={{ marginTop: 16 }}>
          <div className="kv"><div className="k">operation</div><div className="v">{dash(s?.operation)}</div></div>
          <div className="kv"><div className="k">started</div><div className="v">{dash(s?.started)}</div></div>
          <div className="kv"><div className="k">updated</div><div className="v">{dash(s?.updated)}</div></div>
          <div className="kv"><div className="k">elapsed (s)</div><div className="v">{dash(s?.elapsed_s)}</div></div>
          <div className="kv"><div className="k">events</div><div className="v">{(s?.events || []).length}</div></div>
          <div className="kv"><div className="k">debug dumps</div><div className="v">{(s?.debug_dirs || []).length}</div></div>
        </div>
        <div className="legend">{(s?.statuses || []).map((st) => <Badge key={st} status={st} />)}</div>
        {attention && (
          <p className="crash">
            Attention: the last recorded operation ended in {s.status}. See the
            error and recovery panel below; a live run is not necessarily
            progressing.
          </p>
        )}
        {s?.status === 'COMPLETED' && (
          <p className="muted">Last recorded operation completed. Verify the deliverables below before sign-off.</p>
        )}
      </div>

      <hr className="rule" />

      <h2>Solver</h2>
      <div className="panel">
        <div className="row">
          <span className={`badge ${SOLVER_BADGE[s?.solver?.state] || 'b-waiting'}`}>
            {s?.solver?.state || 'UNKNOWN'}
          </span>
          <span className="muted">code</span>
          <strong>{dash(s?.solver?.code)} {dash(s?.solver?.code_name)}</strong>
          <span className="muted">executable</span>
          <span className="muted">{dash(s?.solver?.struds_exe)}</span>
        </div>
        {(s?.solver?.reasons || []).map((r, i) => <p key={i} className="crash">{r}</p>)}
        {s?.solver?.remediation && <p className="muted">What to do: {s.solver.remediation}</p>}
        {(s?.solver?.warnings || []).map((w, i) => <p key={i} className="muted">warning: {w}</p>)}
        {s?.solver?.lock && (
          <p className="muted">
            Desktop held by pid {dash(s.solver.lock.pid)} ({dash(s.solver.lock.owner)}),
            last heartbeat {dash(s.solver.lock.age_s)} s ago.
          </p>
        )}
        {s?.solver?.last_receipt && (
          <p className="muted">
            Last receipt: run {dash(s.solver.last_receipt.run_id)} — {dash(s.solver.last_receipt.code)}{' '}
            {dash(s.solver.last_receipt.code_name)} at {dash(s.solver.last_receipt.phase)}:{' '}
            {dash(s.solver.last_receipt.message)}
          </p>
        )}
      </div>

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

      <h2>Lane trigger</h2>
      <div className="row">
        <button className="btn-outline" onClick={() => trigger('shadow')}>Run default lane</button>
        {lane && <span className="muted">lane: <strong>{lane}</strong></span>}
      </div>
      <p className="muted">
        The default lane is preflight-only and never drives the desktop; the
        delegated lane is opt-in on the STRUDS machine (patch 008 B1).
      </p>

      <hr className="rule" />

      <h2>Live log</h2>
      <div className="row" style={{ marginBottom: 8 }}>
        <a className="dl" href={api.automationDiag()}>Download diagnostics (.zip)</a>
      </div>
      <pre>{
        [...(s?.events || []).map((e) => [e.iso || e.ts, e.phase, e.action].filter(Boolean).join('  ')),
         '', '--- struds_pipeline_log.txt (tail) ---', ...(s?.log_tail || [])].join('\n')
      }</pre>

      <hr className="rule" />

      <h2>Error and recovery panel</h2>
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

      <h2>Deliverables</h2>
      <table>
        <thead><tr><th>kind</th><th>name</th><th>path</th><th className="num">bytes</th><th>modified</th></tr></thead>
        <tbody>
          {(s?.deliverables || []).map((d, i) => (
            <tr key={i}><td>{d.kind}</td><td>{d.name}</td><td>{d.path}</td><td className="num">{d.size}</td><td>{d.mtime}</td></tr>
          ))}
        </tbody>
      </table>

      <hr className="rule" />

      <h2>Revision history (Jinalaya)</h2>
      <table>
        <thead><tr><th>version</th><th>std</th><th>bld</th><th>status</th><th>track</th><th>note</th></tr></thead>
        <tbody>
          {(s?.revisions || []).map((v, i) => (
            <tr key={i}><td>{v.version}</td><td>{v.std}</td><td>{v.bld}</td><td>{v.status}</td><td>{v.track}</td><td>{v.note}</td></tr>
          ))}
        </tbody>
      </table>

      {err && <p className="crash">Could not read automation state: {err}</p>}
    </main>
  )
}
