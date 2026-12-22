# Changelog

## [Unreleased]

### Changed

- **Single design basis.** `project_basis.py` wraps
  `design-projects/rajat-villa/input/project_basis.json` — the sole source of truth for SBC
  (250 kN/m² net) and Df — plus the canonical FG position map.
  Generators, landing cards, binder scripts and AGENTS.md all read from it.
  Legacy 300 kN/m² gross basis strings retired.
- **Landing / Netlify path alignment.** `netlify.toml` now redirects `/app`,
  `/design`, `/new-project`, `/deploy-pack`, `/drafting`, `/lift` and soft
  `/api/*` + `/collections/*` fallbacks — no more hard 404s on the static site.
  Flask also serves `/calculator` (no-slash) and `/lift` as first-class routes.
- **Offline honesty on the landing page.** Every live-API catch block shows a
  clear "needs the local Flask server" message instead of raw `Failed to fetch`.
- **Binder grade consistency.** `generate_binder_A`/`B` footing-schedule pages
  and sheet footers corrected M20 → M25 (slab stays M20 — its own basis).
- **STRUDS phase-2 attach.** Range button (id 0x95F) preferred over ALL;
  Column-below-Node (id 0x423) added as a column-only fallback.
  `handle_assertions` re-checks the PID after every Ignore click.
- **Phase-2 snapshot gate.** `sections_already_ok()` reads the current `.std`
  without touching the STRUDS GUI; if B230x450 and C230x450 are already
  attached, phase 2 short-circuits with a confirmed report and exits cleanly.
  `ensure_std_export()` forces a fresh `.std` export when the file is missing
  or older than the `.bld`.
- **RCC design mode (design.exe) hardening.** strudwin.exe hands the session
  to design.exe and may exit, so phases 4/5 now locate the 'Mode-RCC design'
  window by design.exe PID (`find_rcc_window`/`rcc_window`) instead of
  strudwin parentage. `answer_design_dialog()` answers the design.exe modal
  chain — Excel ODBC error-126 warning (verified dismissal via
  SendMessageTimeout/mouse fallback, since posted BM_CLICK is ignored),
  'design files already exist' overwrite confirm (Yes), 'Select Load
  Combination' (first combo + OK), per-division 'Stirrup Detailing' reviews
  (Dia 10 / leg 4 then OK — bare OK just re-validates), 'not sufficient'
  notices and MFC debug asserts (Ignore). Phase 6 saves via design.exe
  File>Save and returns through Mode>Prepro when strudwin.exe is absent.

### Added

- `AUTOMATION_FAILURE_REGISTER.md` — persistent register of every observed
  STRUDS automation failure (AFR-01..AFR-09) with triggering operation, dialog
  evidence, root cause, corrective change and guarding regression test, plus an
  open-items table. Applies `CODE-JUNCTION/Ec chat.txt` Stage 1 / §3.
- `automation.html` + `automation_state.py` + `GET /automation`,
  `GET /api/automation/state`, `GET /api/automation/diagnostics` — read-only
  STRUDS execution dashboard (Ec chat.txt §J): execution-stage indicator (six
  states + IDLE, §B3 stage pipeline), live log, error/recovery panel and
  deliverables/revision browser. `automation_state.snapshot()` derives status
  from `output/pipeline_run.jsonl` and never drives the desktop.
- `project_basis.py` — canonical constants + `FG_POSITION` + `basis_dict()` +
  `is_boundary()` + `is_interior()` + `basis_line()`.
- `GET /api/basis` — JSON feed for the four landing basis cards.
- `GET /api/struds/sections` — desktop-free section inventory from RAJAT.std.
- `GET /lift`, `GET /lift/` — lift page route in Flask.
- `struds/units/` — `Qty` dimensional safety wrapper + `boundary.py` helpers
  (PATCH-W01 from Txt.txt).
- `struds/codes/tables.py` — grade-aware IS 456 Table 19/20; M25 tail corrected
  0.86→0.92 at pt=3.00 (PATCH-W02).
- `struds/errors.py` — typed `StrudsError` hierarchy: `InputError`,
  `CodeViolation`, `GeometryError`, `InteropError` (PATCH-W04).
- `ds/` — 21-sheet openpyxl generator (from GENERATE SHEETS 28.txt).

### Fixed

- `strap_footing.py` `_bars`: n now starts from steel demand; spacing limits
  adjust upward only; provided area is never below Ast_mm2 (PATCH-W03).
- `strap_footing.py` `design_single_pad`: `q_max` always assigned even when
  resultant is at or beyond the pad edge — no more `KeyError` (PATCH-W04).
- `strap_footing.py` `_tau_c`: accepts `fck` grade parameter; delegates to
  corrected multi-grade table (PATCH-W02).

### Fixed

- **Pinned depth is judged against the span/6 floor.** The 0.1.1 check compared
  against moment demand, so a merely doubly reinforced beam was reported as a
  shallow pinned one. `STRAP_PINNED_DEPTH_RATIO` separates the two.
- **Bar fit outranks shear.** `tau_c` is read from the steel, so a section
  whose bars cannot be placed has no shear capacity to report; verdict order
  is depth, lever, pinned depth, bar fit, shear.
- **The rear pad is sized for anchorage.** It starts at the top-bar
  `Ld + 8φ` rather than at the front pad's size; growth is then for hold-down
  only.
- **`_beam_depth` keeps the cover fraction inside the lever limit**
  (`LEVER_MAX`), so a searched beam is never born already past it.
- **`beam_width_mm` pins the cap, not just the seed.** It previously set the
  starting width only, so the section could still grow past the stated value.

### Added

