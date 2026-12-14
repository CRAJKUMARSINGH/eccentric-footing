# StructCalc / STRUDS — Software Architecture

**Version:** 0.2.0  
**Stack:** Python 3.11+ · React 19.1 · Vite 8 · FastAPI · SQLite WAL  
**Principle:** One instruction file in → two signed, hashed, A4-landscape B&W binders out.

---

## 1. What this software is

A local, offline structural design automation engine for IS 456:2000 buildings.  
An engineer writes one structured text file — one line per intent — and the system
produces two PDF binders:

| Binder | Code | Contains |
|--------|------|----------|
| Design & Detailing Set | BINDER-A | Cover, design basis, GEN_NOTES, all schedules, all plans, sections, details, BBS summary, calculation appendix |
| Construction Issue Set | BINDER-B | Cover, revision register, schedules + plans + sections + details **only** — no calc sheets, enforced by the sheet registry |

Both binders are **A4 landscape (297 × 210 mm), 15 mm margins, black and white, vector**.  
Drawing fit uses actual content extents, not source-page bounds — no half-empty pages.

---

## 2. Repository layout

```
struds-design-automation/          ← Python package root
├── src/struds/
│   ├── grammar/                   ← Lark DSL (instruction.lark, 40 verbs)
│   ├── design/                    ← IS 456 design engine
│   │   ├── adapter.py             ← IR → design model
│   │   ├── moment.py              ← Mu, Ast, slab/beam loads
│   │   ├── rebar.py               ← bar / mesh selection
│   │   ├── marks.py               ← immutable bar marks
│   │   ├── layout.py              ← column/beam/slab geometry
│   │   ├── strap_footing.py       ← single-pad / strap / combined decision
│   │   ├── biaxial_column.py      ← IS 456 Cl 39.6 biaxial column check
│   │   ├── saved_library.py       ← SQLite design library (save/fetch/diff)
│   │   └── workbook_to_struds.py  ← Excel workbook → .std + DSL fixture
│   ├── draw/                      ← Drawing engine
│   │   ├── sheet.py               ← A4 canvas (ezdxf + matplotlib + pymupdf)
│   │   ├── layers.py              ← fixed layer table (GRID/REBAR/DIM/TEXT…)
│   │   ├── dispatch.py            ← sheet type → renderer lookup
│   │   ├── plan_column.py         ← column plan sheet
│   │   ├── plan_beam.py           ← beam plan sheet
│   │   ├── plan_slab.py           ← slab plan sheet
│   │   ├── plan_footing.py        ← footing plan sheet
│   │   ├── sect_column.py         ← column section
│   │   ├── sect_beam.py           ← beam section
│   │   ├── sect_slab.py           ← slab section
│   │   ├── sect_footing.py        ← footing section
│   │   ├── detail_junction.py     ← beam-column junction 1:5
│   │   ├── sched_sheet.py         ← schedule table renderer
│   │   ├── notes.py               ← GEN_NOTES sheet
│   │   ├── grid.py                ← grid axis helper
│   │   ├── table.py               ← tabular layout helper
│   │   └── dxf_import.py          ← DXF / JSON / CSV → column list + DSL
│   ├── binder/                    ← PDF assembly
│   │   ├── page_layout.py         ← A4 297×210, 15mm margin, B&W constants
│   │   ├── registry.py            ← sheet registry (include_in A/B flag)
│   │   ├── order.py               ← binder ordering rules
│   │   ├── compile.py             ← PyMuPDF assembly
│   │   ├── toc.py                 ← bookmarks, page labels
│   │   ├── pdfa.py                ← PDF/A-2b, font embed
│   │   ├── manifest.py            ← SHA-256 per-sheet + file hash
│   │   └── stamp.py               ← digital signature hook
│   ├── opt/                       ← Constrained optimisation
│   │   ├── solve.py               ← scipy MILP wrapper
│   │   └── checks_is456.py        ← IS 456 constraint verifier
│   ├── rules/                     ← Code-check engine
│   │   ├── engine.py              ← run() / write() / input_hash()
│   │   ├── is456.py               ← IS 456 rule set
│   │   └── finding.py             ← Finding dataclass
│   ├── projects/                  ← Project model + store
│   │   ├── model.py
│   │   └── store.py
│   ├── review/                    ← PE review gate
│   │   ├── model.py
│   │   └── store.py
│   ├── sched/                     ← Schedule / BBS engine
│   │   └── weight.py
│   ├── web/                       ← FastAPI backend (localhost only)
│   │   ├── app.py                 ← all HTTP endpoints
│   │   ├── jobs.py                ← thread-pool job queue
│   │   └── review.py              ← review-gate web handlers
│   ├── cli.py                     ← struds parse|check|apply|undo|version
│   ├── ir.py                      ← typed IR dataclasses + IS 456 validators
│   ├── parser.py                  ← Lark → AST → IR nodes
│   ├── pipeline.py                ← IR → registry → sheets → binders
│   ├── gate.py                    ← @REVIEW / @ISSUE gate
│   ├── txn.py                     ← transaction log + @UNDO
│   ├── diff.py                    ← --diff flag implementation
│   ├── explain/                   ← --explain flag (clause citations)
│   │   ├── engine.py
│   │   └── clauses.py
│   └── doctor.py                  ← environment / dependency check

(root)                             ← RAJAT VILLA project (served by this engine)
├── src/
│   ├── main.jsx                   ← React 19.1 footing pressure calculator
│   ├── calculate.js               ← biaxial contact-pressure logic
│   ├── examples.js                ← sample load cases
│   └── style.css
├── app_server.py                  ← Flask server: landing page + PDF generate
├── structcalc_landing.html        ← StructCalc SPA (plain HTML, no build step)
├── generate_final_binder.py       ← RAJAT VILLA final binder (ReportLab)
├── generate_binder_A.py           ← RAJAT VILLA Binder A
├── generate_binder_B.py           ← RAJAT VILLA Binder B
├── design_data.py                 ← RAJAT VILLA rationalised design data
├── generate_edge_footing_designs.py ← fieldReady methodology, eccentric footings
├── RAJAT VILLA/                   ← project data (STRUDS files, HTML reports, PDFs)
├── fixtures/                      ← DSL fixtures (rajat_villa.txt, sample_valid.txt)
├── tests/                         ← parser tests (9 passing)
└── docs/                          ← tutorial_16_strap_analysis.md, instruction-spec.md
```

