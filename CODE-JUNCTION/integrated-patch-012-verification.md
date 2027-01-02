# Integrated patch 012 verification

## Scope and base

Base: GitHub main cc253e39e5ebd0a1a2dddd551c851429236551c7,
checked through the connected GitHub API on 2027-01-02.

This integration preserves the PEB optimization/purlins and engineering updates
already committed in a9cb89b and the subsequent inbox/document triage. It does
not revive the deleted handoff documents or overwrite current engineering data.

## Delivered changes

- Unified STRUDS executable discovery and repository-root pin/run paths.
- Read-only STAAD readiness in the shared solver verdict and /staad report.
- Contract run state takes precedence over heuristic desktop log wording.
- Offline fake driver is importable without the tests package.
- Resume validates frozen intake, solver identity, artifacts, terminal state
  and retry limits; refusals preserve the original state and write separate
  resume_refusal.json evidence. Completed checkpoints advance to the next phase.
- Preview handling is unified, output-root constrained, typed and cached;
  legacy PDF/PNG passthrough remains supported.
- Current PEB optimization and purlins remain available. Drawing response
  handling, direct deep-link asset loading and drafting overlays are corrected.
- The A-Z register stays at /app/intake; workbook import is added separately.
  Live-console polling and controls remain in the Live monitor tab.
- Legacy Flask pages remain served. Accepted ADR 0009 remains unchanged;
  further cutover is frozen in ADR 0010.
- Test-only project outputs are isolated. Existing generated output is neither
  deleted nor untracked by this integration.

## Verification environment

Linux, Python 3.11.18; editable root installation with [ci,docs].
The pinned drawing dependencies include PyMuPDF 1.24.10 and matplotlib 3.9.2.
React is built with Vite; Vitest runs with at most two workers.

The source was acquired as a GitHub zipball, which contains no Git metadata.
The ordinary first verify --all run had exactly three failures: gate-api,
changelog, and the test that invokes gate-api. All were missing-history errors,
not failing engineering calculations. Default tests had no other failures;
slow, packaged and end-to-end phases passed.

For the final run, a temporary read-only archive adapter supplies actual
GitHub-fetched evidence for six Git read commands: current main SHA, the
current-main API snapshot, the real v0.1.1 tag, complete release commit messages
and changed paths, and the zipball's tracked paths. It writes no Git objects,
changes no project check, and is not included in the source patch. The full
release diff was read because the comparison JSON file list is truncated at
300 files. R23 was independently checked over all 2,729 archive file paths.

## Final results

The final `python -m tools.verify --all` run exited 0: all 25 phases passed.
The optional desktop phase was explicitly skipped for missing strudwin.exe;
this is not a live-solver pass. Default, slow, packaged and end-to-end phases
returned 0. The final React build passed and all 12 Vitest tests passed.
The additional residual-gap suite passed 18 tests, including all resume-refusal
rules. Preview/deep-link regression checks passed after the last source edits.

## Browser checks

A real Chromium browser exercised the locally running Flask-served build:

- One-click optimization returned 648 ranked candidates for the first example.
- Candidate CSV downloaded and had nonzero content.
- Purlin comparison returned SHS and Z results and a screening verdict.
- PEB drawings rendered actual SVG sheets; SVG download was inspected.
- Direct links loaded the register, workbook, console, drafting and deploy pages.
- The retained live-console screen remained reachable.
- A real uploaded PNG rendered its column and closed outline overlay.
- Purlin controls were checked at a 390-pixel phone width.

Desktop, drawing, drafting and phone screenshots were inspected. The browser
had no page exceptions or unexpected API failures; the only console warning
was the pre-existing missing favicon request.

## Limits and outstanding operational checks

No live STRUDS or STAAD execution was performed on this Linux host. The
mandatory preflight reports Windows and automation modules unavailable. The
runbook dry-run command produced the phase plan, not a completed design run.
Windows/live verification and delegated MODEL_BUILD evidence still require the
real solver machine. Optimization and purlins remain screening aids, not a
substitute for verified structural design or independent engineering review.

Current main tracks 628 output files totaling 33,576,215 bytes. The retention
policy is documented, but one-time untracking is a separate deliberate commit.
No generated output, trace digest, or engineering project data is changed by
this source patch. Fresh checkouts apply the CRLF rule through .gitattributes.