- **Shear goes to stirrups, not to width.** `tc` is concrete alone; the excess
  goes into 2-leg T8 at a Cl 40.4 spacing, floored by the Cl 26.5.1.6 minimum
  and capped at `0.75d` / 300 mm. `tau_c,max` is the only remaining section
  failure, so the search no longer widens a beam until concrete alone carries
  the shear — which produced 1.5 m wide beams that could not develop their top
  bars.
- `beam["sv_mm"]`, `asv_mm2`, `vs_kN`, `stirrup_ok` and `sv_practical_ok`
  added; `sv_practical_ok` flags a legal-but-cramped 50 mm spacing — reported,
  not enforced.
- `tests/test_strap_gates.py` is now a pytest wrapper over the 121-gate
  `tools/gate_footing.py` harness (G120/G121 added; G85/G86 moved to the
  beam-face formula; G113 skips — no fixture reaches `beam_transverse` ahead
  of `front_pad`). Harness fixtures retuned where the new verdicts changed
  the reachable outcomes (G74/G88 uplift via capped rear, G95 via load,
  G99/G100 caps, G105 `_overloaded`, G107/G119 tolerances, G117 edge
  position).

Release notes: [docs/notes/0.1.2.md](docs/notes/0.1.2.md)

## [0.1.1] - 2026-12-15

### Added

- Added `tools/site.py` — Netlify publish-tree checker: broken refs, clean
  URLs, redirects, configured entry points, deploy-doc declaration drift, and
  `--orphans` reachability.
- Added `tools/docs.py` — markdown link/anchor checker over `docs/` and
  `docs/notes/`.
- Added `tools/gen_codes.py` + `docs/codes.md` — generated finding-code table
  from the `struds.codes` catalogue.
- Added `tools/release.py` + `make release` / `make release-check` — mechanical
  version bump, changelog rewrite, verify, commit and tag.
- Added `struds.codes` catalogue (`Sev`, `Code`, `ALL`, `BY_ID`),
  `Finding.meta` / `tagged()` / `is_()` / `from_code()`, and `struds.messages`
  wording leaf.
- Added docs-linting subsystem: `tools/prose.py`, `tools/prosefix.py`,
  `tools/_scope.py`, `tools/_mask.py`, `tools/_prose.py`, `docs/STYLE.md`.
- Added `tools/bootstrap.py` + `make bootstrap` / `make rebootstrap` —
  cross-platform venv creation that installs through the venv interpreter.
- Added `tools/help.py` — `make help` is the default target and lists every
  target with its `##` description, exiting 1 on an undescribed target.
- Added `tools/clean.py` — `make distclean` without `rm`; `--dry-run` and
  `--venv` variants (`distclean-dry`, `distclean-all`).
- Added `tools/changelog.py check` — structural CHANGELOG validation (one
  Unreleased, dated semver releases, notes files, tags, stale entries) wired
  in as a verify phase.
- Added `tools/std_sections.py` — desktop-free STAAD `.std` section readers
  (shape, snapshot, discover, advanced, digest) used by the pipeline gates.
- Added `tools/gate_repo.py` — nineteen repository invariants (R01–R19).
- Added `.github/workflows/verify.yml` + `packaged.yml`; packaged distribution
  renamed to `struds-legacy`; `__layer__` markers on both `struds` packages.
- Added `tests/test_strap_gates.py` — behaviour gates for
  `struds.components.strap`.

### Fixed

- **Beam shear is the couple, not the column load.** `vu` was `g * P_kN`, the
  whole factored column load, although the column bears straight onto the front
  pad. It is now `mu_beam / (0.7 * span_m)`, the couple reaction the beam
  actually spans. This was the single largest defect: shear failed at every
  realistic load and, because it is checked before the shape verdicts, it masked
  `beam_depth`, `beam_flexure`, `rear_uplift` and `front_pad` on nearly every
  call.
- **Rear uplift now raises.** `rear_uplift` returned a result dict like every
  other verdict, so a caller could not tell a plot finding from a feasible
  strap. It now raises `CodeViolation` with the last attempt in `.result`.
- **Top steel is the couple layer.** `ast_bottom` was `max(asc, min_steel,
  ast_top / 3)`, which on a lightly loaded strap made the two layers equal.
  The bottom layer is now held at its floor and the top kept at least 25 % above
  it, and `tv`/`tc` are re-read at the final `Ast`.
- **`beam_width_mm` is used.** It was validated and then ignored; the seed was
  always `column + 100`. An explicit width now pins the section so
  `beam_width` / `beam_transverse` can report against it.
- **Pinned depth gets its own verdict.** An explicit `beam_depth_mm` shallower
  than the moment needs now reports `beam_depth` after the lever check, instead
  of silently passing as a heavily doubly reinforced section.
- **`needs_strap` judges failed pads.** An infeasible pad returned `False`
  before its overhang was read, so the pad the strap exists to rescue was the
  one pad never offered the strap. Shape is now judged from geometry whenever
  geometry exists.
- Dead `fixed_width = seed_from_explicit = fixed_width_mm = ...` line removed.

### Changed

- Changed `Sev` to live in `struds.codes`, re-exported from `struds.checks`;
  severities gained `NOTE` and explicit `rank`.
- Changed `tools/verify.py` to run lint, docs, codes-doc, docs-links, prose,
  repo, changelog, test, packaged-test and gate phases, reporting every
  failure; `--phase`/`--all`/`--list` selection, phase announcements on
  stderr, and exit 2 for preflight failures.
- Changed `tools/release.py`: `--notes` (default `docs/notes/<version>.md`),
  changelog guard, `gh` CI guard with `--no-ci`, annotated tag from the notes
  file.
- `avail_anchor_mm` stays measured from the beam face; the centroid figure is
  added alongside as `avail_anchor_centroid_mm`.

Release notes: [docs/notes/0.1.1.md](docs/notes/0.1.1.md)
