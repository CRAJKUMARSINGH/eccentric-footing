// Patch 009 R5 / patch 010 C1 — Project intake route.
//
// NOT YET PORTED: the intake wizard is the largest state machine (patch 009 R6
// row 4, patch 010 C7 step 3). Until ported it links to the legacy Flask pages.
export default function Intake() {
  return (
    <main>
      <h1>Project intake</h1>
      <p className="lede">Instruction-file workflow: intake, validation, model build.</p>
      <hr className="rule" />
      <p className="note">
        This route is scaffolded but not yet ported. The legacy intake pages
        remain live and are backed by <code>/api/workflow</code>.
      </p>
      <p>
        <a href="/new-project">Open legacy new project →</a>
        <span className="pipe"> | </span>
        <a href="/new-building">Open legacy new building →</a>
      </p>
    </main>
  )
}
