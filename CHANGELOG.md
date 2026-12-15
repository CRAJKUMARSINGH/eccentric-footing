# Changelog

## [Unreleased]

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
- Added `tests/test_strap_gates.py` — 20 behaviour gates for
  `struds.components.strap` (G01, G72–G75, G81, G83–G87, G93, G95, G97–G100,
  G107, plus standalone `needs_strap` tests). G74 and G88 are marked `xfail`
  pending real fixtures from `gate_footing.py`; ~99 pending gate ids are
  reserved in `PENDING` for a follow-up paste.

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
- `avail_anchor_mm` is measured from the beam face, the point the bars
  actually leave the beam. The centroid figure is kept alongside as
  `avail_anchor_centroid_mm`.