---

## 3. Data flow

```
instruction.txt  ──Lark──▶  AST  ──transform──▶  IR nodes
                                                      │
                              ┌───────────────────────┤
                              │                       │
                         IS 456 check            design engine
                         (rules/engine)          (design/adapter)
                              │                       │
                         PASS / FAIL             Model + Marks
                              │                       │
                         @REVIEW gate          draw/dispatch
                              │               (sheet PDFs via
                         @ISSUE gate          matplotlib+ezdxf)
                              │                       │
                         binder/registry ◀────────────┘
                              │
                    ┌─────────┴──────────┐
                    │                    │
              BINDER-A.pdf         BINDER-B.pdf
              (design issue)       (construction issue)
              + manifest.sha256    + manifest.sha256
```

---

## 4. API surface (FastAPI, localhost:8000)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/api/parse` | Grammar check only — no DB write |
| POST | `/api/check` | IS 456 rules, writes gate record |
| POST | `/api/build` | Full pipeline → BINDER-A + BINDER-B |
| GET  | `/api/jobs/{id}` | Poll job progress |
| GET  | `/api/status` | Gate status for a project/rev |
| GET  | `/api/download/{name}` | Download binder PDF |
| GET  | `/api/download/sheet/{name}` | Download individual sheet DXF/PDF |
| POST | `/api/library/save` | Save a completed design to library |
| GET  | `/api/library/{project}` | List all saved designs |
| GET  | `/api/library/{project}/{rev}/{mark}` | Fetch one record |
| POST | `/api/library/diff` | Diff two revisions for one mark |
| POST | `/api/footing/pad` | Single-pad / strap / combined decision |
| POST | `/api/footing/strap` | Design one strap beam |
| POST | `/api/column/biaxial` | IS 456 Cl 39.6 biaxial column check |
| POST | `/api/import/dxf` | DXF/JSON/CSV → column list + DSL |
| POST | `/api/workbook/to_std` | Excel workbook → STAAD .std + DSL |
| GET  | `/api/sample` | Return sample instruction fixture |

StructCalc landing page (Flask, localhost:5000) — RAJAT VILLA project tools:

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET  | `/` | StructCalc landing page |
| POST | `/parse` | Validate instruction.txt via Lark |
| POST | `/generate/binder_a` | Build RAJAT VILLA Binder A |
| POST | `/generate/binder_b` | Build RAJAT VILLA Binder B |
| POST | `/generate/both` | Build both, dated filenames |
| GET  | `/download/{filename}` | Download a dated PDF |
| GET  | `/status` | List existing PDFs |

---

## 5. Frontend layers

```
Layer 1 — React 19.1 + Vite 8
  src/main.jsx          Footing pressure calculator (biaxial, partial contact)
  Runs at: http://localhost:5173 (dev) or dist/ (built)
  Communicates with: standalone — does not call FastAPI or Flask

Layer 2 — StructCalc SPA (plain HTML, no build step)
  structcalc_landing.html   Project input form + PDF generator
  Served by: Flask app_server.py at localhost:5000
  Communicates with: Flask /parse, /generate/*, /download/*

Layer 3 — STRUDS console (FastAPI web UI)
  struds-design-automation/src/struds/web/app.py
  Serves: struds-design-automation/src/struds/web/static/index.html
  Communicates with: FastAPI all /api/* endpoints
  Runs at: http://localhost:8000
```

