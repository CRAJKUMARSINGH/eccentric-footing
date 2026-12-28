// Patch 009 R5 / patch 010 C1 — STRUDS console route.
//
// NOT YET PORTED: the legacy console (ecc_console.html) remains the live page.
export default function Console() {
  return (
    <main>
      <h1>STRUDS console</h1>
      <p className="lede">Receiver-side view of the STRUDS pipeline.</p>
      <hr className="rule" />
      <p className="note">
        This route is scaffolded but not yet ported. Use the legacy console
        until its parity checklist item is complete.
      </p>
      <p><a href="/console">Open the legacy console →</a></p>
    </main>
  )
}
