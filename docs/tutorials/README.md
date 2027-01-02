# Tutorials — how to use this repository

This repository does more than one job. It designs and checks RCC buildings
(fresh design, revision, independent proof check), designs individual RCC
components, and designs pre-engineered steel buildings (PEB). These tutorials
give one worked, runnable page per job.

Every command and every captured output below was run on this repository. Steps
that need the STRUDWIN 2009 or STAAD desktop are marked **desktop-only** and were
not run here; those steps come from the desktop runbook.

## Before you start

Run everything from the repository root. Two things trip people up.

The engine lives under `src/`, but a bare `import struds` can resolve to the
packaged copy under `struds-design-automation/` instead. Put `src/` first:

```powershell
$env:PYTHONPATH='src'      # Windows PowerShell
```

```bash
export PYTHONPATH=src      # macOS / Linux
```

`pip install -e .` also works and is the cleaner option once you have done it.

There are three separate apps and three ports. They have no cross-dependency:

- `python app_server.py` — Flask, <http://localhost:5000> (landing page, the
  component designer, the A-Z workflow register, binders).
- `python -m struds.web.app` — packaged console, <http://localhost:8000>.
- The React footing calculator is built into `dist/` and served by Flask at
  `/app/`.

## Which guide do you need?

| I want to ... | Guide |
| --- | --- |
| Design a brand-new RCC building (frame, schedules, footings, report) | [new-rcc-building](new-rcc-building.md) |
| Revise a design that already exists | [revision](revision.md) |
| Independently proof-check someone else's design | [proof-check](proof-check.md) |
| Design an eccentric / strap / combined pad footing | [eccentric-footing](eccentric-footing.md) |
| Design a dog-legged RCC staircase | [staircase](staircase.md) |
| Design a rectangular shear wall | [shear-wall](shear-wall.md) |
| Design a cantilever sunshade (chhajja) | [sunshade](sunshade.md) |
| Design an RCC lintel over an opening | [lintel](lintel.md) |
| Design a plinth tie beam | [plinth-beam](plinth-beam.md) |
| Design an RCC lift well (shaft walls + pit) | [lift](lift.md) |
| Design a pre-engineered steel building (portal-frame shed) | [peb](peb.md) |

## How the guides are arranged

Each guide follows the same shape, so you can skim any of them:

1. **Goal** and **engine** — what the guide does and which file implements it.
2. **Before you start** — inputs you must have, and any path setup.
3. **Quick start** — one command, with the real output.
4. **Reading the result** — what each field means.
5. **Variations** — the common changes and their effect.
6. **Desktop-only steps** — clearly marked, not run here.
7. **Troubleshooting** and **related** links.

## Two kinds of work

- **Offline / Python.** The RCC component engine (`struds components`), the
  new-building driver, the review engine and the PEB engine all run on any
  platform with no solver. These commands were run and checked here.
- **Desktop.** Building the STRUDWIN model, the live RCC design pass and the
  STAAD confirmation need Windows, STRUDS 2009 (`strudwin.exe`) and STAAD.Pro.
  The procedure is the [desktop runbook](../../STRUDS-RUNBOOK.md); the tutorials
  quote it and mark those steps **desktop-only**.

## The design register

Fresh design, revision and review each follow a mandated A-Z register in
[DESIGN-WORKFLOW.md](../DESIGN-WORKFLOW.md), opened at `/workflow`. The register
records who decided what, when, and against which evidence. The tutorials show
the command steps; the register is what makes them a deliverable.

## Where the rules live

- Public API and freeze policy: [API.md](../API.md), [API-POLICY](../audit/API-POLICY.md)
- Design decisions: [docs/adr](../adr/README.md)
- Beam and column revision standard: [RCC-MEMBER-REVISION.md](../RCC-MEMBER-REVISION.md)
- Findings and codes: [FINDINGS.md](../FINDINGS.md)
- Prose and link conventions: [STYLE.md](../STYLE.md)
- Product surface and exit codes: [PRODUCT.md](../PRODUCT.md)
- Repo operating rules: [AGENTS.md](../../AGENTS.md)
