- **Doc deviations corrected:** `Qty` unit exponents made physically consistent; `tau_c` callers beyond `eccentric_footing.py` fixed; two W4 test values (`depth_mm` 80â†’50 so the guard trips; `My_kNm` 180â†’250 so the solver path is entered) reconciled to their stated intent.

## Session update â€” W0â€“W4 commit + push (2026-12-14)

- Committed the W0â€“W4 work plus the accumulated session backlog as one commit (amended to fold in the mirrored session log): `7f579f0` â€” "feat: Func Eccentricity W0-W4 + accumulated session backlog".
- Pushed `master -> origin/master` (`584a3cb..7f579f0`); then fast-forwarded `origin/main` to match (`1d85ab0..7f579f0`) so the two branches stay identical per the workspace rule.
- Working tree clean; `creat.md`/`readme.md` are byte-identical mirrors.
- Next per spec: W5, the iterator/sizing controller consuming `governing` and `_REASONS`.

## Session update â€” Func Eccentricity W5 applied (2026-12-14)

- Source: `CODE-JUNCTION/Func Eccentricity.txt` "## Delivery W5 â€” `design()` proportions instead of checking".
- `src/struds/errors.py`: `CodeViolation` now carries `.result` (the last `_check` dict) so a failed search can report what it tried.
- `src/struds/components/eccentric_footing.py`: split `design()` into a bounded controller (`iterate=True` default, 50 mm growth, caps 6000 mm plan / 2000 mm depth / 40 iterations) over a new single-pass `_check()`; added `_growth_order`, `_grow`, `_validate`, and the `GROW_MM`/`MAX_DIMENSION_MM`/`MAX_DEPTH_MM`/`MAX_ITERATIONS` constants. A hopeless pad now raises `CodeViolation` (cap / oscillation / iteration limit) instead of returning a verdict.
- `tests/test_iterate.py` added (13 tests). `tests/test_bearing_status.py` + `tests/test_components.py` calls that assert a single-pass verdict now pass `iterate=False`.
- **Verify:** `pytest tests/test_iterate.py tests/test_bearing_status.py -q` â†’ 26 passed. Full suite 109 passed / 12 pre-existing `app_server` route failures (unchanged = spec's deferred W6.5). Ruff clean on `errors.py` + the changed tests. No `tests/golden` dir exists, so the spec's golden re-run is moot.
- **Doc deviations corrected (empirical):** `test_plan_cap_raises` / `test_cap_failure_carries_the_last_attempt` needed `max_iterations=300` (50 mm steps can't span 1000â†’6000 mm in the default 40, so they hit the iteration cap, not the dimension cap); `test_corner_pad_grows_both_free_sides` was changed because `_grow` grows exactly one axis per call, so it now asserts the corner order `("L","B")` and that `L` grows.
- Open follow-up from the spec: `app_server.py` / `components.html` need a `try` for the new `CodeViolation` (that is W6.5). Working tree left uncommitted.

## Session update â€” Func Eccentricity W6.5 applied (2026-12-14)

- Source: `CODE-JUNCTION/Func Eccentricity.txt` "## Delivery W6.5 â€” the component page is orphaned; restore the routes".
- `src/struds/components/__init__.py`: added `describe()` (name â†’ description) and exported it.
- `app_server.py`: documented and added the missing routes â€” `GET /design/` (serves `components.html`), `GET /components` (JSON from `describe()`), `POST /component/<name>` (dispatch; `CodeViolation` â†’ 422 with the partial `result`, `InputError` â†’ 400, `BdError` â†’ 500, `TypeError` â†’ 400, else 500). `CodeViolation` is caught before `InputError` because it is not a `ValueError`.
- `components.html`: a 422 with a `result` now renders the failing attempt and shows the reason, instead of throwing.
- `structcalc_landing.html`: already carried the `<a href="/design/">Component designer</a>` nav link â€” no change needed.
- `tests/test_design_routes.py` added (9 tests).
- **Verify:** `pytest tests/test_design_routes.py -q` â†’ 9 passed. Full suite **119 passed / 11 failed**, down from 12: W6.5 fixed `tests/test_components.py::test_designer_page_and_landing_link`. The 11 remaining are pre-existing app_server gaps outside W6.5's scope (`/staad`, `/project`, `/new-project`, `/drafting`, `/calculator/dxf`, module attrs `OUT`/`COLLECTIONS`), plus `test_component_routes_dispatch`, which now gets past `/components` but still expects 422 for `lift_well(wall_mm=50)` while `liftwell.design` raises a bare `ValueError` (â†’500).
- **Doc deviations corrected (empirical):** the spec assumed a four-component `REGISTRY`; the live one has six (adds `combined_footing_screen`, `strap_footing_screen`), so `test_component_list_covers_the_registry` asserts against the registry rather than a hard-coded four. The spec's landing-link and "existing `/design/` test in `test_workflow.py`" assumptions did not apply (link already present; no such test).
- Ruff: no new violations from these edits (`test_design_routes.py` clean; `app_server.py`/`__init__.py` findings are pre-existing, deferred to W37). Working tree left uncommitted.
