# Contributing

## Setup

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows
# or: source .venv/bin/activate  # Linux/macOS
pip install -e ".[dev]"
```

## Rules

- Every design check must cite the governing IS 456 / IS 800 clause in its
  docstring and have a corresponding test. See `standards_map.md`.
- Golden fixtures under `tests/golden/` and `tests/test_*_golden.py` lock
  observable behaviour; update them only with a documented reason.
- STRUDS desktop automation is Windows-only; keep GUI code behind
  `sys.platform` guards and skip tests on non-Windows runners.
- Run the local gate before pushing:

```bash
pytest tests/test_golden_footing.py tests/test_peb_golden.py tests/test_envelope.py -q
python -m tools.verify --phase repo
```

- CI runs `.github/workflows/verify.yml` and
  `.github/workflows/footing-peb-golden.yml` on every push/PR.
