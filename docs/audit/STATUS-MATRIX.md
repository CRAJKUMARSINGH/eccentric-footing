# Contact status matrix

Every member of ``struds.api.ContactStatus`` is accounted for exactly once,
either pinned by a footing golden row or explicitly recorded as
un-pinnable with the reason. The machine-readable copy is
``tests/golden/footing/_status_matrix.json``; this page is the readable one.
A new enum member fails ``tests/test_golden_status_matrix.py`` until it gets
a row.

| Status | Pinned by | Reason when not pinned |
|---|---|---|
| `FULL_CONTACT` | FG2 (interior rows) | — |
| `PARTIAL_CONTACT` | — | No RAJAT row lands outside the kern after growth; constructed by the property tests (`tests/test_props_contact.py`) instead of a project number |
| `NO_NET_COMPRESSION` | — | Needs net tension at the pad base; outside the RAJAT load envelope |
| `RESULTANT_OUTSIDE` | — | Engine raises `CodeViolation` before a fixture row can capture it; covered by the raising boundary rows |
| `SOLVER_DID_NOT_CONVERGE` | — | Numerical fallback; not constructible deterministically from a request |

Adding a member: extend the enum, add a matrix row (pinned or reasoned), and
update this table in the same change.