---

## 6. Page geometry — enforced everywhere

```python
# page_layout.py — single source of truth
MM     = 72 / 25.4           # pt per mm
WIDTH  = 297 * MM            # 841.9 pt  A4 landscape
HEIGHT = 210 * MM            # 595.3 pt
MARGIN =  15 * MM            #  42.5 pt  all four sides
# Printable area: 267 × 180 mm
```

**Drawing fit rule** — `page_layout.append_sheet()`:
1. Find actual content bounding box of the source sheet.
2. Scale to fit the printable area, preserving aspect ratio.
3. Never pad to full page if content is narrower — aspect ratio is correct, the
   unused space sits to the right or bottom.
4. No colour: everything rendered in greyscale (K channel only in CMYK).

**Why drawings were half-sized before:** the old `LayoutDrawing` used a hard-coded
class-level width instead of the parametric `avail_w` passed at instantiation.
Fixed in `generate_final_binder.py` — `LayoutDrawing(267*mm, 150*mm)`.

---

## 7. Technology stack — honest assessment

| Component | Tech | Version | Current fashion? |
|-----------|------|---------|-----------------|
| Instruction parser | Lark (Earley) | 1.1.9 | ✓ Yes — Lark is standard |
| Design engine | Python | 3.13 | ✓ Yes |
| Drawing (DXF) | ezdxf | 1.3.4 | ✓ Yes — industry standard |
| Drawing (PDF) | matplotlib + PyMuPDF | 3.9/1.24 | ✓ Adequate for vector B&W |
| PDF binder | PyMuPDF (pymupdf) | 1.24.10 | ✓ Yes |
| Backend | FastAPI + Pydantic v2 | 0.115/2.9 | ✓ Current best practice |
| Job queue | Python ThreadPoolExecutor | stdlib | ✓ Correct for single-node |
| DB | SQLite WAL | stdlib | ✓ Correct for offline tool |
| Footing calculator | React 19.1 + Vite 8 | 19.1/8.0 | ✓ Current React series |
| Landing page | Plain HTML/JS + Flask | — | Functional, not React |
| STRUDWIN runner | Python + pywinauto | Windows only | ✓ Correct for desktop app |

**React 19.1 is the current stable series** (19.x). The lockfile shows `react@19.1.0`
and `vite@8.0.0` — these are production-current as of 2026.

The landing page (`structcalc_landing.html`) is intentionally plain HTML — it
serves a local offline tool that starts with one command and needs no build step.
For a public SaaS product the React scaffold would replace it.

---

## 8. What is NOT yet built (tracked here, not hidden)

| Item | Status | Notes |
|------|--------|-------|
| Full IR `transform()` wired to saved_library | Partial | CLI wired; library save not called from pipeline yet |
| scipy MILP optimiser (`opt/solve.py`) | Stub | Interface defined; solver not called in pipeline |
| PDF/A-2b output intent | Stub | `pdfa.py` exists; ICC profile not embedded |
| Digital signature (`stamp.py`) | Stub | Hook present; not called |
| Astro/React landing page wired to FastAPI | Scaffold only | `struds-design-automation/web/` has Astro pages |
| DXF-to-calculator import UI button | Backend done | `/api/import/dxf` live; not wired in landing page |
| Per-floor STAAD loads for column design | Manual input | GF/FF 60% split is an estimate |
| Biaxial column check (IS 456 Cl 39.6) | Implemented | `design/biaxial_column.py` + `POST /api/column/biaxial`; Xu-based capacities are preliminary — verify final sections with a strain-compatibility solver |
| Strap SE (FG9→FG2) 12.19m replacement | Not resolved | Tutorial 16 documents the problem |

---

## 9. Single-command start

```powershell
# RAJAT VILLA project tools (Flask, port 5000)
python app_server.py

# Full automation engine (FastAPI, port 8000)
cd struds-design-automation
uvicorn struds.web.app:app --host 127.0.0.1 --port 8000

# Footing pressure calculator (React, port 5173)
pnpm dev

# CLI
struds check fixtures/rajat_villa.txt
struds parse fixtures/rajat_villa.txt
```

---

## 10. Non-negotiables (never relax these)

1. **BINDER-B never contains a calculation sheet** — asserted in `binder/registry.py`
2. **Bar marks are immutable once issued** — enforced at DB level
3. **Every `@OPTIMISE` result is re-verified** by an independent checker, not the solver
4. **Every applied line is reversible** via `@UNDO <txid>`
5. **No network calls at build time** — fully offline
6. **PE review gate blocks `@ISSUE`** until `status=CLEAR`
7. **All output: A4 landscape, 15mm margins, B&W vector** — `page_layout.py` is the single source
