// Patch 009 R1 / patch 010 C1 — Home (/). Echoes structcalc_landing.html as a
// React route; the landing's marketing copy is not design output, so it is safe
// to re-present here. Every link either stays in the SPA or points at a legacy
// Flask page that still exists during the migration.
import { Link } from 'react-router-dom'

export default function Home() {
  return (
    <main>
      <div className="intro">
        <div>
          <h1>StructCalc — eccentric footing design</h1>
          <p>
            RCC footing analysis, STRUDS automation and drafting deliverables.
            The interface is React; the numbers are computed once, in Python,
            behind the Flask API.
          </p>
        </div>
      </div>
      <section>
        <h2>Tools</h2>
        <ul className="home-list">
          <li><Link to="/calculator">Footing resultant calculator</Link> — resultant location and gross soil pressure.</li>
          <li><Link to="/components">Component index</Link> — the design modules and their checks.</li>
          <li><Link to="/automation">Automation dashboard</Link> — live STRUDS pipeline status (read-only).</li>
          <li><Link to="/intake">Project intake</Link> — instruction-file workflow.</li>
          <li><Link to="/peb/drawings">PEB drawings</Link> — screening portal-frame sheets (screening only).</li>
          <li><Link to="/peb/optimize">PEB optimisation</Link> — lightest passing frame, ranked in one click (screening only).</li>
          <li><Link to="/peb/purlins">PEB purlin screening</Link> — hot-rolled SHS vs cold-formed Z for roofs, by weight and cost (screening only).</li>
        </ul>
        <p className="note">
          Legacy pages remain served by Flask at their own URLs until each route
          above is fully ported (patch 010 C5 parity checklist).
        </p>
      </section>
    </main>
  )
}
