# AFR-NN — <title>

| Field | Value |
|---|---|
| **Symptom** | <what the operator sees> |
| **Status** | OPEN |
| **Scenario** | <fake_solver scenario name, e.g. mfc_assert_floor2> |
| **Expected** | <exit code int> |
| **Test** | tests/test_afr_regressions.py::test_open_afr_row |
| **P0** | <P0 or blank> |
| **First observed** | <date/run> |
| **Root cause** | <why> |
| **Fix** | <what changed> |
| **Evidence** | <receipt/evidence paths> |

## Reproduction

Offline: add/choose a `tests/fakes/fake_solver.py` scenario, add a row to the
machine table in `AUTOMATION_FAILURE_REGISTER.md`, run
`pytest tests/test_afr_regressions.py -k AFR-NN`.

Live: <manual steps on the STRUDS host>.

## Notes

<free text>
