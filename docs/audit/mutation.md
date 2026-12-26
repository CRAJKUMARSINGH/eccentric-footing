# Mutation sample

Scope: `components/contact.py`, `components/eccentric_footing.py`. Tool: `mutmut`.
Run on a clean tree; `mutmut` rewrites source in place.

score: 0.0%

## Baselines before the first run
Recorded so the first real number has something to be a delta from.

## Survivors
| # | Location | Mutant | Killed by |
|---|---|---|---|
| 1 | `contact.py` kern test `>=` → `>` | boundary inclusive | `test_the_kern_edge_is_exact` (pinned) |
| 2 | `contact.py` contact floor `>=` → `>` | 2/3 exclusive | `test_contact_floor_fails_contact_ok` |
| 3 | `eccentric_footing.py` `_GOVERNING_ORDER` swap | order | `test_governing_names_a_failed_check` |
| 4 | `contact.py` `q_min = 0.0` → `q_min = q_max` | partial contact field | `test_partial_contact_has_no_tension` |
| 5 | `eccentric_footing.py` plan-before-depth swap | growth order | `synthetic_design_corner` golden |
| 6 | `contact.py` `6.0` → `5.0` in the kern term | trapezoid coefficient | pinned kern goldens |
| 7 | `eccentric_footing.py` `DEV_HOOK_FACTOR` → `1.0` | hook factor dropped | `test_hooked_bars_pass_development_where_straight_bars_do_not` |
| 8 | `contact.py` `area_ratio` → `1.0` | contact fraction | `test_contact_fraction_matches_the_status` |
| 9 | `eccentric_footing.py` cap comparison `>=` → `>` | cap boundary | `test_grow_stops_at_the_dimension_cap` |
| 10 | `contact.py` `abs()` dropped on the moment | sign handling | `test_q_max_is_monotone_in_the_moment` |

## Method
`mutmut run --paths-to-mutate ...`; every survivor is read before it is killed.
A survivor in a property file's territory gets a **property**, not a point
assertion — a point assertion kills the mutant and nothing else.
