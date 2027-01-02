// Patch 009 R1 — the SPA shell. One nav item per migrated route; legacy Flask
// pages are still reachable by their own URLs until their route lands here
// (strangler pattern, patch 010 C5). Absolute <a> links leave the SPA on
// purpose — that is the rollback path, not a bug.
import { NavLink, Outlet } from 'react-router-dom'

const ROUTES = [
  ['/', 'Home'],
  ['/calculator', 'Calculator'],
  ['/components', 'Components'],
  ['/automation', 'Automation'],
  ['/intake', 'Intake'],
  ['/console', 'Console'],
  ['/peb/drawings', 'PEB drawings'],
  ['/peb/optimize', 'PEB optimise'],
  ['/peb/purlins', 'PEB purlins'],
]

// Flask still serves these at the repo root while the migration is partial.
const LEGACY = ['/components', '/automation', '/drafting', '/deploy-pack', '/console']

export default function Shell() {
  return (
    <>
      <div className="app-strip">
        Presentation layer — React (patch 009). Every design number still comes
        from the Python engines behind the Flask API.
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
