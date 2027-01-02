// Patch 009 R1 — the SPA shell. One nav item per migrated route; legacy Flask
// pages are still reachable by their own URLs until their route lands here
// (strangler pattern, patch 010 C5). Absolute <a> links leave the SPA on
// purpose — that is the rollback path, not a bug.
//
// Patch 011 E5 — the read-only solver verdict is surfaced here, app-wide: a
// live RUN needs READY, and every reason a run would be refused (BUSY lock,
// UNPINNED / UNAVAILABLE install) belongs in front of the user on every route,
// not only inside /automation.
import { useEffect, useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { api } from '../api.js'
import { SOLVER_BADGE } from '../solver.js'

const ROUTES = [
  ['/', 'Home'],
  ['/calculator', 'Calculator'],
  ['/components', 'Components'],
  ['/intake', 'Intake'],
  ['/projects/new', 'Workbook import'],
  ['/automation', 'Automation'],
  ['/peb/drawings', 'PEB drawings'],
  ['/drafting/pdf', 'Drafting'],
  ['/console', 'Console'],
  ['/peb/optimize', 'PEB optimise'],
  ['/peb/purlins', 'PEB purlins'],
  ['/deploy', 'Deploy'],
]

// Flask still serves these at the repo root while the migration is partial.
const LEGACY = ['/workflow', '/new-project', '/new-building', '/drafting/eccentric']

export default function Shell() {
  const [solver, setSolver] = useState(null)

  useEffect(() => {
    let alive = true
    const tick = () => api.solver()
      .then((v) => { if (alive) setSolver(v) })
      .catch(() => { if (alive) setSolver(null) })
    tick()
    const id = setInterval(tick, 30000)
    return () => { alive = false; clearInterval(id) }
  }, [])

  const state = solver?.state
  const code = solver?.code ? `${solver.code} ${solver.code_name || ''}`.trim() : null

  return (
    <>
      <div className="app-strip">
        Presentation layer — React (patch 009). Every design number still comes
        from the Python engines behind the Flask API.
      </div>
      <div className="solver-strip">
        <span className={`badge ${SOLVER_BADGE[state] || 'b-waiting'}`}>{state || '—'}</span>
        <span className="muted">solver</span>
        <span className="muted">{code || '—'}</span>
        {state && state !== 'READY' && solver?.remediation && (
          <span className="muted">— {solver.remediation}</span>
        )}
        <NavLink to="/automation" className="solver-more">automation →</NavLink>
      </div>
      <nav className="app-nav">
        {ROUTES.map(([to, label], i) => (
          <span key={to}>
            {i > 0 && <span className="pipe">|</span>}
            <NavLink
              to={to}
              end={to === '/'}
              className={({ isActive }) => (isActive ? 'active' : undefined)}
            >
              {label}
            </NavLink>
          </span>
        ))}
        <span className="pipe">|</span>
        <span className="muted">legacy:</span>
        {LEGACY.map((href) => (
          <a key={href} href={href} className="legacy">
            {href}
          </a>
        ))}
      </nav>
      <Outlet />
    </>
  )
}
