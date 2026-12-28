// Patch 009 R5 / patch 010 C1 — Component index route.
//
// NOT YET PORTED: this is a placeholder that states the migration status and
// links to the legacy Flask page, which stays the source of truth until the
// parity checklist (docs/migration-parity.md) for this page is complete.
export default function Components() {
  return (
    <main>
      <h1>Component index</h1>
      <p className="lede">The design modules and their checks.</p>
      <hr className="rule" />
      <p className="note">
        This route is scaffolded but not yet ported. Until it is, the live page
        is the legacy Flask view, which already calls <code>/components</code>
        and <code>/component/&lt;name&gt;</code>.
      </p>
      <p><a href="/components">Open the legacy component index →</a></p>
    </main>
  )
}
