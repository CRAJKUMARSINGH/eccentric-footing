# Standards Traceability Map

| IS 456 Clause | Check | Implementation | Test |
|---|---|---|---|
| Cl 26.5.2.1(a) | Max steel, 4% of gross area | `src/struds/components/is456.py` | `tests/` column/beam suites |
| Cl 26.5.2.1(b) | Min steel, 0.12% (Fe415) of gross area | `src/struds/components/is456.py` | `tests/` min-steel tests |
| Cl 26.2.1.1 | Development length, deformed bar Fe415 | `src/struds/components/is456.py` | development-length tests |
| Cl 34.2.3.1 | Critical section for one-way shear at d from column face | `src/struds/components/eccentric_footing.py` | `tests/test_eccentric_footing_golden.py` |
| Cl 34.2.2 | Critical section for two-way shear at d/2 from column face | `src/struds/components/eccentric_footing.py` | `tests/test_eccentric_footing_golden.py` |
| Cl 31.6 / 34.1 | Bearing stress on footing | `src/struds/components/eccentric_footing.py` | `tests/test_golden_footing.py` |
| IS 800 Cl 7.1.2.1 | Column buckling (Perry-Robertson) | `peb/checks.py::_perry_robertson_fcd` | `tests/test_peb_golden.py` |
| IS 800 Cl 10 | Connection checks (knee/ridge/base) | `peb/checks.py::_check_connections` | `tests/test_peb_golden.py` |

> Every design check MUST have (a) a clause citation in its docstring and
> (b) a test in this table. New checks without a row here fail review.
