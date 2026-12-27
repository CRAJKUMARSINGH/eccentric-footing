# Independent review checklist

Run by someone who did not write the code, on a clean clone, in order, stopping
at the first red. The author may not fill this in.

## 0. Environment

| Field | Value |
|---|---|
| reviewer | |
| date | |
| clone path | |
| commit sha (`git rev-parse HEAD`) | |
| python (`python -V`) | |
| OS | |

```bash
git clone <repo> /tmp/review-$$ && cd /tmp/review-$$
python -m venv .venv && . .venv/bin/activate && pip install -e .[dev]
python -m tools.baseline --check
```

`baseline --check` must pass **first**: a regression before any gate means the
rest is measuring a broken tree.

## 1. P1 — harness
| Gate | Command | Expected | ✅ | Init. |
|---|---|---|---|---|
| lint | `ruff check .` | exit 0 | | |
| docs | `python -m tools.docs` | every `src/` module listed | | |
| codes-doc | `python -m tools.codes_doc` | every clause cited is in `docs/CODES.md` | | |
| docs-links | `python -m tools.docs_links` | exit 0 | | |
| prose | `python -m tools.prose README.md docs/` | exit 0 | | |
| repo | `python -m tools.gate_repo --check` | R01–R26 pass | | |
| changelog | `python -m tools.gate_changelog --check` | entry present, valid prefix | | |
| nav | `pytest tests/test_nav_contract.py -q` | pass | | |

## 2. P2 — API
| Gate | Command | Expected | ✅ | Init. |
|---|---|---|---|---|
| design | `python -m tools.gate_design --check` | R09–R11 pass | | |
| runbook | `python -m tools.gate_runbook --check` | R12 pass | | |
| api | `python -m tools.gate_api --check` | `API_VERSION` matches the surface diff | | |
| apidoc | `python -m tools.gate_apidoc --check` | every public symbol documented | | |
| units | `python -m tools.gate_units --check` | allowlist holds | | |

## 3. P3 — numbers
| Gate | Command | Expected | ✅ | Init. |
|---|---|---|---|---|
| golden | `python -m tools.gate_golden --check` | 26 fixtures, all with a `§` rationale | | |
| tolerance | `python -m tools.gate_tolerance --check` | every row cites §1–§7 | | |
| coverage | `pytest -q --cov --cov-fail-under=90` on `components/contact.py`, `eccentric_footing.py` | ≥ 90 % | | |
| pragma | `python -m tools.gate_pragma --check` | no unannotated `# pragma` | | |
| matrix | `python -m tools.gate_matrix --check` | no empty cell | | |
| test | `pytest -q` | green except `KNOWN_RED` | | |
| packaged-test | `pytest -q tests/test_packaged.py` | pass against the built wheel | | |

## 4. P4 — sessions
| Gate | Command | Expected | ✅ | Init. |
|---|---|---|---|---|
| session | `python -m tools.gate_session --check` | `MAX_RECOVERIES` honoured, no silent pass | | |
| gate | `python -m tools.gate_gate --check` | `KNOWN_RED` did not grow | | |

## 5. P5 — PEB
| Gate | Command | Expected | ✅ | Init. |
|---|---|---|---|---|
| peb | `python -m tools.gate_peb --check` | P01–P10 pass | | |
| oracles | `pytest tests/oracles -q` | pass, divergence register matches | | |

## 6. P6 — envelope and mutation
| Gate | Command | Expected | ✅ | Init. |
|---|---|---|---|---|
| envelope | `python -m tools.design_envelope_run --sample s01 --dry-run` | all five stages, `dev_ok` counted not blocking | | |
| mutation | `python -m tools.gate_mutation --check` | score ≥ recorded | | |

## 7. P7 — release
| Gate | Command | Expected | ✅ | Init. |
|---|---|---|---|---|
| verify | `python -m tools.verify --all` | exit 0 | | |
| pack | `AUDIT-PACK.md` Δ column all filled, limitations listed | no empty cell | | |
| clean | `git status --porcelain` | empty | | |

## 8. Negative checks
A gate that only ever passes proves nothing. Introduce each fault, confirm red,
revert.

| Fault | Gate that must go red | ✅ | Init. |
|---|---|---|---|
| change one golden by 1 % past its tolerance | `gate_golden` | | |
| add a field to a public dataclass without a version bump | `gate_api` | | |
| delete a `KNOWN_RED` entry while leaving the test red | `gate_gate` | | |
| add a hold id to `severity.py` only | `gate_peb` P09 | | |
| hand-edit `peb/sections.py` | `gate_peb` P02 | | |
| `xfail` a test with no ticket | `gate_repo` | | |

## 9. Sign-off
| Verdict | |
|---|---|
| all gates green, negative checks red as expected | |
| reviewer signature | |
| anything unexplained (name it) | |
